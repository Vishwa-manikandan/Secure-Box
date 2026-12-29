# SECUREBOX PHASE 0E — STAGE 2 INDEPENDENT SECURITY REVIEW RECHECK

**Repository:** `C:\Users\Vishwa\.config\freebuff-desktop\local-projects\d18f9d22-4aec-47e9-a753-d5a94df1bef2\repo`
**Review date:** 2026-12-07
**Review type:** Post-correction and final-hardening re-review of the Stage 2 auth primitives
**Reviewed commit:** `4c66e965ca9c69fea93573ea35e45aa9bd22d43d` (`main`); Stage 2 files remain uncommitted working-tree changes
**Prior review:** `docs/PHASE_0E_STAGE_2_INDEPENDENT_SECURITY_REVIEW.md` — recommendation **C**
**Current Stage 2 status:** **PENDING OWNER REVIEW — NOT PASS**

## 1. Executive summary

The bounded correction closes the three blockers from the prior independent review:

- **HIGH-01 — CLOSED.** Rotation and both revocation helpers now use session-first, token-second locking. A PostgreSQL logout-versus-refresh race passes without a deadlock, and the test verifies that the full token family is revoked.
- **MEDIUM-01 — CLOSED.** Terminal rejection revocations no longer commit through the caller's session. The caller's transaction is rolled back, revocation is committed in a separate `Session`, and only then is the stable exception raised. The unrelated-write regression test confirms caller-owned pending work is not committed.
- **MEDIUM-02 — CLOSED.** The PostgreSQL positive test observes a real lock wait in `pg_stat_activity` before releasing the winner. A committed negative control removes `FOR UPDATE` and demonstrates the race. The logout-versus-refresh test is now an additional independent race.

No new HIGH or MEDIUM finding was identified in the corrected code. The final hardening also closes the three prior LOW findings:

- **LOW-01 — CLOSED.** Production requires an absolute HTTPS `github_api_base`; development/test HTTP remains available for local mocks.
- **LOW-02 — CLOSED.** Production enforces TTL ceilings and a password floor, and `validate_password_strength()` now reads `settings.password_min_length`.
- **LOW-03 — CLOSED.** `revoke_session()` and `revoke_refresh_family()` require an explicit `commit` argument, with tests for both durable and caller-owned rollback behavior.

**Recommendation: A. CORRECTIONS VERIFIED — OWNER REVIEW REQUIRED.** Stage 2 is no longer blocked by any HIGH, MEDIUM, or LOW finding from this review. It remains **PENDING OWNER REVIEW — NOT PASS** until the owner decides, and Stage 3 remains unauthorized.

## 2. Scope and method

The re-review covered only:

- `apps/backend/app/core/auth.py`
- `apps/backend/app/core/config.py`
- `apps/backend/app/core/security.py`
- `apps/backend/tests/test_auth_core.py`
- `apps/backend/tests/test_auth_postgres.py`
- `apps/backend/tests/test_security_config.py`
- `apps/backend/pyproject.toml`
- the three Stage 2 documentation files

It did not review or change auth endpoints, frontend code, project CRUD, migrations, deployment, or Stage 3 behavior. No Git write was performed.

Method:

1. Read the corrected lock acquisition and terminal-revocation paths.
2. Run the focused SQLite auth tests and the PostgreSQL race tests against PostgreSQL 16.
3. Run the full SQLite and PostgreSQL backend suites and the original 75-test baseline.
4. Run targeted Ruff formatting/checking and mypy.
5. Re-read the prior findings and map each required correction to code and test evidence.
6. Repeat the independent deadlock and unrelated-write diagnostics against the corrected behavior.
7. Re-check the final LOW hardening for production URL policy, TTL/password policy, password wiring, and direct-revocation transaction ownership.

The prior review and this re-review were produced by the same assistant that implemented the correction. That is a limitation on independence: this is a repeat review with direct evidence, not a separate human assessor. The owner's review is still required.

## 3. HIGH-01 — lock-order inversion

