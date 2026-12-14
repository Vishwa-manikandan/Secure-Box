# SECUREBOX PHASE 0C — MIGRATION READINESS AND SOURCE CONSOLIDATION

**Status: BLOCKED — ready for review, not ready to migrate.**
**Scope:** read-only inspection of `repo/`, `recovery-phase1-backend/`, and GitHub `main` at `49aced311f528397e3bf550f4ce3014d1af141c7`. No source changes, commits, branches, merges, resets, stashes, or cleanup were performed. This document is the only new file.

## 0. Executive decision

The approved canonical layout remains:

```text
apps/backend/
apps/frontend/
```

No existing implementation is safe to promote wholesale. The migration must be a **merge with adaptation**, not a copy:

- **Backend authority for scanning, paths, coverage, masking, reports, SARIF, configuration, and the 70-test contract:** `repo/apps/backend`.
- **Backend authority for users, projects, ownership scaffolding, auth, GitHub connections, and project-centric scan records:** `recovery-phase1-backend/backend`.
- **Frontend authority for the responsive shell, visual system, scan/report screens, and Next proxy:** `repo/apps/frontend`.
- **Frontend authority for independently verified auth/project/GitHub/report flows:** `recovery-phase1-backend/frontend`, as behavior and E2E reference only.
- **Remote `49aced3`:** not an implementation authority. It contains syntax errors, import errors, and stubs (Section 2).

Migration is blocked until the API identity/ID contract and the auth-token transport decision are approved. Two immediate quality gates also fail: the canonical frontend does not type-check or build, and the canonical backend has three Ruff violations.

## 1. Current workspace verification

### 1.1 Git and worktree state

| Workspace | Git state | Commit | Working-tree state |
|---|---|---|---|
| `repo/` | Linked checkout, branch `main`; `origin/main` is 7 commits ahead | `4c66e965ca9c69fea93573ea35e45aa9bd22d43d` (`Initial commit`, shallow/grafted) | 13 status entries: `README.md` modified; 12 untracked paths, including all of `apps/`, `docs/`, `.github/`, `infra/`, Docker files, `.env.example`, and repository policy files |
| `recovery-phase1-backend/` | **Linked Git worktree**, not an independent repository (`.git` is a file) | Branch `recovery/phase1-backend` at `49aced311f528397e3bf550f4ce3014d1af141c7`, the current `origin/main` | 56 status entries: 22 modified tracked files and 34 untracked paths (recovery app/tests/docs/frontend) |
| Remote `origin/main` | GitHub main | `49aced311f528397e3bf550f4ce3014d1af141c7` — “fix: restore critical API routers and fix import chain” | Root `backend/` and `frontend/` only; no `apps/` layout |

`repo/apps/backend` and `repo/apps/frontend` are untracked in the canonical checkout. They must be committed or otherwise preserved before any structural migration; they are not protected by Git today.

### 1.2 Verification snapshot

| Check | Result | Evidence |
|---|---|---|
| Canonical backend tests | **PASS** | `70 passed in 3.20s` |
| Canonical backend Ruff | **FAIL** | 3 pre-existing violations in `app/services/reports.py`: C414 line 114, E501 line 187, SIM102 line 390 |
| Canonical backend mypy | **PASS** | `Success: no issues found in 32 source files` |
| Canonical frontend TypeScript | **FAIL** | 5 errors in `src/app/scans/[id]/page.tsx` and `src/providers/workspace-provider.tsx` |
| Canonical frontend ESLint | **PASS with warnings** | 0 errors; 2 unused-import warnings in `src/app/page.tsx` |
| Canonical frontend production build | **FAIL** | Stops at `src/app/scans/[id]/page.tsx:82` (`description` expects `string`, receives `Element`) |
| Recovery backend tests | **PASS** | 38 collected; `36 passed, 2 skipped in 7.47s` |
| Recovery frontend E2E | **PASS** | Prior Phase 5A: 9/9 Chromium tests in 16.5s; not rerun in Phase 0C |
| Recovery frontend responsive layout | **FAIL** | 390 px viewport: `scrollWidth=711`, fixed sidebar 256 px, main content 134 px |
| Docker Compose configuration | **PASS** | `docker compose config` exit 0; Docker 29.8.1 available |
| Docker image build | **NOT RUN** | No image build during this phase |
| CI execution | **NOT RUN** | Local gates already fail (Ruff, canonical frontend build) |
| Live GitHub integration | **NOT RUN** | Recovery tests use mock transport; Phase 5A used a local GitHub-compatible double |
| Migration implementation | **NOT RUN** | Prohibited by Phase 0C rules |

### 1.3 Canonical frontend failures (must be fixed before migration)

```text
src/app/scans/[id]/page.tsx(82,9): TS2322 Element is not assignable to string
src/app/scans/[id]/page.tsx(122,13): TS2322 Severity includes "info"; Tone does not
src/providers/workspace-provider.tsx(48,46): TS2532 object possibly undefined
src/providers/workspace-provider.tsx(80,18): TS2532 object possibly undefined
src/providers/workspace-provider.tsx(92,7): TS2322 DemoProject | undefined not assignable
```

`workspace-provider.tsx` indexes `DEMO_PROJECTS[0]`; the canonical frontend still contains demo project/repository/workflow data. That is a migration dependency, not a cosmetic issue.

## 2. Remote baseline assessment

`49aced3` is the current main commit, but it is not a working baseline:

| Remote file | Observed condition |
|---|---|
| `backend/app/models/all_models.py` | Invalid syntax (`mapped_//s column`, `M,Mapped`), invalid `backend.app` imports; no User, refresh-token, or GitHub models |
| `backend/app/services/scan_service.py` | Stub: returns `{"status": "started"}`; no persistence, scanner, ownership, or failure handling |
| `backend/app/services/reports/generator.py` | Stubs: JSON `"{}"`, Markdown `""`, SARIF `"{}"` |
| `backend/app/integrations/github/client.py` | Stub: returns empty repositories/content and blindly reports PR comment success |
| `backend/app/main.py` | No auth, CORS, security middleware, migrations, or working router chain |
| `frontend/` | Skeleton only: no `app/` pages, no `lib/api.ts`; shell components cannot provide a usable product |
| `.github/workflows/ci.yml` | Root-backend/root-frontend assumptions; no canonical `apps/*` paths or frontend build/E2E |

