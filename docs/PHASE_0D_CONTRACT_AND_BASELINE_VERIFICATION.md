# SECUREBOX PHASE 0D — CONTRACT APPROVAL AND BASELINE STABILIZATION

**Date:** 2026-11-10
**Canonical checkout:** `repo/` at `4c66e965ca9c69fea93573ea35e45aa9bd22d43d`
**Recovery reference:** `recovery-phase1-backend/` at `49aced311f528397e3bf550f4ce3014d1af141c7`
**Baseline status:** **PASS**
**Contract status:** **APPROVED — 2026-11-10**
**Migration status:** **PLANNING AUTHORIZED; IMPLEMENTATION BLOCKED**

This phase stabilizes the canonical baseline and records the contract needed before migration. It does not implement the compatibility adapter, project-centric scan lifecycle, cookie authentication, database migration, or any frontend migration flow.

No branches, commits, pushes, merges, resets, stashes, or cleanup operations were performed.

## 1. Scope

Phase 0D covers:

1. Finalizing the UUID scan ID and integer project ID contract.
2. Defining project ownership and authorization rules.
3. Defining cookie authentication, CSRF protection, and token revocation.
4. Repairing the five frontend TypeScript errors and the production build.
5. Repairing the three Ruff violations without changing lint rules.
6. Preserving the existing 70 passing backend tests.
7. Recording verification before any migration implementation.

Phase 0D does **not** authorize migration implementation. The contract below was approved by the owner on 2026-11-10; that approval authorizes preparation of the migration implementation plan only.

## 2. Baseline repairs

### 2.1 Frontend

| File | Change | Reason |
|---|---|---|
| `apps/frontend/src/components/page-header.tsx` | `description` now accepts `React.ReactNode`; description wrapper changed from `<p>` to `<div>` | The scan detail page supplies structured target/date content, not a plain string |
| `apps/frontend/src/app/scans/[id]/page.tsx` | Added `MetricSeverity = Exclude<Severity, "info">`; severity metrics use only critical/high/medium/low | `SecurityMetric` intentionally has no `info` tone |
| `apps/frontend/src/lib/demo-data.ts` | `DEMO_PROJECTS` is typed as a non-empty tuple: `[DemoProject, ...DemoProject[]]` | Makes the existing `DEMO_PROJECTS[0]` invariant true under `noUncheckedIndexedAccess` |

These are type and structure corrections. They do not change the scan API, scanner behavior, demo content, or navigation.

### 2.2 Backend

All three changes are in `apps/backend/app/services/reports.py`:

| Rule | Change | Behavior preservation |
|---|---|---|
| `C414` | Removed redundant `list()` inside `sorted()` | `sorted()` already materializes the iterable |
| `E501` | Extracted the discovered-file value before the Markdown line | Same rendered Markdown output |
| `SIM102` | Combined the nested coverage-region condition into one guarded `if` | Same SARIF validation result |

**No Ruff rules were disabled, narrowed, or suppressed.** `pyproject.toml` lint configuration is unchanged.

## 3. Verification results

Commands were run from `repo/apps/frontend` and `repo/apps/backend`.

| Check | Command | Result |
|---|---|---|
| Frontend TypeScript | `bun run typecheck` | **PASS** — exit 0; five errors resolved |
| Frontend lint | `bun run lint` | **PASS** — exit 0; 0 errors, 2 pre-existing unused-import warnings in `src/app/page.tsx` |
| Frontend production build | `bun run build` | **PASS** — compiled and generated all routes in 7.2s |
| Backend Ruff | `python -m ruff check app tests` | **PASS** — all checks passed |
| Backend mypy | `.venv/Scripts/python.exe -m mypy` | **PASS** — no issues in 32 source files |
| Backend tests | `python -m pytest -o addopts='' -q` | **PASS** — 70 passed, 7 warnings in 3.43s |
| Docker Compose config | `docker compose config` | **PASS** — exit 0 |

