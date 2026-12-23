"""Symbols in TypeScript and JavaScript source."""

from __future__ import annotations

from tree_sitter import Node

from scarfile.symbols import SymbolInfo, make_symbol, node_text

_CLASS_TYPES: frozenset[str] = frozenset({"class_declaration", "abstract_class_declaration"})
_FUNCTION_TYPES: frozenset[str] = frozenset(
    {"function_declaration", "generator_function_declaration"}
)
_FIELD_TYPES: frozenset[str] = frozenset({"public_field_definition", "field_definition"})
_FUNCTION_VALUE_TYPES: frozenset[str] = frozenset(
    {"arrow_function", "function_expression", "generator_function"}
)


def _definition(node: Node, *, in_class: bool) -> tuple[str, Node] | None:
    """Return `(kind, node that holds the body)` if a node defines a symbol."""
    if node.type in _CLASS_TYPES:
        return "class", node
    if node.type in _FUNCTION_TYPES:
        return "function", node
    if node.type == "method_definition" and in_class:
        return "method", node

    value = node.child_by_field_name("value")
    if value is None:
        return None
    if node.type in _FIELD_TYPES and in_class and value.type in _FUNCTION_VALUE_TYPES:
        return "method", value
    if node.type == "variable_declarator":
        name = node.child_by_field_name("name")
        if name is None or name.type != "identifier":
            return None
        if value.type in _FUNCTION_VALUE_TYPES:
            return "function", value
        if value.type == "class":
            return "class", value
    return None


def _walk_children(
    parent: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    in_class: bool,
    out: list[SymbolInfo],
) -> None:
    decorator_line: int | None = None
    for child in parent.named_children:
        if child.type == "decorator":
            if decorator_line is None:
                decorator_line = child.start_point.row + 1
            continue
        _walk(
            child,
            file_path=file_path,
            scope=scope,
            in_class=in_class,
            out=out,
            decorator_line=decorator_line,
        )
        decorator_line = None


def _walk(
    node: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    in_class: bool,
    out: list[SymbolInfo],
    decorator_line: int | None,
) -> None:
    definition = _definition(node, in_class=in_class)
    name = node_text(node.child_by_field_name("name")) if definition else ""
    if definition is None or not name:
        _walk_children(node, file_path=file_path, scope=scope, in_class=in_class, out=out)
        return

    kind, holder = definition
    out.append(
        make_symbol(
            node,
            file_path=file_path,
            name=name,
            scope=scope,
            kind=kind,
            start_line=decorator_line,
        )
    )
    body = holder.child_by_field_name("body")
    if body is not None:
        _walk_children(
            body,
            file_path=file_path,
            scope=(*scope, name),
            in_class=kind == "class",
            out=out,
        )


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every function, class and method below a parsed program."""
    symbols: list[SymbolInfo] = []
    _walk_children(root, file_path=file_path, scope=(), in_class=False, out=symbols)
    return symbols
