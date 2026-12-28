"""Project-local BM25 with bounded structural expansion and explicit score reasons."""

import math
import posixpath
import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from typing import Literal

from pydantic import Field

from ..bolt.models import digest
from ..scout.models import Strict
from .syntax import key, words


class Search(Strict):
    query: str = Field(default="", max_length=1200)
    top_k: int = Field(default=5, ge=1, le=12)
    strategy: Literal["lexical", "hybrid"] = "hybrid"
    depth: int = Field(default=1, ge=0, le=3)
    structure: float = Field(default=1.0, ge=0, le=3)
    git_weight: float = Field(default=0.4, ge=0, le=2)
    offset: int = Field(default=0, ge=0, le=16000)
    focus: str = Field(default="", max_length=24)
    share_embeddings: bool = False
    embedding: str = Field(default="", pattern=r"^[a-zA-Z0-9._:/-]{0,100}$")


def hints(text: str) -> list[str]:
    return list(dict.fromkeys(words(text[:4096])))[:64]


def resolve(path: str, spec: str, paths: dict) -> str:
    py = path.endswith(".py")
    if py:
        n = len(spec) - len(spec.lstrip("."))
        module = spec[n:].replace(".", "/")
        base = (
            posixpath.join(posixpath.dirname(path), "../" * (n - 1), module)
            if n
            else module
        )
    elif spec.startswith("."):
        base = posixpath.join(posixpath.dirname(path), spec)
    else:
        return ""
    base = posixpath.normpath(base)
    candidates = (
        [base + ".py", base + "/__init__.py"]
        if py
        else [
            base,
            *[
                base + s
                for s in (
                    ".ts",
                    ".tsx",
                    ".js",
                    ".jsx",
                    ".mjs",
                    ".cjs",
                    "/index.ts",
                    "/index.tsx",
                    "/index.js",
                    "/index.jsx",
                )
            ],
        ]
    )
    found = [p for p in candidates if p in paths]
    return found[0] if len(found) == 1 else ""


def public(c: dict) -> dict:
    return {
        k: v
        for k, v in c.items()
        if k not in {"terms", "body_hash", "calls", "git_hash"}
    }


