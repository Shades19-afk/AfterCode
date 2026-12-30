"""Minimal stdio tool server. No tool accepts a path, code or browser target."""

import argparse
import json
import sys

from .doctor import ROOT, check

TOOLS = {
    "environment": "Check local AfterCode prerequisites. No provider calls.",
    "inspect_sample": "Run the read-only static inspector on the bundled tiny sample.",
}


def call(method: str, params: dict) -> dict:
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "aftercode-local", "version": "0.12.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {
            "tools": [
                {
                    "name": key,
                    "description": value,
                    "inputSchema": {
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False,
                    },
                    "annotations": {"readOnlyHint": True},
                }
                for key, value in TOOLS.items()
            ]
        }
    if method != "tools/call":
        raise LookupError
    name = params.get("name")
    if (
        not isinstance(name, str)
        or name not in TOOLS
        or params.get("arguments", {}) != {}
    ):
        raise ValueError
    if name == "environment":
        result = check()
    else:
        from ..engine import audit

        result = [item.model_dump() for item in audit(str(ROOT / "examples/tiny"))]
    return {"content": [{"type": "text", "text": json.dumps(result)}]}


def serve(args: list[str]):
    argparse.ArgumentParser(prog="aftercode mcp").parse_args(args)
    ready = False
    while line := sys.stdin.buffer.readline(65537):
        if len(line) > 65536:
            return
        response: dict = {"jsonrpc": "2.0", "id": None}
        try:
            msg = json.loads(line)
            if (
                not isinstance(msg, dict)
                or msg.get("jsonrpc") != "2.0"
                or not isinstance(msg.get("method"), str)
            ):
                raise ValueError
            if "id" not in msg:
                continue
            response["id"] = msg["id"]
            method = msg["method"]
            params = msg.get("params", {})
            if (
                not isinstance(params, dict)
                or not ready
                and method not in ("initialize", "ping")
            ):
                raise ValueError
            response["result"] = call(method, params)
            ready = ready or method == "initialize"
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            response["error"] = {"code": -32700, "message": "Invalid JSON"}
        except ValueError:
            response["error"] = {
                "code": -32602,
                "message": "Invalid request or arguments",
            }
        except LookupError:
            response["error"] = {"code": -32601, "message": "Unknown method"}
        except (OSError, ImportError, RuntimeError):
            response["error"] = {"code": -32603, "message": "Check local prerequisites"}
        print(json.dumps(response), flush=True)
