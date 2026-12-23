"""Symbols in Go source."""

from __future__ import annotations

from tree_sitter import Node

from scarfile.symbols import SymbolInfo, make_symbol, node_text


def _receiver_type(method: Node) -> str:
    """Return the type name a method is declared on, e.g. `Server` for `(s *Server)`."""
    receiver = method.child_by_field_name("receiver")
    if receiver is None or not receiver.named_children:
        return ""
    node = receiver.named_children[0].child_by_field_name("type")
    while node is not None and node.type in ("pointer_type", "parenthesized_type"):
        node = node.named_children[0]
    if node is not None and node.type == "generic_type":
        node = node.child_by_field_name("type")
    return node_text(node)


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

    if node.type == "method_declaration":
        name = node_text(node.child_by_field_name("name"))
        receiver = _receiver_type(node)
        method_scope = (receiver,) if receiver else ()
        out.append(
            make_symbol(node, file_path=file_path, name=name, scope=method_scope, kind="method")
        )
        return

    if node.type in ("type_spec", "type_alias"):
        name = node_text(node.child_by_field_name("name"))
        out.append(make_symbol(node, file_path=file_path, name=name, scope=scope, kind="type"))
        scope = (*scope, name)

    if node.type == "method_elem":
        name = node_text(node.child_by_field_name("name"))
        out.append(
            make_symbol(node, file_path=file_path, name=name, scope=scope, kind="method")
        )
        return

    for child in node.named_children:
        _walk(child, file_path=file_path, scope=scope, out=out)


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every symbol below a parsed Go file."""
    symbols: list[SymbolInfo] = []
    _walk(root, file_path=file_path, scope=(), out=symbols)
    return symbols
