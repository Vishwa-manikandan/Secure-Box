# SECUREBOX PHASE 0E — STAGE 2 INDEPENDENT SECURITY REVIEW

**Review date:** 2026-11-12
**Reviewer role:** Independent backend security and database-transaction review
**Stage 2 status at review start:** PENDING OWNER REVIEW — NOT PASS
**Stage 3 status:** NOT AUTHORIZED
**Final recommendation:** **C. INDEPENDENT REVIEW — CORRECTIONS REQUIRED**

This review is independent of the implementation agent's verification report. It does not accept Stage 2 on the owner's behalf, does not mark Stage 2 PASS, and does not authorize Stage 3.

## 1. Executive summary

The Stage 2 primitives are substantially implemented and the reported test counts reproduce: the PostgreSQL-backed suite passes 99 tests, the SQLite-only suite passes 98 with one intentional PostgreSQL skip, and the original 75-test baseline passes. Password hashing, JWT validation, CSRF comparison, cookie attributes, Fernet handling, and the main production configuration guards were examined and did not produce critical or high-severity findings.

Two material transaction problems remain:

1. **HIGH-01 — Lock-order inversion can deadlock logout against refresh.** `rotate_refresh_token()` locks the refresh-token row and then the session row, while `revoke_session()` locks the session row and then the token rows. A controlled two-session PostgreSQL diagnostic produced `psycopg.errors.DeadlockDetected`; one operation failed.
2. **MEDIUM-01 — Terminal reuse revocation commits the caller's unrelated pending writes.** `rotate_refresh_token()` calls `db.commit()` on reuse before raising. An independent diagnostic added a pending `User` row in the same session; reuse committed that row along with the family/session revocation.

The PostgreSQL concurrency test also has a material evidence gap: it uses a timing sleep but never asserts that the contender is blocked. It can pass if the contender runs after the winner commits. The implementation report's claimed negative control is not present as a reproducible test artifact.

Stage 2 scope is respected: no authentication routes, project CRUD, frontend auth, Stage 3 functionality, new migration, or deployment change was found.

## 2. Repository baseline and review date

| Item | Value |
|---|---|
| Canonical checkout | `repo/` |
| Branch | `main` |
| Commit | `4c66e965ca9c69fea93573ea35e45aa9bd22d43d` (`Initial commit`, shallow/grafted) |
| Working tree | `README.md` modified; `apps/`, `docs/`, `.env.example`, and other project trees untracked |
| Review date | 2026-11-12 |
| Postgres test server | Disposable PostgreSQL 16 container, test database only |

`git diff --stat` reports only `README.md` (249 insertions, 2 deletions), timestamped 2026-11-03, before Stage 2. Because `apps/` and `docs/` are untracked, Git cannot provide a reliable Stage 2 patch or prove provenance. This review therefore uses path-level inventory and timestamps, not an assumed Git diff.

## 3. Actual Stage 2 file inventory

The implementation report's inventory matches the following Stage 2 files; no additional Stage 2 application/test file was found.

| Path | Role |
|---|---|
| `.env.example` | Stage 2 environment template |
| `apps/backend/pyproject.toml` | PyJWT, cryptography, psycopg binary, pytest PostgreSQL marker |
| `apps/backend/app/core/config.py` | Settings and production guards |
| `apps/backend/app/core/security.py` | Password, JWT, refresh, CSRF, cookie, Fernet primitives |
| `apps/backend/app/core/auth.py` | Session creation, rotation, reuse, revocation |
| `apps/backend/app/core/errors.py` | Auth/CSRF/project error classes |
| `apps/backend/app/core/logging.py` | Sensitive-key and exception redaction |
| `apps/backend/tests/test_security_config.py` | Password, CSRF, cookies, config, Fernet, logging |
| `apps/backend/tests/test_auth_core.py` | JWT, session, rotation, reuse |
| `apps/backend/tests/test_config.py` | Existing production config test updated for HTTPS origin |
| `apps/backend/tests/test_auth_postgres.py` | PostgreSQL rotation/reuse test |
| `docs/PHASE_0E_STAGE_2_SECURITY_CONFIG_VERIFICATION.md` | Implementation verification report |
| `docs/PHASE_0E_MIGRATION_IMPLEMENTATION_PLAN.md` | Stage 2 status/report link |