The global `python` executable on this machine does not have mypy installed; the project virtual environment is the authoritative backend environment and contains mypy 1.20.2.

### 3.1 Not run

| Check | Status | Reason |
|---|---|---|
| Frontend Playwright E2E | **NOT RUN** | Phase 0D does not require E2E; local smoke suite remains unexecuted |
| Docker image build | **NOT RUN** | Compose configuration was validated, images were not built |
| CI workflow | **NOT RUN** | Local checks were run directly |
| Live GitHub integration | **NOT RUN** | No live credential; recovery tests use mocks/local doubles |
| Migration stages | **NOT RUN** | Prohibited until Phase 0D approval and later migration authorization |

The two frontend lint warnings are the existing unused `CardHeader` and `CardTitle` imports in `src/app/page.tsx`. They are warnings only and are outside the requested baseline fixes; they do not fail the build.

## 4. Identity contract

### 4.1 Identifiers

| Entity | Type | Contract |
|---|---|---|
| Project | Integer | Positive database primary key; API accepts and returns integers |
| Scan | String UUID | Canonical ID for detail, findings, reports, SARIF, and download URLs |
| Finding | Integer | Scoped through its parent scan; not a globally addressable resource |
| User | Integer | Owner identity; never accepted from a client payload |
| GitHub integration | Integer | Owner-scoped connection record |

Numeric scan IDs from the recovery worktree are not part of the canonical API. The recovery frontend must adapt its route and type usage to UUID scan IDs.

### 4.2 Required relations

```text
User 1---* Project
Project 1---* Scan
Scan 1---* Finding
User 1---* GitHubIntegration
```

- `Project.owner_id` is required for every new project.
- `Scan.project_id` is required for every new scan.
- `Scan.project_id` may be nullable only for legacy rows during the transition.
- New scans written through the project-centric API or the target compatibility adapter must always have `project_id`.
- `Scan.id` remains a UUID string; it is not replaced by a numeric recovery ID.
- Timestamps are stored and returned as timezone-aware UTC ISO-8601 values.

### 4.3 API paths

| Method | Path | Identity rule |
|---|---|---|
| `POST` | `/api/v1/projects` | Owner is the authenticated user |
| `GET` | `/api/v1/projects` | Owner-scoped list |
| `GET` | `/api/v1/projects/{project_id}` | Integer project ID |
| `PUT` | `/api/v1/projects/{project_id}` | Integer project ID |
| `DELETE` | `/api/v1/projects/{project_id}` | Integer project ID |
| `POST` | `/api/v1/scans` | `project_id` integer for canonical requests |
| `GET` | `/api/v1/scans` | Owner-scoped, optional `project_id` filter |
| `GET` | `/api/v1/scans/{scan_id}` | UUID scan ID |
| `GET` | `/api/v1/scans/{scan_id}/findings` | UUID scan ID |
| `GET` | `/api/v1/scans/{scan_id}/report?format=` | UUID scan ID |
| `GET` | `/api/v1/scans/{scan_id}/sarif` | UUID scan ID |
| `GET` | `/api/v1/reports/{scan_id}/{format}` | Compatibility alias; same UUID and authorization |

`scan_type=full` is the only implemented scan type initially. `scan_type=secrets` returns 422 until a real secrets-only execution path exists; it must not silently run a full scan.

### 4.4 Target compatibility adapter

The existing target-based request remains a compatibility path:

```json
{"target": "tests", "label": "legacy target"}
```

The adapter must:

1. Require exactly one of `project_id` or `target`; reject both or neither with 422.
2. Resolve `target` through the existing path policy (`realpath`, allowed roots, existence, regular file/directory).
3. Find a project owned by the current user with `source_type="local"` and the same normalized repository path.
4. Create that project transactionally if absent, with a unique `(owner_id, repository_path)` constraint and race handling.
5. Invoke the same canonical project-centric scan service; no fabricated findings or coverage.
6. Return normal scan detail with `project_id`, while retaining `target`, `target_name`, and `label` for legacy consumers.
7. Reject `github://` paths with `400 project_not_scannable` until a checkout/fetch pipeline exists.
8. Apply the same ownership check as a direct `project_id` request.

