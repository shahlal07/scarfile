"""Tree-sitter AST symbol extraction and git diff hunk anchoring."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

SUPPORTED_PYTHON_EXTENSIONS: frozenset[str] = frozenset({".py"})
SUPPORTED_TS_EXTENSIONS: frozenset[str] = frozenset({".ts", ".mts", ".cts"})
SUPPORTED_TSX_EXTENSIONS: frozenset[str] = frozenset(
    {".tsx", ".js", ".jsx", ".mjs", ".cjs"}
)
SUPPORTED_EXTENSIONS: frozenset[str] = (
    SUPPORTED_PYTHON_EXTENSIONS | SUPPORTED_TS_EXTENSIONS | SUPPORTED_TSX_EXTENSIONS
)

_HUNK_HEADER_RE = re.compile(
    r"^@@\s+-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s+@@"
)
_DIFF_GIT_HEADER_RE = re.compile(r'^diff --git (?:"?a/(.+?)"?|a/(\S+)) (?:"?b/(.+?)"?|b/(\S+))$')

_TS_FUNCTION_VALUE_TYPES: frozenset[str] = frozenset(
    {"arrow_function", "function_expression", "generator_function"}
)
_TS_CLASS_VALUE_TYPES: frozenset[str] = frozenset({"class"})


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


@dataclass(frozen=True)
class DiffHunkRange:
    """1-indexed inclusive line range modified in the target (new) file."""

    start_line: int
    end_line: int


def _normalize_path(file_path: str) -> str:
    normalized = file_path.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def language_for_file(file_path: str) -> str | None:
    """Return the grammar key ('python', 'typescript', 'tsx') for a file path, or None."""
    suffix = Path(file_path).suffix.lower()
    if suffix in SUPPORTED_PYTHON_EXTENSIONS:
        return "python"
    if suffix in SUPPORTED_TS_EXTENSIONS:
        return "typescript"
    if suffix in SUPPORTED_TSX_EXTENSIONS:
        return "tsx"
    return None


@lru_cache(maxsize=4)
def _get_language(lang_key: str) -> Language:
    if lang_key == "python":
        return Language(tree_sitter_python.language())
    if lang_key == "typescript":
        return Language(tree_sitter_typescript.language_typescript())
    if lang_key == "tsx":
        return Language(tree_sitter_typescript.language_tsx())
    raise ValueError(f"Unsupported language key: {lang_key}")


def _node_text(node: Node | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.decode("utf-8", errors="replace").strip()


def _make_symbol(
    *,
    file_path: str,
    name: str,
    scope: tuple[str, ...],
    kind: str,
    start_line: int,
    end_line: int,
) -> SymbolInfo:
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


def _walk_python(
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
            _walk_python(
                definition,
                file_path=file_path,
                scope=scope,
                in_class=in_class,
                out=out,
                span_override=dec_span,
            )
            return

    if node_type == "class_definition":
        name = _node_text(node.child_by_field_name("name"))
        if name:
            start_line, end_line = span_override or (
                node.start_point.row + 1,
                node.end_point.row + 1,
            )
            out.append(
                _make_symbol(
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
                        _walk_python(
                            child,
                            file_path=file_path,
                            scope=(*scope, name),
                            in_class=True,
                            out=out,
                        )
            return

    if node_type == "function_definition":
        name = _node_text(node.child_by_field_name("name"))
        if name:
            start_line, end_line = span_override or (
                node.start_point.row + 1,
                node.end_point.row + 1,
            )
            kind = "method" if in_class else "function"
            out.append(
                _make_symbol(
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
                        _walk_python(
                            child,
                            file_path=file_path,
                            scope=(*scope, name),
                            in_class=False,
                            out=out,
                        )
            return

    for child in node.children:
        if child.is_named:
            _walk_python(
                child,
                file_path=file_path,
                scope=scope,
                in_class=in_class,
                out=out,
            )


def _walk_typescript_children(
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
        _walk_typescript(
            child,
            file_path=file_path,
            scope=scope,
            in_class=in_class,
            out=out,
            decorator_start=pending_decorator_start,
        )
        pending_decorator_start = None


def _walk_typescript(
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
        name = _node_text(node.child_by_field_name("name"))
        if name:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                _make_symbol(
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
                _walk_typescript_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=True,
                    out=out,
                )
            return

    if node_type in ("function_declaration", "generator_function_declaration"):
        name = _node_text(node.child_by_field_name("name"))
        if name:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                _make_symbol(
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
                _walk_typescript_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=False,
                    out=out,
                )
            return

    if node_type == "method_definition" and in_class:
        name = _node_text(node.child_by_field_name("name"))
        if name:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                _make_symbol(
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
                _walk_typescript_children(
                    body,
                    file_path=file_path,
                    scope=(*scope, name),
                    in_class=False,
                    out=out,
                )
            return

    if node_type in ("public_field_definition", "field_definition") and in_class:
        name = _node_text(node.child_by_field_name("name"))
        value = node.child_by_field_name("value")
        if name and value is not None and value.type in _TS_FUNCTION_VALUE_TYPES:
            start_line = (
                min(decorator_start, node.start_point.row + 1)
                if decorator_start is not None
                else node.start_point.row + 1
            )
            end_line = node.end_point.row + 1
            out.append(
                _make_symbol(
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
                _walk_typescript_children(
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
            name = _node_text(name_node)
            if name and value.type in _TS_FUNCTION_VALUE_TYPES:
                start_line = node.start_point.row + 1
                end_line = node.end_point.row + 1
                out.append(
                    _make_symbol(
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
                    _walk_typescript_children(
                        body,
                        file_path=file_path,
                        scope=(*scope, name),
                        in_class=False,
                        out=out,
                    )
                return
            if name and value.type in _TS_CLASS_VALUE_TYPES:
                start_line = node.start_point.row + 1
                end_line = node.end_point.row + 1
                out.append(
                    _make_symbol(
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
                    _walk_typescript_children(
                        body,
                        file_path=file_path,
                        scope=(*scope, name),
                        in_class=True,
                        out=out,
                    )
                return

    _walk_typescript_children(
        node,
        file_path=file_path,
        scope=scope,
        in_class=in_class,
        out=out,
    )


def extract_symbols(source: str, file_path: str) -> list[SymbolInfo]:
    """Extract top-level and nested symbols from source code using Tree-sitter.

    Returns an empty list for unsupported file extensions, empty sources, or
    files with syntax errors (allowing callers to fall back to file-level anchoring).
    """
    norm_path = _normalize_path(file_path)
    lang_key = language_for_file(norm_path)
    if lang_key is None or not source or not source.strip():
        return []

    parser = Parser(_get_language(lang_key))
    tree = parser.parse(source.encode("utf-8", errors="replace"))
    root = tree.root_node
    if root.has_error:
        return []

    symbols: list[SymbolInfo] = []
    if lang_key == "python":
        _walk_python(root, file_path=norm_path, scope=(), in_class=False, out=symbols)
    else:
        _walk_typescript_children(
            root,
            file_path=norm_path,
            scope=(),
            in_class=False,
            out=symbols,
        )
    return symbols


def _merge_line_numbers(lines: Sequence[int]) -> list[DiffHunkRange]:
    if not lines:
        return []
    ordered = sorted({ln for ln in lines if ln >= 1})
    if not ordered:
        return []
    merged: list[DiffHunkRange] = []
    start = ordered[0]
    end = ordered[0]
    for ln in ordered[1:]:
        if ln <= end + 1:
            end = ln
        else:
            merged.append(DiffHunkRange(start_line=start, end_line=end))
            start = ln
            end = ln
    merged.append(DiffHunkRange(start_line=start, end_line=end))
    return merged


def parse_diff_hunks(diff_text: str) -> list[DiffHunkRange]:
    """Parse unified diff text for a single file into changed 1-indexed line ranges.

    Handles both `-U0` (zero-context) and standard `-U3` unified diffs accurately by
    tracking exact `+`/`-` lines inside each hunk body whenever body lines are present.
    """
    if not diff_text:
        return []

    changed_lines: list[int] = []
    lines = diff_text.splitlines()
    idx = 0
    total = len(lines)

    while idx < total:
        line = lines[idx]
        match = _HUNK_HEADER_RE.match(line)
        if not match:
            idx += 1
            continue

        new_start = int(match.group(3))
        new_count = int(match.group(4)) if match.group(4) is not None else 1
        idx += 1

        # Collect body lines until next hunk header or next diff file header.
        body_lines: list[str] = []
        while idx < total:
            cur = lines[idx]
            if _HUNK_HEADER_RE.match(cur) or cur.startswith("diff --git "):
                break
            body_lines.append(cur)
            idx += 1

        has_change_markers = any(
            (bl.startswith("+") and not bl.startswith("+++ "))
            or (bl.startswith("-") and not bl.startswith("--- "))
            or bl.startswith(" ")
            for bl in body_lines
        )

        if not has_change_markers:
            # Header-only diff snippet fallback.
            if new_count == 0:
                changed_lines.append(max(1, new_start))
            else:
                changed_lines.extend(range(max(1, new_start), new_start + new_count))
            continue

        cur_new_line = max(1, new_start) if new_count > 0 else new_start
        pending_deletion = False
        saw_addition_after_deletion = False

        for bl in body_lines:
            if bl.startswith(("+++ ", "--- ")):
                continue
            if bl.startswith("\\"):
                # "\ No newline at end of file"
                continue
            if bl.startswith("+"):
                if new_count == 0 and cur_new_line == 0:
                    cur_new_line = 1
                changed_lines.append(max(1, cur_new_line))
                cur_new_line += 1
                if pending_deletion:
                    saw_addition_after_deletion = True
            elif bl.startswith("-"):
                pending_deletion = True
            elif bl.startswith(" "):
                if pending_deletion and not saw_addition_after_deletion:
                    # Pure deletion block: anchor to the line immediately preceding it.
                    anchor_line = max(1, cur_new_line - 1) if cur_new_line > 1 else 1
                    changed_lines.append(anchor_line)
                pending_deletion = False
                saw_addition_after_deletion = False
                cur_new_line += 1

        if pending_deletion and not saw_addition_after_deletion:
            if new_count == 0:
                changed_lines.append(max(1, new_start))
            else:
                anchor_line = max(1, cur_new_line - 1) if cur_new_line > 1 else 1
                changed_lines.append(anchor_line)

    return _merge_line_numbers(changed_lines)


def _extract_path_from_diff_header(line: str, prefix: str) -> str | None:
    """Extract a normalized path from a `+++ b/...` or `--- a/...` line."""
    raw = line[len(prefix) :].strip()
    if raw == "/dev/null":
        return None
    if raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1]
    if raw.startswith(("b/", "a/")):
        raw = raw[2:]
    return _normalize_path(raw)


def parse_multi_file_diff(diff_text: str) -> dict[str, list[DiffHunkRange]]:
    """Parse multi-file `git diff` output into `{file_path: [DiffHunkRange, ...]}`."""
    if not diff_text:
        return {}

    result: dict[str, list[DiffHunkRange]] = {}
    sections: list[list[str]] = []
    current: list[str] = []

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            if current:
                sections.append(current)
            current = [line]
        elif current:
            current.append(line)
    if current:
        sections.append(current)

    for section in sections:
        file_path: str | None = None
        fallback_path: str | None = None
        is_deleted = False

        header_match = _DIFF_GIT_HEADER_RE.match(section[0])
        if header_match:
            b_path = header_match.group(3) or header_match.group(4)
            a_path = header_match.group(1) or header_match.group(2)
            fallback_path = _normalize_path(b_path or a_path or "")

        for line in section[1:]:
            if line.startswith("rename to "):
                file_path = _normalize_path(line[len("rename to ") :])
            elif line.startswith("+++ "):
                parsed = _extract_path_from_diff_header(line, "+++ ")
                if parsed is None:
                    is_deleted = True
                else:
                    file_path = parsed
                break

        target_path = file_path or fallback_path
        if not target_path:
            continue

        if is_deleted:
            result.setdefault(target_path, [])
            continue

        hunks = parse_diff_hunks("\n".join(section))
        existing = result.get(target_path, [])
        if existing:
            combined_lines: list[int] = []
            for r in (*existing, *hunks):
                combined_lines.extend(range(r.start_line, r.end_line + 1))
            result[target_path] = _merge_line_numbers(combined_lines)
        else:
            result[target_path] = hunks

    return result


def _innermost_symbol_for_line(
    symbols: Sequence[SymbolInfo],
    line_num: int,
) -> SymbolInfo | None:
    best: SymbolInfo | None = None
    best_key: tuple[int, int] | None = None
    for sym in symbols:
        if sym.start_line <= line_num <= sym.end_line:
            span = sym.end_line - sym.start_line
            depth = sym.qualname.count(".")
            # Prefer smallest span, then deepest nesting.
            key = (span, -depth)
            if best_key is None or key < best_key:
                best = sym
                best_key = key
    return best


def map_line_ranges_to_symbols(
    symbols: Sequence[SymbolInfo],
    ranges: Sequence[DiffHunkRange | tuple[int, int]],
    *,
    source: str | None = None,
) -> list[SymbolInfo]:
    """Map 1-indexed inclusive line ranges to the exact enclosing AST symbol(s).

    For each modified line, selects the innermost enclosing symbol. When `source`
    is provided, blank lines inside a multi-line range are skipped unless all lines
    in that range are blank, preventing spurious parent-class matches across method
    separators.
    """
    if not symbols or not ranges:
        return []

    source_lines = source.splitlines() if source is not None else None
    matched: list[SymbolInfo] = []
    seen_ids: set[str] = set()

    for raw_range in ranges:
        if isinstance(raw_range, DiffHunkRange):
            start_line, end_line = raw_range.start_line, raw_range.end_line
        else:
            start_line, end_line = raw_range
        if end_line < start_line:
            start_line, end_line = end_line, start_line

        candidate_lines = list(range(max(1, start_line), max(1, end_line) + 1))
        if source_lines is not None and len(candidate_lines) > 1:
            non_blank = [
                ln
                for ln in candidate_lines
                if 1 <= ln <= len(source_lines) and source_lines[ln - 1].strip()
            ]
            if non_blank:
                candidate_lines = non_blank

        for ln in candidate_lines:
            sym = _innermost_symbol_for_line(symbols, ln)
            if sym is not None and sym.symbol_id not in seen_ids:
                seen_ids.add(sym.symbol_id)
                matched.append(sym)

    return matched


def map_diff_to_symbols(
    source: str,
    file_path: str,
    diff_text: str,
) -> list[SymbolInfo]:
    """Extract symbols from `source` and return those touched by `diff_text`."""
    symbols = extract_symbols(source, file_path)
    if not symbols:
        return []
    ranges = parse_diff_hunks(diff_text)
    if not ranges:
        return []
    return map_line_ranges_to_symbols(symbols, ranges, source=source)


def ancestor_symbol_ids(symbol_id: str) -> list[str]:
    """Return enclosing ancestor symbol IDs for a canonical `<file>::<A.B.c>` symbol_id."""
    if "::" not in symbol_id:
        return []
    file_part, qualname = symbol_id.split("::", 1)
    parts = qualname.split(".")
    if len(parts) <= 1:
        return []
    return [f"{file_part}::{'.'.join(parts[:i])}" for i in range(1, len(parts))]
