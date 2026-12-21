# scarfile

[![PyPI version](https://img.shields.io/pypi/v/scarfile)](https://pypi.org/project/scarfile/)
[![CI](https://github.com/zorzalabs/scarfile/actions/workflows/ci.yml/badge.svg)](https://github.com/zorzalabs/scarfile/actions/workflows/ci.yml)
[![Glama MCP Server](https://glama.ai/mcp/servers/zorzalabs/scarfile/badges/score.svg)](https://glama.ai/mcp/servers/zorzalabs/scarfile)

![scarfile demo](assets/demo.gif)

`scarfile` mines reverts, bugfixes, race conditions, workarounds, and churn hotspots straight from your local git history, anchors them to Tree-sitter AST symbols so warnings survive line shifts and refactors, and surfaces them via CLI, pre-commit, and a read-only stdio MCP server.

100% offline. No cloud services, no API keys, no telemetry.

## Install

Requires Python 3.12+ and `git`.

Try it immediately with `uvx` (no install required):

```bash
uvx scarfile scan
```

Or install globally:

```bash
uv tool install scarfile
# or
pip install scarfile
```

## Quickstart

Run from the root of any git repository:

```bash
# Index git history into .scarfile/scarfile.db
scarfile scan

# Inspect historical scars and pinned rules for a file or symbol
scarfile explain auth/session.py
scarfile explain auth/session.py::refresh_session

# Pin a human-authored invariant to a file or AST symbol (.scarfile/rules.json)
scarfile pin auth/session.py::refresh_session "Hold _session_lock across token lookup and rotation"

# Check staged changes against mined scars and pinned rules (non-zero exit on warnings)
scarfile check --staged --strict
```

## Pre-commit

Add `scarfile-check` to `.pre-commit-config.yaml` to block commits that touch fragile symbols without review:

```yaml
repos:
  - repo: https://github.com/zorzalabs/scarfile
    rev: v0.1.0
    hooks:
      - id: scarfile-check
```

## MCP Setup

`scarfile mcp` runs a read-only stdio MCP server exposing three tools:

- `check_symbol_invariants` — inspect mined scars and pinned rules for a file or AST symbol before editing it
- `check_diff_risk` — check a unified diff against AST-anchored scars and pinned rules
- `search_repo_scars` — full-text (FTS5) search across mined history and pinned rules

### Claude Code

```bash
claude mcp add scarfile -- uvx scarfile mcp
```

### Antigravity CLI

```bash
agy mcp add scarfile uvx scarfile mcp
```

### Generic `mcpServers` JSON

```json
{
  "mcpServers": {
    "scarfile": {
      "command": "uvx",
      "args": ["scarfile", "mcp"]
    }
  }
}
```

## Supported Languages

Tree-sitter AST symbol anchoring (functions, classes, methods, and nested definitions) is built in for:

- Python: `.py`
- TypeScript / JavaScript: `.ts`, `.tsx`, `.js`, `.jsx` (plus `.mts`, `.cts`, `.mjs`, `.cjs`)

Any other file extension—or any file with syntax errors—automatically falls back to file-level anchoring.

## Storage Layout

`scarfile` keeps its state under `.scarfile/` in the repository root:

- `.scarfile/scarfile.db` — local SQLite + FTS5 index built by `scarfile scan`. Keep this gitignored:
  ```gitignore
  .scarfile/*.db
  .scarfile/*.db-*
  ```
- `.scarfile/rules.json` — human-authored rules created by `scarfile pin`. Commit this file to git so your team and coding agents share the same pinned invariants.

## License

[MIT](LICENSE)
