# SECUREBOX PHASE 0E — STAGE 2 SECURITY/CONFIG VERIFICATION

**Date:** 2026-11-10
**Hardening:** 2026-11-12
**Final hardening:** 2026-12-07
**Status:** **PENDING OWNER REVIEW — NOT PASS**
**Authorization:** Stage 2 only — security and configuration primitives
**Baseline:** Stage 0 archive preserved; Stage 1 implementation unchanged
**Scope:** Configuration guards, production URL/TTL/password policy, password hashing, JWT access tokens, refresh-token rotation/reuse detection, serialized rotation, durable reuse revocation, explicit revocation transaction ownership, CSRF helpers, auth cookies, Fernet credential encryption, log redaction, and Stage 2 tests

## 1. Delivered

| File | Change |
|---|---|
| `apps/backend/app/core/config.py` | Added auth/cookie/JWT/CSRF/GitHub settings and production validation |
| `apps/backend/app/core/security.py` | Added password, JWT, refresh, CSRF, cookie, and Fernet primitives |
| `apps/backend/app/core/auth.py` | Added session creation, expiration, rotation, reuse-family revocation, and explicit-commit session revocation |
| `apps/backend/app/core/errors.py` | Added stable auth, CSRF, and project error classes |
| `apps/backend/app/core/logging.py` | Expanded sensitive-key redaction and redacted exception text |
| `apps/backend/pyproject.toml` | Added `PyJWT`, `cryptography`, and `psycopg[binary]`; promoted `httpx` to runtime; registered the PostgreSQL test marker |
| `.env.example` | Documented the Stage 2 settings |
| `apps/backend/tests/test_security_config.py` | Password, JWT-adjacent security, CSRF, cookie, config, Fernet, and redaction tests |
| `apps/backend/tests/test_auth_core.py` | JWT, session, rotation, reuse, and revocation tests |
| `apps/backend/tests/test_config.py` | Production acceptance test now supplies the required HTTPS origin |
| `apps/backend/tests/test_auth_postgres.py` | PostgreSQL serialized-rotation, durable-revocation, and lock-order tests |
| `docs/PHASE_0E_STAGE_2_SECURITY_CONFIG_VERIFICATION.md` | This report |
| `docs/PHASE_0E_MIGRATION_IMPLEMENTATION_PLAN.md` | Recorded Stage 2 as pending owner review, not passed |

No authentication endpoints, project CRUD, frontend code, scan integration, database migrations, deployment configuration, or Git history were changed in Stage 2.

### 1.1 Diff summary and repository state

The canonical `apps/` and `docs/` trees are untracked in this checkout, so Git cannot produce a useful Stage 2 patch. `git status --short` shows `README.md` as modified and the application, documentation, environment, and infrastructure trees as untracked. `git diff --stat` reports only `README.md` (249 insertions, 2 deletions); its timestamp is 2026-11-03 and it predates Stage 2.

Stage 2 therefore has the following path-level diff:

| Path | Kind |
|---|---|
| `apps/backend/app/core/config.py` | Settings and production guards |
| `apps/backend/app/core/security.py` | Password, JWT, refresh, CSRF, cookie, Fernet primitives |
| `apps/backend/app/core/auth.py` | Session and refresh-token lifecycle helpers; row locking and durable terminal revocation |
| `apps/backend/app/core/errors.py` | Stable auth, CSRF, and project errors |
| `apps/backend/app/core/logging.py` | Sensitive-key and exception redaction |
| `apps/backend/pyproject.toml` | PyJWT/cryptography/psycopg dependencies; `httpx` runtime; PostgreSQL test marker |
| `.env.example` | Stage 2 environment settings |
| `apps/backend/tests/test_security_config.py` | Stage 2 security/config tests |
| `apps/backend/tests/test_auth_core.py` | Stage 2 session/rotation tests |
| `apps/backend/tests/test_config.py` | Existing production test updated for HTTPS origin |
| `apps/backend/tests/test_auth_postgres.py` | PostgreSQL-only serialization test |
| `docs/PHASE_0E_STAGE_2_SECURITY_CONFIG_VERIFICATION.md` | This report |
| `docs/PHASE_0E_MIGRATION_IMPLEMENTATION_PLAN.md` | Stage 2 status and report link |

Scope evidence collected without Git writes:

