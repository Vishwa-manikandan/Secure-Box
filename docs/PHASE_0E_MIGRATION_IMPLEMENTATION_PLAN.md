# SECUREBOX PHASE 0E — MIGRATION IMPLEMENTATION PLAN

**Prepared:** 2026-11-10
**Canonical checkout:** `repo/` at `4c66e965ca9c69fea93573ea35e45aa9bd22d43d`
**Contract:** Phase 0D approved 2026-11-10
**Baseline:** **PASS** — 70 backend tests, frontend typecheck/build, Ruff, mypy, Docker Compose config
**Plan status:** **COMPLETE FOR REVIEW**
**Stage 0:** **PASS — PRESERVATION AND READINESS COMPLETE**
**Stage 1 execution:** **PASS — SCHEMA AND REVERSIBLE MIGRATION COMPLETE**
**Stage 2 execution:** **PENDING OWNER REVIEW — VERIFICATION COMPLETE, NOT PASS** (post-correction re-review: `docs/PHASE_0E_STAGE_2_INDEPENDENT_SECURITY_REVIEW_RECHECK.md`)

This plan converts the approved Phase 0D contract into dependency-ordered implementation stages. Stage 1 was subsequently implemented and verified under separate authorization; later stages remain unimplemented. No branches, commits, pushes, merges, database migrations, auth code, or frontend changes were made while preparing this plan.

## 0. Execution gate

The owner approved the architecture contract and authorized **preparation** of this plan. Stage 1 was subsequently authorized and completed; that authorization does not extend to any later stage.

Each stage is independently reviewable and must not be combined with the next without a new decision. The first executable slice was **Stage 1 only**.

### 0.1 Preconditions

1. Preserve the canonical `apps/` and `docs/` work. They are currently untracked and are not protected by Git history.
2. Create the preservation checkpoint the owner authorizes before structural changes. Do not merge or cherry-pick recovery `49aced3`.
3. Confirm the canonical baseline is still green at execution time.
4. Confirm the target database backup/restore procedure before any migration is applied.
5. Do not use production data for the first migration run.

### 0.2 Non-negotiables

- Canonical scanner, rules, path containment, coverage, masking, reports, and SARIF remain authoritative.
- Scan IDs remain UUID strings; project IDs remain integers.
- Every new project has an owner; every new scan has a project.
- Foreign resources return 404; no cross-user metadata.
- Authentication uses HttpOnly cookies, refresh rotation, CSRF validation, and immediate session revocation.
- GitHub scanning uses a controlled, isolated workspace; GitHub repositories are never treated as local filesystem paths.
- The existing 70 backend tests remain green after every stage.
- No lint/type rules are weakened to make a stage pass.
- No secrets, tokens, absolute repository paths, or raw credential values appear in responses, logs, reports, or SARIF.
- Old routes and target-based scans remain available until their replacements have proven acceptance.

### 0.3 Stage 0 preservation gate

Stage 0 is complete. The canonical working tree was archived and hash-verified at `preservation/securebox-pre-stage1-20261110T105403Z.tar.gz`; the archive contains 148 source/test/docs/config files and was restored and checked 148/148. The restored backend passed Ruff, mypy (32 files), and all 70 tests. A byte-identical external copy is confirmed at `C:\Users\Vishwa\Securebox-Preservation`. The detailed review is in `docs/PHASE_0E_STAGE_0_PRESERVATION_READINESS.md`.

The owner explicitly authorized Stage 1 on 2026-11-10. Stage 1 was implemented and verified; see `docs/PHASE_0E_STAGE_1_SCHEMA_VERIFICATION.md`. The archive remains the fallback. Stage 2 was subsequently authorized separately, implemented, and verified; it remains pending owner review. Stage 3 is not authorized.

## 1. Baseline and invariants

### 1.1 Completed baseline evidence (Phase 0D)

| Gate | Result |
|---|---|
| `bun run typecheck` | PASS |
| `bun run lint` | PASS — 0 errors, 2 warnings |
| `bun run build` | PASS |
| `ruff check app tests` | PASS |
| `.venv/Scripts/python.exe -m mypy` | PASS — 32 source files |
| `python -m pytest -o addopts='' -q` | PASS — 70 passed |
| `docker compose config` | PASS |

### 1.2 Canonical source map

| Area | Existing authority |
|---|---|
| Models | `apps/backend/app/db/models.py` |
| Session/engine | `apps/backend/app/db/session.py` |
| Initial migration | `apps/backend/migrations/versions/0001_initial.py` |
| API aggregation | `apps/backend/app/api/router.py` |
| Scan routes | `apps/backend/app/api/routes/scans.py` |
| Report routes | `apps/backend/app/api/routes/reports.py` |
| Scan service | `apps/backend/app/services/scans.py` |
| Report/SARIF service | `apps/backend/app/services/reports.py` |
| Error envelope | `apps/backend/app/core/errors.py` |
| Settings | `apps/backend/app/core/config.py` |
| Frontend API client | `apps/frontend/src/lib/api.ts` |
| Same-origin proxy | `apps/frontend/src/app/api/securebox/[...path]/route.ts` |
| Workspace state | `apps/frontend/src/providers/workspace-provider.tsx` |
| Scan UI | `apps/frontend/src/components/scan-form.tsx`, `src/app/scans/*` |
| Frontend smoke tests | `apps/frontend/e2e/smoke.spec.ts` |