**Decision: REPLACE the remote backend/report/GitHub implementations.** Do not cherry-pick or merge these stubs. Use fixed recovery files and the local canonical implementations as the only sources.

## 3. File-by-file comparison and authority

Legend: **DIRECT PORT** — move essentially unchanged; **ADAPT** — same logic with contract/runtime changes; **MERGE** — combine two implementations; **RETAIN** — keep canonical file; **REPLACE** — discard source; **BLOCKED** — requires a decision or missing capability.

### 3.1 Database models, migrations, and persistence

| File / module | Remote `49aced3` | Local `apps/backend` | Recovery worktree | Decision |
|---|---|---|---|---|
| `app/db/models.py` vs `backend/app/models/all_models.py` | Corrupt syntax; Project/Scan/Finding only | Scan UUID + rich Finding; sync SQLAlchemy; `Base.metadata` | Project/Scan/Finding integers; User, AuthRefreshToken, GitHubIntegration; async; no FK ondelete for scans | **MERGE** local Scan/Finding with recovery identity/project/GitHub models |
| `database/base.py`, `database/session.py` vs `db/session.py` | Async session; no migration | Sync engine/session, SQLite URL handling, `create_all` | Async engine, global `settings`, `create_all` | **RETAIN** local sync session; adapt recovered repositories/routes |
| `migrations/versions/0001_initial.py` | Absent | Scans/findings schema, indexes, downgrade | No Alembic migrations | **RETAIN** local `0001`; add new `0002` |
| Project repository | Stub/partial | Absent | Full duplicate protection/CRUD, async | **ADAPT** to sync session and local error envelope |
| Scan/finding/project schemas | Corrupt/incomplete | Rich local scan/finding/coverage schemas | Project and project-centric scan schemas; numeric IDs; coverage float | **MERGE** local scan detail/coverage with recovery project and auth schemas |

**Recommended schema authority:** local `Scan`/`Finding` remain authoritative. Add `Project`, `User`, `AuthRefreshToken`, and `GitHubIntegration` from recovery. Add nullable `Scan.project_id` in the transition, backfill legacy targets into synthetic local projects, then enforce it for new API writes. Keep UUID scan IDs to preserve the 70-test/report contract; adapt the recovery frontend from numeric scan IDs. Keep integer project IDs.

### 3.2 Authentication and authorization

| File / module | Remote | Local | Recovery | Decision |
|---|---|---|---|---|
| `core/auth.py` | Absent | Absent | PBKDF2-SHA256 200k, HMAC JWT, refresh hashing/rotation, optional/required user dependency, owner helper | **ADAPT**; do not change auth architecture without approval |
| `api/v1/auth.py` | Absent | Absent | Register/login/refresh/logout/me | **ADAPT** to sync session and local error envelope |
| `core/security.py` / masking | Absent | `core/logging.py` redaction only | Regex masking for secrets and sensitive keys | **MERGE** into local masking/logging; keep local redaction stronger |
| Ownership helper | Absent | Absent | `require_owner_or_legacy`; allows unowned resources | **ADAPT**: close unowned-resource and list-scoping gaps before use |

**Authority:** recovery for auth behavior; local for error/logging conventions. Auth is functionally tested but not production-ready: logout revokes the refresh token but leaves the access JWT valid until expiry, tokens are stored in browser `localStorage`, and project/scan list endpoints are not owner-scoped.

### 3.3 Projects and ownership

| File / module | Remote | Local | Recovery | Decision |
|---|---|---|---|---|
| Project model | Present but incomplete | Absent | `owner_id`, name, source type, repository path, timestamps | **ADAPT/MERGE** into local models |
| Project repository | Incomplete | Absent | Duplicate protection, list/get/update/delete | **ADAPT** to sync DB; scope duplicate check/list by owner |
| Project API | Incomplete | Absent | Create/list/get/update/delete; owner checks on single-resource routes | **ADAPT**; list must never be global |
| Project schemas | Incomplete | Absent | Create/update/response | **ADAPT** to canonical response/error shapes |

**Authority:** recovery semantics, corrected for ownership. Cross-user list leakage is a release blocker, not a cosmetic bug.

### 3.4 Scan lifecycle and scanner orchestration

| File / module | Remote | Local | Recovery | Decision |
|---|---|---|---|---|
| Scan service | Stub | Mature synchronous lifecycle; path policy; persistence; coverage; severity counts; failure handling | Project-based synchronous lifecycle; async DB; JSON summary; float coverage; partial logic | **MERGE**: local lifecycle/scan engine, recovery project association |
| Scan API | Create only | Target-based create/history/detail/SARIF; structured errors | Project-centric create/list/detail/findings; numeric IDs; inconsistent error bodies | **MERGE** and add target compatibility adapter |
| Scanner orchestrator | Stub/partial | LangGraph discovery/analysis/finalize, limits, coverage, patterns + secrets | SecretDetector only; six regex patterns; line-based; no pattern rules; no file/time/finding caps | **RETAIN local**, do not replace with recovery scanner |
| Discovery | Incomplete | Recursive, ignored dirs, symlinks, binary/oversize/limit accounting, skip samples | Inventory walk; exclusions; skipped paths; no size/time/finding limits; full paths in skipped list | **RETAIN local**; merge only useful inventory metadata if needed |
| Secret rules | Incomplete | 10 declarative secret rules + entropy/placeholder checks | 6 regexes + high-entropy line check | **RETAIN local** |
| Pattern rules | Absent | 17 insecure-code rules with CWE/remediation/globs | None | **RETAIN local** |
| Redaction | Absent | Snippet redaction and log redaction | `mask_secret_text` / `mask_data` | **MERGE** local redaction as primary |
| Path containment | Inline/lax | `core/paths.py`, realpath + normcase, traversal/symlink tests | Inline async validation; returns absolute-path errors | **RETAIN local** |