The adapter is a design decision in this report, not implemented code.

## 5. Ownership and authorization contract

### 5.1 Ownership model

- A project has exactly one owner, represented by `Project.owner_id`.
- A scan inherits ownership through `Scan.project_id`; it does not accept an independent owner from the client.
- Findings inherit scan ownership and are never queried without a scan/project ownership check.
- Reports and SARIF downloads inherit scan ownership.
- GitHub connections are owner-scoped and are never shared between users.
- `owner_id` is derived from the authenticated session, never from request JSON, query parameters, or client headers.

### 5.2 Authorization rules

1. **Authentication required:** production mode requires an authenticated user. The default is `SECUREBOX_AUTH_REQUIRED=true`.
2. **Explicit local-only exception:** an unauthenticated local mode may exist only when explicitly enabled for loopback development. Production startup must refuse unauthenticated mode.
3. **Owner-only access:** the first release has no administrator or cross-owner read role. Every project, scan, finding, report, and GitHub operation is owner-only.
4. **Owner-scoped lists:** `GET /projects` and `GET /scans` return only the current user’s records. No endpoint may return global metadata as a convenience.
5. **Creation:** create operations always use the current user as owner. Reject an `owner_id` supplied by the client.
6. **Foreign identifiers:** return 404 for another owner’s resource to avoid confirming its existence. Use 403 only for a non-enumeration permission decision where the resource is already known to the caller.
7. **Project selection:** creating a scan with a project owned by another user returns 404.
8. **Reports:** every report/SARIF route performs the same scan ownership check; an alias cannot bypass authorization.
9. **Deletion:** deleting a project cascades to its scans and findings transactionally and invalidates report links. A user cannot delete another owner’s project.
10. **Legacy rows:** pre-project scans are assigned to an explicit migration/legacy owner. They are not made globally visible. Target-based scans create a project for the authenticated user rather than reusing an unowned project.
11. **GitHub:** connection lookup, repository sync deduplication, and disconnect are scoped by `owner_id`. A GitHub account connected by one user cannot be used by another.

### 5.3 Required authorization tests

- User B cannot list User A’s projects or scans.
- User B receives 404 for User A’s project, scan, finding, report, SARIF, and GitHub connection.
- User B cannot create a scan against User A’s project.
- User B cannot delete User A’s project or connection.
- Project deletion cascades only the owner’s scans/findings.
- Unauthenticated production requests receive 401; unauthenticated development mode is explicit and loopback-only.
- Target adapter reuses or creates a project only for the current owner.

## 6. Cookie authentication, CSRF, and revocation

### 6.1 Cookie contract

| Cookie | Contents | Lifetime | HttpOnly | SameSite | Path | Secure |
|---|---|---:|---|---|---|---|
| `sb_access` | Short-lived signed JWT | 15 minutes | Yes | `Lax` | `/` | Production: yes |
| `sb_refresh` | Opaque random refresh token | 7 days | Yes | `Strict` | `/api/v1/auth` | Production: yes |
| `sb_csrf` | Random CSRF token | 7 days | No, by design | `Strict` | `/` | Production: yes |

All cookies are host-only: no `Domain` attribute. `Secure` is mandatory in production. A loopback-only development exception may set `Secure=false` only when an explicit `SECUREBOX_ALLOW_INSECURE_COOKIES=true` is set; production configuration validation rejects that exception.

No access or refresh token may be written to `localStorage`, `sessionStorage`, IndexedDB, URLs, logs, or response JSON.

### 6.2 Authentication flow