`recovery-phase1-backend/` remains a behavior/reference worktree only. Its async session stack, numeric scan IDs, and localStorage bearer tokens are not adopted.

## 2. Delivery rules

- **One stage, one reviewable change.** Keep the old path working until the new path passes its gate.
- **Backend before frontend.** Do not make the UI depend on an unimplemented endpoint.
- **Migration before model-dependent code.** Schema changes land before services/routes use them.
- **No fabricated data.** Demo data may remain in isolated tests, never in production pages as a fallback.
- **No hidden fallback.** A failed auth, ownership, GitHub, or scan operation returns a stable error; it does not silently run a less-safe path.
- **No test weakening.** Existing assertions stay; new behavior gets new tests.
- **No destructive rollback.** Database downgrade requires a backup; never reset or delete an existing database automatically.
- **No direct browser-to-backend credentials.** Cookies remain same-origin through the Next proxy.

## 3. Stage summary

| Stage | Outcome | Primary risk | Exit gate |
|---|---|---|---|
| Phase 0D | Green baseline | None | **COMPLETE** |
| 0 | Preservation and migration readiness | Loss of untracked work; unverified backfill/reversal | **PASS** — archive verified; Stage 1 subsequently completed |
| 1 | Schema and reversible migration | SQLite/PostgreSQL drift; legacy backfill | **PASS** — up/down/backfill verified; 75 tests |
| 2 | Security/config primitives — **PENDING REVIEW** | Weak defaults; secret leakage | Unit tests; production guards |
| 3 | Auth API and identity | Cookie/CSRF/revocation mistakes | Full auth flow; two-user isolation |
| 4 | Project CRUD and ownership | IDOR; path disclosure | CRUD + foreign-resource 404 |
| 5 | Project scans and target adapter | Behavior drift; partial scans | 70 tests + canonical/legacy equivalence |
| 6 | Reports/SARIF alias | Path/secret leakage | Format parity + ownership tests |
| 7 | GitHub and isolated workspace | Token leakage; unsafe checkout | Mocked GitHub + archive safety |
| 8 | Frontend migration | Demo fallbacks; server cookie forwarding; mobile overflow | Typecheck/lint/build + E2E |
| 9 | CI, Docker, release verification | Migration bypass; deployment drift | Clean-database deploy drill |

## 4. Stage 1 — Schema foundation and reversible migration

### 4.1 Objective

Add the user, session, project, and GitHub persistence required by the contract while preserving all existing scan/finding rows and UUID scan IDs.

### 4.2 Files

- Modify `apps/backend/app/db/models.py`
- Add `apps/backend/migrations/versions/0002_projects_auth_github.py`
- Modify `apps/backend/migrations/env.py` only if model imports require it
- Modify `apps/backend/app/db/session.py` only for a phase-safe `create_all` guard
- Add `apps/backend/tests/test_migrations.py`
- Add `apps/backend/tests/test_models.py`

### 4.3 Model additions

```text
User
  id: int PK
  username: string, unique, indexed
  email: string | null, unique, indexed
  password_hash: text
  is_active: bool, default true
  created_at, updated_at: timestamptz

AuthSession
  id: string UUID PK
  user_id: int FK users.id ON DELETE CASCADE
  created_at, expires_at: timestamptz
  revoked_at: timestamptz | null
  last_seen_at: timestamptz | null

AuthRefreshToken
  id: int PK
  session_id: string FK auth_sessions.id ON DELETE CASCADE
  token_hash: string, unique, indexed
  family_id: string UUID, indexed
  expires_at: timestamptz
  used_at, revoked_at: timestamptz | null
  replaced_by_id: int | null FK auth_refresh_tokens.id

Project
  id: int PK
  owner_id: int FK users.id, required for new rows
  name: string
  source_type: "local" | "github"
  repository_path: text, normalized
  repository_name: string | null
  default_branch: string | null
  external_id: string | null
  created_at, updated_at: timestamptz
  unique (owner_id, repository_path)

Scan additions
  project_id: int | null in 0002, FK projects.id ON DELETE CASCADE
  scan_type: string, default "full"

GitHubIntegration
  id: int PK
  owner_id: int FK users.id, required
  github_user_id: string | null
  github_user_login: string | null
  encrypted_token: text
  scopes: text | null
  status: string, default "active"
  revoked_at: timestamptz | null
  created_at, updated_at: timestamptz
  unique (owner_id, github_user_id)
```

