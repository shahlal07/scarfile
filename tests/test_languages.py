"""Tests for per-language symbol extraction."""

from __future__ import annotations

from scarfile.ast_anchor import extract_symbols


def _spans(source: str, file_path: str) -> dict[str, tuple[str, int, int]]:
    """Return `{qualname: (kind, start_line, end_line)}` for a source file."""
    return {
        sym.qualname: (sym.kind, sym.start_line, sym.end_line)
        for sym in extract_symbols(source, file_path)
    }


def test_typescript_decorators_count_as_part_of_the_symbol() -> None:
    source = """\
@Injectable()
@Trace()
class Session {
    @Retry(3)
    refresh() {
        return 1;
    }
}
"""
    assert _spans(source, "session.ts") == {
        "Session": ("class", 1, 8),
        "Session.refresh": ("method", 4, 7),
    }


def test_typescript_abstract_generator_and_class_expression() -> None:
    source = """\
abstract class Base {
    run(): void {}
}

function* ids() {
    yield 1;
}

const Impl = class {
    stop() {}
};
"""
    assert _spans(source, "base.ts") == {
        "Base": ("class", 1, 3),
        "Base.run": ("method", 2, 2),
        "ids": ("function", 5, 7),
        "Impl": ("class", 9, 11),
        "Impl.stop": ("method", 10, 10),
    }


def test_typescript_plain_values_are_not_symbols() -> None:
    source = "const limit = 3;\nclass A {\n    size = 1;\n}\n"
    assert _spans(source, "a.ts") == {"A": ("class", 2, 4)}
