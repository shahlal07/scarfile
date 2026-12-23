"""Tests for the scarfile command-line interface."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from git_helpers import init_repo
from scarfile.cli import app
from scarfile.store import RuleStore


def test_rules_lists_pinned_rules(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")
    store = RuleStore(repo / ".scarfile" / "rules.json")
    store.add_rule(
        file_path="src/auth.py",
        symbol_id="AuthService.verify",
        rule="Reject expired bearer tokens",
        rule_id="rule-123",
        created_at="2026-12-01T12:00:00+00:00",
    )
    store.add_rule(
        file_path="src/config.py",
        rule="Keep defaults backwards compatible",
        rule_id="rule-456",
        created_at="2026-12-02T12:00:00+00:00",
    )

    result = CliRunner().invoke(app, ["rules", "--repo", str(repo)])

    assert result.exit_code == 0, result.output
    for expected in (
        "rule-123",
        "src/auth.py::AuthService.verify",
        "2026-12-01",
        "Reject expired bearer tokens",
        "rule-456",
        "src/config.py",
        "2026-12-02",
        "Keep defaults backwards compatible",
    ):
        assert expected in result.output


def test_rules_reports_empty_store(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "repo")

    result = CliRunner().invoke(app, ["rules", "--repo", str(repo)])

    assert result.exit_code == 0, result.output
    assert "No pinned rules found." in result.output
