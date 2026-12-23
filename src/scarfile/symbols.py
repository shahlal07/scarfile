"""The symbol record shared by every language walker."""

from __future__ import annotations

from dataclasses import dataclass

from tree_sitter import Node


@dataclass(frozen=True)
class SymbolInfo:
    """Extracted AST symbol with 1-indexed inclusive line span and canonical symbol_id."""

    file_path: str
    name: str
    qualname: str
    kind: str
    start_line: int
    end_line: int
    symbol_id: str


def node_text(node: Node | None) -> str:
    """Return the stripped source text of a node, or an empty string."""
    if node is None or node.text is None:
        return ""
    return node.text.decode("utf-8", errors="replace").strip()


def make_symbol(
    *,
    file_path: str,
    name: str,
    scope: tuple[str, ...],
    kind: str,
    start_line: int,
    end_line: int,
) -> SymbolInfo:
    """Build a symbol whose ID is `<file_path>::<scope>.<name>`."""
    qualname = ".".join((*scope, name)) if scope else name
    return SymbolInfo(
        file_path=file_path,
        name=name,
        qualname=qualname,
        kind=kind,
        start_line=start_line,
        end_line=end_line,
        symbol_id=f"{file_path}::{qualname}",
    )
