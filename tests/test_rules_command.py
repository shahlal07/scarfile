"""Tests for the pinned-rules listing command."""

from __future__ import annotations

from pathlib import Path

from git_helpers import init_repo
from typer.testing import CliRunner

from scarfile.cli import app
from scarfile.store import DEFAULT_RULES_RELATIVE_PATH, RuleStore


def test_rules_lists_pinned_rules(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "rules_repo")
    store = RuleStore(repo / DEFAULT_RULES_RELATIVE_PATH)
    store.add_rule(
        file_path="src/auth.py",
        symbol_id="src/auth.py::verify_token",
        rule="Reject expired tokens",
        rule_id="rule-123",
        created_at="2026-12-01T12:00:00+00:00",
    )
    store.add_rule(
        file_path="src/config.py",
        rule="Do not commit secrets",
        rule_id="rule-456",
        created_at="2026-12-02T12:00:00+00:00",
    )

    result = CliRunner().invoke(app, ["rules", "--repo", str(repo)])

    assert result.exit_code == 0, result.output
    assert "rule-123" in result.output
    assert "src/auth.py::verify_token" in result.output
    assert "2026-12-01" in result.output
    assert "Reject expired tokens" in result.output
    assert "rule-456" in result.output
    assert "src/config.py" in result.output
    assert "2026-12-02" in result.output
    assert "Do not commit secrets" in result.output


def test_rules_reports_empty_store(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "empty_rules_repo")

    result = CliRunner().invoke(app, ["rules", "--repo", str(repo)])

    assert result.exit_code == 0, result.output
    assert "No pinned rules found." in result.output