1. Browser calls `GET /api/v1/auth/csrf`; server sets `sb_csrf` and returns no credentials.
2. `POST /api/v1/auth/login` and `POST /api/v1/auth/register` require same-origin validation and the CSRF header.
3. On successful authentication, the server creates a new session ID, sets `sb_access` and `sb_refresh`, rotates `sb_csrf`, and returns a user profile without tokens.
4. Browser requests use same-origin credentials (`credentials: "same-origin"`); the Next proxy keeps the API same-origin.
5. `POST /api/v1/auth/refresh` rotates the refresh token, updates the session, and issues a new access cookie.
6. `POST /api/v1/auth/logout` is CSRF-protected, revokes the session, clears all three cookies, and is idempotent.
7. `GET /api/v1/auth/me` returns the current user profile; it never returns token material.

### 6.3 CSRF protection

- Every state-changing method (`POST`, `PUT`, `PATCH`, `DELETE`) requires `X-CSRF-Token`.
- The header must match the `sb_csrf` cookie using a constant-time comparison.
- The request must have an allowed `Origin` exactly matching the configured application origin; cross-origin requests are rejected.
- `Sec-Fetch-Site` is checked when present and must be `same-origin` for browser mutations.
- CSRF tokens rotate on login, refresh-session creation, logout, and privilege/credential changes.
- `GET` endpoints must not mutate server state; cookie issuance is the only side effect of `/auth/csrf`.
- A missing, stale, or mismatched token returns 403 with a stable `csrf_invalid` error code.
- SameSite is defense in depth, not a substitute for the token and origin checks.

### 6.4 Token revocation

- Access JWTs include `sub`, `sid`, `jti`, `iat`, `exp`, and `ver`.
- The server checks that the session identified by `sid` is active and unexpired on every authenticated request.
- Logout revokes the session immediately; a still-valid access JWT is rejected after logout.
- Refresh tokens are stored only as hashes, rotate on every use, and are single-use.
- Reuse of an already-rotated refresh token revokes the token family and returns 401.
- Password changes increment the user's auth version and revoke all sessions.
- Expired/revoked sessions return 401 and clear the relevant cookies.
- The access TTL remains short (15 minutes) even though session revocation is immediate.
- Auth responses are `Cache-Control: no-store`.

### 6.5 Required auth tests

- Successful login sets the cookies with the required flags and returns no token in JSON.
- Wrong password and unknown user return the same generic 401 response.
- Missing/wrong CSRF token returns 403; wrong Origin returns 403.
- Refresh rotates the token; reuse of an old refresh token fails and revokes the family.
- Logout clears cookies and an old access token is rejected with 401.
- Password change invalidates all existing sessions.
- Two users cannot read each other’s projects, scans, reports, SARIF, or GitHub connections.
- No token appears in browser storage, URLs, logs, or responses.
- Production configuration rejects missing/weak secrets, wildcard CORS, and insecure cookies.

## 7. API compatibility contract

### 7.1 Canonical response shapes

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
  severity_counts: {critical, high, medium, low, info}
  findings: Finding[]
  coverage: Coverage