**Prior finding:** rotation locked token then session, while `revoke_session()` locked session then tokens. A controlled PostgreSQL diagnostic produced `DeadlockDetected`.

**Correction:**

- `rotate_refresh_token()` performs an unlocked initial token lookup only to obtain the token and session IDs. It then locks the **session** row, then re-reads and locks the **token** row.
- `revoke_session()` locks the **session** row, then its tokens in `id` order.
- `revoke_refresh_family()` reads the family IDs, locks the affected sessions in sorted order, then re-reads and locks family tokens in `id` order.
- Post-lock token and session reads use `populate_existing=True`, preventing a pre-lock ORM instance from hiding a concurrent `used_at`, `revoked_at`, or replacement update.

The order is therefore session-first, then token rows, in every Stage 2 helper that takes both locks. Family revocation takes multiple sessions in sorted order, so two family revocations cannot invert each other.

**Evidence:**

- `test_postgres_revoke_and_rotate_do_not_deadlock` starts logout and rotation behind a barrier against the same session/token.
- Both threads finish; no deadlock is raised.
- The test now calls `_assert_family_revoked()`, so a rotation replacement that escaped revocation fails the test.
- The full PostgreSQL suite passes.

**Residual risk:** external future code that locks these tables in a different order could reintroduce a deadlock. Stage 3 must not introduce a second lock order. This is a documented integration constraint, not an open Stage 2 blocker.

**Status: CLOSED.**

## 4. MEDIUM-01 — terminal revocation and caller transaction ownership

**Prior finding:** the reuse path called `db.commit()` on the caller's session, committing unrelated caller-owned pending writes.

**Correction:**

- `_run_terminal_revocation()` captures the caller's bind, rolls back the caller's transaction, opens a separate `Session`, runs the revocation callback, commits it, closes it, and only then raises.
- Reuse, expired-token, and inactive-session terminal paths all use this helper.
- The successful rotation path remains flushed for the caller to commit; it does not commit inside the helper.

**Evidence:**

- `test_reuse_revocation_does_not_commit_unrelated_work` adds a pending unrelated `User` in the caller session, triggers reuse, catches `SessionRevokedError`, and verifies from a fresh session that the unrelated user was not persisted while the revocation is durable.
- The existing SQLite rollback-path reuse test still passes.
- The PostgreSQL reuse test verifies family/session revocation after the race.
- An independent diagnostic that previously observed the unrelated row being committed now observes it absent.

**Residual risk:** a terminal rejection deliberately rolls back the caller's transaction. Stage 3 code must not expect pending caller objects to survive that exception. Direct `revoke_session()`/`revoke_refresh_family()` calls now require an explicit `commit` argument; LOW-03 is closed.

**Status: CLOSED.**

## 5. MEDIUM-02 — deterministic concurrency evidence

**Prior finding:** the PostgreSQL test used timing and did not prove the contender waited; the earlier negative control was a manual experiment.

**Correction:**

- `_wait_for_blocked_token_query()` polls `pg_stat_activity` for an active backend with `wait_event_type = 'Lock'` and a query touching `auth_refresh_tokens` or `auth_sessions`.
- The positive race asserts that a waiter exists **before** the winning transaction exits its context and commits.
- `test_postgres_negative_control_without_row_lock_is_reproducible` monkeypatches `Select.with_for_update` to a no-op and expects a successful contender rotation, making the control repeatable in the suite.
- A separate logout-versus-rotation test exercises the HIGH-01 path.

The positive test is ordered by an observed database wait, not by an assumed sleep. Polling remains bounded by an 8-second timeout and fails with a clear assertion if no waiter appears. The negative control is reproducible, but it is a test-local monkeypatch of the lock clause; it does not simulate a database that cannot take row locks.

**Evidence:**

- PostgreSQL: 114 passed.
- SQLite: 111 passed, 3 skipped (the PostgreSQL-only tests).
- Original baseline: 75 passed.

**Status: CLOSED.**

## 6. New or remaining findings

### LOW-01 — plaintext `github_api_base` in production (CLOSED)