**Critical evidence:** recovery scans cannot find insecure-code findings (`eval`, `shell=True`, `pickle`, etc.) and do not account for size/time limits. Replacing the local scanner with recovery would regress detection and coverage. Recovery's async scan service is not the authority.

### 3.5 Findings and secret masking

| Concern | Local authority | Recovery | Decision |
|---|---|---|---|
| Finding identity/content | UUID scan link, rule/title/severity/category/path/line/column/snippet/fingerprint/CWE/remediation | Integer scan link, confidence, description, evidence reference, status; no column/fingerprint/title | **MERGE**: retain local fields; optionally add confidence/status |
| Persistence safety | Raw secret never persisted; tests inspect SQLite rows | Masks evidence before persistence; regex-based | **RETAIN local** as primary; add recovery status/confidence fields |
| API masking | Responses and reports re-sanitize all strings | Masking in service/report generator | **MERGE** defense-in-depth |
| Report evidence | Sanitized snippet, no raw secret | Sanitized evidence reference | **MERGE** local report shape |

The local implementation has stronger field fidelity and tests proving raw AWS key/password values are absent from the database and all report formats.

### 3.6 JSON, Markdown, and SARIF reports

| File / module | Remote | Local | Recovery | Decision |
|---|---|---|---|---|
| Report service/generator | Empty stubs | Full JSON/Markdown/SARIF, sorting, sanitization, coverage notes, filenames, content types | Full generator with project metadata, safe repository metadata, partial status | **MERGE** local generator + recovery project metadata |
| SARIF | Stub | SARIF 2.1.0; rules, locations, snippets, `partialFingerprints`, invocations, structural validation | SARIF 2.1.0; project/scan properties; no fingerprint/column | **RETAIN local**, add project properties |
| Report API | Stub | `/scans/{id}/report?format=` and `/scans/{id}/sarif` | `/reports/{scan_id}/{format}` | **ADAPT** local routes plus compatibility alias |
| Secret handling | None | Re-sanitizes persisted values in all formats | Masks before serialization | **MERGE**; test idempotence and untrusted DB evidence |

**Authority:** local report/SARIF implementation. Recovery contributes project-safe metadata and the alternate route. Do not replace the local schema with recovery's reduced finding fields.

### 3.7 GitHub integration

| File / module | Remote | Local | Recovery | Decision |
|---|---|---|---|---|
| `integrations/github/client.py` | Empty stub | Absent | Real async client, pagination, status/error classes, content limits | **ADAPT** to local sync HTTP/session and canonical error envelope |
| `integrations/github/credentials.py` | Absent | Absent | Fernet encryption/decryption, configuration errors | **ADAPT**; add key lifecycle/rotation requirements |
| `api/v1/github.py` | Stub | Absent | Connect/validate/list/repos/contents/sync/disconnect | **ADAPT**; owner-scope all connection and dedupe queries |
| GitHub model | Absent | Absent | Encrypted token, owner, login/id, scopes, revocation | **MERGE** into local models |

**Authority:** recovery. Risks: connection lookup by `github_user_id` and sync dedupe by `repository_path` are global, not per owner; sync creates metadata only; a `github://` project path cannot be passed to the local filesystem scanner; token encryption depends on a correctly managed key; live GitHub was never exercised.

### 3.8 Frontend API client and screens

| File / module | Local canonical | Recovery | Decision |
|---|---|---|---|
| `src/lib/api.ts` vs `frontend/lib/api.ts` | Typed target-only client; string scan IDs; structured coverage; server-side proxy | Auth/project/GitHub/report client; numeric IDs; `localStorage`; `summary`/float coverage | **MERGE/ADAPT** local client + recovery operations; update types to canonical UUID/project/coverage |
| API route proxy | Same-origin `/api/securebox/[...path]`; Docker-safe runtime target | Browser calls backend base URL directly | **RETAIN local**; recovery direct-origin behavior must not be copied |
| App shell/layout | Desktop + mobile nav, responsive sidebar, global search, accessible shell | Fixed sidebar, no mobile navigation | **RETAIN local** |
| Dashboard | Real target-scan history/metrics; project-unaware | Real project/auth data but bounded/incorrect metrics | **MERGE** local presentation + project-aware queries after aggregation contract exists |
| Repositories | Demo cards only; button disabled | Real project/GitHub flow | **REPLACE demo page with adapted recovery flow** |
| Settings | Local preferences only | Real auth + GitHub connection UI | **ADAPT** local settings page; add auth/GitHub sections |
| Scan history/detail | Real local scans; SARIF download | Project scans; JSON/MD/SARIF downloads | **MERGE** local layout + project_id/report aliases |
| Security center | Real findings from scans | Real findings with filters; duplicate summary/detail rendering | **ADAPT/MERGE** into local finding components |
| E2E | 5 smoke specs, not run this phase | 9 Chromium tests, 9/9 passing | **ADAPT** recovery assertions to canonical shell/API; retain local smoke |

**Authority:** local shell and design for UI; recovery for verified flows and API behavior. Do not use the recovery frontend as the base: it has no mobile navigation, no canonical proxy, no typecheck script, a fixed desktop sidebar, and Phase 5A documented responsive failure.

### 3.9 Configuration, dependencies, Docker, and CI