`Finding` fields remain unchanged in this stage. Recovery-only confidence/status fields are not introduced until a concrete UI/report requirement exists.

### 4.4 Migration rules

1. Create users, auth sessions, refresh tokens, projects, and GitHub integrations before altering scans.
2. Add `scan_type` and nullable `project_id` to `scans`; add the foreign key and index.
3. Backfill legacy scans only when rows already exist:
   - Create one inactive `legacy` user with an unusable password hash; it cannot log in.
   - Group legacy scans by normalized `target` and create a local project owned by that user.
   - Set `project_id` for every legacy scan.
   - Do not expose legacy rows to a new authenticated user.
4. On an empty database, do not create a synthetic legacy user.
5. Use SQLite batch operations for column/foreign-key changes; keep PostgreSQL-compatible types.
6. Downgrade removes only the new tables/columns/indexes; existing scans and findings survive.
7. `create_all()` must not be the production schema path. Keep it for tests/development only and ensure production startup requires `alembic upgrade head`.

### 4.5 Tests and acceptance

- Upgrade empty database to head.
- Upgrade a `0001` database containing scans/findings; verify UUIDs and rows survive and every legacy scan has a project.
- Downgrade to `0001` and re-upgrade.
- Verify unique constraints and foreign keys.
- Run the original 70 tests unchanged.
- Run `ruff`, `mypy`, and migration tests.
- Verify no raw scan evidence is copied into project names or metadata.

**Stage 1 execution result (2026-11-10): PASS.** The empty-database upgrade, legacy backfill, unique constraints, foreign keys, downgrade, and re-upgrade all passed. The backend gate is Ruff PASS, mypy PASS on 32 files, and 75 tests PASS (the original 70 plus five Stage 1 tests). Full evidence and the pre-existing repository-wide formatting caveat are in `docs/PHASE_0E_STAGE_1_SCHEMA_VERIFICATION.md`.

### 4.6 Rollback

Back up the database, run `alembic downgrade 0001`, restore the backup if downgrade cannot preserve data, and stop before service code depends on the new tables. Do not drop an existing database.

## 5. Stage 2 — Security, configuration, and auth primitives

**Stage 2 execution status (2026-11-10; hardened 2026-11-12; final-hardened 2026-12-07): PENDING OWNER REVIEW — NOT PASS.** The primitives and tests are implemented, including session-first locking, a separate terminal-revocation transaction, deterministic PostgreSQL concurrency coverage with a reproducible negative control, production HTTPS/TTL/password policy, settings-driven password validation, and explicit revocation transaction ownership. The full backend suite passes 114 tests with PostgreSQL and 111 tests plus three conditional PostgreSQL skips in SQLite-only mode; the original 75-test baseline remains green. The stage is not marked PASS pending owner review. See `docs/PHASE_0E_STAGE_2_SECURITY_CONFIG_VERIFICATION.md` and `docs/PHASE_0E_STAGE_2_INDEPENDENT_SECURITY_REVIEW_RECHECK.md`. Stage 3 remains unauthorized.

### 5.1 Objective

Add the cryptographic and configuration foundation without exposing auth endpoints yet.

### 5.2 Files

- Modify `apps/backend/app/core/config.py`
- Add `apps/backend/app/core/auth.py`
- Add `apps/backend/app/core/security.py`
- Modify `apps/backend/app/core/errors.py`
- Modify `apps/backend/pyproject.toml`
- Modify `.env.example`
- Add `apps/backend/tests/test_auth_core.py`
- Add `apps/backend/tests/test_security_config.py`
- Add `apps/backend/tests/test_auth_postgres.py`

### 5.3 Settings

Add validated settings with `SECUREBOX_` names:

```text
auth_required: true
app_origin: http://localhost:3000
access_token_ttl_seconds: 900
refresh_token_ttl_seconds: 604800
csrf_token_ttl_seconds: 604800
cookie_secure: derived / production true
cookie_samesite: access=lax, refresh=strict, csrf=strict
password_min_length: 12
jwt_issuer: securebox
jwt_audience: securebox-web
github_credentials_key: SecretStr | null
github_api_base: https://api.github.com
workspace_root: Path
max_workspace_bytes: integer
max_workspace_files: integer
```

Production validation must reject:

- `auth_required=false`
- missing/weak `secret_key` (less than 32 characters)
- wildcard CORS
- insecure cookies
- SQLite
- missing `github_credentials_key` when GitHub is enabled
- `app_origin` without HTTPS, except explicitly permitted localhost test configuration
- `github_api_base` without an absolute HTTPS URL
- access-token TTL above 900 seconds
- refresh-token or CSRF TTL above 604800 seconds
- password minimum below 12 characters

### 5.4 Primitives

