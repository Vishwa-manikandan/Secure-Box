# Securebox

Securebox is an AI-powered code security and skill-intelligence platform. This repository
contains the **Phase 1 foundation**: a working, tested static-analysis pipeline that scans
repositories for exposed credentials and insecure code, stores redacted findings, accounts
for every file it did not scan, and exports SARIF.

The AI review layer, GitHub App integration and skill validation are deliberately **not**
implemented yet. The UI and API expose only capabilities that are real today.

## Current capabilities

| Capability | Status |
| --- | --- |
| Repository tree discovery with symlink/escape protection | Implemented |
| 27 built-in rules: 10 secret rules, 17 insecure-code rules | Implemented |
| Entropy and placeholder filtering for secret candidates | Implemented |
| Secret redaction before persistence and API responses | Implemented |
| Explicit coverage accounting (scanned / skipped / reasons) | Implemented |
| LangGraph orchestration (`discover → analyze → finalize`) | Implemented |
| SQLite persistence with PostgreSQL-ready SQLAlchemy models | Implemented |
| Scan history and finding detail UI | Implemented |
| SARIF 2.1.0 export with partial fingerprints | Implemented |
| Structured errors, request IDs, security headers, CORS allowlist | Implemented |
| Pytest, Playwright, Ruff, mypy, ESLint, TypeScript build | Implemented |
| Docker images and Compose stack | Defined (see Docker) |
| AI code review and fix generation | Deferred |
| GitHub App / repository connection, PR scans, SARIF upload | Deferred |
| Skill creation, inspection and validation | Deferred |

## Stack

- **Frontend** — Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, shadcn/ui-style primitives.
- **Backend** — Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, LangGraph.
- **Database** — SQLite by default; schema and session layer are portable to PostgreSQL.
- **Quality** — Pytest, Playwright, Ruff, mypy, ESLint, `tsc --noEmit`.
- **Deployment** — Docker / Docker Compose.

## Architecture

```text
┌────────────┐     same-origin      ┌──────────────────────┐     HTTP      ┌─────────────────────┐
│  Browser   │ ───────────────────► │  Next.js server      │ ────────────► │  FastAPI            │
│  React UI  │  /api/securebox/*    │  route proxy         │  /api/v1/*    │  routers + Pydantic │
└────────────┘                      └──────────────────────┘               └──────────┬──────────┘
                                                                                       │
                                                                            ┌──────────▼──────────┐
                                                                            │  ScanService        │
                                                                            │  (LangGraph)        │
                                                                            │  discover → analyze │
                                                                            │  → finalize         │
                                                                            └──────────┬──────────┘
                                                                                       │
                                                          ┌────────────────────────────┼───────────────────────┐
                                                          │                            │                       │
                                                 ┌────────▼────────┐       ┌───────────▼─────────┐   ┌─────────▼────────┐
                                                 │ Discovery       │       │ Rule engine         │   │ Redaction        │
                                                 │ (containment,   │       │ (regex + entropy,   │   │ (snippets, API)  │
                                                 │ coverage)       │       │ severity, CWE)      │   │                  │
                                                 └─────────────────┘       └─────────────────────┘   └──────────────────┘
                                                                                       │
                                                                            ┌──────────▼──────────┐
                                                                            │ SQLAlchemy → SQLite │
                                                                            │ scans / findings    │
                                                                            └─────────────────────┘
```

The frontend never talks to the backend origin directly. A Next.js route handler at
`/api/securebox/[...path]` forwards requests to `SECUREBOX_API_URL` at **runtime**, so the same
build works locally and inside Docker. Responses are cached `no-store`.

More detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Repository layout

```text
.
├── .github/workflows/ci.yml          Lint, type-check, tests, build, Playwright
├── .dockerignore / .gitignore / .env.example
├── LICENSE / NOTICE                  Apache 2.0 + third-party attribution
├── README.md / CONTRIBUTING.md / SECURITY.md
├── docker-compose.yml
├── docs/ARCHITECTURE.md
├── infra/docker/
│   ├── backend.Dockerfile            Non-root image, Alembic on start, healthcheck
│   └── frontend.Dockerfile           Bun build → Next standalone runtime
└── apps/
    ├── backend/
    │   ├── alembic.ini
    │   ├── migrations/               Alembic env + 0001_initial
    │   ├── pyproject.toml            FastAPI, Pydantic, SQLAlchemy, LangGraph; Ruff/mypy/pytest
    │   ├── app/
    │   │   ├── api/                  deps, router, routes/{health,rules,scans}
    │   │   ├── core/                 config, errors, logging, path containment
    │   │   ├── db/                   models, session
    │   │   ├── scanners/             types, discovery, rules, secrets, patterns, redaction, graph
    │   │   ├── schemas/              Pydantic API contracts
    │   │   ├── services/             scans (persistence), sarif
    │   │   └── main.py               app factory, lifespan, middleware, handlers
    │   └── tests/                    Config, discovery, patterns, secrets, API, SARIF, security
    └── frontend/
        ├── e2e/smoke.spec.ts         Playwright: landing, rules, history, scan, 404
        ├── playwright.config.ts      Starts uvicorn + Next dev, isolated e2e.db
        ├── src/app/                  pages: /, /scans, /scans/[id], /rules, api proxy
        ├── src/components/           scan form, severity badge, header/footer, ui primitives
        └── src/lib/                  typed API client and class helpers
```

## Quickstart

Prerequisites: **Python 3.12+**, **Bun 1.2+**. Docker is optional.