| Area | Local | Recovery / remote | Decision |
|---|---|---|---|
| Backend settings | `SECUREBOX_*` prefix, Pydantic settings, production guards, scan limits | Unprefixed `SECRET_KEY`, `DATABASE_URL`, `SCAN_ROOT`, `CORS_ORIGINS`, GitHub settings; insecure default secret | **RETAIN local**, **ADAPT** recovery fields to `SECUREBOX_*`; remove insecure defaults |
| Backend dependencies | `pyproject.toml`, Python >=3.11, Ruff/mypy/pytest, LangGraph | `requirements.txt`, async SQLite, pytest-asyncio, cryptography, httpx | **RETAIN local**; add runtime `httpx` and `cryptography`; do not switch to requirements.txt |
| Frontend toolchain | Next 15, React 19, Tailwind 3, Bun lockfile, typecheck/lint/build/E2E scripts | Next 16, Tailwind 4, npm lockfile, no typecheck script | **RETAIN local**; adapt recovered components to local toolchain |
| CI | Canonical `apps/*`, Python 3.12, Bun, tests/lint/types/build/E2E | Root `backend`/`frontend`, `npm install`, no build | **RETAIN local**; add auth/GitHub/project migration checks |
| Docker | Backend/frontend Dockerfiles target `apps/*`; Compose health/dependency; standalone Next output | No aligned recovery Docker/CI | **RETAIN local**; add new env vars and migration step verification |
| Environment example | `SECUREBOX_*` contract documented | Uses unprefixed recovery names | **ADAPT local** with auth/GitHub entries; never commit secrets |

`docker compose config` passes. The images were not built, so “Docker defined” is not equivalent to “Docker verified.” CI was not run; the local Ruff and frontend build failures mean the current canonical CI would not pass.

### 3.10 Tests and fixtures

| Suite | Result / coverage | Decision |
|---|---|---|
| Local backend `tests/` | 70 passed: config, discovery, patterns, secrets, reports, SARIF, scans API, security | **RETAIN** and extend; this is the regression baseline |
| Recovery backend `tests/` | 38 collected; 36 passed, 2 skipped: project, scan, reports, GitHub, auth/security | **ADAPT** to sync canonical DB/error/ID contract; preserve cases |
| Local frontend `e2e/smoke.spec.ts` | 5 specs; not run in Phase 0C; build currently fails | **RETAIN/ADAPT** after build repair |
| Recovery frontend `tests/e2e/phase5a.spec.ts` | 9/9 Chromium; real backend, local GitHub double; mobile test records failure | **ADAPT** flows to canonical shell and canonical scan IDs |
| Fixtures | Local sync `TestClient`; recovery async fixtures | **MERGE** only after choosing sync session; avoid maintaining two DB stacks |

## 4. Authoritative decisions by module

| Module | Authority | Decision | Reason |
|---|---|---|---|
| Scanner/rules/redaction | Local `apps/backend` | **RETAIN** | More rules, pattern detection, entropy/placeholder filtering, resource limits, tests |
| Discovery/coverage | Local | **RETAIN** | Complete skip accounting and no false-clean behavior |
| Path policy | Local | **RETAIN** | Centralized containment with traversal/symlink tests |
| Reports/SARIF | Local | **MERGE** | Local schema/SARIF fidelity; recovery project metadata |
| Config/errors/logging | Local | **MERGE/ADAPT** | Production guards and error contract; add auth/GitHub settings |
| Scan persistence | Local model + recovery project relation | **MERGE** | Preserve 70 tests and rich findings; add project ownership |
| Auth | Recovery | **ADAPT** | Only implemented auth; must fix revocation, token transport, and list scoping |
| Projects | Recovery | **ADAPT** | Only implemented project CRUD; make owner-scoped and sync |
| GitHub | Recovery | **ADAPT** | Only real client/encryption; scope ownership and remote-scan limitations |
| Frontend shell | Local | **RETAIN** | Responsive, accessible, mobile navigation, canonical proxy |
| Frontend flows | Recovery | **ADAPT** | Verified auth/project/GitHub/download behavior; rebuild in local shell |
| Demo pages | Local | **REPLACE** | Demo repository/workflow data cannot ship as live functionality |
| Remote backend/frontend | `49aced3` | **REPLACE** | Stubs, invalid syntax/imports, no usable app |
| Project-centric API contract | New design | **BLOCKED** | Requires approval of ID/schema/error compatibility |
| Auth cookie/CSRF migration | New design | **BLOCKED** | Requires explicit approval; do not change architecture silently |
| Remote GitHub repository scanning | Not implemented | **BLOCKED** | Sync stores metadata only; `github://` is not a local scan path |
| Adapter implementation | Phase 0C | **NOT IMPLEMENTED** | This report designs it only |

**No recovered file qualifies as a DIRECT PORT unchanged.** Every recovered module needs at least one of: sync/async conversion, `SECUREBOX_*` configuration, local error envelope, owner scoping, UUID/project ID adaptation, or local toolchain adaptation.

## 5. API compatibility contract

This section is a design recommendation for approval. The compatibility adapter is **not implemented**.

### 5.1 Canonical identities

- **Project ID:** integer, owner-scoped.
- **Scan ID:** string UUID. This preserves the local 70-test report/API contract and existing UUID URLs. Recovery numeric scan IDs are adapted at the frontend/API boundary; they are not adopted.
- **Finding ID:** integer, scoped through its scan.
- **Ownership:** every Project has an owner in authenticated mode; every Scan is owned through its Project. List endpoints never return another owner’s metadata.
- **Transition:** `Scan.project_id` is nullable in `0002` solely to preserve pre-project scans; new project-centric and adapted target scans always write it.

### 5.2 Project-centric endpoints

| Method | Path | Request | Response | Status |
|---|---|---|---|---|
| POST | `/api/v1/projects` | `{"name","source_type","repository_path"}` | Project | 201 / 400 / 409 / 422 |
| GET | `/api/v1/projects` | `limit`, `offset` | `Project[]` scoped to owner | 200 |
| GET | `/api/v1/projects/{id}` | — | Project | 200 / 403 / 404 |
| PUT | `/api/v1/projects/{id}` | `name?`, `repository_path?` | Project | 200 / 400 / 403 / 404 / 409 |
| DELETE | `/api/v1/projects/{id}` | — | empty | 204 / 403 / 404 |
| POST | `/api/v1/scans` | canonical: `{"project_id": 1, "scan_type": "full", "label"?}` | Scan detail | 201 / 400 / 401 / 403 / 404 / 422 / 500 |
| GET | `/api/v1/scans` | `project_id?`, `limit`, `offset` | Scan history scoped to owner | 200 |
| GET | `/api/v1/scans/{scan_id}` | — | Scan detail | 200 / 403 / 404 |
| GET | `/api/v1/scans/{scan_id}/findings` | — | Finding[] | 200 / 403 / 404 |