- Password hashing: versioned PBKDF2-HMAC-SHA256 with per-password salt and at least 600,000 iterations; constant-time verification; password validation reads `settings.password_min_length` and production requires at least 12.
- Access token: signed JWT with `sub`, `sid`, `jti`, `iat`, `exp`, `iss`, `aud`, `ver`; HS256 with the configured secret.
- Refresh token: 48+ random bytes, URL-safe; store only SHA-256 hash; single-use; family identifier for reuse detection; session-first then token `FOR UPDATE` locking; post-lock re-reads with `populate_existing`; terminal revocation committed in a separate transaction after rolling back the caller.
- Direct revocation: `revoke_session` and `revoke_refresh_family` require an explicit `commit` argument; `True` commits, `False` leaves the transaction to the caller.
- CSRF: random token, SHA-256 digest stored in `sb_csrf`, constant-time comparison; the browser echoes the readable cookie digest in `X-CSRF-Token`.
- Cookie helpers set the exact names, path, HttpOnly, Secure, SameSite, and TTL from the contract.
- Error classes: `authentication_required`, `invalid_credentials`, `invalid_token`, `csrf_invalid`, `session_revoked`, `project_not_found`, `project_not_scannable`.
- Log redaction covers passwords, cookies, authorization headers, refresh tokens, GitHub tokens, and CSRF values.

### 5.5 Dependencies

- Add `PyJWT` for JWT signing/verification.
- Add `cryptography` for Fernet credential encryption.
- Promote `httpx` from dev-only to runtime for GitHub API calls.
- Add `psycopg[binary]` so the required PostgreSQL production URL is usable and PostgreSQL concurrency tests can run.
- Keep the existing sync SQLAlchemy/FastAPI stack; do not introduce an async session stack.

### 5.6 Tests and acceptance

- Password hash/verify, wrong password, malformed hash, iteration bounds, and settings-driven minimum length.
- JWT valid/expired/tampered/wrong issuer/audience.
- Refresh hash, rotation, reuse-family revocation helper.
- Durable reuse revocation across a rollback path and an unrelated-write rejection; deterministic PostgreSQL rotation race with a `pg_stat_activity` wait assertion, a reproducible lock-removal negative control, and a logout-versus-rotation lock-order test.
- CSRF generation/comparison; cookie attribute assertions.
- Production settings reject every unsafe case, including HTTP `github_api_base`, excessive token TTLs, and a sub-12 password minimum; stricter TTL/password values are accepted.
- Direct revocation tests prove `commit=True` survives a caller rollback and `commit=False` rolls back with the caller for both session and family revocation.
- Existing 75 tests remain green in test/local mode.
- No plaintext password, token, or secret appears in logs or errors.

### 5.7 Rollback

Revert the Stage 2 code and dependency changes. Stage 1 tables remain unused.

## 6. Stage 3 — Authentication API and request identity

### 6.1 Objective

Implement cookie-based registration, login, refresh, logout, CSRF issuance, current-user lookup, and immediate session revocation.

### 6.2 Files

- Add `apps/backend/app/schemas/auth.py`
- Add `apps/backend/app/services/auth.py`
- Add `apps/backend/app/api/routes/auth.py`
- Modify `apps/backend/app/api/deps.py`
- Modify `apps/backend/app/api/router.py`
- Modify `apps/backend/app/main.py`
- Modify `apps/backend/tests/conftest.py`
- Add `apps/backend/tests/test_auth_api.py`
- Add `apps/backend/tests/test_auth_isolation.py`

### 6.3 Endpoints

| Method | Path | Behavior |
|---|---|---|
| `GET` | `/api/v1/auth/csrf` | Set `sb_csrf`; no credentials in body |
| `POST` | `/api/v1/auth/register` | Create user; set session cookies; 201 |
| `POST` | `/api/v1/auth/login` | Verify credentials; rotate session; set cookies; 200 |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token; set new access/refresh cookies |
| `GET` | `/api/v1/auth/me` | Return current user profile; no tokens |
| `POST` | `/api/v1/auth/password` | Verify current password; rehash; revoke all other sessions |
| `POST` | `/api/v1/auth/logout` | Revoke session; clear cookies; 204 |

The access cookie is `sb_access` (15 minutes), refresh is `sb_refresh` (7 days, path `/api/v1/auth`), and CSRF is `sb_csrf` (7 days, readable). All are host-only. Production cookies are Secure. No token is returned in JSON or stored in browser storage.

### 6.4 Request identity

- `get_current_user_optional` reads `sb_access`, verifies signature/issuer/audience/expiry, loads the user, and checks `AuthSession.revoked_at` and `expires_at`.
- `get_current_user` returns 401 when absent/invalid/revoked.
- In production, all protected routes use `get_current_user`; in explicit test/local mode `auth_required=false` may permit anonymous access.
- The session ID (`sid`) is authoritative for revocation; a valid JWT alone is insufficient.
- CORS enables credentials only for exact configured origins; allowed methods include `PUT`, `PATCH`, `DELETE`; allowed headers include `X-CSRF-Token`.
- The CSRF dependency validates origin and header/cookie before every unsafe method.
- Login and refresh rotate CSRF tokens; logout clears all three cookies.