The `README.md` modification predates Stage 2. No Stage 2 change was found under `apps/frontend/src`, `apps/backend/migrations`, or the API route modules.

## 4. Methodology and commands

Read-only and test commands were run from `repo/` or `repo/apps/backend` using the project virtual environment.

- `git rev-parse --abbrev-ref HEAD`, `git rev-parse HEAD`, `git status --short`, `git diff --stat`, `git log -1`.
- `find`/`stat` for Stage 2 files, migrations, and frontend source.
- Source inspection of `config.py`, `security.py`, `auth.py`, `errors.py`, `logging.py`, `main.py`, `api/deps.py`, `api/router.py`, models, migrations, tests, `pyproject.toml`, and `.env.example`.
- `python -m ruff format --check` on the nine touched Python files.
- `python -m ruff check app tests`.
- `.venv/Scripts/python.exe -m mypy`.
- `.venv/Scripts/python.exe -m pytest -o addopts='' -q -rs`.
- The same suite with `SECUREBOX_TEST_POSTGRES_URL` pointing at a disposable PostgreSQL 16 test database.
- The baseline suite excluding the three Stage 2 test files.
- Independent diagnostics for malformed password hashes, cookie clearing, production configuration, lock-order deadlock, and unrelated-write commit behavior.

No application source, test, configuration, dependency, migration, or existing documentation file was modified during this review. Only this new report was created.

## 5. Findings

### HIGH-01 — Lock-order inversion between logout and refresh can deadlock

**Severity:** HIGH
**File:** `apps/backend/app/core/auth.py`
**Functions:** `rotate_refresh_token()` (lines 87-112), `revoke_refresh_family()` (lines 153-165), `revoke_session()` (lines 179-185)
**Blocking Stage 2 acceptance:** Yes

**Evidence:**

- `rotate_refresh_token()` locks `auth_refresh_tokens` first with `.with_for_update()` (lines 87-91), then locks `auth_sessions` with `.with_for_update()` (lines 110-112).
- `revoke_refresh_family()` locks family token rows first (lines 153-155), then session rows (lines 162-165). This is consistent with rotation.
- `revoke_session()` does the reverse: it locks `auth_sessions` first (line 179), then locks `auth_refresh_tokens` (lines 183-185).

**Failure scenario:**

1. Transaction A calls `revoke_session()` and obtains the session-row lock.
2. Transaction B calls `rotate_refresh_token()` and obtains the token-row lock.
3. A attempts to lock the token rows; B attempts to lock the session row.
4. PostgreSQL detects a deadlock and aborts one transaction.

This was reproduced independently with two database sessions and the actual helpers. The result was:

```text
rotate error OperationalError (psycopg.errors.DeadlockDetected) deadlock detected
revoke ok bool
```

The reverse victim is also possible. If the logout transaction is aborted, the session may remain active while the user believes logout succeeded. If refresh is aborted, the user receives an unexpected failure. This violates the intended serialization and can undermine immediate session revocation.

**Impact:** High. A concurrent logout/refresh race can fail with a 500-level database error and may leave a session active. Retrying logout is possible, but the security guarantee is not reliable under concurrency.

**Recommended correction:** Establish one lock order across every session/token operation. The simplest correction is token rows first, then the session row, in `revoke_session()`, matching `rotate_refresh_token()` and `revoke_refresh_family()`. Add deterministic `ORDER BY id` to all multi-row token/session lock queries. Alternatively, lock the session first everywhere and refactor rotation to obtain the session ID without holding the token lock, then lock session and token in that order. Add a PostgreSQL test that races logout against refresh and asserts neither operation silently leaves the session active.

**Do not** merely retry on deadlock; the ordering must be consistent.

### MEDIUM-01 — Terminal reuse revocation commits unrelated pending writes

**Severity:** MEDIUM
**File:** `apps/backend/app/core/auth.py`
**Function:** `rotate_refresh_token()` (lines 95-103; also lines 105-108 and 113-118)
**Blocking Stage 2 acceptance:** Yes, unless the owner explicitly accepts a dedicated-session contract

