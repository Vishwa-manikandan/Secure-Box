# Securebox backend

FastAPI service with accounts, private projects, background scans and
suggested fixes.

## Development

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

alembic upgrade head
pytest
ruff check .
mypy
uvicorn app.main:app --reload --port 8000
```

API docs are served at <http://127.0.0.1:8000/docs>. The API prefix is
`/api/v1`.

## Configuration

Settings are read from `SECUREBOX_*` environment variables and an optional
`.env` file (the repository root `.env` is picked up when running from this
directory). See the root `.env.example`.

Run `alembic upgrade head` before the first start and after each update. The
API refuses to start on an old schema.

## Operator commands

```bash
python -m app.manage reset-password person@example.com
```

## Tests

```
pytest -q
```

Every scanner, the coverage accounting, the path policy, the API contract and
the SARIF exporter are covered. Tests never execute scanned code.
