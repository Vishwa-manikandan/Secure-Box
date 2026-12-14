# SECUREBOX PHASE 0B — Verified Code Preservation and Migration Plan

Repository: `Vishwa-manikandan/Secure-Box`  
Remote baseline: `49aced311f528397e3bf550f4ce3014d1af141c7` (`origin/main`)  
Local working copy: `repo/` (`main` @ `4c66e96`, grafted; substantial untracked/uncommitted work)  
Recovery worktree: `recovery-phase1-backend/` (branch `recovery/phase1-backend`, from `49aced3`, uncommitted)  
Date: 2026-05-11  
Document status: **READ-ONLY planning artifact. No source code modified. No branch/reset/stash/commit/push performed.**

> **Important:** This phase performs **no migration**. The test evidence below is context-specific and is **not** proof that implementations are portable across layouts. No code has been migrated by this phase, and no cross-layout verification is claimed.

---

## 1. Source layouts compared

### 1.1 Local working copy (`repo/`)

```text
apps/backend/
  app/
    main.py
    api/{deps.py, router.py, routes/{health,reports,rules,scans}.py}
    core/{config,errors,logging,paths}.py
    db/{models.py, session.py}
    scanners/{discovery,graph,patterns,redaction,rules,secrets,types}.py
    schemas/scan.py
    services/{scans.py, reports.py, sarif.py}
  migrations/, alembic.ini, pyproject.toml, tests/ (9 test files)
apps/frontend/  (Next.js src/app, components, lib/api.ts, e2e)
infra/docker/{backend,frontend}.Dockerfile
docker-compose.yml
.github/workflows/ci.yml
```

- Package root: `apps/backend`, imports `app.*`.
- Runtime: FastAPI + **synchronous** SQLAlchemy (`Session`/`sessionmaker`).
- Domain: scan by `target` + optional `label`; `scans.id` is a UUID string; coverage/severity counts are JSON; findings use `path`, `line`, `column`, `snippet`.
- API: `app/api/routes/*`, mounted by `app/api/router.py`.
- Tests: sync `TestClient` fixtures; 70 collected cases.

### 1.2 Remote baseline (`49aced3`)

```text
backend/
  app/
    main.py
    api/v1/{projects,scans,reports,github}.py
    core/config.py
    database/{base,session}.py
    models/all_models.py
    repositories/project.py
    schemas/{finding,project,scan}.py
    services/{scan_service.py, reports/generator.py}
    services/scanner/{orchestrator.py, discovery/inventory.py, secrets/detector.py}
    integrations/github/client.py
  requirements.txt, tests/test_main.py
frontend/  (components/types/config only; no app/pages)
docker-compose.yml, .github/workflows/ci.yml
```

- Package/import convention: `backend.app.*` (e.g. `from backend.app.api.v1 import ...`), which is incompatible with running `cd backend && pytest` unless normalized.
- Runtime: FastAPI + **async** SQLAlchemy (`AsyncSession`, async repository).
- Domain: project-centric (`projects`, `scans.project_id`, integer scan id, enum statuses, summary text, coverage float).
- API: `api/v1/*`.
- Known baseline defects from Phase 0 audit: corrupted `models/all_models.py`, corrupted `schemas/finding.py`, stub scan service, placeholder reports, fake GitHub client with token in query, missing project CRUD/list/detail, broken repository delete, missing package `__init__` files, import-time `SECRET_KEY` requirement, frontend missing app/pages.

### 1.3 Recovery worktree (`recovery-phase1-backend`, uncommitted)

- Root `backend/` + `frontend/` layout from `49aced3`, imports normalized to `app.*` for testability.
- Phases 1–5 have since implemented and tested:
  - Phase 1: model/schema repair, `PARTIAL` status, project CRUD, async scan lifecycle, scanner hardening.
  - Phase 2: real JSON/Markdown/SARIF report generation and report API.
  - Phase 3: real GitHub client, encrypted credentials, connection/repo/sync endpoints.
  - Phase 4: auth foundation, transition-safe ownership checks, API hardening.
  - Phase 5: minimal frontend shell + typed API client + core screens (dashboard, repositories/scanner, security center, history/reports, settings).
- This is a **staging implementation**, not yet the canonical `apps/*` layout.

