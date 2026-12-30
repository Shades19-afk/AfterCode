"""Distribution entry point. The historical CLI remains byte-for-byte intact."""

import argparse
import json
import sys

from .doctor import available, check


def main():
    if sys.argv[1:2] == ["mcp"]:
        from .mcp import serve

        serve(sys.argv[2:])
        return
    if sys.argv[1:2] not in (["doctor"], ["serve"]):
        from ..__main__ import main as legacy

        legacy()
        return
    parser = argparse.ArgumentParser(prog="aftercode " + sys.argv[1])
    parser.add_argument("--port", type=int, default=8765)
    if sys.argv[1] == "doctor":
        parser.add_argument("--json", action="store_true")
    args = parser.parse_args(sys.argv[2:])
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port from 1 to 65535.")
    if sys.argv[1] == "doctor":
        rows = check(args.port)
        if args.json:
            print(json.dumps(rows))
        else:
            for row in rows:
                print("{name:22} {state:20} {detail}".format(**row))
    else:
        if not available(args.port):
            parser.error("Port unavailable. Try aftercode serve --port 8877.")
        import uvicorn

        uvicorn.run("aftercode.api:app", host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
