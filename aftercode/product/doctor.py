"""Local capability probes. Never import the application or issue provider requests."""

import os
import shutil
import socket
import sys
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def available(port: int) -> bool:
    try:
        with socket.socket() as sock:
            if sys.platform != "win32":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False


def browser() -> bool:
    candidates = [
        Path("/opt/google/chrome/chrome"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    ]
    for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if key in os.environ:
            candidates.append(
                Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe"
            )
    if any(p.is_file() for p in candidates):
        return True
    if find_spec("playwright"):
        try:
            from playwright.sync_api import Error, sync_playwright

            with sync_playwright() as pw:
                path = Path(pw.chromium.executable_path)
                return path.is_file() and any(
                    path.parents[2].glob("chromium_headless_shell-*")
                )
        except (Error, OSError, RuntimeError):
            return False
    return False


def check(port: int | None = 8765) -> list[dict[str, str]]:
    rows = []

    def add(name: str, state: str, fix: str):
        rows.append({"name": name, "state": state, "detail": fix})

    add(
        "Python",
        "available" if sys.version_info >= (3, 12) else "unsupported",
        sys.version.split()[0] + " · use Python 3.12",
    )
    for name, packages, req in (
        ("Core", "fastapi uvicorn pydantic playwright PIL", "requirements"),
        (
            "Code Intelligence",
            "tree_sitter tree_sitter_css tree_sitter_typescript tree_sitter_javascript pathspec",
            "requirements-code",
        ),
        ("AI libraries", "httpx keyring", "requirements-ai"),
    ):
        missing = [p for p in packages.split() if not find_spec(p)]
        add(
            name,
            "missing" if missing else "available",
            f"Install {', '.join(missing)} via python -m pip install -r {req}.txt"
            if missing
            else "Modules found",
        )
    built = (ROOT / "web/out/index.html").is_file()
    add(
        "Dashboard",
        "available" if built else "missing",
        "Static export found"
        if built
        else "Use Node 24, npm --prefix web ci and npm --prefix web run build",
    )
    if port is not None:
        add(
            f"Port {port}",
            "available" if available(port) else "busy",
            "Use serve --port with a free loopback port if occupied.",
        )
    add(
        "Browser",
        "available" if browser() else "missing",
        "Binary discovery only. Use Chrome or run python -m playwright install chromium.",
    )
    add(
        "Ollama CLI",
        "available" if shutil.which("ollama") else "missing",
        "Optional. Check the running service and discover installed models in AI Settings.",
    )
    add(
        "Docker execution",
        "unsupported",
        "Docker CLI "
        + ("found" if shutil.which("docker") else "absent")
        + " · no runner in this build",
    )
    add("Project scripts", "disabled", "Static inspection reads files only.")
    add(
        "Browser interactions",
        "awaiting permission",
        "Review actions on a disposable app. Approve repeats separately.",
    )
    return rows
