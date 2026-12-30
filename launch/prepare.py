"""Derive site inputs from verified local packages and the frozen application revision."""

import gzip
import hashlib
import io
import json
import os
import subprocess
import tarfile
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
base = here.parent
art = Path(os.getenv("AFTERCODE_RELEASES", base.parent / "artifacts"))
revision = "591e0413510feea64509a50364633f8deefe428a"
out = here / "inputs"
out.mkdir(exist_ok=True)
downloads = out / "downloads"
downloads.mkdir(exist_ok=True)
pins = {
    "aftercode-local-preview.zip": "b48ae4d58bf492297d65c096b6eceebfb4a32bf598921d76c044939b9c519ce8",
    "aftercode-local-preview-0.12.0.tgz": "d622dda2f03de2277bd72f9f12c899e848d65694c0f15248fd286a9b330269b7",
    "aftercode-local-0.12.0.vsix": "a3bcb89ed5170c1280a65dc801ce115596100f2be5f0c3f063a3f6bb64aebe37",
}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=base)


def original(path):
    return git("show", revision + ":" + path)


def record(path):
    return json.loads(original("benchmarks/" + path + ".json"))


def save(name, data):
    (out / name).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


def archive(name, entries):
    raw = io.BytesIO()
    if name.endswith(".tgz"):
        with tarfile.open(fileobj=raw, mode="w") as tar:
            for path, data in sorted(entries.items()):
                item = tarfile.TarInfo("package/" + path)
                item.mode = 0o755 if path.endswith("aftercode.cjs") else 0o644
                item.size = len(data)
                tar.addfile(item, io.BytesIO(data))
        return gzip.compress(raw.getvalue(), mtime=0)
    with zipfile.ZipFile(raw, "w") as z:
        for path, data in sorted(entries.items()):
            entry = zipfile.ZipInfo(path)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    return raw.getvalue()


release = []


def stage(name, data, kind, version):
    if version != "0.12.0":
        raise ValueError("Preview version mismatch")
    (downloads / name).write_bytes(data)
    release.append(
        {
            "kind": kind,
            "file": name,
            "version": version,
            "bytes": len(data),
            "sha256": digest(data),
        }
    )


runtime = [
    "requirements.txt",
    "requirements-code.txt",
    "requirements-ai.txt",
    "Start-AfterCode.cmd",
    "benchmarks/evaluation/history.json",
    "benchmarks/evaluation/report.json",
]
manuals = [
    "INSTALLATION",
    "PRIVACY",
    "SECURITY",
    "GETTING_STARTED",
    "TROUBLESHOOTING",
    "USER_GUIDE",
    "THIRD_PARTY_NOTICES",
]
docs = {key + ".md": original(key + ".md") for key in manuals}
docs["README.md"] = (
    b"# AfterCode 0.12.0 preview\n\nSee INSTALLATION.md, GETTING_STARTED.md and USER_GUIDE.md. Review PRIVACY.md before recording or sharing evidence. This preview has no independent repair executor.\n"
)
for name, pin in pins.items():
    data = (art / name).read_bytes()
    if digest(data) != pin:
        raise ValueError(f"Unapproved archive {name}")
    if name.endswith(".vsix"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            stage(
                name,
                data,
                "editor",
                json.loads(z.read("extension/package.json"))["version"],
            )
        continue
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files = {p: z.read(p) for p in z.namelist() if not p.endswith("/")}
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            files = {
                p.name.removeprefix("package/"): t.extractfile(p).read()
                for p in t
                if p.isfile()
            }
    entries = {
        p: v
        for p, v in files.items()
        if p.startswith(
            ("aftercode/", "web/out/", "examples/tiny/", "examples/scout/", "notices/")
        )
        or p
        in runtime
        + ["package.json", "distribution/aftercode.cjs", "web/package-lock.json"]
    }
    if (
        not set(
            runtime
            + ["aftercode/api.py", "web/out/index.html", "distribution/aftercode.cjs"]
        )
        <= entries.keys()
    ):
        raise ValueError("Incomplete package")
    stage(
        name,
        archive(name, entries | docs),
        "bundle" if name.endswith(".zip") else "npm",
        json.loads(entries["package.json"])["version"],
    )

paths = (
    git(
        "ls-tree",
        "-r",
        "--name-only",
        revision,
        "aftercode",
        "web",
        "distribution",
        "examples/scout",
        "examples/tiny",
        *runtime,
    )
    .decode()
    .splitlines()
)
source = {path: original(path) for path in paths}
stage(
    "aftercode-source-0.12.0.zip",
    archive("source.zip", source | docs),
    "source",
    json.loads(source["distribution/package.json"])["version"],
)
save("release.json", release)
save("docs.json", {k: v.decode() for k, v in docs.items() if k != "README.md"})


def only(row, keys):
    return {key: row[key] for key in keys.split()}


four = record("results/metrics")
five = record("5d/results/metrics")
forge = record("forge/results")["rows"]
primary = [value for key, value in forge.items() if key.endswith("+")]
pixel = original("PIXEL.md").decode()
if "54 / 54" not in pixel or "22 / 32" not in pixel or len(primary) != 32:
    raise ValueError("Refresh study mapping")
studies = {
    "browser": {
        k: only(four[k], "tp fp fn completed skipped inconclusive precision recall")
        for k in ["automatic", "assisted"]
    },
    "integrated": {
        k: {
            mode: only(
                v[mode], "tp fp fn tn tested skipped inconclusive precision recall"
            )
            for mode in ("confirmed", "inclusive")
        }
        for k, v in list(five.items())[:3] + list(five["D"].items())
    },
    "bolt": record("bolt_results")["summary"],
    "pixel": {"cases": 54, "confirmed": 22, "warnings": 32},
    "ai": {
        k: only(v, "name top1 top3 coverage unsupported abstention")
        for k, v in record("evaluation/report")["metrics"].items()
    },
    "retrieval": {
        k: only(v, "file_at_1_3_5 function_at_1_3_5 top1 top3 unsupported abstention")
        for k, v in record("retrieval/metrics").items()
    },
    "repair": {
        "retained": sum(int(v["retained"]) for v in primary),
        "eligible": len(primary),
        "attempts": sum(len(v["attempts"]) for v in primary),
    },
}
save("studies.json", studies)
# Use only the relevant original handlers, isolated from the fixture's network and file controls.
fixture = original("examples/scout/index.html").decode()
add = fixture[
    fixture.index('el("add").onclick') : fixture.index('el("saved").textContent')
]
profile = fixture[
    fixture.index('el("saved").textContent') : fixture.index('el("open").onclick')
]
save("handlers.json", {"note": add.strip(), "profile": profile.strip()})
print("Prepared", len(release), "packages from", revision)
