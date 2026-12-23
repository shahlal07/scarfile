"""End-to-end tests on a repository of Go code."""

from __future__ import annotations

from pathlib import Path

from git_helpers import commit_file, init_repo
from typer.testing import CliRunner

from scarfile.cli import app
from scarfile.store import DEFAULT_DB_RELATIVE_PATH, ScarStore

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