**Conclusion:** the implementations are **not directly interchangeable**. They differ in package roots, sync vs async DB, target-based vs project-centric scan contracts, model IDs/field names, route layout, scanner interfaces, report bindings, and test fixtures.

---

## 2. Canonical layout recommendation

### Recommendation

**Adopt `apps/backend/` + `apps/frontend/` as the canonical repository layout**, and migrate verified remote/recovery functionality into it by **ADAPT/MERGE**. Do **not** retain the remote root `backend/`/`frontend/` layout as the long-term canonical structure, and do **not** replace the verified local implementations wholesale.

### Evidence

1. **Current repository organization is already `apps/*`.**
   - `README.md` documents `apps/backend`/`apps/frontend` commands.
   - `docs/ARCHITECTURE.md` documents `apps/backend` + `apps/frontend` as the system components.
   - `.github/workflows/ci.yml` uses `working-directory: apps/backend` and `apps/frontend`.
   - `infra/docker/backend.Dockerfile` and `frontend.Dockerfile` `COPY apps/backend/...` / `apps/frontend/...`.
   - `docker-compose.yml` builds via `infra/docker/*` and mounts those apps.
2. **Verified local functionality already lives in `apps/backend`.**
   - 70 tests pass in `apps/backend` (9 test files; counts in §4).
   - Report generation, scan history, coverage, path containment, redaction, SARIF, and API behavior are implemented and tested there.
3. **The remote `49aced3` layout is older/simpler for deployment.**
   - Remote CI uses `cd backend` and `cd frontend`; remote compose builds `./backend`/`./frontend`.
   - Adopting root `backend/` would require rewriting current CI, Dockerfiles, README/architecture docs, and moving verified local code — higher regression risk for no structural benefit.
4. **Recovery work is best treated as a staging source.**
   - `recovery-phase1-backend` contains valuable 49aced3-layout fixes/features (project CRUD, async lifecycle, reports, GitHub, auth, frontend). These should be **ported/adapted** into `apps/*`, then the staging root can be retired after parity.

### Tradeoff / required adaptation

- Remote/recovery code imports `app.*` after normalization, matching `apps/backend` package root; original `49aced3` imports `backend.app.*` must be rewritten during porting.
- Remote model/contract is project-centric; local canonical is target-based. This is the **blocking contract decision** (see §7, Step 1).
- **Recommended contract:** make **project-centric scans** the canonical API (`project_id`), with a **target-based compatibility adapter** preserving existing local scan/report behavior and frontend/tests during migration. This combines remote/recovery project management with verified local scan/report semantics. It must be explicitly approved before implementation.

---

## 3. Verified functionality inventory

### 3.1 Local `apps/backend` — fresh test evidence

Command executed during this planning inspection:

```bash
cd apps/backend
.venv/Scripts/python.exe -m pytest
# 70 passed in 2.90s, exit 0
```

Collection by actual source file (`pytest --collect-only -q`):

| Test file | Collected cases |
|---|---:|
| `tests/test_config.py` | 6 |
| `tests/test_discovery.py` | 4 |
| `tests/test_health.py` | 7 |
| `tests/test_patterns.py` | 8 |
| `tests/test_reports.py` | 14 |
| `tests/test_sarif.py` | 3 |
| `tests/test_scans_api.py` | 9 |
| `tests/test_secrets.py` | 13 |
| `tests/test_security.py` | 6 |
| **Total** | **70** |

`tests/conftest.py` provides fixtures but contains no test cases. The 70-test count is therefore **identified by source file**, not inferred from a single number.

| Functionality | Local files | Tests | Status in local context |
|---|---|---|---|
| Scan creation/retrieval/history, SARIF route | `app/api/routes/scans.py`, `app/services/scans.py`, `app/schemas/scan.py` | `test_scans_api.py` | Verified in local context |
| Finding persistence/detail | `app/services/scans.py`, `app/db/models.py` | `test_scans_api.py` | Verified in local context |
| Coverage/skip accounting | `app/scanners/discovery.py`, `app/scanners/types.py`, `app/schemas/scan.py` | `test_discovery.py`, `test_scans_api.py` | Verified in local context |
| Path validation/scan-root containment/traversal | `app/core/paths.py`, `app/core/config.py` | `test_security.py`, `test_config.py` | Verified in local context |
| Symlink handling in discovery | `app/scanners/discovery.py` | `test_discovery.py` | Verified in local context (POSIX-specific behavior still needs CI coverage) |
| Secret detection/masking/redaction | `app/scanners/secrets.py`, `app/scanners/redaction.py`, `app/core/logging.py`, `app/services/reports.py` | `test_secrets.py`, `test_reports.py` | Verified in local context |
| JSON/Markdown/SARIF 2.1.0 reports | `app/services/reports.py`, `app/services/sarif.py` | `test_reports.py`, `test_sarif.py` | Verified in local context |
| Report API content types/filenames/errors | `app/api/routes/reports.py`, `app/core/errors.py` | `test_reports.py` | Verified in local context |
| Rules/patterns/health/config | `app/api/routes/rules.py`, `app/api/routes/health.py`, `app/scanners/{rules,patterns}.py` | `test_patterns.py`, `test_health.py`, `test_config.py` | Verified in local context |