```bash
# 1. Environment contract (all backend settings use the SECUREBOX_ prefix)
cp .env.example .env

# 2. Backend
cd apps/backend
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 3. Frontend (new terminal)
cd apps/frontend
bun install
bun run dev
```

Open <http://127.0.0.1:3000>. The scan form accepts a path **inside the configured scan
roots**. With the backend running from `apps/backend`, try `tests`.

Backend API docs are available at <http://127.0.0.1:8000/docs>.

### Configuration

Settings are read from the environment (or `.env`) by `app/core/config.py`. Invalid values
fail fast at startup.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECUREBOX_ENVIRONMENT` | `development` | `development`, `test` or `production` |
| `SECUREBOX_DATABASE_URL` | `sqlite+pysqlite:///./securebox.db` | SQLAlchemy URL; PostgreSQL supported in production |
| `SECUREBOX_SCAN_ROOTS` | `.` | Comma-separated/JSON list; scan targets must resolve inside one of these |
| `SECUREBOX_CORS_ORIGINS` | `http://localhost:3000` | Browser origins allowed to call the API; `*` rejected in production |
| `SECUREBOX_MAX_FILE_BYTES` | `1048576` | Per-file read limit |
| `SECUREBOX_MAX_FILES` | `5000` | Discovery limit |
| `SECUREBOX_MAX_SCAN_SECONDS` | `120` | Time budget; remaining files are reported as skipped |
| `SECUREBOX_MAX_FINDINGS` | `5000` | Finding cap |
| `SECUREBOX_SECRET_KEY` | unset | Required in production (≥ 32 chars) for future signing needs |
| `SECUREBOX_API_URL` | `http://127.0.0.1:8000` | Frontend proxy target (runtime) |
| `SECUREBOX_E2E_PYTHON` | `python` | Interpreter used by Playwright's backend web server |

Production refuses to start with SQLite, a wildcard CORS origin, or a short/missing secret key.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Liveness plus version/environment |
| `GET` | `/api/v1/rules` | Full rule catalog (id, severity, category, CWE) |
| `POST` | `/api/v1/scans` | Start a synchronous scan of `{ "target": "...", "label": "..." }` |
| `GET` | `/api/v1/scans?limit=` | Scan history, newest first |
| `GET` | `/api/v1/scans/{id}` | Scan detail with redacted findings and coverage |
| `GET` | `/api/v1/scans/{id}/sarif` | SARIF 2.1.0 report (`application/sarif+json`) |

Scan targets must be relative paths (or absolute paths inside a configured root). Traversal,
symlink escapes, oversized files, binary files and unsupported extensions are never silently
dropped: each produces a coverage reason with a count, and the API reports totals.

## Security properties

- Scanned files are **read only**; repository code is never imported or executed.
- Secrets are redacted with a fixed mask before leaving the scanner. Raw secret values are
  never written to the database, logs or API responses (covered by tests).
- Path containment is enforced with `realpath` + `normcase`, rejecting `..`, symlink escapes
  and paths outside every configured root.
- Resource use is bounded by file size, file count, findings and a wall-clock budget.
- CORS is an explicit allowlist, responses carry `nosniff`/`no-referrer`/frame-deny headers,
  and production configuration is validated at startup.
- No API keys or credentials are hardcoded; `.env`, databases and build output are ignored.

See [`SECURITY.md`](SECURITY.md) for the threat model and reporting process, and
[`NOTICE`](NOTICE) for third-party attribution.

## Quality gates

```bash
# Backend
cd apps/backend
ruff format --check .
ruff check .
mypy
pytest -q

# Frontend
cd apps/frontend
bun run typecheck
bun run lint
bun run build
bun run test:e2e        # install browsers once: bunx playwright install chromium
```

Current results on this checkout:

| Check | Result |
| --- | --- |
| `pytest` | 56 passed |
| `ruff format --check` / `ruff check` | Clean |
| `mypy` | Clean (30 source files) |
| `tsc --noEmit` / ESLint / `next build` | Clean |
| Playwright (5 specs) | 5 passed (Chromium) |
| Alembic migration | Upgrade and downgrade verified against SQLite |
| `docker compose config` | Valid |
| Docker image build | Not run in the development environment (Docker daemon unavailable) |

## Docker

```bash
# Scan the repository itself by default; point SECUREBOX_SCAN_PATH at any local tree.
docker compose up --build

# Example: scan a checkout from the host (mounted read-only)
SECUREBOX_SCAN_PATH=/absolute/path/to/repo docker compose up --build
```

The API container runs `alembic upgrade head` before starting and runs as a non-root user.
The workspace mount is read-only. The frontend reaches the API over the Compose network at
`http://api:8000`; no backend port is exposed to the browser bundle.

## Roadmap

Deferred by design until this foundation is accepted:

1. GitHub App integration: connect accounts, list/select repositories, branch scans, PR
   comparison, check runs and SARIF upload with least-privilege, encrypted tokens.
2. AI review graph node: model-backed review with evidence, prompt-injection isolation and
   deterministic post-validation of every claim.
3. Controlled fix generation and verification: patch proposals, test execution in isolation,
   re-scan confirmation.
4. Skill intelligence: create, inspect and validate agent skill packages.
5. PostgreSQL deployment profile, background job execution and authentication/multi-tenancy.

## License

Apache License 2.0 — see [`LICENSE`](LICENSE). The project was designed with reference to
NVIDIA SkillSpector's public documentation (Apache 2.0); no upstream source code is
incorporated. See [`NOTICE`](NOTICE).
