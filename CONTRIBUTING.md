# Contributing to Securebox

Thanks for helping build Securebox. This document covers the development workflow and the
standards a change must meet before it is merged.

## Development setup

```bash
cp .env.example .env

cd apps/backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000

cd apps/frontend
bun install
bun run dev
```

Run the frontend checks once after installing dependencies. For end-to-end tests, install a
browser and point Playwright at an interpreter with the backend dependencies:

```bash
cd apps/frontend
bunx playwright install chromium
SECUREBOX_E2E_PYTHON="$PWD/../backend/.venv/bin/python" bun run test:e2e
```

## Quality gates

Every pull request must pass CI, which runs:

- `ruff format --check .`, `ruff check .`, `mypy`, `pytest` in `apps/backend`
- `bun run typecheck`, `bun run lint`, `bun run build` in `apps/frontend`
- Playwright smoke tests against a real backend

Locally, run the same commands before opening a pull request. Do not disable a rule, skip a
test or weaken an assertion to make a check pass; fix the cause.

## Engineering standards

- Keep modules small and purposeful. Prefer a plain function over a new abstraction layer.
- Never hardcode credentials, tokens or environment-specific URLs.
- Never execute scanned repository code. The scanner may read bytes and parse text only.
- Never silently skip a file. Report the reason and count in coverage.
- Do not ship placeholder UI or endpoints that pretend to work. If a feature is deferred,
  it must not appear as functional.
- New backend behavior needs tests. Security-relevant behavior needs a test proving the
  negative case (escape rejected, secret absent from output/database).
- Keep the database portable: use SQLAlchemy constructs that work on SQLite and PostgreSQL.

## Adding a detection rule

1. Add the rule to `apps/backend/app/scanners/rules.py` using the existing `Rule`/`SecretRule`
   types: stable `id`, title, severity, category, description, remediation and CWE.
2. Keep the pattern conservative and anchor it with a characterization test.
3. Add positive and negative fixtures in `tests/test_patterns.py` or `tests/test_secrets.py`.
4. If the rule can match a real credential, confirm it is redacted in API output and storage
   (`tests/test_scans_api.py` covers the pipeline).
5. Run the backend gates. The catalog endpoint and `/rules` page update automatically.

## Commits and pull requests

- Use focused commits with an imperative subject, for example `Add AWS session token rule`.
- Describe the security impact of scanner changes: false positives, false negatives, and
  whether coverage or redaction behavior changed.
- Include the commands you ran and their results in the pull request description.
- Never commit `.env` files, databases, build output or generated reports.

## Reporting security issues

Do not open a public issue for a vulnerability. Follow [`SECURITY.md`](SECURITY.md).
