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
    span_override: tuple[int, int] | None = None,
) -> None:
    node_type = node.type

    if node_type == "decorated_definition":
        dec_span = (node.start_point.row + 1, node.end_point.row + 1)
        definition = node.child_by_field_name("definition")
        if definition is not None:
            _walk(
                definition,
                file_path=file_path,
                scope=scope,
                in_class=in_class,
                out=out,
                span_override=dec_span,
            )
            return

    if node_type == "class_definition":
        name = node_text(node.child_by_field_name("name"))
        if name:
            start_line, end_line = span_override or (
                node.start_point.row + 1,
                node.end_point.row + 1,
            )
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
                for child in body.children:
                    if child.is_named:
                        _walk(
                            child,
                            file_path=file_path,
                            scope=(*scope, name),
                            in_class=True,
                            out=out,
                        )
            return

    if node_type == "function_definition":
        name = node_text(node.child_by_field_name("name"))
        if name:
            start_line, end_line = span_override or (
                node.start_point.row + 1,
                node.end_point.row + 1,
            )
            kind = "method" if in_class else "function"
            out.append(
                make_symbol(
                    file_path=file_path,
                    name=name,
                    scope=scope,
                    kind=kind,
                    start_line=start_line,
                    end_line=end_line,
                )
            )
            body = node.child_by_field_name("body")
            if body is not None:
                for child in body.children:
                    if child.is_named:
                        _walk(
                            child,
                            file_path=file_path,
                            scope=(*scope, name),
                            in_class=False,
                            out=out,
                        )
            return

    for child in node.children:
        if child.is_named:
            _walk(
                child,
                file_path=file_path,
                scope=scope,
                in_class=in_class,
                out=out,
            )


def collect_symbols(root: Node, file_path: str) -> list[SymbolInfo]:
    """Return every function, class and method below a parsed module."""
    symbols: list[SymbolInfo] = []
    _walk(root, file_path=file_path, scope=(), in_class=False, out=symbols)
    return symbols
