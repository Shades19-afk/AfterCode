"""Content checks only. Never import or execute a candidate."""

import ast
import difflib
import re
import textwrap
from pathlib import Path

from ..ingest import SENSITIVE, TOKEN
from ..intelligence.boundary import LIMIT, plain, sha
from ..intelligence.syntax import parse
from .models import Attempt, Region, Replacement


class Refusal(ValueError):
    """Only use fixed messages, safe to display."""


TEST = re.compile(
    r"(?i)(?:^|[./_-])(?:tests?|specs?|__tests__|fixtures?|mocks?|snapshots?|e2e|conftest)(?:[./_-]|$)|(?:Test|Spec)\.(?:tsx?|jsx?|py)$"
)
INFRA = re.compile(
    r"(?i)(?:^|[./_-])(?:ci|devops|deployment|deploy|infra|scripts?|tools|config|configuration|settings|setup|migrations?|webpack|vite|babel|docker|lock|requirements|package|bootstrap|install|manage|build|dependencies|auth|security|crypto|benchmark[s]?)(?:[./_-]|$)"
)
GUARD = re.compile(
    r"(?i)\b(?:assert\w*|expect|describe|it|test|unittest|pytest|skip|xfail|raise|throw|exit|import|require|eval|exec|subprocess|fetch|request|open|system|writefile|child_process|process|innerHTML|dangerouslySetInnerHTML|__import__|debugger|eslint|noqa|ts-ignore|istanbul|console\.error)\b|://|(?:#|//|/\*)"
)
BYPASS = re.compile(
    r"(?i)\b(?:catch|except)\b[^{:\n]*(?:\{\s*(?:return(?:\s+(?:true|null|false))?\s*;?)?\s*\}|:\s*(?:pass|continue|return\b))|\b(?:assert\s+true|pass|todo|fixme|benchmark|disable|suppress)\b|(?:\.\.\.|…)|(?:\bif\s*\(?\s*(?:false|true)\b)|(?:\|\||\bor\b)\s*true\b|@import|url\s*\(|javascript:"
)
CONSTANT = re.compile(
    r"""(?i)(?:\breturn\b|=>)\s*\(?\s*(?:[+-]?\d+(?:\.\d+)?|true|false|null|none|undefined|["'][^"'\n]*["']|\[\]|\{\})\s*\)?\s*(?:;|$|\})"""
)


def secret(text: str) -> bool:
    return bool(
        SENSITIVE.search(text)
        or TOKEN.search(text)
        or re.search(
            r"(?i)-----BEGIN .*PRIVATE KEY|://[^\s/]+:[^\s/]+@|@generated|generated file|do not edit|[\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e\u2066-\u2069]",
            text,
        )
    )


def path_ok(path: str, test=False):
    parts = path.split("/")
    if (
        not path
        or len(path) > 400
        or len(parts) > 32
        or any(
            not plain(s) or s.endswith((" ", ".")) or Path(s).is_reserved()
            for s in parts
        )
        or not re.fullmatch(r"[\w@+./ -]+\.(?:py|jsx?|tsx?|[cm]js|css)", path)
        or path.endswith(".d.ts")
        or INFRA.search(path)
        or not test
        and TEST.search(path)
    ):
        raise Refusal(
            "Only ordinary application source is supported. Tests and configuration are read-only."
        )


def css_chunks(data: bytes) -> list[dict]:
    import tree_sitter_css
    from tree_sitter import Language, Parser

    tree = Parser(Language(tree_sitter_css.language())).parse(data)
    if tree.root_node.has_error:
        raise ValueError("CSS syntax error")
    chunks = []
    for rule in tree.root_node.named_children:
        if rule.type == "rule_set":
            sel = rule.named_children[0]
            selector = data[sel.start_byte : sel.end_byte].decode()
            block = rule.named_children[-1]
            if not block.named_children or any(
                n.type == "declaration"
                and not n.child_by_field_name("value")
                and len(n.named_children) < 2
                for n in block.named_children
            ):
                raise ValueError("Incomplete CSS")
            chunks.append(
                {
                    "symbol": selector,
                    "kind": "selector",
                    "start": rule.start_point.row + 1,
                    "end": rule.end_point.row + 1,
                }
            )
    return chunks


