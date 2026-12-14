# Securebox backend

FastAPI service that discovers repository files, runs the secret and
insecure-code analyzers through a LangGraph pipeline, and stores scan history.

## Development

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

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

`SECUREBOX_SCAN_ROOTS` is a security boundary: a scan target must resolve
inside one of those roots. Use a read-only mount in Docker so the scanner
cannot read arbitrary host files.

## Tests

```
pytest -q
```

Every scanner, the coverage accounting, the path policy, the API contract and
the SARIF exporter are covered. Tests never execute scanned code.
