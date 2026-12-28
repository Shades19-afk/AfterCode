"""Structural slices. Store hashed search terms rather than source bodies."""

import ast
import re
from collections import Counter
from pathlib import Path
from typing import Any

from ..bolt.models import digest
from .boundary import LANG, sha


def terms(text: str) -> list[str]:
    names = re.findall(r"[A-Za-z][A-Za-z0-9_]{1,79}", text)
    values = []
    for name in names:
        values.append(name.lower())
        parts = re.sub("([a-z0-9])([A-Z])", r"\1 \2", name).replace("_", " ").split()
        if len(parts) > 1:
            values.extend(p.lower() for p in parts if len(p) > 1)
    return values


def key(word: str) -> str:
    return sha(word.casefold().encode())[:16]


def words(text: str) -> list[str]:
    return [key(t) for t in terms(text)]


def py(text: str, add, imports, exports):
    tree = ast.parse(text)

    def visit(node: ast.AST, parent="", depth=0):
        if depth > 100:
            raise ValueError("Deep syntax")
        if isinstance(node, ast.Import):
            imports.extend(a.name for a in node.names)
        if isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            imports.extend(
                [module] if node.module else [module + a.name for a in node.names]
            )
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = node.name
            if not parent and not name.startswith("_"):
                exports.append(name)
            routes = []
            for dec in node.decorator_list:
                if (
                    isinstance(dec, ast.Call)
                    and isinstance(dec.func, ast.Attribute)
                    and dec.func.attr
                    in {"route", "get", "post", "put", "patch", "delete"}
                    and dec.args
                    and isinstance(dec.args[0], ast.Constant)
                    and isinstance(dec.args[0].value, str)
                ):
                    routes.append(dec.args[0].value)
            calls = [
                n.func.id
                for n in ast.walk(node)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            ]
            kind = (
                "class"
                if isinstance(node, ast.ClassDef)
                else "method"
                if parent
                else "function"
            )
            add(
                name,
                kind,
                min([node.lineno, *[d.lineno for d in node.decorator_list]]),
                node.end_lineno,
                parent,
                calls,
                routes,
            )
            parent = name
        for child in ast.iter_child_nodes(node):
            visit(child, parent, depth + 1)

    visit(tree)


def js(data: bytes, extension: str, add, imports, exports):
    import tree_sitter_javascript as javascript
    import tree_sitter_typescript as typescript
    from tree_sitter import Language, Parser

    grammar = {
        ".ts": typescript.language_typescript,
        ".tsx": typescript.language_tsx,
    }.get(extension, javascript.language)
    tree = Parser(Language(grammar())).parse(data)
    if tree.root_node.has_error:
        raise ValueError("Incomplete syntax")

    def raw(n):
        return data[n.start_byte : n.end_byte].decode() if n else ""

    def visit(n, parent="", calls=None, depth=0):
        if depth > 100:
            raise ValueError("Deep syntax")
        field = n.child_by_field_name
        kind = n.type
        symbol = ""
        routes = []
        if kind in {"import_statement", "export_statement"}:
            if source := field("source"):
                imports.append(raw(source)[1:-1])
            if kind == "export_statement":
                if re.match(r"export\s+default\b", raw(n)):
                    exports.append("default")
                for sub in n.named_children:
                    if sub.type == "export_clause":
                        exports.extend(
                            raw(
                                it.child_by_field_name("alias")
                                or it.child_by_field_name("name")
                            )
                            for it in sub.named_children
                        )
        if kind in {
            "function_declaration",
            "generator_function_declaration",
            "class_declaration",
            "method_definition",
            "interface_declaration",
            "type_alias_declaration",
        }:
            symbol = raw(field("name"))
            kind = {
                "method_definition": "method",
                "class_declaration": "class",
                "interface_declaration": "interface",
                "type_alias_declaration": "type",
            }.get(kind, "function")
        elif (
            kind in {"variable_declarator", "pair"}
            and field("value")
            and field("value").type in {"arrow_function", "function_expression"}
        ):
            symbol = raw(field("name") or field("key"))
            kind = "function"
        elif kind == "call_expression":
            callee = raw(field("function"))
            if calls is not None and callee.isidentifier():
                calls.append(callee)
            args = field("arguments")
            if args and args.named_children and args.named_children[0].type == "string":
                value = raw(args.named_children[0])[1:-1]
                if callee == "require":
                    imports.append(value)
                elif re.fullmatch(
                    r"\w+\.(?:get|post|put|delete|patch|use|all)", callee
                ) and value.startswith("/"):
                    symbol = callee
                    routes = [value]
                    kind = "route"
        elif (
            kind in {"jsx_opening_element", "jsx_self_closing_element"}
            and calls is not None
        ):
            calls.append(raw(field("name")))
        elif kind == "assignment_expression":
            left = raw(field("left"))
            if left.startswith(("module.exports", "exports.")):
                exports.append(
                    left.split(".")[-1] if left != "module.exports" else "default"
                )
        if symbol:
            if (
                kind == "function"
                and symbol[:1].isupper()
                and re.search(r"<[A-Za-z>]|createElement\(", raw(n))
            ):
                kind = "component"
            decl = n.parent
            if decl and decl.type in {"lexical_declaration", "variable_declaration"}:
                decl = decl.parent
            if decl and decl.type == "export_statement":
                exports.append(symbol)
            calls = []
            add(
                symbol,
                kind,
                n.start_point.row + 1,
                n.end_point.row + 1,
                parent,
                calls,
                routes,
            )
            parent = symbol
        for child in n.named_children:
            visit(child, parent, calls, depth + 1)

    visit(tree.root_node)