`scan_type` is accepted and stored. Only `full` is implemented initially; `secrets` must return 422 until a real secrets-only path exists rather than silently running a full scan.

### 5.3 Target-based compatibility adapter

The legacy request remains accepted only through an explicit adapter:

```json
{"target": "tests", "label": "legacy target"}
```

Algorithm:

1. Require exactly one of `project_id` or `target`; reject both or neither with 422.
2. Resolve `target` with the existing `resolve_scan_target` policy (realpath, allowed roots, existence, regular file/directory).
3. Find a project owned by the current user with `source_type="local"` and the same normalized `repository_path`.
4. If none exists, create one transactionally with `name=target_name` and `repository_path=resolved_path`; enforce a unique `(owner_id, repository_path)` constraint and handle a creation race.
5. Invoke the same project-centric scan service; never fabricate findings or coverage.
6. Return the canonical scan detail, including `project_id`; preserve `target`, `target_name`, and `label` for legacy consumers.
7. Reject `github://` project paths with `400 project_not_scannable` until a checkout/fetch pipeline exists.
8. Apply the same ownership check as a direct `project_id` request.

This adapter preserves the local target-based API while making every new scan project-associated. It must be feature-flagged until the contract is approved.

### 5.4 Request and response schemas

```text
Project
  id: int
  name: string
  source_type: "local" | "github"
  repository_path: string
  created_at: datetime
  updated_at: datetime

ScanCreate (canonical)
  project_id: int
  scan_type: "full"
  label?: string | null

ScanCreate (legacy adapter)
  target: string
  label?: string | null
  # project_id must be absent

ScanDetail
  id: string (UUID)
  project_id: int
  label: string | null
  target: string
  target_name: string
  scan_type: string
  status: "pending" | "running" | "completed" | "partial" | "failed" | "cancelled"
  created_at: datetime
  completed_at: datetime | null
  duration_ms: int
  files_discovered: int
  files_scanned: int
  files_skipped: int
  findings_count: int
  severity_counts: {critical,high,medium,low,info}
  findings: Finding[]
  coverage: Coverage

Finding
  rule_id, title, severity, category, path, line, column,
  snippet, fingerprint, cwe, remediation
  # optional merged recovery fields: confidence, status

Coverage
  files_discovered, files_scanned, files_skipped, bytes_scanned,
  skipped[{path,reason,size?}], skipped_counts, ignored_directories,
  truncated, notes[]
```

The recovery frontend currently expects numeric scan IDs, a string `summary`, and float `coverage`. Those are **not** canonical. The frontend adapter must map canonical `coverage`/`findings_count` and display UUID scan IDs correctly.

### 5.5 Error envelope and status codes

Canonical envelope (local contract):

```json
{"error":{"code":"scan_not_found","message":"Scan was not found.","details":null,"requestId":"..."}}
```

| Status | Meaning | Examples |
|---|---|---|
| 200 | Successful read/update | project/scan/detail/report |
| 201 | Created | project, completed/partial scan record |
| 204 | Deleted | project deletion |
| 400 | Invalid request/target/format | `invalid_scan_target`, `unsupported_report_format`, `project_not_scannable` |
| 401 | Authentication required/invalid | missing/expired access token |
| 403 | Authenticated but not owner / GitHub permission / revoked connection | cross-owner resource, GitHub 403 |
| 404 | Resource not found | project/scan/connection/report target |
| 409 | Conflict | duplicate project, username taken |
| 422 | Schema validation / unsupported scan type | malformed payload, `scan_type=secrets` initially |
| 429 | GitHub rate limit | GitHub upstream |
| 500 | Scan execution/unexpected server error | persisted failed scan + error response |
| 502 | GitHub upstream/network failure | GitHub API error |
| 503 | Credential configuration/decryption unavailable | missing Fernet key |

Recovery currently returns FastAPI `{"detail": ...}`. The canonical API should return the local `error` envelope. The recovery frontend's `getErrorMessage` and any recovery API tests must read both during transition; no endpoint should emit two incompatible error shapes indefinitely.

Scan execution failure policy: preserve the local `500` response and persist a `failed` scan record for retrieval. Do not return 201 with a failed scan unless the contract is explicitly changed.

Coverage/status policy: local scans currently remain `completed` when coverage is truncated. The canonical service must set `partial` (or force `is_complete=false`) when `coverage.truncated`, unreadable/limit conditions apply. This is required to avoid false-clean reporting.

### 5.6 Report and SARIF compatibility

Preserve the local report contract exactly:

- `GET /api/v1/scans/{scan_id}/report?format=json|markdown|sarif|md`
- `GET /api/v1/scans/{scan_id}/sarif`
- Content types: `application/json; charset=utf-8`, `text/markdown; charset=utf-8`, `application/sarif+json`
- Attachment filenames: `securebox-{scan_id}.json|.md|.sarif`
- JSON fields: `report_type`, `format`, `scan`, `summary`, `findings`
- SARIF: version 2.1.0, schema URL, `tool.driver.rules`, locations/regions, sanitized snippets, `partialFingerprints`, invocation `executionSuccessful`, coverage properties

Add only additive project metadata:

```text
scan.project_id
scan.project {id, name, source_type, repository_name, repository_path_disclosed:false}
```

Do not expose absolute repository paths in reports. Add `projectId` to SARIF run properties. Preserve local report routes and add a compatibility alias:

```text
GET /api/v1/reports/{scan_id}/{format}
```

The alias must return the same canonical body/content type/filename and the same ownership/404 checks. Recovery's `securebox-scan-{id}` filename is not adopted; update the recovery E2E expectation to the canonical filename. Existing local report/SARIF tests remain the acceptance suite.

