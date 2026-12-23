"""End-to-end tests on a repository of Go code."""

from __future__ import annotations

from pathlib import Path

from git_helpers import commit_file, git, init_repo
from typer.testing import CliRunner

from scarfile.checker import check_repository
from scarfile.cli import app
from scarfile.mcp_server import check_diff_risk
from scarfile.store import DEFAULT_DB_RELATIVE_PATH, InvariantRecord, ScarStore

CACHE_V1 = """\
package cache

type Cache struct {
	items map[string]string
}

func (c *Cache) Get(key string) string {
	return c.items[key]
}

func (c *Cache) Set(key, value string) {
	c.items[key] = value
}
"""
CACHE_V2 = CACHE_V1.replace(
    "\tc.items[key] = value\n",
    "\tif c.items == nil {\n\t\tc.items = map[string]string{}\n\t}\n\tc.items[key] = value\n",
)


def _go_repo(path: Path) -> tuple[Path, str]:
    """Return a scanned repo where `Cache.Set` was fixed once, and the fix's hash."""
    repo = init_repo(path)
    commit_file(repo, "cache/cache.go", CACHE_V1, "feat: add cache")
    fix = commit_file(repo, "cache/cache.go", CACHE_V2, "fix: panic when Set runs on an empty cache")
    result = CliRunner().invoke(app, ["scan", str(repo)])
    assert result.exit_code == 0, result.output
    return repo, fix


def test_scan_anchors_a_go_fix_to_its_method(tmp_path: Path) -> None:
    repo, fix = _go_repo(tmp_path / "go_repo")

    with ScarStore(repo / DEFAULT_DB_RELATIVE_PATH) as store:
        scars = store.get_invariants_for_file("cache/cache.go")

    assert [(s.invariant.symbol_id, s.invariant.commit_hash) for s in scars] == [
        ("cache/cache.go::Cache.Set", fix)
    ]


def _stage(repo: Path, content: str) -> None:
    (repo / "cache/cache.go").write_text(content, encoding="utf-8")
    git(repo, "add", "cache/cache.go")


def test_check_warns_only_for_the_go_method_that_was_fixed(tmp_path: Path) -> None:
    repo, fix = _go_repo(tmp_path / "go_repo")

    _stage(repo, CACHE_V2.replace("return c.items[key]", "value := c.items[key]\n\treturn value"))
    untouched = check_repository(repo, staged=True)
    assert untouched.targets[0].touched_symbols == ("cache/cache.go::Cache.Get",)
    assert not untouched.has_warnings

    _stage(repo, CACHE_V2.replace("if c.items == nil", "if len(c.items) == 0"))
    touched = check_repository(repo, staged=True)
    assert [(w.symbol_id, w.commit_hash) for w in touched.warnings] == [
        ("cache/cache.go::Cache.Set", fix)
    ]


def test_rule_pinned_to_a_go_type_covers_its_methods(tmp_path: Path) -> None:
    repo, _ = _go_repo(tmp_path / "go_repo")
    pinned = CliRunner().invoke(
        app,
        ["pin", "cache/cache.go::Cache", "The zero value must be usable", "--repo", str(repo)],
    )
    assert pinned.exit_code == 0, pinned.output

    # Go methods live outside the type's own lines, so this only works through the receiver.
    _stage(repo, CACHE_V2.replace("return c.items[key]", "value := c.items[key]\n\treturn value"))
    warnings = check_repository(repo, staged=True).warnings
    assert [(w.kind, w.symbol_id, w.message) for w in warnings] == [
        ("pinned_rule", "cache/cache.go::Cache", "The zero value must be usable")
    ]


def test_scanning_again_replaces_scars_from_an_older_version(tmp_path: Path) -> None:
    """Up to 0.1.1, a fix in a Go file was stored against the whole file."""
    repo, fix = _go_repo(tmp_path / "go_repo")
    old_scar = InvariantRecord(
        file_path="cache/cache.go",
        commit_hash=fix,
        signal_type="bugfix",
        confidence=0.8,
        summary="fix: panic when Set runs on an empty cache",
    )
    with ScarStore(repo / DEFAULT_DB_RELATIVE_PATH) as store:
        store.upsert_invariant(old_scar)
        assert len(store.get_invariants_for_file("cache/cache.go")) == 2

    result = CliRunner().invoke(app, ["scan", str(repo)])
    assert result.exit_code == 0, result.output

    with ScarStore(repo / DEFAULT_DB_RELATIVE_PATH) as store:
        scars = store.get_invariants_for_file("cache/cache.go")
        assert [s.invariant.symbol_id for s in scars] == ["cache/cache.go::Cache.Set"]
        assert len(store.search_invariants("panic")) == 1


def test_mcp_diff_risk_names_the_go_method(tmp_path: Path) -> None:
    repo, fix = _go_repo(tmp_path / "go_repo")
    (repo / "cache/cache.go").write_text(
        CACHE_V2.replace("if c.items == nil", "if len(c.items) == 0"), encoding="utf-8"
    )

    risk = check_diff_risk(git(repo, "diff"), repo_path=str(repo))

    assert risk["modified_files"][0]["touched_symbols"] == ["cache/cache.go::Cache.Set"]
    assert [w["commit_hash"] for w in risk["warnings"]] == [fix]
