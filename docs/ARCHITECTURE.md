# Architecture

## 1. Scope of this phase

The foundation delivers one complete vertical slice: start a scan of a local repository,
analyze it deterministically, persist redacted results with coverage, and present them through
a typed API and UI, including SARIF export. AI review, GitHub connectivity, fix generation and
skill validation are later phases; no module pretends to provide them.

## 2. Components

```text
apps/frontend (Next.js, server components)
  └── /api/securebox/[...path]  runtime proxy → SECUREBOX_API_URL
apps/backend (FastAPI)
  ├── api/routes        health, rules, scans
  ├── schemas           Pydantic request/response contracts
  ├── services/scans    orchestration + persistence + redaction boundary
  ├── services/sarif    SARIF 2.1.0 serialization
  ├── scanners/graph    LangGraph: discover → analyze → finalize
  ├── scanners/*        discovery, rule catalog, entropy, redaction
  ├── db                SQLAlchemy models and session factory
  └── core              settings, errors, logging, path containment
```

The frontend is a server-rendered UI. Pages fetch through a same-origin route handler so the
browser never needs a backend origin and the Docker image can be configured at runtime.

## 3. Scan pipeline

`POST /api/v1/scans` performs a synchronous scan. Synchronous execution keeps the foundation
honest: the response is the finished scan, not a job id that would require a worker that does
not exist yet.

1. **Validate** — Pydantic validates the request (`target` length/format, optional label).
2. **Resolve** — `resolve_scan_target` normalizes the target and enforces containment inside
   one of `SECUREBOX_SCAN_ROOTS`. Failures return a structured 4xx error.
3. **Discover** — `discovery.py` walks the tree without following directory symlinks into
   unapproved locations. It records every candidate as scannable or skipped with a reason
   (`binary`, `too_large`, `unsupported_extension`, `symlink`, `excluded`, `budget`).
4. **Analyze** — with a per-file cap of 200 findings and a global limit, each text file is
   matched against the rule catalog. Secret rules add entropy and placeholder filtering so
   documentation examples do not dominate results. Snippets are redacted immediately.
5. **Finalize** — severity counts, coverage totals, duration and status are computed. The
   scan and findings are written in one transaction. If the wall-clock budget is exhausted,
   remaining files are counted as skipped with reason `not_analyzed_budget` — never dropped.

LangGraph owns the sequencing (`StateGraph` with typed state). Nodes are thin: the business
logic lives in testable functions, and the graph makes the stages explicit for the upcoming AI
review node.

## 4. Data model

```text
scans
  id (uuid str, pk), label, target, target_name, status,
  created_at, completed_at, duration_ms,
  files_discovered, files_scanned, files_skipped,
  findings_count, severity_counts (JSON), coverage (JSON), error

findings
  id (int, pk), scan_id (fk, cascade delete), rule_id, title, severity,
  category, path, line, column, snippet (redacted), fingerprint, cwe, remediation
```

- `severity_counts` and `coverage` are JSON documents so coverage reasons can evolve without a
  migration per reason. They are validated by Pydantic before storage.
- `fingerprint` is a truncated SHA-256 over rule id, path, line and the redacted match,
  intended for stable identity across runs (SARIF `partialFingerprints`).
- Indexes: scan `created_at`, finding `scan_id`, and `(scan_id, severity)`.
- Alembic owns schema changes. `Base.metadata.create_all` is used only for tests and local
  bootstrap. Models avoid SQLite-only types; JSON maps to `JSONB`-compatible SQLAlchemy `JSON`.
- PostgreSQL readiness: swap `SECUREBOX_DATABASE_URL` and install the driver. Nothing in the
  query layer uses raw SQL or SQLite-specific syntax.

## 5. Rule model

Rules are declarative data, not code:

```python
Rule(id, title, severity, category, description, remediation, cwe)
SecretRule(rule, pattern, entropy_floor, placeholder_terms)
PatternRule(rule, pattern, file_globs, ...)
```

The catalog is the single source of truth for the API, the UI and the scanner. Adding a rule
requires no wiring in the pipeline. Regexes are bounded and run on line-oriented text with a
snippet cap, and matches are deduplicated by rule/path/line/column.

Secret detection layers:

1. Provider-prefixed patterns (AWS, GitHub, Google, Slack, Stripe, OpenAI, JWT, private keys).
2. A generic assignment pattern with a Shannon-entropy floor.
3. Placeholder filtering (`example`, `changeme`, `your_`, `<...>`, repeated characters) to
   avoid manufacturing findings from documentation.

Redaction happens at the boundary: the scanner returns a masked match and the persistence
layer only ever sees redacted snippets. Tests assert that known fake secrets never appear in
API responses or the SQLite file.

## 6. Error and response contract

Errors are structured JSON: `{"error": {"code", "message", "request_id"}}`. The app attaches a
request id to every response (`X-Request-ID`) and logs with the same id. Validation errors map
to 422, unknown scans to 404, containment violations to 400/403, and unexpected failures to a
generic 500 without leaking internals.

The frontend distinguishes "backend unavailable" (network failure, `status: 0`) from an
authoritative 404, so a dead backend never renders a misleading "not found" page.

## 7. SARIF

`GET /api/v1/scans/{id}/sarif` emits SARIF 2.1.0 with one run per scan:

- `tool.driver.rules` mirrors the rule catalog used by the scan.
- Results carry rule id, level (`error`/`warning`/`note`), message, physical location and
  `partialFingerprints`.
- Coverage is attached as run properties so consumers can see what was skipped and why.

## 8. Deployment

- `infra/docker/backend.Dockerfile`: Python 3.12 slim, non-root user, migrations at start,
  healthcheck against `/api/v1/health`, data volume at `/data`, scan mount at `/workspace`.
- `infra/docker/frontend.Dockerfile`: Bun install/build, Next.js standalone output, non-root
  Node runtime, runtime `SECUREBOX_API_URL`.
- `docker-compose.yml` wires the two services, a named data volume and a **read-only** scan
  mount. The frontend waits for the API healthcheck.

## 9. Deliberate decisions

- **No background queue yet.** A synchronous scan is truthful and testable; a queue without
  workers, retries and progress would be a placeholder. Timeouts are enforced and surfaced.
- **Regex rules before AST/taint.** They are deterministic, fast and auditable, and they match
  the first real use case (leaked credentials). Taint analysis needs per-language parsers and
  belongs in a dedicated phase.
- **LangGraph from day one.** The graph is small but real, so the AI review node can be added
  as a stage with explicit state rather than a rewrite.
- **Runtime proxy, not build-time rewrites.** Keeps a single frontend build deployable to any
  environment and avoids exposing the backend origin to the client.

## 10. Extension points

| Area | Where |
| --- | --- |
| New rules | `app/scanners/rules.py` |
| New skip reasons / file classes | `app/scanners/discovery.py`, `app/schemas/scan.py` |
| AI review stage | `app/scanners/graph.py` (new node), `app/services/scans.py` |
| New persistence backend | `app/db/session.py` + `SECUREBOX_DATABASE_URL` |
| GitHub integration | new `app/services/github.py` + routes; tokens encrypted at rest |
| UI surfaces | `apps/frontend/src/app/*`, typed client in `src/lib/api.ts` |