## 6. Dependency-ordered migration stages

Each stage is a separate reviewable change. Do not combine stages. Preserve the 70-test baseline and keep old routes alive until the new path is proven. No stage in this report has been executed.

### Stage 0 — Freeze and make the canonical baseline green

**Source/destination (same files):**

- `repo/apps/backend/app/services/reports.py` — fix C414, E501, SIM102 without behavior change.
- `repo/apps/frontend/src/app/scans/[id]/page.tsx` — correct `PageHeader.description` and severity/tone typing.
- `repo/apps/frontend/src/providers/workspace-provider.tsx` — remove unsafe `DEMO_PROJECTS[0]` assumptions.
- `repo/apps/frontend/src/app/page.tsx` — remove two unused imports.

**Tests:** `pytest -q` (70), `ruff check app tests`, `mypy`, `bun run typecheck`, `bun run lint`, `bun run build`; record results before any schema change.

**Acceptance:** all commands exit 0; no API/UI behavior change; 70 tests still pass.

**Rollback:** revert the Stage 0 commit. No database changes.

### Stage 1 — Schema foundation and migration

**Source:** recovery `backend/app/models/all_models.py` (User, AuthRefreshToken, Project, GitHubIntegration); local `apps/backend/app/db/models.py` (Scan/Finding); local `migrations/versions/0001_initial.py`.

**Destination:**

- `apps/backend/app/db/models.py`
- `apps/backend/migrations/versions/0002_projects_auth_github.py` (new)
- `apps/backend/migrations/env.py` if model imports change

**Adaptation:** local sync `Base`; retain UUID Scan IDs and rich Finding fields; add `Project`, `User`, `AuthRefreshToken`, `GitHubIntegration`; add nullable `Scan.project_id`, `scan_type`, optional confidence/status; owner/foreign-key indexes; SQLite/PostgreSQL portable migration; no `create_all`-only production path.

**Tests:** Alembic upgrade from empty and from `0001`; downgrade to `0001` and re-upgrade; existing 70 tests; model constraints; legacy scan with null project_id.

**Acceptance:** migration is reversible on SQLite; all existing tests pass; no raw secrets in rows.

**Rollback:** back up the database; `alembic downgrade 0001`; restore backup if downgrade is unsafe. Never reset or delete an existing database automatically.

### Stage 2 — Config, errors, masking, and auth core

**Source:** recovery `backend/app/core/auth.py`, `core/security.py`, `core/config.py`; local `core/config.py`, `core/errors.py`, `core/logging.py`.

**Destination:** `apps/backend/app/core/{config,security,auth,errors,logging}.py`; `.env.example`.

**Adaptation:** convert recovery settings to `SECUREBOX_*`; no insecure default secret; add `SECUREBOX_GITHUB_CREDENTIALS_KEY`, GitHub API base, token TTLs, auth-required flag; merge masking with local log redaction; add auth/project/GitHub error classes and status mappings; production guards.

**Tests:** config validation; password hash/verify; token create/decode/expiry/tamper; masking idempotence; no secrets in logs/errors; existing 70 tests.

**Acceptance:** production refuses missing/weak secret and wildcard CORS; no plaintext password/token in responses/logs; auth unit tests pass.

**Rollback:** revert the Stage 2 commit; Stage 1 tables remain unused.

### Stage 3 — Auth API and request identity

**Source:** recovery `api/v1/auth.py`, `core/auth.py`; local `api/deps.py`, `main.py`.

**Destination:** `apps/backend/app/api/routes/auth.py`; `api/deps.py`; `api/router.py`; `main.py`; `schemas/auth.py`.

**Adaptation:** sync `Session`; local `error_body` responses; register/login/me/refresh/logout; refresh rotation; explicit access-token revocation strategy (denylist or token version) before accepting logout as complete; optional user for legacy local mode, required user for production; never trust client-supplied user IDs.

**Tests:** register, duplicate user, login success/failure, `/me`, refresh rotation/reuse rejection, logout refresh revocation and access-token rejection, expired/tampered token, anonymous behavior.

**Acceptance:** complete sign-in/logout flow; cross-user identity cannot be spoofed; tokens absent from logs.

**Rollback:** remove/disable auth routes and restore optional dependency; existing scans remain readable. Keep the DB schema (Stage 1).

### Stage 4 — Project CRUD and enforcement

**Source:** recovery `repositories/project.py`, `api/v1/projects.py`, `schemas/project.py`.

**Destination:** `apps/backend/app/repositories/project.py`; `api/routes/projects.py`; `schemas/project.py`; `api/router.py`.

**Adaptation:** sync repository; owner-scoped create/list/get/update/delete; duplicate check per owner; delete cascade; normalize paths; local error envelope; no absolute-path leakage to non-owners.

**Tests:** CRUD; duplicate 409; missing 404; cross-user list/get/update/delete; project delete cascades scans/findings; legacy unowned transition behavior.

**Acceptance:** no list can reveal another owner’s project; deleting a project removes its scans/findings transactionally.

**Rollback:** disable the project router; scans remain; revert Stage 4 code. Do not drop Stage 1 tables automatically.

### Stage 5 — Project-centric scans plus target adapter

**Source:** local `services/scans.py`, `scanners/*`, `schemas/scan.py`, `api/routes/scans.py`; recovery `services/scan_service.py`, `api/v1/scans.py`.

**Destination:** same local files plus `api/routes/scans.py`; optionally `services/scan_compat.py`.

**Adaptation:** project lookup/ownership before scan; source path from project; preserve local scanner/coverage/findings; add `project_id`; target adapter as in Section 5.3; mark truncated/unreadable scans `partial`; preserve UUID; keep old response fields.

**Tests:** existing 70; project scan; target adapter create/reuse; target path traversal; cross-owner project/scan; missing project; truncation/partial; scanner failure persisted/500; no raw secret.