### 6.5 Test gates

- Full register → login → me → refresh → logout flow.
- Wrong password and unknown user return the same generic 401.
- Missing/stale/wrong CSRF returns 403; foreign Origin returns 403.
- Refresh rotation and old-token reuse revoke the family.
- Logout rejects the old access JWT immediately.
- Password change revokes other sessions.
- Two accounts cannot spoof identity or share cookies.
- No token in JSON, logs, URLs, or browser storage.
- Existing 70 tests either authenticate explicitly or use the documented test-only `auth_required=false` fixture; production-mode auth tests remain mandatory.

### 6.6 Rollback

Disable the auth router and restore optional identity. Keep Stage 1 tables; existing scans remain readable. Do not delete user/session rows.

## 7. Stage 4 — Project CRUD and ownership enforcement

### 7.1 Objective

Introduce owner-scoped projects and make foreign-resource behavior consistently 404.

### 7.2 Files

- Add `apps/backend/app/schemas/project.py`
- Add `apps/backend/app/services/projects.py`
- Add `apps/backend/app/api/routes/projects.py`
- Modify `apps/backend/app/api/router.py`
- Add `apps/backend/tests/test_projects_api.py`
- Add `apps/backend/tests/test_project_ownership.py`

Use the existing service layer rather than introducing a second repository abstraction.

### 7.3 Behavior

- `POST /api/v1/projects` accepts `name`, `source_type` (`local` only in this stage), and `repository_path`.
- Local paths are resolved and contained by the existing path policy; reject traversal, symlink escape, non-existent paths, and paths outside configured roots.
- Store a normalized path for uniqueness, not a client-supplied owner.
- `GET /projects` returns only the current user’s projects, paginated.
- `GET/PUT/DELETE /projects/{id}` return 404 when absent or owned by another user.
- Duplicate `(owner_id, repository_path)` returns 409 without revealing another owner’s data.
- Deleting a project cascades its scans/findings in one transaction.
- GitHub project creation returns 400 `github_connection_required` until Stage 7.

### 7.4 Tests and acceptance

- CRUD happy path.
- Duplicate 409; missing 404; malformed path 400.
- User B cannot list, read, update, or delete User A’s project.
- Delete cascades scans/findings and removes report access.
- No absolute path appears in another owner’s response or error.
- Existing 70 tests remain green.
- `ruff` and `mypy` pass.

### 7.5 Rollback

Disable the project router and revert Stage 4 code. Keep Stage 1 tables. Scans remain readable through the legacy path.

## 8. Stage 5 — Project-centric scans and target compatibility adapter

### 8.1 Objective

Make every new scan project-associated while preserving the existing target-based contract and scanner behavior.

### 8.2 Files

- Modify `apps/backend/app/schemas/scan.py`
- Modify `apps/backend/app/services/scans.py`
- Modify `apps/backend/app/api/routes/scans.py`
- Add `apps/backend/tests/test_project_scans.py`
- Add `apps/backend/tests/test_target_adapter.py`
- Modify `apps/backend/tests/test_scans_api.py` only for the authenticated project path; keep its original coverage assertions.

### 8.3 Request contract

```text
ScanCreate
  project_id: int | None
  target: string | None
  scan_type: "full" = "full"
  label: string | null

Rules:
  exactly one of project_id or target
  both/neither -> 422
  scan_type != "full" -> 422
  project_id must be owned by the current user
```

### 8.4 Service split

- `create_for_project(project, scan_type, label)`: resolves the project’s source path, invokes the existing scanner, persists findings, sets `project_id` and `scan_type`.
- `create_from_target(target, label)`: resolves the local target through `resolve_scan_target`, finds or creates an owned local project using normalized path, then calls the same project scan path.
- `get`, `history`, and `findings` require the current user; all queries join/filter through `Project.owner_id`.
- History supports `project_id` filtering and remains owner-scoped.
- The target adapter is the only place that accepts a raw local path. It is enabled for the transition and must not accept `github://` paths.

### 8.5 Status and coverage

- `completed` only when execution finished and coverage is not truncated.
- `partial` when `coverage.truncated` is true or a configured resource limit prevented complete discovery.
- `failed` persists the scan record and returns the existing 500 contract.
- Do not report a clean, complete scan when coverage is incomplete.
- Preserve UUID scan IDs, target/target_name/label for legacy clients, and all finding fields.

### 8.6 Tests and acceptance

- Existing 70 tests pass.
- Canonical project scan and target adapter produce equivalent findings/coverage for the same local repository.
- Target adapter creates exactly one project per user/path; concurrent creation is race-safe.
- Traversal, symlink escape, missing path, and outside-root targets are rejected.
- User B cannot scan, read, or list User A’s project/scan.
- Truncated scan becomes `partial`; failed scan persists and returns 500.
- No raw secret in response or database rows.
- `ruff` and `mypy` pass.

