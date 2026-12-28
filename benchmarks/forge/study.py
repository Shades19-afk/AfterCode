"""Resumable local Qwen runs. No target is imported or executed."""

import argparse
import asyncio
import difflib
import json
import os
import sys
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from cases import CASES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from aftercode.api import db
from aftercode.atlas.contracts import Inference
from aftercode.bolt.models import digest
from aftercode.forge.context import prepare, preview
from aftercode.forge.engine import LocalWriter, generate
from aftercode.forge.library import update, view
from aftercode.forge.models import Generate, Objective
from aftercode.intelligence.catalog import build

# Independently labelled changed-line scope, relative to the declaration.
ALLOWED = [
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    2,
    3,
    4,
    2,
]
CONTROLS = {
    "blank": ({"expected": ""}, "Requires developer clarification"),
    "missing": ({"regression": ""}, "Requires additional evidence"),
    "protected": ({"path": "tests/test_board.py"}, "Unsupported repair"),
    "stale": ({"run": "missing", "investigation": "missing"}, "Stale investigation"),
}


def setup(root):
    os.environ["AFTERCODE_DB"] = str(root / "study.sqlite")
    projects = {}
    with closing(db()) as c, c:
        for name, _, _, _, _, body, *extra in CASES:
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((body + "\n").encode())
            if extra:
                p.with_name("schema.ts").write_bytes(extra[0].encode())
            folder = name.split("/")[0]
            if folder not in projects:
                projects[folder] = c.execute(
                    "INSERT INTO projects(path) VALUES(?)", (str(root / folder),)
                ).lastrowid
    for k in projects.values():
        build(k, {})
    return projects


def objective(i, projects, context):
    name, symbol, category, observed, expected, *_ = CASES[i - 1]
    folder, path = name.split("/", 1)
    return Objective(
        project=projects[folder],
        category=category,
        path=path,
        symbol=symbol,
        observed=observed,
        expected=expected,
        regression="Compare the reported case with an unchanged normal input and check both outcomes.",
        context=context,
    )


def jobs():
    for i, row in enumerate(CASES, 1):
        for use in [bool(i % 2), not bool(i % 2)] if len(row) > 6 else [True]:
            yield str(i) + ("+" if use else "-"), i, use


def measure(q, p, i):
    result = {
        "attempts": [a.model_dump() for a in p.attempts],
        "state": p.state,
        "reason": p.reason,
        "retained": p.available,
        "regenerations": p.regenerations,
        "shared": len(p.shared),
        "category": p.category,
    }
    if p.available:
        v = view(p.id)
        if v.stale or not p.handoff:
            raise ValueError("Invalid candidate")
        old = v.original.splitlines()
        new = v.proposed.splitlines()
        changed = [
            (a + 1, b, c, d)
            for tag, a, b, c, d in difflib.SequenceMatcher(
                None, old, new, autojunk=False
            ).get_opcodes()
            if tag != "equal"
        ]
        line = ALLOWED[i - 1]
        touched = [
            a.path
            for a, b in zip(p.handoff.originals, p.handoff.proposed, strict=True)
            if a != b
        ]
        result.update(
            correct_file=touched == [CASES[i - 1][0].split("/", 1)[1]],
            extra=any(a < line or b > line or d - c > 1 for a, b, c, d in changed),
            changed=changed,
            revision=p.target.revision,
            patch_hash=digest(v.diff),
        )
        update(p.id)
    return result


