# Contributing

Start with an existing issue or propose a narrowly scoped change. The roadmap uses
milestone IDs M01–M12; changes should reference the relevant issue.

1. Branch from `main` using a descriptive name (for example `feature/m02-log-ingestion`).
2. Keep changes focused, typed and tested. Update documentation and decision records when needed.
3. Run `uv sync --locked` and `uv run --locked python scripts/check.py`.
4. Open a pull request with scope, tests, limitations and a linked issue.
5. Merge only after acceptance criteria are satisfied and review is complete.

For dependency changes, update `pyproject.toml` and `uv.lock` together using uv.
Unit tests must not require a live LLM, database or network. Use deterministic fixtures
and test doubles; document separate integration and model evaluation commands.
Never submit secrets, personal data, production logs or unverified benchmark claims.
Use descriptive commits and preserve a reviewable history.