**Acceptance:** all 70 existing tests plus new tests pass; canonical project scans and legacy target scans produce equivalent real findings; no cross-owner data.

**Rollback:** disable adapter and new create branch; keep nullable project_id; revert route/service. Existing target scans remain functional.

### Stage 6 — Reports, SARIF, and compatibility alias

**Source:** local `services/reports.py`, `services/sarif.py`, `api/routes/reports.py`; recovery `services/reports/generator.py`, `api/v1/reports.py`.

**Destination:** local report files; add `/reports/{scan_id}/{format}` alias in `api/routes/reports.py`.

**Adaptation:** add project metadata; preserve local filename/content types; keep SARIF fields; make `is_complete` false for failed/partial/truncated; no absolute paths; owner checks on every route.

**Tests:** existing report/SARIF tests; canonical and alias routes; project metadata; partial/truncated; failed scan; unsupported format; missing scan; cross-owner; raw-secret absence across JSON/Markdown/SARIF.

**Acceptance:** old local report contract unchanged; alias returns identical content; no path/secret leakage.

**Rollback:** remove alias and project metadata additions; keep local report service.

### Stage 7 — GitHub integration

**Source:** recovery `integrations/github/{client,credentials}.py`, `api/v1/github.py`; recovery model fields.

**Destination:** `apps/backend/app/integrations/github/{__init__,client,credentials}.py`; `api/routes/github.py`; `schemas/github.py`.

**Adaptation:** convert to the canonical sync DB/session (or an explicitly isolated async boundary; do not mix two session stacks); local error envelope; owner-scope connection lookup, dedupe, and project sync; encrypt tokens; no query-string tokens; constant-time/status-safe errors; no remote scan until a checkout pipeline exists.

**Tests:** recovery GitHub cases adapted; encryption at rest; invalid/expired token; pagination/private repos; rate limit/permission/404; connection ownership; sync duplicate per owner; disconnect revokes; no filesystem writes; live GitHub remains NOT RUN.

**Acceptance:** mocked tests pass; cross-user GitHub connections cannot be read or reused; no token in responses/logs.

**Rollback:** disable GitHub router; keep encrypted rows; revert client/routes. Do not delete tokens.

### Stage 8 — Frontend merge into the canonical shell

**Source:** local `src/components/shell/*`, `src/app/layout.tsx`, `src/components/settings/settings-view.tsx`, scan/report pages, `src/lib/api.ts`; recovery `frontend/lib/api.ts`, `app/{page,repositories,security,history,settings}.tsx`, report download logic.

**Destination:** `apps/frontend/src/app/*`, `src/components/*`, `src/lib/api.ts`, `src/providers/*`.

**Adaptation:** retain local shell/mobile-nav; add auth/project/GitHub API operations; canonical UUID/project_id/structured coverage; replace demo repositories; add auth/GitHub settings; project selector; report aliases; keep same-origin proxy; no direct backend origin in browser; preserve local Tailwind 3/Next 15/Bun.

**Tests:** `typecheck`, lint, build; local smoke; ported Phase 5A 9 tests; responsive 390 px; cross-user UI; report downloads; auth failure; no demo data.

**Acceptance:** canonical shell holds all verified recovery flows; no demo/live-data ambiguity; mobile navigation works; E2E passes Chromium.

**Rollback:** revert the frontend stage commit; backend target-style scans remain available through the compatibility adapter; no database rollback is required.

## 7. Risks and open decisions

### 7.1 Authentication and token transport — BLOCKED

Recovery stores access and refresh tokens in `localStorage`. Any XSS can exfiltrate both. Logout clears browser storage and revokes the refresh token, but the access JWT remains valid until expiry. Required before production:

- move refresh token to `HttpOnly`, `Secure`, `SameSite` cookie; keep access token in memory or a protected cookie;
- add CSRF protection for cookie-authenticated mutations;
- revoke access tokens via denylist/token version or shorten their lifetime;
- never log tokens, passwords, authorization headers, or GitHub credentials;
- test complete login/callback/session/logout flow and two-account isolation.

This is an architecture change and requires explicit approval.

### 7.2 Resource ownership and IDOR — FAIL

Recovery `GET /projects/` and `GET /scans/` are not owner-scoped. A second user can see the first user’s project/scan metadata. Single-resource checks exist but are inconsistent with list behavior. Required before migration acceptance:

- scope every list query by `owner_id`/project owner;
- return only the caller’s resources;
- use 404 for foreign IDs where enumeration is a concern (or document 403 consistently);
- add cross-user tests for every route, including reports, findings, GitHub connections, and scan creation.

### 7.3 GitHub token and connection risks — PARTIAL

Encryption at rest is implemented with Fernet and tests verify ciphertext. Remaining risks:

- connection dedupe by GitHub user ID is global, not owner-scoped;
- sync dedupe by `repository_path` is global, allowing cross-owner collision;
- `GITHUB_CREDENTIALS_KEY` must be set and rotated deliberately; missing key yields 503;
- tokens are submitted in request bodies (acceptable over TLS, but must never appear in URLs/logs);
- client follows redirects; restrict redirects so Authorization cannot cross origins;
- sync stores project metadata only; `github://` paths cannot be scanned by the local filesystem scanner;
- live GitHub was not tested; no token is available.

### 7.4 Secret masking — LOCAL PASS / RECOVERY PARTIAL

Local scanner redacts matched values before persistence and report generation re-sanitizes stored evidence. Tests prove raw AWS key/password are absent from API and SQLite rows. Recovery uses regex masking but has fewer finding fields and no test proving every database path is masked. Migration must keep local redaction as the primary boundary and test all formats, failed scans, skipped-file metadata, and GitHub error bodies.

### 7.5 Scanner coverage and skipped files — LOCAL PASS / RECOVERY FAIL

Local discovery records binary/oversize/symlink/unreadable/ignored/truncated counts and notes. Recovery scans only secrets, lacks pattern rules and file/time/finding limits, and can report clean while missing entire categories. Do not replace the local scanner. Add tests for truncation/partial status, unreadable files, symlink escapes, and clean-but-incomplete scans.