- `apps/backend/app/api/router.py` still includes only `health`, `rules`, `scans`, and `reports`. There is no auth router, auth route module, login/register/refresh/logout endpoint, current-user dependency, or auth middleware.
- No file under `apps/frontend/src` is newer than 2026-11-07; the frontend tree contains no Stage 2 edit.
- `apps/backend/migrations/versions` contains the pre-existing `0001_initial.py` and the Stage 1 `0002_projects_auth_github.py`; `0002` is the only Phase 0E migration, timestamped 2026-11-10 16:42, before Stage 2 work began. No Stage 2 migration exists.
- No Stage 3 route, service, schema, frontend, or migration work exists.
- Only read-only `git status` and `git diff` inspection was performed. No Git write operation occurred.

## 1.2 Hardening summary

This bounded hardening closes the three Stage 3 integration risks recorded in the earlier independent review:

- **Durable reuse revocation:** terminal rotation failures roll back the caller transaction and commit the family/session revocation in a separate session. The reuse test verifies revocation after the caller's rollback, and an unrelated-write test proves the caller's pending work is not committed.
- **Serialized rotation:** rotation and revocation use one session-first, then token-row lock order. Post-lock re-reads use `populate_existing=True`. The PostgreSQL test observes an actual `pg_stat_activity` lock wait before releasing the winner and includes a reproducible lock-removal negative control.
- **PostgreSQL coverage:** `psycopg[binary]` is a runtime dependency, and `tests/test_auth_postgres.py` runs against a real PostgreSQL 16 instance when `SECUREBOX_TEST_POSTGRES_URL` is set. The rest of the backend suite remains SQLite-backed.

The bounded final hardening closes the three remaining LOW review items:

- **Production endpoint policy:** `github_api_base` must be an absolute HTTPS URL in production; development/test may use HTTP for local mocks.
- **Token and password policy:** production rejects access-token TTLs above 900 seconds, refresh/CSRF TTLs above 604800 seconds, and password minimums below 12.
- **Password wiring and revocation ownership:** password validation reads `settings.password_min_length`, and direct revocation helpers require an explicit `commit` decision.

The only runtime dependency change outside `auth.py`, `security.py`, and `config.py` remains the PostgreSQL driver and test marker in `pyproject.toml`. No migration or endpoint was added.

## 2. Implemented primitives

### 2.1 Password hashing

- Versioned `pbkdf2_sha256` format: `pbkdf2_sha256$iterations$salt$digest`.
- 16-byte per-password salt and 32-byte derived digest.
- 600,000 default iterations; accepted hashes are bounded to 600,000–2,000,000 iterations.
- Constant-time digest verification with `hmac.compare_digest`.
- Malformed or unsupported stored hashes return `False` rather than raising.
- Plaintext is absent from the encoded hash.
- Password policy reads the configured `password_min_length`; production requires at least 12 characters. The upper bound remains 4,096.

### 2.2 Access tokens

- HS256 JWT using `SECUREBOX_SECRET_KEY`.
- Claims: `sub`, `sid`, `jti`, `iat`, `exp`, `iss`, `aud`, and `ver`.
- Version `1` is required.
- Decoding validates the signature, expiry, issuer, audience, required claims, claim types, and token version.
- Invalid or expired tokens raise the stable `invalid_token` error class.
- Timestamp conversion failures are converted to `InvalidTokenError`.

### 2.3 Refresh tokens and sessions

- Refresh tokens contain 48 random bytes encoded URL-safely.
- Only the SHA-256 hash is stored in `auth_refresh_tokens`.
- A new session receives a UUID session ID and a UUID token-family ID.
- Rotation marks the old token used, links `replaced_by_id`, preserves the family, caps the replacement expiry at the session expiry, and issues a new access token.
- Reuse of a previously used, replaced, or revoked token revokes every token in the family and the session, then raises `SessionRevokedError`.
- An expired refresh token is revoked and rejected.
- An inactive or expired session revokes the presented token and raises `SessionRevokedError`.
- `revoke_session` revokes the session and all of its refresh tokens.
- Direct `revoke_session` and `revoke_refresh_family` calls require an explicit keyword-only `commit` argument: `True` commits the revocation, while `False` flushes and leaves the transaction to the caller.
- Rotation locks the session row first and then the token row; family/session revocation uses the same order.
- Terminal rotation failures roll back the caller transaction and commit revocation in a separate session; successful rotations are flushed for the caller to commit. The caller still owns the success transaction boundary.

### 2.4 CSRF