def parse(path: str, data: bytes) -> dict:
    text = data.decode("utf-8-sig")
    lines = text.split("\n")
    ext = Path(path).suffix.lower()
    chunks: list[dict[str, Any]] = []
    imports: list[str] = []
    exports: list[str] = []
    counts: Counter = Counter()

    def add(name, kind, start, end, parent, calls, routes):
        if len(chunks) >= 400:
            raise ValueError("Symbol budget")
        identity = [path, parent, name, kind]
        tag = digest(identity)
        counts[tag] += 1
        if name in {"GET", "POST", "PUT", "PATCH", "DELETE"} and re.search(
            r"(?:^|/)app/(.*)/route\.tsx?$", path
        ):
            routes.append("/" + path.split("app/", 1)[1].rsplit("/", 1)[0])
        chunks.append(
            {
                "id": digest([tag, counts[tag]])[:24],
                "symbol": name[:128],
                "kind": kind,
                "start": start,
                "end": end,
                "parent": parent[:128],
                "calls": calls,
                "routes": [
                    x[:150] for x in routes if x.startswith("/") and "?" not in x
                ],
            }
        )

    if ext == ".py":
        py(text, add, imports, exports)
    else:
        js(data, ext, add, imports, exports)
    cursor = 1
    for part in sorted(
        [x for x in chunks if not x["parent"]], key=lambda x: x["start"]
    ):
        if cursor < part["start"] and any(
            x.strip() for x in lines[cursor - 1 : part["start"] - 1]
        ):
            add("", "module", cursor, part["start"] - 1, "", [], [])
        cursor = max(cursor, part["end"] + 1)
    if not chunks or any(x.strip() for x in lines[cursor - 1 :]):
        add("", "module", cursor, len(lines), "", [], [])
    for chunk in chunks:
        body = "\n".join(lines[chunk["start"] - 1 : chunk["end"]])
        chunk["calls"] = sorted(
            {c for c in chunk["calls"] if c.isidentifier() and len(c) <= 100}
        )[:64]
        chunk["terms"] = dict(Counter(words(body[:18000])).most_common(280))
        chunk["body_hash"] = sha(body.encode())
    return {
        "path": path,
        "language": LANG[ext],
        "revision": sha(data),
        "imports": sorted({x for x in imports if re.fullmatch(r"[\w@./-]{1,160}", x)})[
            :100
        ],
        "exports": sorted({x for x in exports if x.isidentifier() and len(x) < 128})[
            :200
        ],
        "chunks": chunks,
    }
