"""Symbols in Go source."""

from __future__ import annotations

from tree_sitter import Node

from scarfile.symbols import SymbolInfo, make_symbol, node_text


def _walk(
    node: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    out: list[SymbolInfo],
) -> None:
    if node.type == "function_declaration":
        name = node_text(node.child_by_field_name("name"))
        out.append(
            make_symbol(node, file_path=file_path, name=name, scope=scope, kind="function")
        )
        return

    if node.type in ("type_spec", "type_alias"):
        name = node_text(node.child_by_field_name("name"))
        out.append(make_symbol(node, file_path=file_path, name=name, scope=scope, kind="type"))
        return

    for child in node.named_children:
        _walk(child, file_path=file_path, scope=scope, out=out)


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every symbol below a parsed Go file."""
    symbols: list[SymbolInfo] = []
    _walk(root, file_path=file_path, scope=(), out=symbols)
    return symbols