**Portability caveat:** these results validate behavior in the local sync/target-based layout only. They do **not** prove the code works against the remote async/project-centric models or routes.

### 3.2 Recovery worktree — fresh test evidence

Command executed during this planning inspection:

```bash
cd recovery-phase1-backend/backend
SECRET_KEY=test-secret DATABASE_URL='sqlite+aiosqlite:///./phase0b_check.db' SCAN_ROOT='.' \
  .venv/Scripts/python.exe -m pytest tests/test_main.py tests/test_phase1_recovery.py \
  tests/test_phase2_reports.py tests/test_phase3_github.py tests/test_phase4_security.py -q
# 36 passed, 2 skipped, 15 warnings in 7.03s
```

Collection: **38 tests** across `test_main.py`, `test_phase1_recovery.py`, `test_phase2_reports.py`, `test_phase3_github.py`, `test_phase4_security.py`.

| Area | Recovery files | Evidence | Status in recovery context |
|---|---|---|---|
| Model/schema corruption repair, `PARTIAL` status | `app/models/all_models.py`, `app/schemas/{finding,scan}.py` | Phase 1 tests | Implemented in staging |
| Project CRUD/list/detail/duplicate/async delete | `app/api/v1/projects.py`, `app/repositories/project.py` | Phase 1 tests | Implemented in staging |
| Project-centric scan lifecycle/path validation/coverage/masking | `app/services/scan_service.py`, `app/api/v1/scans.py`, scanner modules | Phase 1 tests | Implemented in staging |
| JSON/Markdown/SARIF report generation + API | `app/services/reports/generator.py`, `app/api/v1/reports.py` | Phase 2 tests | Implemented in staging |
| GitHub client/credentials/connection/repo/sync | `app/integrations/github/*`, `app/api/v1/github.py` | Phase 3 mocked-HTTP tests | Implemented in staging; no live GitHub test |
| Auth, ownership checks, API hardening | `app/core/auth.py`, `app/api/v1/auth.py`, `app/main.py` | Phase 4 tests | Implemented in staging; transition mode |
| Frontend integration shell/screens/API client | `frontend/app/*`, `frontend/lib/api.ts` | Not built/E2E tested | Implemented in staging; build/tests NOT RUN |

Skipped recovery tests (Windows host): symlink-escape effective assertion and chmod-unreadable simulation. These are **NOT RUN**, not passes.

### 3.3 Proposed only

- Merging recovery staging code into canonical `apps/backend`/`apps/frontend`.
- Unified project-centric + target-compatible API contract.
- Porting local report/scan logic onto the remote/recovery model shape (or vice versa).
- Production auth rollout, live GitHub verification, sandbox/repair workflow, full frontend E2E, CI/Docker reconciliation.

---

## 4. Architecture comparison