- `sb_csrf` is readable by JavaScript (`HttpOnly` is intentionally false).
- The cookie contains the SHA-256 digest of a random server-side token.
- The browser echoes the readable cookie digest in `X-CSRF-Token`; the helper compares the two values with `hmac.compare_digest`.
- The `Origin` header must exactly match `SECUREBOX_APP_ORIGIN`.
- `Sec-Fetch-Site` is rejected when present and not `same-origin`.
- Missing, stale, or mismatched values raise the stable `csrf_invalid` error class.
- The raw generated token is not exposed in a response body.

### 2.5 Cookies

| Cookie | Max-Age | HttpOnly | SameSite | Path | Secure in production |
|---|---:|---|---|---|---|
| `sb_access` | 900 seconds | Yes | `Lax` | `/` | Yes |
| `sb_refresh` | 604800 seconds | Yes | `Strict` | `/api/v1/auth` | Yes |
| `sb_csrf` | 604800 seconds | No, by design | `Strict` | `/` | Yes |

All cookies are host-only; no `Domain` attribute is set. Development/test cookies default to `Secure=false`; production forces `Secure=true`.

### 2.6 Production configuration guards

Production rejects:

- `auth_required=false`
- A missing or shorter-than-32-character `secret_key`
- A SQLite `database_url`
- `cookie_secure=false`
- An `app_origin` that is not HTTPS
- A `github_api_base` that is not an absolute HTTPS URL
- `access_token_ttl_seconds` above 900
- `refresh_token_ttl_seconds` above 604800
- `csrf_token_ttl_seconds` above 604800
- `password_min_length` below 12
- `debug=true`
- Wildcard CORS
- `github_enabled=true` without a credentials key
- An invalid GitHub Fernet key

Production forces `cookie_secure=true`. A valid Fernet key is also validated whenever provided outside production. Development/test settings retain HTTP and wider local ranges for mocks and fast tests.

### 2.7 Credential encryption and log redaction

- GitHub credentials use Fernet encryption/decryption with the configured key.
- Invalid ciphertext raises the stable `invalid_token` error class.
- Log context redacts passwords, password hashes, cookies, authorization headers, access/refresh tokens, CSRF values, GitHub tokens, encrypted tokens, database URLs, and GitHub credential keys.
- Exception text is passed through the same secret-pattern redaction as messages.

## 3. Verification results

Commands were run from `repo/apps/backend` using the project virtual environment.

| Gate | Command | Result |
|---|---|---|
| Targeted formatting | `python -m ruff format` on the nine touched Python files | **PASS** — all formatted |
| Targeted format check | `python -m ruff format --check` on the same files | **PASS** — 9 files already formatted |
| Ruff | `python -m ruff check app tests` | **PASS** — all checks passed |
| mypy | `.venv/Scripts/python.exe -m mypy` | **PASS** — no issues in 34 source files |
| Full backend suite, PostgreSQL | `SECUREBOX_TEST_POSTGRES_URL=... .venv/Scripts/python.exe -m pytest -o addopts='' -q` | **PASS** — 114 passed, 6 warnings, 29.70s |
| Full backend suite, SQLite-only | `.venv/Scripts/python.exe -m pytest -o addopts='' -q` | **PASS** — 111 passed, 3 skipped, 6 warnings, 7.07s |
| Original baseline | The same suite with the three Stage 2 test files excluded | **PASS** — 75 passed, 6 warnings, 5.62s |
| Repository-wide format check | `python -m ruff format --check .` | **Pre-existing caveat** — 49 files formatted; `app/services/reports.py` and `tests/test_reports.py` would be reformatted |

The 114 tests are the original 75 plus 39 Stage 2 test cases. The six warnings are dependency and Alembic `path_separator` deprecations; none are failures. The three PostgreSQL tests are skipped when `SECUREBOX_TEST_POSTGRES_URL` is absent; the SQLite-only run is therefore 111 passed and 3 skipped.

The repository-wide formatting caveat is unchanged from Stage 1 and is outside Stage 2. The Stage 2 files themselves pass the targeted format check.

### 3.1 Verification corrections made during the run

The first full run produced 95 passes and two test failures. Both were test defects, not primitive failures:

- The refresh-reuse test reused a token before its first rotation. It now rotates once, commits that rotation, and then reuses the original token.
- The cookie test used the response-header API `get_list`; the installed Starlette version exposes `getlist`.

During review, a CSRF integration mismatch was also corrected: the cookie stores the digest, so the header must echo that cookie value rather than being hashed a second time. Log exception text was added to the redaction path at the same time.

The deterministic PostgreSQL coverage now includes an actual wait assertion, a lock-removal negative control, and a logout-versus-refresh race test. The negative control is a committed test, not a one-off manual experiment.