**Evidence:** On reused, expired, or inactive-token paths, the helper calls `db.commit()` before raising. The commit applies to the caller-owned SQLAlchemy `Session`, not a dedicated revocation transaction.

An independent diagnostic added a pending, unrelated `User` row to the same session and then invoked rotation with a reused token. After `SessionRevokedError` and the session context's rollback, the unrelated row was present in a fresh session:

```text
UNRELATED_WRITE_PERSISTED= True
```

**Failure scenario:** A Stage 3 endpoint or a future caller uses one session for rotation plus another pending write. A reuse detection commits both the revocation and the unrelated write. The caller's expected rollback cannot undo the committed write.

**Impact:** Medium. This is a transaction-atomicity and unit-of-work violation. It can persist partial user, project, audit, or privilege state during a security rejection. The implementation report discloses the transaction-wide commit as a Stage 3 constraint, but the primitive itself still permits the failure.

**Recommended correction:** Perform terminal revocation in a dedicated session/transaction, or require and enforce a dedicated session parameter for rotation. Do not commit an arbitrary caller's transaction from a security helper. If the API intentionally retains caller-owned sessions, add a test proving unrelated pending writes are rolled back and document the contract on the helper.

### MEDIUM-02 — PostgreSQL concurrency test can pass without proving that the contender waited

**Severity:** MEDIUM
**File:** `apps/backend/tests/test_auth_postgres.py`
**Test:** `test_postgres_rotation_serializes_and_reuse_revocation_is_durable()` (lines 40-90)
**Blocking Stage 2 acceptance:** Yes for the independent concurrency claim

**Evidence:**

- The winner opens a transaction and calls `rotate_refresh_token()`.
- The contender thread sets `started` before calling the helper (line 59).
- The winner sleeps for one second (line 75), then commits.
- The test asserts that the contender eventually returns `SessionRevokedError` and that the family/session are revoked.
- It never asserts that the contender was blocked, nor that it acquired the lock after the winner's commit.

If the contender is scheduled only after the winner commits, it still sees the used token and raises `SessionRevokedError`; the final revocation assertions also pass. A lockless implementation that runs sequentially can therefore pass. The test is useful, but it does not by itself establish serialization.

The implementation report claims a negative control failed when the lock was removed. No negative-control test or artifact exists in the repository. This reviewer did not modify source to reproduce that claim because the review restrictions prohibit source changes. The report's claim is therefore not independently reproducible from the committed test evidence.

**Recommended correction:** Use a barrier and a PostgreSQL-observable wait condition (`pg_stat_activity`, an event, or an explicit lock probe) to prove the contender is waiting before the winner commits. Add a negative control that removes the lock and demonstrates two successful rotations. Add a separate logout-versus-refresh race once HIGH-01 is fixed.

### LOW-01 — `github_api_base` accepts plaintext HTTP in production configuration

**Severity:** LOW
**File:** `apps/backend/app/core/config.py`
**Field:** `github_api_base` (line 86); production guard (lines 121-158)
**Blocking Stage 2 acceptance:** No

**Evidence:** `github_api_base` has no URL validator. A production Settings instance with `github_api_base="http://api.github.com"` was accepted. GitHub integration is not implemented in Stage 2, so there is no current token transmission path.

**Impact:** Low for Stage 2, but a future GitHub integration could send credentials over plaintext if an operator supplies an HTTP endpoint. This becomes higher risk in the GitHub stage.

**Recommended correction:** Require `https://` for `github_api_base` in production (and preferably in every environment), and validate the configured host or document an explicit test override.

### LOW-02 — Production policy ranges are looser than the plan's stated values

**Severity:** LOW
**File:** `apps/backend/app/core/config.py`
**Fields:** `access_token_ttl_seconds` (line 74), `password_min_length` (line 78)
**Blocking Stage 2 acceptance:** No, but should be resolved before Stage 3

**Evidence:** The plan states a 900-second access-token TTL and a 12-character password minimum. The configuration permits `access_token_ttl_seconds` up to 86,400 seconds and `password_min_length` as low as 8. Production does not tighten either value.