### 8.7 Rollback

Disable the adapter and project create branch, keep nullable `project_id`, revert route/service changes. Existing target scans remain usable.

## 9. Stage 6 — Reports, SARIF, and compatibility alias

### 9.1 Objective

Add project metadata and owner checks without changing the established report/SARIF contract.

### 9.2 Files

- Modify `apps/backend/app/services/reports.py`
- Modify `apps/backend/app/api/routes/reports.py`
- Add `apps/backend/tests/test_report_ownership.py`
- Modify existing report/SARIF tests only to authenticate and assert additive project fields; do not remove existing assertions.

### 9.3 Changes

- Add `scan.project_id` and additive safe project metadata:
  - `id`, `name`, `source_type`, `repository_name`
  - never an absolute repository path
- Add `projectId` to SARIF run properties.
- Preserve local routes, media types, filenames, JSON fields, and SARIF 2.1.0 structure.
- Add `GET /api/v1/reports/{scan_id}/{format}` returning exactly the same body, content type, filename, and ownership behavior as `/scans/{scan_id}/report`.
- `is_complete` is false for failed, partial, or truncated scans; `executionSuccessful` follows the same rule.
- Re-sanitize persisted evidence for every format.
- All report/SARIF routes use the same owner-scoped scan lookup; an alias must not bypass authorization.

### 9.4 Tests and acceptance

- Existing JSON/Markdown/SARIF tests pass.
- Alias and canonical route produce byte-equivalent bodies and matching headers.
- Project metadata appears additively; no absolute paths.
- Missing/foreign scan returns 404 for every format and alias.
- Unsupported format returns 400.
- Partial/truncated/failed scans are marked incomplete.
- Raw AWS/password values absent from JSON, Markdown, SARIF, and filenames.
- `ruff` and `mypy` pass.

### 9.5 Rollback

Remove the alias and additive metadata; retain the local report service and routes.

## 10. Stage 7 — GitHub integration and isolated workspaces

### 10.1 Objective

Connect GitHub accounts and scan repositories only through a controlled, isolated workspace. Never pass a GitHub repository as a local path or execute repository code.

### 10.2 Files

- Add `apps/backend/app/integrations/github/__init__.py`
- Add `apps/backend/app/integrations/github/client.py`
- Add `apps/backend/app/integrations/github/credentials.py`
- Add `apps/backend/app/services/workspaces.py`
- Add `apps/backend/app/schemas/github.py`
- Add `apps/backend/app/api/routes/github.py`
- Modify `apps/backend/app/api/router.py`
- Add `apps/backend/tests/test_github_api.py`
- Add `apps/backend/tests/test_workspace_materialization.py`

### 10.3 Connection contract

- `POST /api/v1/github/connect` validates a token against `/user`, encrypts it with Fernet, and stores it owner-scoped.
- `GET /api/v1/github/connection` returns connection metadata only; never the token.
- `GET /api/v1/github/repositories` lists accessible repositories with pagination.
- `POST /api/v1/github/projects` imports a repository as a project with `source_type=github`, `repository_path=owner/repo`, `external_id`, and `default_branch`.
- `DELETE /api/v1/github/connection/{id}` revokes the connection and clears decryptable credentials.
- All connection/project operations are owner-scoped; foreign IDs return 404.

### 10.4 Workspace materialization

GitHub scans use a per-scan isolated workspace:

1. Resolve the connection and repository reference from the authenticated owner.
2. Download the repository archive through the GitHub API using the decrypted token in an Authorization header. Do not put the token in a URL, query string, filename, or log.
3. Stream into a unique directory under `SECUREBOX_WORKSPACE_ROOT` (outside the canonical repository), with restrictive permissions.
4. Enforce compressed/uncompressed byte limits and maximum file count before and during extraction.
5. Reject absolute paths, `..` components, symlinks, hardlinks, device files, and archive entries escaping the workspace.
6. Strip the archive’s single top-level directory and record only the safe repository name.
7. Invoke the existing scanner on the workspace path through a containment check; never call `resolve_scan_target` with a `github://` string.
8. Remove the workspace in `finally`, including after scanner failure. Do not persist the absolute workspace path.
9. A missing/expired token, permission failure, rate limit, or download failure returns the approved GitHub error; it never falls back to a local path.

This is intentionally not a `git clone`: it avoids executing hooks, submodules, filters, or repository-controlled tooling. If a future design uses `git`, it needs a separate approved threat model.

### 10.5 Tests and acceptance

