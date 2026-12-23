"""Symbols in Python source."""

from __future__ import annotations

from tree_sitter import Node

from scarfile.symbols import SymbolInfo, make_symbol, node_text


def _walk(
    node: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    in_class: bool,
    out: list[SymbolInfo],
    start_line: int | None = None,
) -> None:
    if node.type == "decorated_definition":
        definition = node.child_by_field_name("definition")
        if definition is not None:
            _walk(
                definition,
                file_path=file_path,
                scope=scope,
                in_class=in_class,
                out=out,
                start_line=node.start_point.row + 1,
            )
            return

    if node.type in ("class_definition", "function_definition"):
        name = node_text(node.child_by_field_name("name"))
        if name:
            is_class = node.type == "class_definition"
            kind = "class" if is_class else "method" if in_class else "function"
            out.append(
                make_symbol(
                    node,
                    file_path=file_path,
                    name=name,
                    scope=scope,
                    kind=kind,
                    start_line=start_line,
                )
            )
            body = node.child_by_field_name("body")
            if body is not None:
                for child in body.named_children:
                    _walk(
                        child,
                        file_path=file_path,
                        scope=(*scope, name),
                        in_class=is_class,
                        out=out,
                    )
            return

    for child in node.named_children:
        _walk(child, file_path=file_path, scope=scope, in_class=in_class, out=out)


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every function, class and method below a parsed module."""
    symbols: list[SymbolInfo] = []
    _walk(root, file_path=file_path, scope=(), in_class=False, out=symbols)
    return symbols