**Impact:** An operator can configure a longer-lived access token or a weaker password policy than the approved contract. The `password_min_length` setting is not yet consumed by `validate_password_strength()`; Stage 3 must wire it, and could accidentally use the helper default instead.

**Recommended correction:** Enforce the approved production limits or explicitly document why broader ranges are acceptable. Stage 3 must pass `settings.password_min_length` into the policy helper.

### LOW-03 — Revocation helpers other than rotation still rely on caller commits

**Severity:** LOW
**File:** `apps/backend/app/core/auth.py`
**Functions:** `revoke_refresh_family()` and `revoke_session()`
**Blocking Stage 2 acceptance:** No, but it is a Stage 3 entry requirement

**Evidence:** These functions flush but do not commit. The existing tests commit manually. The report documents the success-path commit boundary for rotation, but does not make the logout/family-revocation commit contract explicit.

**Impact:** A Stage 3 logout or family revocation could be rolled back if the request dependency rolls back. The refresh-reuse path is protected because it commits internally, but direct family/session revocation is not.

**Recommended correction:** Document and test the commit contract for every revocation helper. Stage 3 must commit logout/family revocation before returning success.

### INFORMATIONAL-01 — CORS and request authentication are not wired for cookies

**File:** `apps/backend/app/main.py` (lines 54-61), `apps/backend/app/api/deps.py` (lines 23-25), `apps/backend/app/api/router.py`
**Blocking Stage 2 acceptance:** No; Stage 3 scope

`allow_credentials=False`, the allowed headers omit `X-CSRF-Token`, and existing routes have no authentication dependency despite `auth_required=true`. This is consistent with Stage 2 having no auth endpoints, but Stage 3 must update CORS, header allowlists, and route protection together. It must not be treated as already integrated auth.

### INFORMATIONAL-02 — Browser CSRF integration and production startup were not exercised

**Blocking Stage 2 acceptance:** No; limitation

The CSRF helper tests are unit-level. No browser flow reads `sb_csrf`, sends `X-CSRF-Token`, follows cookie paths, or runs a real login/refresh/logout cycle. No production startup against PostgreSQL or a reverse proxy was performed. These remain Stage 3/deployment evidence requirements.

## 6. Refresh-token transaction analysis

### Token creation

`create_auth_session()` generates a 48-byte URL-safe refresh token, stores only its SHA-256 hash, assigns a UUID family, and flushes. The raw token is returned to the caller; it is not logged by the helper. This is appropriate.

### Successful rotation

The sequence is:

1. `SELECT auth_refresh_tokens ... FOR UPDATE`.
2. Verify the token is unused, unrevoked, unreplaced, and unexpired.
3. `SELECT auth_sessions ... FOR UPDATE`.
4. Verify the session is active.
5. Mark the old token used.
6. Insert a replacement in the same family/session, capped at session expiry.
7. Set `replaced_by_id`.
8. Flush and return the new token set.

The old token is invalidated before the replacement is flushed. A failed commit rolls back both changes, so the old token remains usable if the transaction fails atomically. A successful commit leaves the old token used and the replacement valid. This part is sound.

The caller must commit a successful rotation before returning tokens; the helper does not commit success. If a caller returns a token before its commit succeeds, the client can receive a token that was never persisted. The report documents this, and the existing `get_session()` dependency commits on normal exit, but Stage 3 must make the response/commit ordering explicit.

### Reuse detection

The reuse path:

1. Locks the presented token row.
2. Detects `used_at`, `revoked_at`, or `replaced_by_id`.
3. Locks all family token rows.
4. Revokes every family token and associated session.
5. Commits the caller transaction.
6. Raises `SessionRevokedError`.

The family/session revocation is durable across a rollback after the commit, and the SQLite test verifies this. The transaction-wide commit is the MEDIUM-01 defect.

### Expired and inactive states

Expired tokens and inactive sessions revoke state and commit before raising. They follow the same caller-transaction-wide commit behavior. Unknown tokens raise without writing.

### Concurrency

Same-token rotation is serialized by the token `FOR UPDATE` lock, provided the database supports row locks. PostgreSQL does; SQLite ignores the clause. The session lock is acquired after the token lock. The lock-order inversion in `revoke_session()` is the HIGH-01 defect.

