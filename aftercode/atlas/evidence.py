"""Compact evidence index. Native evidence remains under each engine's retention policy."""

import platform
import re
import sqlite3

from ..audit import store
from ..scout import store as scout_store
from ..scout.models import SIZES, now
from .contracts import Assignment, Evidence
from .registry import ToolOutput, registry


class Index:
    def __init__(self, report: dict):
        self.report = report
        self.records: dict[str, Evidence] = {}
        self.by_fingerprint: dict[str, str] = {}
        self.add(
            "atlas",
            "environment",
            f"{platform.system()} · Python {platform.python_version()} · {len(report['profiles'])} profiles",
            "observed",
            self.base,
        )
        for h in store.history(set()):
            if (
                h["scope"] == report["scope"]
                and h["id"] != report["id"]
                and h["status"] in {"complete", "partial"}
            ):
                parent = self.add(
                    "atlas",
                    "history",
                    "Earlier compatible audit · " + h["status"],
                    "observed",
                    "/api/audits/" + h["id"],
                )
                try:
                    previous = store.read(h["id"], set())
                except LookupError:
                    break
                for i, row in enumerate(previous["areas"]):
                    if row["findings"] and len(self.records) < 12:
                        self.add(
                            registry.modules[row["module"]],
                            "history",
                            f"{len(row['findings'])} earlier findings",
                            "confirmed"
                            if any(f["level"] == "confirmed" for f in row["findings"])
                            else "warning",
                            "/api/audits/" + h["id"] + "#/areas/" + str(i),
                            [parent],
                        )
                break

    @property
    def base(self):
        return "/api/audits/" + self.report["id"]

    def add(self, source, kind, summary, reliability, reference, related=()) -> str:
        key = f"e{len(self.records) + 1}"
        self.records[key] = Evidence(
            id=key,
            source=source,
            at=now(),
            project=self.report["project"],
            run=self.report["id"],
            type=kind,
            summary=summary[:220],
            reference=reference,
            reliability=reliability,
            related=list(related)[:12],
        )
        return key

    def collect(self, t: Assignment, rows: list[dict]) -> dict:
        output = {}
        for row in rows:
            agent = registry.modules[row["module"]]
            idx = next(i for i, a in enumerate(self.report["areas"]) if a is row)
            native = row.get("reference", self.base + "#/areas/" + str(idx))
            kind = {
                "project": "source",
                "sherlock": "source",
                "orbit": "pipeline",
                "scout": "browser",
                "nexus": "contract",
                "pixel": "visual",
                "bolt": "performance",
                "tesla": "draft",
            }[agent]
            ref = self.add(
                agent,
                kind,
                f"{row['module']} · {row['status']} · {len(row['evidence'])} observations · {len(row['findings'])} findings",
                "observed" if row["status"] == "tested" else "incomplete",
                native,
                t.inputs,
            )
            row["atlas_id"] = ref
            records = [ref]
            if agent == "bolt":
                for measurement in row["evidence"][:32]:
                    records.append(
                        self.add(agent, kind, measurement, "observed", native, [ref])
                    )
            for issue in row["findings"][:40]:
                item = self.add(
                    agent,
                    kind,
                    issue["title"] + " · " + issue["detail"],
                    issue["level"],
                    native,
                    [ref],
                )
                issue["atlas_id"] = item
                records.append(item)
                self.by_fingerprint[issue["fingerprint"]] = item
                if issue.get("capture"):
                    records.append(
                        self.add(
                            agent,
                            "screenshot",
                            "Marked visual observation",
                            "observed",
                            issue["capture"],
                            [item],
                        )
                    )
            if (
                agent == "pixel"
                and native.startswith("/api/pixel/")
                and row["status"] == "tested"
            ):
                screen = "x".join(map(str, SIZES[row["profile"]]))
                records.append(
                    self.add(
                        agent,
                        "screenshot",
                        "Current visual capture",
                        "observed",
                        native + "/" + screen + "/current",
                        [ref],
                    )
                )
            if agent in {"scout", "nexus", "tesla"} and native.startswith(
                "/api/scout/runs/"
            ):
                try:
                    artifacts = scout_store.read(native.split("/")[-1]).get(
                        "artifacts", []
                    )
                except (LookupError, ValueError, OSError, sqlite3.Error):
                    artifacts = []
                for name in artifacts[:12]:
                    if re.fullmatch(r"[\w-]+\.(jpg|zip)", name):
                        records.append(
                            self.add(
                                agent,
                                "trace" if name.endswith(".zip") else "screenshot",
                                "Retained SCOUT artifact",
                                "observed",
                                native + "/files/" + name,
                                [ref],
                            )
                        )
            t.outputs.extend(records)
            output[agent] = ToolOutput(
                status=row["status"],
                evidence=records,
                findings=[i["fingerprint"] for i in row["findings"]],
            ).model_dump()
        return output

    def snapshot(self):
        for pair in self.report["links"]:
            a = self.by_fingerprint.get(pair["from"])
            b = self.by_fingerprint.get(pair["to"])
            if a and b:
                for start, end in [(a, b), (b, a)]:
                    refs = self.records[start].related
                    if end not in refs and len(refs) < 16:
                        refs.append(end)
        return [r.model_dump() for r in self.records.values()]
