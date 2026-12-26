"""Bounded local text and GitHub Actions archive ingestion."""

import io
import re
import zipfile
import zlib
from datetime import UTC, datetime
from time import monotonic

from pydantic import BaseModel

MAX_BYTES = 2 * 1024 * 1024
MAX_LINES = 20000
MAX_WIDTH = 4096


def check_budget(start: float) -> None:
    if monotonic() - start > 12:
        raise ValueError("Analysis time limit reached. Import a smaller failed step.")


class Line(BaseModel):
    part: int
    number: int
    time: str | None
    text: str


ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?)")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
STAMP = re.compile(
    r"^\s*\[?((?:\d{4}-\d\d-\d\d[T ])?\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:\d\d)?)\]?(?:\s+|$)"
)
SENSITIVE = re.compile(
    r"(?:authorization|proxy-authorization|cookie|set-cookie|password|passwd|pwd|token|api[_-]?key|secret|access[_-]?key|private[_-]?key|credentials?|signature|_auth|client[_-]?secret)['\x22]?\s*(?:[=:]|\s+(?!is\b|missing\b|required\b|not\b|undefined\b))"
    r"|\b(?:Bearer|Basic)\s+\S+|::add-mask::|--(?:password|token|secret|api-key)\b",
    re.IGNORECASE,
)
ASSIGN = re.compile(
    r"(?:^|[\s,;{\x22'])((?:[A-Za-z_][\w.-]{0,90})['\x22]?\s*=\s*(?!=|>))|(?:^|[\s{\x22'])\b(?:[A-Z][A-Z0-9_]*_[A-Z0-9_]+|HOME|PATH|USER|SHELL|HOST|PORT)['\x22]?\s*:\s*"
)
TOKEN = re.compile(
    r"\b(?:gh[pousr]_|github_pat_|glpat-|npm_|sk-|xox[baprs]-|AKIA|ASIA|eyJ)[\w./+-]{6,}|\b[\w+-]{36,}\b",
    re.IGNORECASE,
)
URL = re.compile(
    r"[\w+.-]{1,24}://\S+|[^\s:@/]{1,80}:[^\s@]{1,120}@[^\s]+|\b[\w.+-]{1,100}@[\w.-]+\.\w+"
)
SOURCE = re.compile(
    r"^(?:[>+]?\s*\d+\s*\||[>+]\s|(?:const|let|var|def|class|function|import|from|return|export)\s|console\.log\()"
)


def clean(line: str) -> str:
    line = re.sub(
        r"^::(error|warning) file=([\w./\\-]+),line=(\d+)[^:]*::", r"\1: \2:\3 ", line
    )
    if SOURCE.match(line):
        return "[source omitted]"
    if line.startswith(("::add-mask::", "::set-output ", "::set-env ")) or re.search(
        r"(?i)\b(?:docker login|curl)\b.*(?: -u | -p | --user )", line
    ):
        return "[redacted]"
    if SENSITIVE.search(line) or ASSIGN.search(line):
        return "[redacted]"
    line = re.sub(r"(?i)(?:[a-z]:[\\/]users|/home|/users)[\\/][^\\/\s]+", "~", line)
    return TOKEN.sub("[redacted]", URL.sub("[redacted]", line))


def timestamp(value: str) -> str:
    value = value.replace(",", ".")
    if len(value) > 10 and value[4] == "-":
        try:
            instant = datetime.fromisoformat(value)
            if instant.tzinfo:
                instant = instant.astimezone(UTC)
            return instant.isoformat(timespec="milliseconds")
        except (ValueError, OverflowError):
            pass
    return value


def parts(data: bytes) -> list[bytes]:
    if not data.startswith(b"PK\x03\x04"):
        return [data]
    if data.count(b"PK\x01\x02") > 100:
        raise ValueError("Archive exceeds 100 entries.")
    items = []
    remaining = MAX_BYTES
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 100:
                raise ValueError("Archive exceeds 100 entries.")
            for entry in entries:
                if entry.is_dir() or not entry.filename.lower().endswith(
                    (".txt", ".log")
                ):
                    continue
                if (
                    entry.compress_type not in (0, 8)
                    or entry.flag_bits & 1
                    or entry.file_size > remaining
                ):
                    raise ValueError(
                        "Use unencrypted stored or deflated logs totaling at most 2 MiB."
                    )
                with archive.open(entry) as f:
                    item = f.read(remaining + 1)
                remaining -= len(item)
                if remaining < 0:
                    raise ValueError("Expanded logs exceed 2 MiB.")
                items.append(item)
    except (
        zipfile.BadZipFile,
        RuntimeError,
        EOFError,
        zlib.error,
        UnicodeError,
    ) as exc:
        raise ValueError("Invalid or unsupported log archive.") from exc
    if not items:
        raise ValueError("No .log or .txt files found in the archive.")
    return items


def ingest(data: bytes) -> list[Line]:
    start = monotonic()
    if len(data) > MAX_BYTES:
        raise ValueError("Log exceeds 2 MiB.")
    lines: list[Line] = []
    masks: set[str] = set()
    for part, raw in enumerate(parts(data), 1):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError as exc:
            raise ValueError("Expected UTF-8 log text.") from exc
        if "\x00" in text:
            raise ValueError("Binary log data is unsupported.")
        private = False
        in_env = False
        traceback = False
        for number, line in enumerate(io.StringIO(text, newline=None), 1):
            check_budget(start)
            if len(lines) >= MAX_LINES or len(line.rstrip("\n")) > MAX_WIDTH:
                raise ValueError(
                    "Limit logs to 20,000 lines and 4,096 characters per line."
                )
            value = CONTROL.sub("", ANSI.sub("", line)).rstrip()
            stamp = STAMP.match(value)
            if stamp:
                value = value[stamp.end() :]
            indented = line.startswith("    ") or bool(
                stamp and stamp[0].endswith("    ")
            )
            value = value.strip()
            if "::add-mask::" in value:
                mask = value.split("::add-mask::", 1)[1]
                if mask:
                    masks.add(mask)
                if len(masks) > 64:
                    raise ValueError(
                        "Too many masking directives. Import a smaller step."
                    )
            if "-----BEGIN " in value:
                private = True
            if in_env and not re.match(
                r"^(?!ERROR:|WARN:|FAIL:)[A-Z_][A-Z0-9_]*:\s", value
            ):
                in_env = False
            if private or in_env:
                safe = "[redacted]"
            elif traceback and indented:
                safe = "[source omitted]"
            else:
                safe = clean(value)
            if value.lower() in {"env:", "environment variables:"}:
                in_env = True
            traceback = bool(re.match(r'^File ".+", line \d+', value))
            if "-----END " in value:
                private = False
            lines.append(
                Line(
                    part=part,
                    number=number,
                    time=timestamp(stamp[1]) if stamp else None,
                    text=safe,
                )
            )
    if masks:
        for row in lines:
            if any(mask in row.text for mask in masks):
                row.text = "[redacted]"
    if not any(line.text for line in lines):
        raise ValueError("Enter a non-empty log.")
    return lines
