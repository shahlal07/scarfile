# Contributing to scarfile

Thanks for helping out! Bug reports, fixes and new languages are all welcome.

## Claim an issue

Issues labeled [good first issue](https://github.com/zorzalabs/scarfile/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) are a good place to start.

- Comment on the issue to claim it, and start once it's assigned to you.
- One assigned issue per person at a time. When its pull request is merged, pick the next one.
- An assignment lapses after 7 days without activity, so someone else can take the issue. If you need more time, a short comment is enough.

## Set up

You need `git` and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv installs the right Python version for you.

Fork the repository on GitHub, then:

```bash
git clone https://github.com/<your-username>/scarfile.git
cd scarfile
uv sync
uv run scarfile --help
```

`uv run scarfile` runs your local copy, so you can try a change right away.

## Run the tests

```bash
uv run pytest
uv run ruff check .
```

Both have to pass, and CI runs them on every pull request. To run one test file while you work:

```bash
uv run pytest tests/test_checker.py
```

Tests run against real temporary git repositories. `tests/git_helpers.py` has the helpers to create one and commit files to it.

## Send a pull request

- Create a branch for your change and keep it to one issue.
- Add a test that fails without your change.
- Write `Closes #<issue number>` in the description.

scarfile works fully offline, so please don't add network calls or telemetry. The MCP server uses stdout for its protocol, so nothing else may print there.