def definitions(path: str, data: bytes) -> list[dict]:
    try:
        if path.endswith(".css"):
            return css_chunks(data)
        if path.endswith(".py"):
            ast.parse(data.decode("utf-8-sig"))
            compile(data.decode("utf-8-sig"), "<candidate>", "exec", dont_inherit=True)
        return parse(path, data)["chunks"]
    except (ValueError, SyntaxError, RecursionError, IndexError) as exc:
        raise Refusal("Syntax check failed.") from exc


def lines(data: bytes) -> list[str]:
    return data.decode("utf-8-sig").replace("\r\n", "\n").split("\n")


def block(data: bytes, start: int, end: int) -> str:
    return "\n".join(lines(data)[start - 1 : end])


def unique(chunks: list[dict], symbol: str) -> dict:
    matches = [c for c in chunks if c["symbol"] == symbol]
    if not symbol or len(matches) != 1:
        raise Refusal(
            "Choose one uniquely named function, component, method or selector."
        )
    chosen = matches[0]
    if chosen["kind"] not in {"function", "component", "method", "selector"} or any(
        c != chosen
        and c["kind"] != "class"
        and c["start"] <= chosen["end"]
        and c["end"] >= chosen["start"]
        for c in chunks
    ):
        raise Refusal("Overlapping declarations or unsupported source location.")
    return chosen


def changes(old: bytes, new: bytes, path: str) -> str:
    # Keep native line endings, including the missing-final-newline marker.
    a, b = [s.decode("utf8").splitlines(keepends=True) for s in (old, new)]
    diff = difflib.unified_diff(a, b, "a/" + path, "b/" + path, n=2)
    return "".join(
        line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
        for line in diff
    )