- Mock GitHub transport: connect, list, private repo, pagination, 401/403/404/429.
- Encrypted token at rest; no plaintext token in responses/logs/errors.
- User B cannot read or reuse User A’s connection or imported project.
- Archive extraction rejects traversal, absolute paths, symlinks, hardlinks, oversized archives, and too many files.
- Workspace is removed after success and failure.
- GitHub project scan produces real findings and never invokes the local path adapter.
- Live GitHub remains `NOT RUN` without a credential; mocked coverage is mandatory.
- `ruff` and `mypy` pass.

### 10.6 Rollback

Disable the GitHub router and workspace service; retain encrypted connection rows. Do not delete tokens automatically. Existing local projects/scans remain unaffected.

## 11. Stage 8 — Frontend migration into the canonical shell

### 11.1 Objective

Replace demo project/repository state with the authenticated API while preserving the canonical design, mobile navigation, and report flows.

### 11.2 Files

- Modify `apps/frontend/src/lib/api.ts`
- Modify `apps/frontend/src/app/api/securebox/[...path]/route.ts`
- Add `apps/frontend/src/providers/auth-provider.tsx`
- Modify `apps/frontend/src/providers/workspace-provider.tsx`
- Add `apps/frontend/src/app/login/page.tsx`
- Add `apps/frontend/src/app/register/page.tsx`
- Modify `apps/frontend/src/app/layout.tsx`
- Modify `apps/frontend/src/app/page.tsx`
- Modify `apps/frontend/src/app/scans/page.tsx`
- Modify `apps/frontend/src/app/scans/[id]/page.tsx`
- Modify `apps/frontend/src/app/security/page.tsx`
- Modify `apps/frontend/src/app/repositories/page.tsx`
- Modify `apps/frontend/src/app/settings/page.tsx`
- Modify `apps/frontend/src/components/scan-form.tsx`
- Modify `apps/frontend/src/components/scans/scan-dialog.tsx`
- Modify `apps/frontend/src/components/shell/project-switcher.tsx`
- Modify `apps/frontend/src/components/shell/user-menu.tsx`
- Modify `apps/frontend/src/components/shell/sidebar.tsx`
- Modify `apps/frontend/src/app/globals.css` for 390 px containment
- Modify `apps/frontend/e2e/smoke.spec.ts`
- Add auth/project/GitHub E2E coverage

### 11.3 API and proxy

- `serverFetchApi` reads Next request cookies and forwards `Cookie` and `Accept` to the backend; no caching.
- `clientFetchApi` uses `/api/securebox`, `credentials: "same-origin"`, and `X-CSRF-Token` from the readable CSRF cookie.
- Proxy forwards:
  - request `Cookie`, `Origin`, `Content-Type`, `Accept`, `X-CSRF-Token`
  - response `Set-Cookie` (all values), `Content-Type`, `Content-Disposition`
  - methods `GET`, `POST`, `PUT`, `PATCH`, `DELETE`
- Proxy never exposes a backend origin, credential, or `Set-Cookie` value in client logs.
- 401 responses clear local auth state and route to login; no infinite refresh loop.

### 11.4 UI behavior

- Login/register use the CSRF endpoint first; no token is stored in localStorage.
- `WorkspaceProvider` loads `/projects` after authentication; active project ID is stored locally only as a preference and validated against the API list.
- Remove `DEMO_PROJECTS` from live selection and `DEMO_REPOSITORIES` from the production repositories page. Demo fixtures may remain only for isolated visual tests.
- Project switcher shows real projects and an empty/create state.
- Scan form uses `project_id`; target mode remains only as a clearly labelled legacy/local option if needed for transition.
- Scans, dashboard, security, and detail views use canonical UUIDs, structured coverage, `project_id`, and partial/failed states.
- GitHub settings connect/disconnect, import repositories, and show connection status.
- User menu shows real identity, logout, and no "no sign-in" text when auth is enabled.
- Report/SARIF downloads go through the same-origin proxy and preserve filenames.
- At 390 px: no horizontal overflow; sidebar becomes a drawer; tables/cards use `min-w-0`, wrapping, and contained overflow.

### 11.5 Tests and acceptance

- `bun run typecheck`, `bun run lint`, `bun run build`.
- Existing 5 smoke tests adapted and passing.
- Auth: login, logout, expired session, CSRF failure.
- Projects: create, switch, list, delete, foreign project hidden.
- Scans: project scan, detail, report, SARIF, partial state.
- GitHub: connect/disconnect and imported project with mocked backend.
- Two accounts: no cross-user projects/scans/reports.
- Responsive 390 px; mobile navigation; keyboard/focus behavior.
- No demo data shown as live; no direct backend origin in browser requests.

### 11.6 Rollback

Revert the frontend stage; backend project/target APIs remain available. No database rollback is required.

## 12. Stage 9 — CI, Docker, and release verification

### 12.1 Objective

Prove the migrated system from a clean database and prevent production startup from bypassing migrations or security settings.

### 12.2 Changes