## 7. PostgreSQL concurrency analysis

The PostgreSQL test uses:

- A real PostgreSQL 16 container.
- A winner session and a separate contender `Database`/`Session`.
- The winner holds its transaction open and sleeps while the contender runs.
- A final check that the family and session are revoked.

It does not use a barrier or a database wait-state assertion. The test's pass condition is compatible with sequential execution. The actual source does contain the token-row lock, so the code intent is correct; the test is not sufficient to prove the lock is responsible for the result.

The independent lock-order diagnostic was deterministic because it manually acquired the two rows in the two orders used by the helpers and observed `DeadlockDetected`. That diagnostic supports HIGH-01; it does not replace a proper concurrency test.

## 8. Cookie and CSRF review

### Cookies

| Cookie | Path | HttpOnly | SameSite | Max-Age | Production Secure |
|---|---|---|---|---|---|
| `sb_access` | `/` | Yes | `lax` | 900 | Yes |
| `sb_refresh` | `/api/v1/auth` | Yes | `strict` | 604800 | Yes |
| `sb_csrf` | `/` | No, intentional | `strict` | 604800 | Yes |

No `Domain` attribute is set, so cookies are host-only. Development/test cookies are non-Secure; production forces Secure. `clear_auth_cookies()` was exercised directly: it emits matching paths, `Max-Age=0`, and the expected HttpOnly/SameSite attributes. The current Starlette `delete_cookie` signature supports these arguments.

The CSRF cookie is readable by JavaScript by design. The cookie value is the SHA-256 digest of a random server-side token; the browser echoes that readable value in `X-CSRF-Token`. The comparison uses `hmac.compare_digest`. The raw token is not returned in a response body.

### CSRF validation

`validate_csrf()` requires an exact `Origin` match, rejects a present `Sec-Fetch-Site` other than `same-origin`, and compares the header/cookie values. Missing or empty values are rejected by `csrf_token_matches()`. Tests cover wrong header, foreign origin, and cross-site `Sec-Fetch-Site`.

No browser integration was tested. CORS currently omits `X-CSRF-Token` and credentials, which is a Stage 3 integration requirement, not a Stage 2 endpoint defect.

## 9. JWT and password security review

No critical/high finding was identified.

- PBKDF2-HMAC-SHA256, 600,000 default iterations, 16-byte salts, 32-byte digests, constant-time verification, and bounded iterations are implemented.
- Plaintext is not present in the encoded hash.
- Malformed hashes are handled without raising. The independent diagnostic confirmed `binascii.Error` is a `ValueError` subclass and malformed base64 returns `False`.
- HS256 is explicit, and the key is loaded from `SecretStr`.
- `jwt.decode` restricts algorithms to HS256, enforces required claims, issuer, audience, expiry, and the `ver` claim.
- Invalid/expired/tampered/wrong-context tokens are converted to the stable `invalid_token` error.
- Refresh tokens are opaque and not confused with JWTs.
- The password minimum is not yet wired from settings; LOW-02 applies.
- No plaintext credential logging was observed.

## 10. Production configuration review

The production guard correctly rejected an independent matrix of unsafe values: `debug=true`, wildcard CORS, a short secret, `cookie_secure=false`, and an HTTP app origin. It accepts a valid PostgreSQL URL and HTTPS origin. It validates a GitHub Fernet key when configured and forces Secure cookies.

The guard is still conditional on `environment=production`. A deployment left in the default/development environment will use non-Secure cookies and SQLite. This is consistent with the plan's environment model but is an operational risk if environment selection is wrong. `.env.example` contains no working secret; secret values are commented placeholders.

LOW-01 (`github_api_base` accepts HTTP) and LOW-02 (looser TTL/password ranges) are the configuration findings.

## 11. Exception and logging review

`JsonFormatter` redacts sensitive context keys, applies token-pattern redaction to messages, and applies the same pattern redaction to exception text. `SENSITIVE_KEYS` covers password hashes, authorization, cookies, refresh/access tokens, CSRF values, GitHub tokens, encryption keys, and database URLs.