def enclosing(path: str, body: str, kind: str) -> str:
    """Compare everything outside the body, including inline siblings."""
    if path.endswith(".py"):
        stmts = ast.parse(textwrap.dedent(body)).body
        if len(stmts) != 1 or not isinstance(
            stmts[0], (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            raise Refusal("Expected one function.")
        fn = stmts[0]
        if fn.decorator_list:
            raise Refusal("Decorated targets require manual review.")
        return (
            ast.dump(fn.args) + ast.dump(fn.returns)
            if fn.returns
            else ast.dump(fn.args)
        )
    if path.endswith(".css"):
        if not re.fullmatch(r"[^{}]+\{[^{}]+\}\s*", body):
            raise Refusal("Only simple style rules are supported.")
        return body.split("{", 1)[0]
    import tree_sitter_javascript as js
    import tree_sitter_typescript as ts
    from tree_sitter import Language, Parser

    grammar = {".ts": ts.language_typescript, ".tsx": ts.language_tsx}.get(
        Path(path).suffix, js.language
    )
    data = (("class Scope {\n" + body + "\n}") if kind == "method" else body).encode()
    tree = Parser(Language(grammar())).parse(data)
    node = tree.root_node
    if node.has_error:
        raise Refusal("Cannot isolate the declaration.")
    while node.type not in {
        "method_definition",
        "function_declaration",
        "arrow_function",
        "function_expression",
    }:
        if (
            node.type == "class_declaration"
            and kind == "method"
            or node.type == "variable_declarator"
        ):
            node = node.named_children[-1]
        elif (
            node.type
            in {
                "program",
                "class_body",
                "export_statement",
                "lexical_declaration",
                "variable_declaration",
            }
            and len(node.named_children) == 1
        ):
            node = node.named_children[0]
        else:
            raise Refusal("Expected one standalone declaration.")
    inner = node.child_by_field_name("body")
    if not inner:
        raise Refusal("Missing function body.")
    return (
        (data[: inner.start_byte] + data[inner.end_byte :]).decode().strip().rstrip(";")
    )


def validate(
    data: bytes, target: Region, edit: Replacement, attempt: Attempt
) -> tuple[bytes, int]:
    path = target.path
    path_ok(path)
    if sha(data) != target.revision:
        raise Refusal("Stale original revision.")
    before, after = edit.before, edit.after
    if any(
        "\r" in s or not s.strip() or len(s.splitlines()) > 30 or secret(s)
        for s in (before, after)
    ):
        raise Refusal("Invalid, sensitive or oversized replacement.")
    source = block(data, target.start, target.end)
    if source.count(before) != 1 or source.find(before) != source.rfind(before):
        raise Refusal(
            "Original block is missing or ambiguous within the approved symbol."
        )
    result = source.replace(before, after, 1)
    if result.strip() == source.strip() or re.sub(r"\s+", "", result) == re.sub(
        r"\s+", "", source
    ):
        raise Refusal("No meaningful change.")
    src = lines(data)
    end = target.start + result.count("\n")
    newline = "\r\n" if b"\r\n" in data else "\n"
    updated = newline.join(
        [*src[: target.start - 1], *result.split("\n"), *src[target.end :]]
    ).encode("utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf8")
    if (
        len(updated) > LIMIT
        or len(changes(data, updated, path).encode()) > 8192
        or secret(updated.decode("utf-8-sig"))
    ):
        raise Refusal("Patch size exceeds review limits.")
    attempt.applicable = True
    original = definitions(path, data)
    proposed = definitions(path, updated)
    attempt.syntax = True
    prior = unique(original, target.symbol)
    current = unique(proposed, target.symbol)
    if (prior["start"], prior["end"], current["start"], current["end"]) != (
        target.start,
        target.end,
        target.start,
        end,
    ) or [(c["kind"], c["symbol"]) for c in original] != [
        (c["kind"], c["symbol"]) for c in proposed
    ]:
        raise Refusal("Change exceeds the approved declaration.")
    if enclosing(path, source, prior["kind"]) != enclosing(
        path, result, current["kind"]
    ):
        raise Refusal(
            "Keep the public signature and surrounding declarations unchanged."
        )
    if re.search(
        r"(?i)\b(?:assert\w*|expect|pytest|unittest|xfail|describe|throw|raise|test)\b",
        source,
    ):
        raise Refusal("Protected checks or failures require manual review.")
    delta = [
        line
        for line in difflib.ndiff(source.splitlines(), result.splitlines())
        if line[:1] in {"+", "-"}
    ]
    if len(delta) > 24:
        raise Refusal("Too many changed lines.")
    if (
        any(GUARD.search(line) for line in delta)
        or BYPASS.search(result)
        or re.search(
            r"(?i)\b(?:eval|exec|assert\w*|test|skip|exit|system|execfile|spawn|child_process|__import__|globalThis|document\.cookie|sendBeacon)\b",
            result,
        )
        or secret(result)
    ):
        raise Refusal("Possible assertion, failure suppression or unsafe operation.")
    if not path.endswith(".css") and (
        any(CONSTANT.search(x) for x in delta if x.startswith("+"))
        or re.search(
            r"""(?:===?|!==?)\s*['"]?\d{2,}|\breturn\s+(?:\[\s*[\d'"]|[0-9]+\s*[;}]?$)""",
            after,
        )
        or re.search(r"\b\d{3,}\b", after)
        and not set(re.findall(r"\b\d{3,}\b", after))
        <= set(re.findall(r"\b\d{3,}\b", source))
    ):
        raise Refusal("Possible hardcoded answer.")
    if not path.endswith(".css") and re.search(
        r"""(?i)(?:==+|!=+)\s*['"][^'"]+['"]\s*(?:\?|:|\)|&&)|\b(?:if|switch)\s*\(?[^()\n]*\b(?:case|fixture|benchmark)\b""",
        after,
    ):
        raise Refusal("Possible hardcoded special case.")
    if path.endswith(".css") and any(
        re.search(
            r"(?i)(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0\b|!important)",
            line,
        )
        for line in delta
        if line.startswith("+")
    ):
        raise Refusal("Hiding a control is not a repair.")
    return updated, end
