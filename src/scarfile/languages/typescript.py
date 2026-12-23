"""Symbols in TypeScript and JavaScript source."""

from __future__ import annotations

from tree_sitter import Node

from scarfile.symbols import SymbolInfo, make_symbol, node_text

_FUNCTION_VALUE_TYPES: frozenset[str] = frozenset(
    {"arrow_function", "function_expression", "generator_function"}
)
_CLASS_VALUE_TYPES: frozenset[str] = frozenset({"class"})


def _walk_children(
    parent: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    in_class: bool,
    out: list[SymbolInfo],
) -> None:
    pending_decorator_start: int | None = None
    for child in parent.children:
        if not child.is_named:
            continue
        if child.type == "decorator":
            if pending_decorator_start is None:
                pending_decorator_start = child.start_point.row + 1
            continue
        _walk(
            child,
            file_path=file_path,
            scope=scope,
            in_class=in_class,
            out=out,
            decorator_start=pending_decorator_start,
        )
        pending_decorator_start = None


def _walk(
    node: Node,
    *,
    file_path: str,
    scope: tuple[str, ...],
    in_class: bool,
    out: list[SymbolInfo],
    decorator_start: int | None = None,
) -> None:
    node_type = node.type

    if node_type in ("class_declaration", "abstract_class_declaration"):
        name = node_text(node.child_by_field_name("name"))
        if name:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                make_symbol(
                    file_path=file_path,
                    name=name,
                    scope=scope,
                    kind="class",
                    start_line=start_line,
                    end_line=end_line,
                )
            )
            body = node.child_by_field_name("body")
            if body is not None:
                _walk_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=True,
                    out=out,
                )
            return

    if node_type in ("function_declaration", "generator_function_declaration"):
        name = node_text(node.child_by_field_name("name"))
        if name:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                make_symbol(
                    file_path=file_path,
                    name=name,
                    scope=scope,
                    kind="function",
                    start_line=start_line,
                    end_line=end_line,
                )
            )
            body = node.child_by_field_name("body")
            if body is not None:
                _walk_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=False,
                    out=out,
                )
            return

    if node_type == "method_definition" and in_class:
        name = node_text(node.child_by_field_name("name"))
        if name:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                make_symbol(
                    file_path=file_path,
                    name=name,
                    scope=scope,
                    kind="method",
                    start_line=start_line,
                    end_line=end_line,
                )
            )
            body = node.child_by_field_name("body")
            if body is not None:
                _walk_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=False,
                    out=out,
                )
            return

    if node_type in ("public_field_definition", "field_definition") and in_class:
        name = node_text(node.child_by_field_name("name"))
        value = node.child_by_field_name("value")
        if name and value is not None and value.type in _FUNCTION_VALUE_TYPES:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                make_symbol(
                    file_path=file_path,
                    name=name,
                    scope=scope,
                    kind="method",
                    start_line=start_line,
                    end_line=end_line,
                )
            )
            body = value.child_by_field_name("body")
            if body is not None:
                _walk_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=False,
                    out=out,
                )
            return

    if node_type == "variable_declarator":
        name_node = node.child_by_field_name("name")
        value = node.child_by_field_name("value")
        if name_node is not None and name_node.type == "identifier" and value is not None:
            name = node_text(name_node)
            if name and value.type in _FUNCTION_VALUE_TYPES:
                start_line = node.start_point.row + 1
                end_line = node.end_point.row + 1
                out.append(
                    make_symbol(
                        file_path=file_path,
                        name=name,
                        scope=scope,
                        kind="function",
                        start_line=start_line,
                        end_line=end_line,
                    )
                )
                body = value.child_by_field_name("body")
                if body is not None:
                    _walk_children(
                        body,
                        file_path=file_path,
                        scope=(*scope, name),
                        in_class=False,
                        out=out,
                    )
                return
            if name and value.type in _CLASS_VALUE_TYPES:
                start_line = node.start_point.row + 1
                end_line = node.end_point.row + 1
                out.append(
                    make_symbol(
                        file_path=file_path,
                        name=name,
                        scope=scope,
                        kind="class",
                        start_line=start_line,
                        end_line=end_line,
                    )
                )
                body = value.child_by_field_name("body")
                if body is not None:
                    _walk_children(
                        body,
                        file_path=file_path,
                        scope=(*scope, name),
                        in_class=True,
                        out=out,
                    )
                return

    _walk_children(
        node,
        file_path=file_path,
        scope=scope,
        in_class=in_class,
        out=out,
    )


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every function, class and method below a parsed program."""
    symbols: list[SymbolInfo] = []
    _walk_children(root, file_path=file_path, scope=(), in_class=False, out=symbols)
    return symbols