No token, password, or key was found in error responses or logging code. `error_body()` returns a stable code/message/request ID envelope. `logger.exception()` returns only a generic client error.

Limitation: redaction is pattern/key based. There is no test that a SQLAlchemy exception containing bound SQL parameters is redacted, and arbitrary opaque values are not caught unless their key is known. Stage 3 should ensure database errors do not log bound credential parameters. This is a coverage limitation, not an observed leak.

## 12. Test results and limitations

| Gate | Result |
|---|---|
| PostgreSQL full suite | **99 passed**, 6 warnings, 7.51s |
| SQLite-only suite | **98 passed, 1 skipped**, 6 warnings, 6.54s |
| Original baseline, three Stage 2 test files excluded | **75 passed**, 6 warnings, 4.39s |
| Ruff | **PASS** — all checks passed |
| Ruff format, nine touched files | **PASS** — already formatted |
| mypy | **PASS** — 34 source files |
| Repository-wide format | **Caveat** — 49 formatted; `app/services/reports.py` and `tests/test_reports.py` would be reformatted |

The six warnings are Alembic `path_separator` deprecation warnings. The SQLite-only skip is `tests/test_auth_postgres.py:40` because `SECUREBOX_TEST_POSTGRES_URL` was not set. The PostgreSQL run used the real test database; the test was not silently substituted with SQLite.

Limitations:

- No independent negative-control lock-removal artifact exists in the repository.
- The concurrency test can pass sequentially.
- No browser CSRF/cookie flow.
- No production startup, reverse proxy, or load test.
- No production database operation.
- Git provenance is limited by the untracked application tree.

## 13. Stage 2 scope-compliance assessment

**Result: COMPLIANT.**

- `apps/backend/app/api/router.py` registers only `health`, `rules`, `scans`, and `reports`.
- No auth route module, login/register/refresh/logout route, current-user dependency, or auth middleware exists.
- No frontend source file is newer than 2026-11-07; no frontend auth/cookie forwarding was found.
- No new migration was added. `0002_projects_auth_github.py` is the Stage 1 migration, timestamped before Stage 2.
- No project CRUD, project-centric scan integration, GitHub workflow, deployment, or Stage 3 implementation was found.
- No source/test/config/migration change was made during this review; only this report was created.

## 14. Required corrections

1. **HIGH-01:** Standardize lock order across rotation and revocation; add ordered row locks and a logout/refresh PostgreSQL race test.
2. **MEDIUM-01:** Remove the caller-transaction-wide commit from the reuse path or enforce a dedicated-session contract with a rollback test for unrelated writes.
3. **MEDIUM-02:** Make the concurrency test assert that the contender actually waits, and add a negative-control artifact.
4. **LOW-01:** Require HTTPS for `github_api_base`.
5. **LOW-02:** Enforce the approved access-token TTL and password-minimum limits, or document the broader policy.
6. **LOW-03:** Explicitly test/document the commit contract for `revoke_session()` and `revoke_refresh_family()`.

## 15. Stage 3 blocking entry requirements

Stage 3 must not start until the owner decides the corrections above. At minimum:

- No deadlock between logout and refresh under PostgreSQL.
- Durable revocation does not commit unrelated caller state, or the dedicated-session contract is explicit and enforced.
- The concurrency test proves waiting, not just eventual reuse detection.
- Stage 3 refresh commits success before returning cookies.
- Logout commits its revocation.
- CORS enables credentials and `X-CSRF-Token` only for exact origins.
- CSRF issuance and cookie forwarding are exercised end-to-end.
- Production startup is validated with PostgreSQL and Secure cookies.

## 16. Final independent recommendation

**C. INDEPENDENT REVIEW — CORRECTIONS REQUIRED**

The Stage 2 implementation is not acceptable as complete in its current form because of the confirmed HIGH-01 deadlock and the MEDIUM-01 transaction-boundary defect. The concurrency test also does not independently establish the serialization it claims.

This recommendation does not mark Stage 2 PASS, does not accept Stage 2 for the owner, and does not authorize Stage 3. The owner must decide whether to direct the required corrections or keep Stage 2 pending.