### 7.6 Frontend build and E2E gaps — FAIL

- Canonical frontend does not type-check or build (five errors above).
- Canonical repositories page is demo-only; settings is workspace preferences only.
- Recovery frontend passes 9 Chromium E2E tests but fails responsive layout and has no mobile navigation.
- Recovery E2E uses numeric scan IDs, a string summary, and float coverage; canonical contract changes these.
- Firefox/WebKit/mobile-chrome were not run; only Chromium is installed.
- Recovery package has no `typecheck` script; Phase 5A ran `tsc` directly.
- No project-delete UI, no dashboard aggregation contract, and no project-wide metrics.

### 7.7 CI, Docker, and architecture consistency — FAIL / NOT RUN

- Canonical backend Ruff fails (three errors); canonical frontend build fails, so CI cannot be green.
- CI expects Python 3.12, Bun, Next 15, `apps/*`; recovery uses Python/requirements, npm, Next 16, Tailwind 4. Do not mix them.
- Recovery env names do not use the `SECUREBOX_*` prefix and include an insecure default secret; adapt before Docker/Compose.
- Docker Compose config parses, but images were not built; the backend Dockerfile runs Alembic and must include `0002`; frontend standalone output must remain enabled.
- Add runtime dependencies (`httpx`, `cryptography`) to local `pyproject.toml`; they are not currently runtime dependencies.
- Add auth/GitHub secrets through environment/secret stores; never commit keys.
- CI must run migration up/down, backend tests/lint/types, frontend typecheck/lint/build, and E2E with an isolated DB.

### 7.8 Data and API migration risks — BLOCKED

- UUID scan IDs vs recovery numeric IDs: canonical choice is UUID, so recovery UI/tests must adapt.
- Structured coverage vs recovery float coverage: canonical choice is structured; frontend must adapt.
- Local `error` envelope vs recovery `detail`: canonical is local; transition parsing is required.
- Nullable `project_id` is a transition aid, not a permanent contract; new writes must enforce it.
- No production database backup/rollback drill has been run; migration rollback must be tested on a copy.
- Deleting projects must cascade scans/findings and invalidate report links safely.

### 7.9 Remote baseline and preservation risks — FAIL

The remote main commit is corrupt and stubbed. Do not “restore” from it, do not reset either worktree, and do not clean untracked `apps/` or recovery files. Preserve the recovery worktree's 56 uncommitted paths and all local untracked canonical files until an approved commit/archive exists.

## 8. Final PASS / FAIL / BLOCKED / NOT RUN table

| Item | Status | Evidence / next action |
|---|---|---|
| Workspace and Git inventory | **PASS** | Both worktrees, branch, commits, 13/56 status counts recorded |
| No source changes in Phase 0C | **PASS** | Only this report is added; source status unchanged |
| No commit/push/merge/branch/reset/clean | **PASS** | Read-only Git inspection only |
| Remote `49aced3` usable as baseline | **FAIL** | Syntax/import errors, stubs, skeleton frontend |
| Canonical backend tests | **PASS** | 70 passed in 3.20s |
| Canonical backend Ruff | **FAIL** | 3 violations in `reports.py` |
| Canonical backend mypy | **PASS** | 32 source files clean |
| Canonical scanner/coverage/redaction | **PASS** | Local tests; stronger than recovery |
| Canonical report/SARIF compatibility | **PASS** | Existing tests; preserve and extend |
| Canonical frontend TypeScript | **FAIL** | 5 errors in 2 files |
| Canonical frontend production build | **FAIL** | Stops at `scans/[id]/page.tsx:82` |
| Canonical frontend ESLint | **PASS** | 0 errors; 2 unused-import warnings |
| Canonical frontend E2E | **NOT RUN** | Build fails; 5 smoke specs not executed |
| Recovery backend tests | **PASS** | 36 passed, 2 skipped, 38 collected |
| Recovery auth/project/GitHub functionality | **PASS** | Functional tests pass; GitHub is mocked; no live credential |
| Recovery auth security / logout revocation | **FAIL** | Access JWT remains valid after logout |
| Recovery project/scan list ownership | **FAIL** | Cross-user metadata visible |
| Recovery frontend E2E | **PASS** | Prior Phase 5A: 9/9 Chromium in 16.5s; not rerun in Phase 0C |
| Recovery responsive navigation | **FAIL** | 390 px: 711 px document width, fixed 256 px sidebar |
| Project-centric API contract | **BLOCKED** | Requires approval of UUID/project/error/coverage choices |
| Target compatibility adapter | **NOT RUN** | Design only; no adapter code implemented |
| Auth cookie/CSRF migration | **BLOCKED** | Requires explicit architecture approval |
| GitHub token encryption tests | **PASS** | Fernet ciphertext/no plaintext assertions; GitHub is mocked |
| Live GitHub integration | **NOT RUN** | No real token; local double only |
| Remote GitHub repository scan | **BLOCKED** | Sync metadata only; `github://` not filesystem-scannable |
| Docker Compose configuration | **PASS** | `docker compose config` exit 0 |
| Docker image build | **NOT RUN** | No build performed |
| CI execution | **NOT RUN** | Local Ruff/frontend gates currently fail |
| Migration implementation | **NOT RUN** | Prohibited in Phase 0C |
| Overall migration readiness | **BLOCKED** | Green baseline + API/auth approval required |

## 9. Recommended next gate

Do not move or rewrite source yet. First approve or amend:

1. UUID scan IDs plus integer project IDs.
2. Project-scoped ownership and required-auth behavior.
3. Target adapter semantics and `project_id` enforcement.
4. Canonical error/coverage/report compatibility contract.
5. Auth token transport (HttpOnly/CSRF) and logout revocation.

Then execute Stage 0 only. Stage 1 cannot start until the canonical frontend is build-clean and the API contract is signed off. Preserve both worktrees exactly as found; create an archive/commit only after explicit approval.
