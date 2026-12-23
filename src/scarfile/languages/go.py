"""Symbols in Go source."""

from __future__ import annotations

from tree_sitter import Node

from scarfile.symbols import SymbolInfo, make_symbol, node_text

_KINDS: dict[str, str] = {
    "function_declaration": "function",
    "func_literal": "function",
    "method_declaration": "method",
    "method_elem": "method",
    "type_spec": "type",
    "type_alias": "type",
}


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


def _assigned_name(function: Node) -> str:
    """Return the variable a func literal is assigned to, or "" if it is anonymous."""
    values = function.parent
    declaration = values.parent if values is not None else None
    if values is None or declaration is None or values.type != "expression_list":
        return ""

    if declaration.type == "var_spec":
        names = declaration.children_by_field_name("name")
    elif declaration.type == "short_var_declaration":
        left = declaration.child_by_field_name("left")
        names = left.named_children if left is not None else []
    else:
        return ""

    position = [node for node in values.named_children if node.type != "comment"].index(function)
    return node_text(names[position]) if position < len(names) else ""


def _walk(
    node: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    out: list[SymbolInfo],
) -> None:
    kind = _KINDS.get(node.type)
    if kind is not None:
        if node.type == "func_literal":
            name = _assigned_name(node)
        else:
            name = node_text(node.child_by_field_name("name"))
        if node.type == "method_declaration":
            receiver = _receiver_type(node)
            scope = (receiver,) if receiver else ()
        if name and name != "_":
            out.append(
                make_symbol(node, file_path=file_path, name=name, scope=scope, kind=kind)
            )
            scope = (*scope, name)

    for child in node.named_children:
        _walk(child, file_path=file_path, scope=scope, out=out)


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every symbol below a parsed Go file."""
    symbols: list[SymbolInfo] = []
    _walk(root, file_path=file_path, scope=(), out=symbols)
    return symbols
