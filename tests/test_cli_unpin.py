"""Tests for the scarfile unpin command."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from git_helpers import init_repo
from scarfile.cli import app
from scarfile.store import RuleStore


def test_unpin_removes_rule_and_confirms_it(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")
    store = RuleStore(repo / ".scarfile" / "rules.json")
    store.add_rule(
        file_path="src/auth.py",
        symbol_id="AuthService.verify",
        rule="Reject expired bearer tokens",
        rule_id="rule-123",
    )

    result = CliRunner().invoke(app, ["unpin", "rule-123", "--repo", str(repo)])

    assert result.exit_code == 0, result.output
    assert "Removed pinned rule" in result.output
    assert "rule-123" in result.output
    assert "src/auth.py::AuthService.verify" in result.output
    assert "Reject expired bearer tokens" in result.output
    assert store.load() == []


def test_unpin_returns_error_for_unknown_id(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")

    result = CliRunner().invoke(app, ["unpin", "missing-id", "--repo", str(repo)])

    assert result.exit_code == 1
    assert "No pinned rule found with ID 'missing-id'." in result.output