Production now requires an absolute HTTPS URL with a hostname; development/test may still use HTTP for local mocks. `test_production_rejects_unsafe_settings` covers HTTP rejection, and `test_production_accepts_https_github_api_base` plus `test_non_production_allows_http_github_api_base` cover the allowed cases.

### LOW-02 — production policy ranges (CLOSED)

Production rejects `access_token_ttl_seconds > 900`, `refresh_token_ttl_seconds > 604800`, `csrf_token_ttl_seconds > 604800`, and `password_min_length < 12`. Stricter values remain valid. `validate_password_strength()` now requires `settings` and reads `settings.password_min_length`; the test uses a 14-character configured policy to prove the wiring.

### LOW-03 — direct revocation commit contract (CLOSED)

`revoke_session()` and `revoke_refresh_family()` now require a keyword-only `commit: bool`. `commit=True` commits and is verified to survive a caller rollback; `commit=False` flushes and is verified to roll back with the caller. Both session and family paths have dedicated tests. Terminal revocation callbacks pass `commit=False` because the dedicated session owns the commit.

### No new HIGH or MEDIUM finding

The re-review found no new high/medium defect in the corrected paths. One stale-identity-map defect was found **during** the correction and fixed before the final gate: re-reading a token after taking the session lock could return the pre-lock ORM instance without refreshing `used_at`, allowing a second rotation. All post-lock token/session reads now use `populate_existing=True`, and the positive race test exercises the sequential-rotation case.

## 7. Verification evidence

All commands were run from `repo/apps/backend`.

| Gate | Command | Result |
|---|---|---|
| Targeted formatting | `python -m ruff format` on the six touched Python files | **PASS** — 6 files unchanged |
| Targeted format check | `python -m ruff format --check` on the same files | **PASS** — 6 files already formatted |
| Ruff | `python -m ruff check app tests` | **PASS** |
| mypy | `.venv/Scripts/python.exe -m mypy` | **PASS** — 34 source files |
| Full suite, PostgreSQL | `SECUREBOX_TEST_POSTGRES_URL=... .venv/Scripts/python.exe -m pytest -o addopts='' -q` | **PASS** — 114 passed, 6 warnings, 29.70s |
| Full suite, SQLite-only | `.venv/Scripts/python.exe -m pytest -o addopts='' -q` | **PASS** — 111 passed, 3 skipped, 6 warnings, 7.07s |
| Original baseline | Same suite excluding the three Stage 2 test files | **PASS** — 75 passed, 6 warnings, 5.62s |
| Repository-wide format | `python -m ruff format --check .` | **Pre-existing caveat** — `app/services/reports.py` and `tests/test_reports.py` would be reformatted |

The PostgreSQL tests ran against a disposable `postgres:16-alpine` container on `127.0.0.1:55432`. No application deployment or production database was touched.

## 8. Stage 2 scope compliance

- No Stage 3 route, dependency, service, schema, or frontend change was made.
- No project CRUD, ownership, scan integration, or deployment change was made.
- No migration was added or altered.
- No commit, push, merge, branch change, reset, or stash occurred.
- Stage 2 remains **PENDING OWNER REVIEW — NOT PASS**.

## 9. Recommendation

**A. CORRECTIONS VERIFIED — OWNER REVIEW REQUIRED**

The corrected auth primitives close HIGH-01, MEDIUM-01, and MEDIUM-02, and the final hardening closes LOW-01, LOW-02, and LOW-03 with code-level and PostgreSQL-observed evidence. No open finding from this review remains.

Conditions:

1. The owner must explicitly accept the Stage 2 transaction/lock contract before Stage 2 is marked PASS.
2. Stage 3 must preserve session-first locking and must not add a competing lock order.
3. Stage 3 must commit successful rotations and call direct logout/family revocation with `commit=True`.
4. No Stage 3 work starts without separate explicit authorization.

This recommendation does not mark Stage 2 PASS, does not accept Stage 2 on the owner's behalf, and does not authorize Stage 3.