class Index:
    def __init__(self, files: dict, state: dict):
        self.files = files
        self.git = state.get("git", {})
        self.nodes: dict[str, dict] = {}
        self.adj: dict[str, list[dict]] = defaultdict(list)
        self.postings: dict[str, dict[str, int]] = defaultdict(dict)
        self.lengths: dict[str, int] = {}
        self.members: dict[str, list[str]] = defaultdict(list)
        self.symbols: dict[str, list[str]] = defaultdict(list)
        for path, file in files.items():
            for c in file["chunks"]:
                k = c["id"]
                self.members[path].append(k)
                self.nodes[k] = {
                    **c,
                    "path": path,
                    "language": file["language"],
                    "revision": file["revision"],
                    "imports": file["imports"],
                    "exported": c["symbol"] in file["exports"],
                }
                if c["symbol"]:
                    self.symbols[c["symbol"]].append(k)
                terms = Counter(c["terms"])
                terms.update(
                    words(path + " " + c["symbol"] + " " + " ".join(c["routes"]))
                )
                for word, tf in terms.items():
                    self.postings[word][k] = tf
                self.lengths[k] = sum(terms.values())
        self.average = sum(self.lengths.values()) / max(1, len(self.nodes))
        for path, file in files.items():
            targets = {
                p for spec in file["imports"] if (p := resolve(path, spec, files))
            }
            owner = self.members[path][0]
            for target in sorted(targets):
                self.connect(owner, self.members[target][0], "import", True)
            for k in self.members[path]:
                c = self.nodes[k]
                if c["exported"] and owner != k:
                    self.connect(owner, k, "export", True)
                for name in c["calls"]:
                    matches = [
                        i
                        for i in self.symbols[name]
                        if self.nodes[i]["path"] == path
                        or self.nodes[i]["path"] in targets
                        and self.nodes[i]["exported"]
                    ]
                    if len(matches) == 1 and matches[0] != k:
                        self.connect(
                            k,
                            matches[0],
                            "component"
                            if self.nodes[matches[0]]["kind"] == "component"
                            else "reference",
                            False,
                        )

    def connect(self, a, b, kind, verified):
        edge = {"from": a, "to": b, "kind": kind, "verified": verified}
        for i in (a, b):
            self.adj[i].append(edge)

    def graph(self, start: str, depth: int) -> dict:
        seen = {start}
        frontier = [start]
        edges: list[dict] = []
        for _ in range(depth):
            more = []
            for k in frontier:
                for edge in self.adj[k]:
                    other = edge["to"] if edge["from"] == k else edge["from"]
                    if other not in seen and len(seen) < 32:
                        seen.add(other)
                        more.append(other)
                    if other in seen and edge not in edges and len(edges) < 64:
                        edges.append(edge)
            frontier = more
        return {"nodes": [public(self.nodes[k]) for k in sorted(seen)], "edges": edges}

    def rank(
        self,
        s: Search,
        extra: list[str] | None = None,
        location="",
        path_hash="",
        component="",
        semantic: dict | None = None,
    ) -> list[dict]:
        query = s.query.replace("\\", "/")
        tokens = set(hints(query)) | set(extra or [])
        scores: dict[str, float] = defaultdict(float)
        reasons: dict[str, list[str]] = defaultdict(list)

        def add(i, score, label):
            if score > 0:
                scores[i] += score
                reasons[i].append(label)

        for token in sorted(tokens):
            hits = self.postings.get(token, {})
            idf = math.log(1 + (len(self.nodes) - len(hits) + 0.5) / (len(hits) + 0.5))
            for k, tf in hits.items():
                scores[k] += (
                    idf
                    * tf
                    * 2.2
                    / (
                        tf
                        + 1.2 * (0.25 + 0.75 * self.lengths[k] / max(self.average, 1))
                    )
                )
        for k in scores:
            reasons[k].append("lexical BM25")
        if s.strategy == "hybrid":
            for k, c in self.nodes.items():
                path = c["path"]
                name = c["symbol"]
                if name and (key(name) in tokens or digest(name)[:12] == component):
                    add(k, 12 * s.structure, "exact symbol")
                if any(digest(r)[:16] == path_hash or r in query for r in c["routes"]):
                    add(k, 15 * s.structure, "route")
                short = PurePosixPath(path).name
                if short.casefold() in query.casefold():
                    add(k, (8 if path in query else 4) * s.structure, "file path")
                match = re.search(
                    re.escape(short) + r'["\x27]?(?:[:(]|,\s*line\s+)(\d+)', query
                )
                loc = re.fullmatch(r"source ([0-9a-f]{10}) line (\d+)", location)
                line = (
                    int(loc[2])
                    if loc and loc[1] == digest(path)[:10]
                    else int(match[1][:9])
                    if match
                    else 0
                )
                if c["start"] <= line <= c["end"] and line:
                    add(
                        k,
                        (22 + 3 / (1 + c["end"] - c["start"])) * s.structure,
                        "recorded line",
                    )
                if semantic:
                    add(k, max(0, semantic.get(k, 0)) * 4, "semantic similarity")
            seeds = sorted(scores, key=lambda k: -scores[k])[:4]
            for root in seeds:
                base = min(scores[root], 12)
                visited = {root}
                near = {root}
                for level in range(s.depth):
                    near = {
                        other
                        for k in near
                        for e in self.adj[k][:32]
                        for other in (e["from"], e["to"])
                    } - visited
                    visited.update(near)
                    for k in sorted(near):
                        if k not in seeds:
                            add(
                                k,
                                base * 0.28 ** (level + 1) * s.structure,
                                "dependency proximity",
                            )
            recent = {
                path
                for change in self.git.get("history", [])
                for path in change["paths"]
            }
            for k in scores:
                path = self.nodes[k]["path"]
                if k in self.git.get("changes", {}).get(path, []):
                    add(k, s.git_weight, "working tree change")
                elif path in recent:
                    add(k, s.git_weight / 2, "recent file history")
        result = []
        seen = set()
        for k in sorted(
            scores,
            key=lambda i: (-scores[i], self.nodes[i]["path"], self.nodes[i]["start"]),
        ):
            c = self.nodes[k]
            identity = (c["path"], c["body_hash"], c["symbol"])
            if identity not in seen:
                seen.add(identity)
                result.append(
                    {
                        **public(c),
                        "score": round(scores[k], 3),
                        "reasons": list(dict.fromkeys(reasons[k])),
                    }
                )
            if len(result) >= s.top_k:
                break
        return result