No test was deleted, weakened, or marked as expected failure. The PostgreSQL tests are conditionally skipped only when their explicit test URL is absent; all three ran in the 114-test gate.

## 4. Acceptance evidence

| Acceptance requirement | Evidence | Result |
|---|---|---|
| Secure password hashing | Round-trip, wrong-password, malformed-hash, iteration-bound, and plaintext-absence tests | Verified |
| JWT signature and expiry validation | Valid, expired, tampered, wrong-issuer, and wrong-audience tests | Verified |
| Refresh rotation and reuse detection | Rotation linkage, family preservation, old-token reuse, session revocation, and all-token revocation tests | Verified |
| Secure production cookies | Exact attributes in development and forced `Secure` in production | Verified |
| CSRF rejection | Wrong header, foreign origin, and cross-site `Sec-Fetch-Site` tests | Verified |
| Durable reuse revocation | SQLite rollback path, unrelated-write rejection, and PostgreSQL reuse test | Verified |
| Serialized concurrent rotation | PostgreSQL 16 wait assertion plus reproducible lock-removal negative control | Verified |
| Lock order under logout/refresh | PostgreSQL concurrent revoke/rotate regression test | Verified |
| Production GitHub endpoint policy | Production rejects HTTP and accepts HTTPS; development/test HTTP remains available | Verified |
| Production token/password policy | TTL ceilings and password floor tests, plus stricter-value acceptance | Verified |
| Settings-driven password validation | Password length follows a configured 14-character minimum | Verified |
| Explicit revocation ownership | `commit=True` survives caller rollback; `commit=False` rolls back with the caller, for sessions and families | Verified |
| Production configuration rejection | Parameterized unsafe production settings plus invalid Fernet key | Verified |
| Existing tests remain green | Original 75-test run without the three Stage 2 files | Verified |

## 5. Scope confirmation

- No authentication routes, request dependencies, login/register/refresh/logout endpoints, or current-user resolution were added.
- No project CRUD, ownership routes, scan integration, or frontend code was changed.
- No database migration was created, modified, or applied.
- No deployment or CI pipeline was run. Docker was used only to start a disposable PostgreSQL 16 test container; no application image was built or deployed, and no live GitHub integration was exercised.
- Only read-only `git status` and `git diff` inspection was performed; no Git commit, branch, push, merge, reset, stash, or cleanup occurred.
- Stage 3 remains unauthorized and has not started; the Stage 2 helpers are not presented as an integrated authentication flow.

## 6. Stage 3 handoff constraints

These are deliberate boundaries or review items for the next stage; they are not a Stage 2 PASS claim.

1. **Commit the success path.** A successful rotation is flushed for the caller. The Stage 3 refresh endpoint must commit it before returning new cookies.
2. **Terminal rejection rolls back the caller.** Terminal rotation failures roll back the caller's transaction and commit revocation in a separate session. Stage 3 should expect that rollback and should not attempt to reuse the caller's pending objects after a terminal rejection.
3. **Direct revocation requires an explicit commit choice.** `revoke_session` and `revoke_refresh_family` require `commit=True` for a direct logout/family revocation; `commit=False` is only for callers that own the surrounding transaction.
4. **CSRF header value.** The frontend must read the `sb_csrf` cookie and send its exact value in `X-CSRF-Token`. It must not hash the cookie or expect the raw server-side token in JSON.
5. **`Sec-Fetch-Site` wiring.** The helper enforces the header when supplied. Stage 3 must pass it from the request; a missing header remains permitted for non-browser clients.
6. **Database coverage.** The rotation lock is exercised against PostgreSQL 16; the rest of the suite remains SQLite-backed. No production-scale or connection-pool concurrency run was performed.
7. **No end-to-end auth flow.** Registration, login, refresh, logout, cookie forwarding, CSRF issuance, and two-user isolation remain Stage 3 work.
8. **No production deployment evidence.** Production guards were unit-tested; startup against a real PostgreSQL deployment was not run.

## 7. Review status

Stage 2 implementation, hardening, and unit/PostgreSQL verification are complete. The post-correction independent re-review is `docs/PHASE_0E_STAGE_2_INDEPENDENT_SECURITY_REVIEW_RECHECK.md`; it closes HIGH-01, MEDIUM-01, and MEDIUM-02, and the final hardening closes LOW-01 through LOW-03. The overall Stage 2 status remains **PENDING OWNER REVIEW — NOT PASS** because the owner requested review before approval and because the remaining Stage 3 integration constraints above are still open.

Stage 3 must not begin without separate explicit authorization.
