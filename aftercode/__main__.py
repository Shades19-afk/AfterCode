import argparse
import sys
from pathlib import Path

from .engine import audit
from .scout import cli as scout


def main():
    cli = argparse.ArgumentParser(prog="aftercode")
    sub = cli.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve")
    scout.configure(sub)
    scan = sub.add_parser("scan")
    scan.add_argument("path", nargs="?", default=".")
    scan.add_argument("--json", action="store_true")
    diagnose = sub.add_parser("diagnose", help="Analyze a local log or stdin (-)")
    diagnose.add_argument("path", nargs="?", default="-")
    diagnose.add_argument("--json", action="store_true")
    args = cli.parse_args()
    if args.cmd == "test":
        raise SystemExit(scout.test(args))
    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("aftercode.api:app", host="127.0.0.1", port=8765)
        return
    try:
        if args.cmd == "diagnose":
            from .ingest import MAX_BYTES
            from .orbit import analyze, render

            if args.path == "-":
                data = sys.stdin.buffer.read(MAX_BYTES + 1)
            else:
                path = Path(args.path)
                if not path.is_file():
                    cli.error("Expected a regular log file.")
                with path.open("rb") as stream:
                    data = stream.read(MAX_BYTES + 1)
            report = analyze(data)
            output = report.model_dump_json() if args.json else render(report)
            sys.stdout.buffer.write((output + "\n").encode("utf-8"))
            return
        for e in audit(args.path):
            print(
                e.model_dump_json()
                if args.json
                else f"{e.status.upper():6} {e.check} [{e.location}] {e.detail} {e.action}"
            )
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