| Area | Local `apps/backend` | Remote `49aced3` / recovery `backend` | Incompatibility |
|---|---|---|---|
| Package root/imports | `apps/backend`, `app.*` | `backend`, `backend.app.*` originally; recovery normalized to `app.*` | Medium: mechanical import rewrite, but test invocation differs |
| DB runtime | Sync SQLAlchemy `Session` | Async `AsyncSession` + async repos | High: signatures, transactions, fixtures |
| Domain contract | Scan by `target`/`label`; string scan id | Project + `scan_id` int; `project_id`; enum status | High: API/schema/DB contract |
| Models | `Scan(id str, target, label, coverage JSON, severity_counts JSON)`; `Finding(path, line, column, snippet, fingerprint)` | `Project`; `Scan(id int, project_id, scan_type, status, coverage float, summary text)`; `Finding(file_path, line_number, evidence_reference, remediation, status)` | High: field/ID/relationship mismatch |
| API layout | `api/routes/*` + router aggregation | `api/v1/*` | Medium: route mapping |
| Services | `services/scans.py` sync orchestration; `services/reports.py` + `sarif.py` | `services/scan_service.py` async lifecycle; `services/reports/generator.py` | High |
| Scanner interface | `scanners.execute_scan` / graph pipeline | `services/scanner/RepoScanner` orchestrator | High |
| Config | `SECUREBOX_*`, scan roots list, production guards | `DATABASE_URL`/`SECRET_KEY`/`SCAN_ROOT(S)`; recovery added auth/GitHub settings | Medium |
| Reports | `render_report(scan, fmt)`, model-specific | `ReportGenerator.to_json/to_markdown/to_sarif`, project-centric model | Medium: logic portable, binding differs |
| Tests | Sync `TestClient`, per-test SQLite | Async `httpx.ASGITransport` + async DB fixtures | High fixture rewrite |
| CI/Docker | `apps/backend`/`apps/frontend` | `backend`/`frontend` | Medium if canonical apps/* chosen |
| Frontend | Rich `apps/frontend/src/app` + proxy + e2e | Remote skeleton; recovery minimal integrated shell | High: neither is canonical yet |

---

## 5. File migration matrix

Actions: **DIRECT PORT, ADAPT, MERGE, RESTORE, RETAIN, REPLACE, BLOCKED**. Target is canonical `apps/backend` unless noted.

| Local file (`repo/apps/backend/...` unless noted) | Remote/recovery file (`49aced3` or staging) | Functionality | Dependencies | Tests | Action | Risk |
|---|---|---|---|---|---|---|
| `app/main.py` | `backend/app/main.py` | App factory, middleware, errors, router include | config, db, router, errors | `test_health.py`, API tests | **MERGE** | Medium |
| `app/api/router.py` | `backend/app/main.py` / v1 includes | Route aggregation | route modules | API tests | **ADAPT** | Low |
| `app/api/routes/health.py` | absent/changed | Health endpoint | config/db | `test_health.py` | **DIRECT PORT** | Low |
| `app/api/routes/scans.py` | `backend/app/api/v1/scans.py` + recovery version | Scan create/history/detail/SARIF | services, schemas, models | `test_scans_api.py`, recovery Phase 1 | **MERGE / BLOCKED (contract)** | High |
| `app/api/routes/reports.py` | `backend/app/api/v1/reports.py` + recovery version | Report endpoint/content types/filenames/errors | report service, models | `test_reports.py`, Phase 2 | **ADAPT** | Medium |
| `app/api/routes/rules.py` | absent in remote | Rules catalog | scanners/rules | `test_patterns.py` | **RETAIN/DIRECT PORT** | Low |
| `app/api/deps.py` | `backend/app/database/session.py` | Session/settings injection | db/config | all API tests | **ADAPT** | High |
| `app/core/config.py` | `backend/app/core/config.py` | Env config, scan roots, guards | pydantic-settings | `test_config.py` | **MERGE** | High |
| `app/core/paths.py` | scan validation in `scan_service.py` | Path containment/traversal/symlink resolution | errors | `test_security.py` | **ADAPT** | Medium |
| `app/core/logging.py` | recovery `core/security.py` masking | Structured logging/redaction | — | security/report tests | **MERGE** | Low |
| `app/core/errors.py` | exception handlers | Structured errors/codes | FastAPI | `test_security.py`, `test_reports.py` | **MERGE** | Medium |
| `app/db/session.py` | `backend/app/database/session.py` | DB engine/session lifecycle | SQLAlchemy | all DB tests | **REPLACE/ADAPT** only with explicit async plan | High |
| `app/db/models.py` | `backend/app/models/all_models.py` (fixed in recovery) | Scan/Finding persistence | SQLAlchemy | scan/report tests | **MERGE / BLOCKED (schema)** | High |
| `app/schemas/scan.py` | `backend/app/schemas/{scan,finding,project}.py` | Request/response/coverage schemas | Pydantic/models | `test_scans_api.py`, reports | **MERGE** | High |
| `app/services/scans.py` | `backend/app/services/scan_service.py` | Scan orchestration/persistence | db, paths, scanners | `test_scans_api.py` | **MERGE / BLOCKED (contract)** | High |
| `app/services/reports.py` | `backend/app/services/reports/generator.py` + recovery version | JSON/MD/SARIF, sanitization | models, masking | `test_reports.py`, Phase 2 | **ADAPT** | Medium |
| `app/services/sarif.py` | generator/SARIF helpers | SARIF helpers/validation | reports/models | `test_sarif.py` | **MERGE/ADAPT** | Low/Medium |
| `app/scanners/discovery.py` | `backend/app/services/scanner/discovery/inventory.py` | Discovery/coverage/symlink/skip accounting | types | `test_discovery.py` | **MERGE** | Medium |
| `app/scanners/types.py` | distributed recovery scanner types | Domain types | — | scanner tests | **ADAPT** | Medium |
| `app/scanners/secrets.py` | `backend/app/services/scanner/secrets/detector.py` | Secret detection/entropy/placeholders | rules, redaction | `test_secrets.py` | **MERGE** | Medium |
| `app/scanners/redaction.py` | recovery `core/security.py` | Snippet masking | — | `test_secrets.py`, reports | **MERGE** | Low |
| `app/scanners/{patterns,graph,rules}.py` | recovery scanner modules | Pattern/rule/graph scanning | types/rules | `test_patterns.py` | **ADAPT** | Medium |
| `app/scanners/__init__.py` (`execute_scan`) | `backend/app/services/scanner/orchestrator.py` | Scanner entrypoint | all scanner modules | `test_scans_api.py` | **ADAPT** | High |
| `tests/conftest.py` | `backend/tests/conftest.py` | Fixtures/app/db | app factory, settings | all tests | **MERGE** | High |
| `tests/test_security.py` | recovery security tests | Traversal/outside roots/rejection | API/config | itself | **MERGE** | Medium |
| `tests/test_reports.py`, `tests/test_sarif.py` | recovery Phase 2 tests | Reports/SARIF/masking | report service/API | itself | **ADAPT** | Medium |
| `tests/test_scans_api.py` | recovery Phase 1 tests | Scan API/coverage/lifecycle | API/db/scanners | itself | **MERGE/BLOCKED (contract)** | High |
| `recovery-phase1-backend/backend/app/models/all_models.py` | `apps/backend/app/db/models.py` (target) | Fixed models incl. `PARTIAL`, projects, auth | SQLAlchemy | recovery Phase 1–4 | **MERGE** | High |
| `recovery-phase1-backend/backend/app/repositories/project.py` | `apps/backend/app/repositories/` (new) | Async project repo | async session/models | Phase 1 | **ADAPT** | Medium |
| `recovery-phase1-backend/backend/app/api/v1/projects.py` | `apps/backend/app/api/routes/projects.py` | Project CRUD/duplicate | schema/repo/models | Phase 1 | **DIRECT PORT/ADAPT** | Medium |
| `recovery-phase1-backend/backend/app/services/reports/generator.py` | `apps/backend/app/services/reports.py` | Real report generation | models/masking | Phase 2 | **MERGE** | Medium |
| `recovery-phase1-backend/backend/app/integrations/github/{client,credentials}.py` | `apps/backend/app/integrations/github/` (new) | Real GitHub client/encrypted credentials | httpx, cryptography, config | Phase 3 | **ADAPT** | Medium |
| `recovery-phase1-backend/backend/app/api/v1/github.py` | `apps/backend/app/api/routes/github.py` | Connections/repos/sync/disconnect | GitHub client/auth | Phase 3 | **ADAPT** | Medium |
| `recovery-phase1-backend/backend/app/core/auth.py`, `api/v1/auth.py` | `apps/backend/app/core/auth.py`, `api/routes/auth.py` | Auth/ownership/tokens | DB/models/config | Phase 4 | **ADAPT** | High |
| `recovery-phase1-backend/backend/app/core/security.py` | `apps/backend/app/core/security.py` or shared masking | Secret masking | — | Phase 2/4 | **MERGE** | Low |
| `recovery-phase1-backend/backend/app/main.py` | `apps/backend/app/main.py` | Security headers/CORS/size limit/auth router | config/auth | Phase 4 | **MERGE** | Medium |
| `recovery-phase1-backend/frontend/app/*`, `lib/api.ts` | `apps/frontend/src/app/*`, `src/lib/api.ts` | Frontend integration shell/screens/client | Next/React | Phase 5 (not run) | **ADAPT** | High |
| `repo/apps/frontend/*` | `49aced3 frontend/*` | Fuller existing UI/e2e vs remote skeleton | Next/React | e2e (not run) | **RETAIN + ADAPT** | High |
| `49aced3 backend/services/scan_service.py`, reports/generator.py | staging fixed versions | Stubs/placeholders | — | none adequate | **REPLACE with adapted verified implementations** | High value/risk |
| `49aced3 backend/integrations/github/client.py`, `api/v1/github.py` | staging real versions | Fake/query-token stub | — | Phase 3 | **REPLACE** | High |
| `49aced3 backend/models/all_models.py`, `schemas/finding.py` | recovery fixed versions | Corrupted baseline | — | Phase 1 | **RESTORE fixed / MERGE** | High |
| `49aced3 frontend/` (skeleton) | `apps/frontend/` | Missing app/pages | API | none | **RESTORE/ADAPT** | High |
| `docker-compose.yml`, `.github/workflows/ci.yml`, `infra/docker/*` | remote equivalents | CI/Docker commands | layout | CI/Docker smoke | **RETAIN apps/*; ADAPT remote assumptions** | Medium |

---

## 6. Missing functionality inventory

| Item | Current state | Preservation/next step |
|---|---|---|
| Corrupted remote models (`all_models.py`) | Fixed in recovery worktree; remote baseline still corrupted | Merge fixed model semantics into canonical model contract |
| Corrupted remote Pydantic schemas (`schemas/finding.py`) | Fixed in recovery worktree | Merge/adapt into canonical schemas |
| Scan lifecycle | Local target-based sync verified; recovery async project-centric verified in staging; remote stub | Unify contract (Step 1); preserve verified behavior |
| Project CRUD/duplicate protection | Recovery staging implemented/tested; local backend lacks projects | Port/adapt into canonical API if project-centric approved |
| Async repository correctness | Recovery project repo implemented/tested | Adopt only with async DB plan; do not mix sync/async implicitly |
| Report generator | Local verified JSON/MD/SARIF; recovery Phase 2 verified; remote placeholder | Adapt verified logic to canonical models; keep tests |
| GitHub client | Recovery real client/encrypted credentials/mocked tests; remote fake | Port/adapt; no live-token test yet |
| Authentication/authorization | Recovery Phase 4 implemented/tested (transition mode); local/remote absent | Port/adapt with explicit auth rollout; not production-ready |
| Frontend application | Local `apps/frontend` is fuller; remote skeleton; recovery integrated minimal shell | Retain local design, adapt recovery API integration; build/E2E not run |
| Docker/CI alignment | Local uses `apps/*`; remote uses root `backend/frontend` | Keep `apps/*`; update remote-derived commands only if needed |
| Sandbox/repair workflow | Not implemented; Phase 4 documented constraints | Separate phase; do not claim production-secure |
| Live GitHub/POSIX symlink/frontend E2E | Not run | Add targeted CI/manual verification |

---

## 7. Dependency map

```text
Config (env, scan roots, DB, auth/GitHub keys)
  -> DB session (sync local OR async recovery)
    -> Base/models (schema contract)
      -> Pydantic schemas
        -> Services (scan/report/GitHub/auth)
          -> API routers/routes
            -> FastAPI app (middleware/errors/lifespan)
              -> frontend API client/routes

Scan service
  -> path containment (core.paths / scan_service validation)
  -> scanner entrypoint (execute_scan OR RepoScanner)
    -> discovery/inventory (coverage, symlink, limits)
    -> secret/pattern/rule scanners
    -> redaction/masking
  -> finding persistence + coverage/summary

Report service
  -> persisted Scan + Findings (model shape critical)
  -> masking/redaction
  -> JSON/Markdown/SARIF renderers
  -> report routes (format/content-type/filename/404/400)

GitHub service
  -> HTTP client (httpx) + encrypted credential store
  -> connection/repo/sync routes
  -> authorization/ownership checks

Auth
  -> users/password hashes/tokens
  -> ownership guards on projects/scans/reports/GitHub
```

Critical coupling: **model fields/IDs ↔ services ↔ schemas ↔ reports ↔ API tests**; changing any one without the others breaks the verified contracts.

---

## 8. Recommended recovery sequence

### Step 0 — Freeze inputs (no code moves)
- Files: none.
- Dependencies: `recovery-artifacts/uncommitted-verified-20261105.tar.gz`, local `apps/backend` uncommitted work, recovery worktree.
- Tests: inventory/collection only.
- Acceptance: inputs readable; git state unchanged except planning docs.
- Rollback: N/A.

### Step 1 — Approve canonical layout and API contract (design gate)
- Files: plan/ADR only.
- Decision: canonical `apps/backend`/`apps/frontend`; recommended **project-centric scans with target-based compatibility adapter**.
- Tests later: contract tests for both access paths.
- Acceptance: written decision covering endpoints, schemas, DB migration, and frontend behavior.
- Rollback: revise decision before migration.

### Step 2 — Establish canonical baseline and import strategy
- Files: `apps/backend` package/import structure, `pyproject.toml`, test config; CI/Docker paths retained.
- Dependencies: Step 1.
- Tests: `pytest` baseline (expect 70), `compileall`, app import smoke.
- Acceptance: existing local suite stays green; no source moves yet beyond compatibility scaffolding.
- Rollback: revert branch/worktree.

### Step 3 — Port model/schema/config/security foundations
- Files: `apps/backend/app/db/models.py`, `schemas/*`, `core/config.py`, `core/security.py`/redaction, DB session adaptation.
- Dependencies: Steps 1–2.
- Tests: adapted `test_config.py`, model/schema import tests, security/path tests.
- Acceptance: no corruption; enum/status compatibility; secrets not logged/serialized; migration path defined.
- Rollback: revert step.

### Step 4 — Port path/coverage/scanner primitives
- Files: `core/paths.py`, `scanners/{discovery,types,secrets,patterns,rules,redaction}.py`, scanner entrypoint.
- Dependencies: Step 3.
- Tests: `test_security.py`, `test_discovery.py`, `test_secrets.py`, `test_patterns.py` (adapted).
- Acceptance: traversal/symlink protections; explicit skip/coverage; no false-clean.
- Rollback: revert step; retain primitives.

### Step 5 — Port scan service/API/project CRUD
- Files: scan service/routes/schemas; project routes/repo if approved; compatibility adapter.
- Dependencies: Steps 1–4.
- Tests: adapted `test_scans_api.py` + recovery Phase 1 scenarios; 201/list/detail/findings; path/root failures; failed/partial handling.
- Acceptance: contract tests pass; findings/coverage persisted; no fabricated success.
- Rollback: revert step; keep primitives and old endpoints behind adapter.

### Step 6 — Port report generation/API
- Files: report service/generator, report routes, error codes.
- Dependencies: Step 5.
- Tests: `test_reports.py`, `test_sarif.py`, recovery Phase 2 tests; runtime content-type/filename/404/400 checks.
- Acceptance: JSON/MD/SARIF from persisted records; seeded raw secrets absent; SARIF structural validation.
- Rollback: revert step; generator isolated.

### Step 7 — Port GitHub integration and auth/authz
- Files: `integrations/github/*`, GitHub routes, `core/auth.py`, auth routes, ownership checks, API hardening.
- Dependencies: Steps 3–6.
- Tests: recovery Phase 3/4 tests adapted; no real token required; cross-user IDOR; credential encryption; no query token.
- Acceptance: mocked integration passes; secrets masked/encrypted; ownership checks enforced per transition policy.
- Rollback: revert step; disable routes if needed.

### Step 8 — Frontend adaptation
- Files: `apps/frontend/src/app/*`, `src/lib/api.ts`, components/proxy; preserve existing design.
- Dependencies: Steps 5–7.
- Tests: typecheck, lint, build, targeted Playwright; auth/project/scan/findings/reports/GitHub/error/empty states.
- Acceptance: real backend data; no mocks in production paths; no dead interactions; existing visual design retained.
- Rollback: revert frontend step; keep backend API stable.

### Step 9 — CI/Docker/cleanup
- Files: `.github/workflows/ci.yml`, `docker-compose.yml`, `infra/docker/*`, README/architecture.
- Dependencies: Steps 2–8.
- Tests: CI-equivalent commands, container smoke, migrations.
- Acceptance: canonical `apps/*` builds/tests; staging root retired only after parity.
- Rollback: revert CI/Docker-only changes; keep staging until green.

---

## 9. Risks and rollback strategy

| Risk | Impact | Mitigation | Rollback |
|---|---|---|---|
| Target-based vs project-centric contract mismatch | Breaks frontend/API/tests | Step 1 decision; compatibility adapter; contract tests | Keep old endpoints behind adapter |
| Sync vs async DB rewrite | Hangs/missed awaits/transactions | Port in small steps; focused tests | Revert service/repo layer |
| Model/schema merge loses fields | Data/report regressions | Explicit mapping/migration; no silent replace | Restore from archive/worktree |
| Report logic bound to old model | Broken exports/masking | Adapt + run report tests early | Revert report step |
| Path/symlink security regression | Traversal/outside-root reads | Preserve `test_security.py`; POSIX CI coverage | Block merge on failure |
| Secret leakage | Credential exposure | Defense-in-depth masking; raw-secret assertions | Hotfix + rotate exposed secrets |
| Losing uncommitted local work | Lost verified progress | Work in branch/worktree; keep archives | Restore tarball/diff/worktree |
| CI/Docker drift | Broken builds | Update workflows with layout; smoke test | Revert CI/Docker changes |
| False confidence from test counts | Unsafe portability claims | Treat tests as context-specific; cross-layout contract tests | Re-open plan gate |

---

## 10. Testing strategy

1. **Baseline preservation:** run local `apps/backend` suite (currently 70 passed) before changes; keep it green.
2. **Collection identification:** track test counts by file, not just totals.
3. **Contract tests first:** target-based compatibility + project-centric canonical behavior (create/list/detail/findings/reports).
4. **Security tests:** path traversal, outside roots, symlink escape (POSIX/CI), unreadable files, secret masking, raw-secret absence, authz/IDOR.
5. **Report tests:** JSON/Markdown/SARIF structure, content types, filenames, 400/404, failed/partial scans, sanitization.
6. **GitHub tests:** mocked HTTP only for normal suite; encryption/no token in URL; live smoke only when explicitly configured.
7. **Auth tests:** invalid/expired tokens, refresh rotation/revocation, cross-user access.
8. **Frontend:** typecheck/lint/build + targeted E2E for auth, projects, scans, findings filters, downloads, GitHub status, errors/empty states/responsive.
9. **CI/Docker:** canonical commands, migrations, healthchecks, read-only scan mount.
10. **No false claims:** report skipped/NOT RUN explicitly (Windows symlink/unreadable, live GitHub, frontend E2E if not run).

---

## 11. Status (PASS / FAIL / BLOCKED / NOT RUN)

| Check | Status | Evidence/notes |
|---|---|---|
| Read-only planning (no source edits/branch/reset/stash/commit/push) | **PASS** | Only this planning document updated |
| Local `apps/backend` suite re-run | **PASS** | `70 passed in 2.90s`, exit 0 |
| 70 tests mapped to actual source files | **PASS** | 9 files + `conftest.py`; counts sum to 70 |
| Recovery suite re-run | **PASS** | `36 passed, 2 skipped, 15 warnings in 7.03s` |
| Recovery test collection | **PASS** | 38 collected across 5 files |
| Architecture/dependency mapping | **PASS** | Sections 1, 4, 7 |
| Canonical layout recommendation | **PASS (recommendation)** | `apps/backend` + `apps/frontend`; no implementation |
| File migration matrix with actions/risk | **PASS** | Section 5; all action vocabulary used |
| Missing functionality inventory | **PASS** | Section 6; distinguishes local verified vs staging vs proposed |
| Implementation sequence with tests/acceptance/rollback | **PASS** | Section 8 |
| Code migrated by this phase | **NOT RUN (prohibited)** | No migration performed or claimed |
| Cross-layout portability verified | **NOT RUN** | Counts alone are not proof; contract tests required |
| API contract decision (target vs project-centric) | **BLOCKED** | Requires explicit approval; Step 1 gate |
| Frontend build/E2E | **NOT RUN** | Dependencies/browser not installed in planning context |
| Live GitHub smoke test | **NOT RUN** | No real token used/configured |
| POSIX symlink/unreadable effective assertions | **NOT RUN** | Skipped on Windows host; require POSIX/CI |
| Docker/CI canonical-layout validation | **NOT RUN** | Requires implementation phase after approval |

---

*End of Phase 0B planning document. No code was migrated in this phase.*