```

`Finding` retains the local schema: `rule_id`, `title`, `severity`, `category`, `path`, `line`, `column`, `snippet`, `fingerprint`, `cwe`, and `remediation`. Optional recovery fields such as confidence/status may be added only additively.

`Coverage` remains structured, not a float: counts, skipped entries, skipped counts, ignored directories, truncation, and notes.

### 7.2 Errors and status codes

Canonical envelope:

```json
{"error":{"code":"scan_not_found","message":"Scan was not found.","details":null,"requestId":"..."}}
```

| Status | Meaning |
|---|---|
| 200 | Successful read/update |
| 201 | Created project or completed/partial scan record |
| 204 | Deleted project or logged-out session |
| 400 | Invalid target/format/request |
| 401 | Missing, invalid, expired, or revoked authentication |
| 403 | Authenticated but forbidden; CSRF or permission failure |
| 404 | Resource absent or not owned by the caller |
| 409 | Duplicate project, username, or connection |
| 422 | Schema validation or unsupported scan type |
| 429 | GitHub rate limit |
| 500 | Scan execution or unexpected server failure |
| 502 | GitHub upstream/network failure |
| 503 | Credential configuration/decryption unavailable |

Scan execution failure policy: preserve the local 500 response and persist a `failed` scan record for retrieval. Do not return 201 with a failed scan unless this contract is explicitly changed.

Coverage/status policy: a scan with truncated coverage or unreadable/limit conditions must be `partial` (or explicitly `is_complete=false`); it must not be presented as a clean, complete scan.

### 7.3 Reports and SARIF

- Preserve local report routes and content types:
  - `GET /api/v1/scans/{scan_id}/report?format=json|markdown|sarif|md`
  - `GET /api/v1/scans/{scan_id}/sarif`
- Add the compatibility alias `GET /api/v1/reports/{scan_id}/{format}` with identical body, content type, filename, and ownership checks.
- Preserve the local attachment names: `securebox-{scan_id}.json|.md|.sarif`.
- Preserve the local JSON fields (`report_type`, `format`, `scan`, `summary`, `findings`) and SARIF 2.1.0 structure.
- Add project metadata additively: `scan.project_id` and `scan.project` with safe repository metadata.
- Add `projectId` to SARIF run properties.
- Do not expose absolute repository paths in reports, SARIF, errors, or skipped-file lists.
- Re-sanitize stored evidence before every report format; never trust persisted snippets.

## 8. Approval gate

**Owner decision:** **APPROVED** on **2026-11-10**.

The approval covers the contract decisions in this document:

- UUID scan IDs and integer project IDs.
- Owner-scoped authorization and 404 behavior for foreign resources.
- HttpOnly cookie authentication, refresh rotation, CSRF validation, and immediate session revocation.
- The controlled-workspace requirement for GitHub scanning.
- The baseline verification results in Section 3.

The approval authorizes preparation of the migration implementation plan at `docs/PHASE_0E_MIGRATION_IMPLEMENTATION_PLAN.md`. It does **not** authorize migration implementation, branches, commits, pushes, merges, database changes, or deployment. Each implementation stage still needs its own execution gate.

## 9. Final status table

| Item | Status | Evidence |
|---|---|---|
| Frontend TypeScript | **PASS** | `bun run typecheck` exit 0; five errors resolved |
| Frontend production build | **PASS** | `bun run build` exit 0; all routes generated |
| Frontend lint | **PASS** | 0 errors; 2 existing unused-import warnings |
| Backend Ruff | **PASS** | `ruff check app tests` exit 0; no rule changes |
| Backend mypy | **PASS** | 32 source files clean in project virtual environment |
| Backend 70-test suite | **PASS** | 70 passed in 3.43s |
| Docker Compose configuration | **PASS** | `docker compose config` exit 0 |
| Phase 0D contract record | **PASS** | This document |
| Contract approval | **PASS** | Owner approved 2026-11-10 |
| Cookie/CSRF/session implementation | **NOT RUN** | Contract only; no auth code changed |
| Frontend E2E | **NOT RUN** | Not required for this baseline phase |
| Docker image build | **NOT RUN** | Compose config only |
| CI execution | **NOT RUN** | Local checks run directly |
| Live GitHub integration | **NOT RUN** | No live credential |
| Migration implementation plan | **PASS** | `docs/PHASE_0E_MIGRATION_IMPLEMENTATION_PLAN.md` |
| Migration implementation | **NOT RUN** | Plan only; execution requires separate authorization |
| Overall migration readiness | **BLOCKED** | Implementation not started; Stage 1 execution gate remains |

## 10. Preservation

- No branches, commits, pushes, merges, resets, stashes, or cleanup operations were performed.
- The 2026-11-10 approval authorizes migration planning only; no migration implementation has started.
- No database migration was created or applied.
- No authentication implementation was introduced.
- No scanner, rules, path policy, coverage, or report behavior was changed; the three report edits are lint/format-preserving.
- The canonical workspace remains uncommitted and untracked as found, apart from the Phase 0D source repairs listed in Section 2 and this report.