- CI backend: run `alembic upgrade head`, migration tests, downgrade/re-upgrade test, 70+ tests, Ruff, mypy.
- CI frontend: typecheck, lint, build, Playwright with auth and project fixtures.
- CI integration: start API and web with isolated SQLite/PostgreSQL, run two-user isolation and report-download tests.
- Docker backend startup: run `alembic upgrade head` before the API; production config rejects `create_all`-only startup.
- Docker health/readiness: `/api/v1/health` with database status; web waits for API.
- Release drill: back up a copy of the database, migrate, run smoke scans, verify report hashes, restore the copy.
- Document rollback: previous image + database restore; never run an automatic destructive downgrade.

### 12.3 Release gate

- Full test suite green from a clean database.
- Migration up/down/re-upgrade green on SQLite; PostgreSQL migration checked where available.
- Docker image build and Compose smoke test green.
- Auth complete flow and two-account isolation green.
- No raw secret/path/token in logs, reports, SARIF, or browser storage.
- Frontend E2E green at desktop and 390 px.
- Live GitHub remains `NOT RUN` without a real credential; mocked GitHub tests must pass.
- Owner accepts remaining risks and authorizes release.

### 12.4 Rollback

Redeploy the previous image and restore the pre-migration database backup. Do not attempt an untested downgrade against production data.

## 13. Cross-stage verification matrix

| Area | Required after every stage |
|---|---|
| Backend tests | `python -m pytest -o addopts='' -q`; original 70 plus new tests |
| Backend lint | `python -m ruff check app tests` |
| Backend types | `.venv/Scripts/python.exe -m mypy` |
| Frontend types | `bun run typecheck` |
| Frontend lint | `bun run lint` |
| Frontend build | `bun run build` |
| Migrations | empty upgrade, `0001` upgrade, downgrade/re-upgrade |
| Compose | `docker compose config`; later image build |
| Security | no secret/token/path leakage in API, DB rows, logs, reports |
| Ownership | two-user 404 matrix for every resource |
| Auth | login, refresh rotation, CSRF, logout, revocation |

The 70-test count is a floor, not a target. New tests are additive; no existing test is deleted or weakened to accommodate migration behavior.

## 14. Risk register

| Risk | Impact | Mitigation |
|---|---|---|
| `apps/` is untracked | Work can be lost before migration | Preserve via owner-authorized checkpoint before Stage 1 |
| SQLite ALTER limitations | Migration failure or drift | Batch operations; test upgrade/downgrade on SQLite; PostgreSQL check |
| Auth rollout breaks existing tests | False regression signal | Test-only unauthenticated fixture plus production auth tests |
| Access token survives logout | Security failure | Session lookup on every request; revocation tests |
| Legacy scans have no owner | Data leak or hidden data | Inactive legacy owner; no cross-user exposure; explicit backfill tests |
| Target adapter becomes a bypass | IDOR/path escape | One adapter; ownership first; path policy; cross-user tests |
| GitHub token leaks | Credential compromise | Fernet at rest; Authorization header only; redaction tests |
| GitHub archive traversal | Arbitrary file write/read | Streaming limits, safe extraction, reject links/absolute paths, cleanup |
| Server components lose cookies | Auth failures | Forward request cookies; integration test authenticated SSR |
| Frontend still shows demo data | False product state | Remove live demo paths; fixtures only in tests |
| 390 px overflow | Mobile regression | `min-w-0`, drawer navigation, contained tables; Playwright viewport |
| No live GitHub credential | Unverified upstream | Mocked transport + explicit `NOT RUN`; live test is release risk |

## 15. Definition of done

The migration is complete only when:

1. A clean database can be migrated forward, downgraded, and re-upgraded.
2. All existing 70 tests pass unchanged; new auth/ownership/project/GitHub tests pass.
3. A project-scoped scan and a legacy target scan produce equivalent real findings.
4. Every resource is owner-scoped with 404 for foreign access.
5. Login, refresh rotation, CSRF, logout, and password-change revocation work end to end.
6. Reports and SARIF preserve their existing contract, add only safe project metadata, and never leak paths or secrets.
7. GitHub scans use an isolated workspace and never the local path resolver.
8. The frontend uses the canonical API with no demo fallback, passes typecheck/lint/build/E2E, and has no 390 px overflow.
9. CI and Docker verify migrations and auth from a clean environment.
10. The owner accepts the release evidence and remaining live-GitHub risk.

## 16. Next decision

**Stage 0 and Stage 1 are complete.** The preservation archive is verified, the readiness review is recorded in `docs/PHASE_0E_STAGE_0_PRESERVATION_READINESS.md`, and the schema/migration evidence is in `docs/PHASE_0E_STAGE_1_SCHEMA_VERIFICATION.md`. The archive remains the recovery checkpoint.

**Recommended next action:** review the Stage 1 evidence before authorizing **Stage 2 only**. No Stage 2 work has started. No Git operations are part of this plan-preparation step.