def summary(data):
    rows = data["rows"]
    if data["meta"]["inputs"] != digest([CASES, ALLOWED, CONTROLS]) or set(
        data["meta"]["prompts"]
    ) != {k for k, _, _ in jobs()}:
        raise ValueError("Mismatched study inputs")
    if set(rows) != {k for k, _, _ in jobs()} or data["controls"] != {
        k: v[1] for k, v in CONTROLS.items()
    }:
        raise ValueError("Incomplete study")
    for key, i, use in jobs():
        r = rows[key]
        attempts = r["attempts"]
        if (
            len(attempts) not in (1, 2)
            or r["regenerations"] != len(attempts) - 1
            or r["category"] != CASES[i - 1][2]
            or r["shared"] != 1 + int(use and len(CASES[i - 1]) > 6)
            or any(
                a["syntax"]
                and not a["applicable"]
                or a["applicable"]
                and not a["structured"]
                for a in attempts
            )
        ):
            raise ValueError("Inconsistent attempt history")
        if r["retained"]:
            line = ALLOWED[i - 1]
            extra = any(
                a < line or b > line or d - c > 1 for a, b, c, d in r["changed"]
            )
            if (
                not attempts[-1]["syntax"]
                or attempts[-1]["reason"]
                or not r["changed"]
                or not r["patch_hash"]
                or r["state"]
                not in {"Verification unavailable", "Awaiting verification"}
                or r["extra"] != extra
            ):
                raise ValueError("Inconsistent candidate metadata")
        elif (
            r["state"] != "Rejected"
            or not r["reason"]
            or r["reason"] != attempts[-1]["reason"]
        ):
            raise ValueError("Missing rejection evidence")
    for name, group in [
        ("main", [rows[k] for k, i, use in jobs() if use]),
        ("paired+", [rows[k] for k, i, use in jobs() if use and len(CASES[i - 1]) > 6]),
        ("paired-", [rows[k] for k, i, use in jobs() if not use]),
    ]:
        attempts = [a for r in group for a in r["attempts"]]
        if any(
            a["calls"] != 1
            or not a["input_tokens"]
            or a["input_tokens"] < 0
            or not a["output_tokens"]
            or a["output_tokens"] < 0
            or a["latency_ms"] <= 0
            or a["provider_failures"]
            for a in attempts
        ):
            raise ValueError("Incomplete provider measurements")
        print(
            name,
            len(group),
            len(attempts),
            {
                key: sum(a[key] for a in attempts)
                for key in (
                    "structured",
                    "applicable",
                    "syntax",
                    "latency_ms",
                    "input_tokens",
                    "output_tokens",
                    "provider_failures",
                )
            },
            {
                key: sum(r.get(key, 0) for r in group)
                for key in ("retained", "correct_file", "extra", "regenerations")
            },
            Counter(a["reason"] for a in attempts if a["reason"]),
        )
    print(
        "Rejections", [(k, r["reason"]) for k, r in rows.items() if not r["retained"]]
    )
    print("Additional lines", [k for k, r in rows.items() if r.get("extra")])


async def run(root, args):
    projects = setup(root)
    base = objective(1, projects, True)
    controls = {
        k: preview(base.model_copy(update=values)).eligibility
        for k, (values, _) in CONTROLS.items()
    }
    if controls != {k: v[1] for k, v in CONTROLS.items()}:
        raise ValueError(controls)
    prompts = {}
    for k, i, use in jobs():
        ctx = prepare(objective(i, projects, use))
        if len(CASES[i - 1]) > 6 and len(ctx.plan.shared) != 1 + int(use):
            raise ValueError(k)
        prompts[k] = digest(ctx.prompt)
    if args.check:
        print("Ready", len(prompts), controls)
        return
    config = Inference(model="qwen3.5:4b", share=True, timeout=60)
    client = LocalWriter(config)
    try:
        model = next(
            m["digest"]
            for m in (await client.data("/tags"))["models"]
            if m["name"] == config.model
        )
    finally:
        await client.close()
    sources = [
        ROOT / "aftercode" / "forge" / f
        for f in ("models.py", "engine.py", "context.py", "library.py", "integrity.py")
    ]
    meta = {
        "model": model,
        "settings": config.model_dump(),
        "prompts": prompts,
        "inputs": digest([CASES, ALLOWED, CONTROLS]),
        "engine": digest([f.read_text(encoding="utf8") for f in sources]),
    }
    path = args.run
    data = (
        json.loads(path.read_text())
        if path.exists()
        else {"meta": meta, "controls": controls, "rows": {}}
    )
    if data["meta"] != meta or data["controls"] != controls:
        raise ValueError("Use a fresh output file for changed inputs")
    for k, i, use in jobs():
        if k in data["rows"]:
            continue
        q = objective(i, projects, use)
        plan = preview(q)
        output = await generate(
            Generate(objective=q, approval=plan.approval, share=True, prepare=True)
        )
        row = measure(q, output.candidates[0], i)
        data["rows"][k] = row
        tmp = path.with_suffix(".partial")
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
        tmp.replace(path)
        print(k, row["state"], [a["reason"] for a in row["attempts"]], flush=True)
        if any(a["provider_failures"] for a in row["attempts"]):
            raise ValueError("Provider failure recorded. Do not score as a pass.")
    summary(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--run", type=Path)
    mode.add_argument("--score", type=Path)
    args = parser.parse_args()
    if args.score:
        summary(json.loads(args.score.read_text()))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(run(Path(tmp).resolve(), args))
