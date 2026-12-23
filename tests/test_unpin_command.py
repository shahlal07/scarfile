"""Tests for removing pinned rules from the CLI."""

from __future__ import annotations

from pathlib import Path

from git_helpers import init_repo
from typer.testing import CliRunner

from scarfile.cli import app
from scarfile.store import DEFAULT_RULES_RELATIVE_PATH, RuleStore


def test_unpin_removes_rule_and_confirms_it(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "unpin_repo")
    store = RuleStore(repo / DEFAULT_RULES_RELATIVE_PATH)
    store.add_rule(
        file_path="src/auth.py",
        rule="Reject expired tokens",
        rule_id="rule-123",
        created_at="2026-12-01T12:00:00+00:00",
    )

    result = CliRunner().invoke(app, ["unpin", "rule-123", "--repo", str(repo)])

    assert result.exit_code == 0, result.output
    assert "Removed pinned rule rule-123" in result.output
    assert "src/auth.py" in result.output
    assert "Reject expired tokens" in result.output
    assert RuleStore(repo / DEFAULT_RULES_RELATIVE_PATH).load() == []


def test_unpin_fails_for_unknown_id(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "missing_unpin_repo")

    result = CliRunner().invoke(app, ["unpin", "missing-id", "--repo", str(repo)])

    assert result.exit_code == 1
    assert "Pinned rule 'missing-id' not found." in result.output
