# SECUREBOX PHASE 0E — STAGE 1 SCHEMA VERIFICATION

**Date:** 2026-11-10
**Status:** **PASS**
**Authorization:** Stage 1 only
**Baseline preserved:** Stage 0 archive restored and verified
**Scope:** Models, reversible migration `0002`, legacy scan backfill, migration/model tests, and this verification report

## 1. Delivered

| File | Change |
|---|---|
| `apps/backend/app/db/models.py` | Added `User`, `AuthSession`, `AuthRefreshToken`, `Project`, and `GitHubIntegration`; added `Scan.project_id`, `Scan.scan_type`, and relationships |
| `apps/backend/app/db/session.py` | Enabled `PRAGMA foreign_keys=ON` for SQLite connections |
| `apps/backend/migrations/versions/0002_projects_auth_github.py` | Reversible schema migration and legacy scan ownership backfill |
| `apps/backend/tests/test_models.py` | Relationship, default, cascade, and metadata tests |
| `apps/backend/tests/test_migrations.py` | Empty upgrade, legacy backfill, downgrade/re-upgrade, unique constraint, and foreign-key tests |
| `docs/PHASE_0E_STAGE_1_SCHEMA_VERIFICATION.md` | This report |

`0001_initial.py`, API routes, schemas, scan services, authentication code, frontend code, deployment configuration, and Git state were not changed by Stage 1.

## 2. Schema result

- `users.username` and `users.email` are uniquely indexed; `email` remains nullable.
- `auth_sessions.user_id` and `auth_refresh_tokens.session_id` cascade from their parents.
- `auth_refresh_tokens.token_hash` is uniquely indexed; `family_id` is indexed.
- `projects` has the required owner relationship and unique `(owner_id, repository_path)` constraint.
- `scans.project_id` is nullable in this transitional stage, indexed, and cascades from `projects`.
- `scans.scan_type` is non-null with a default of `"full"`.
- `github_integrations` has the required owner relationship and unique `(owner_id, github_user_id)` constraint.
- Existing `Scan` and `Finding` fields, UUID scan identifiers, and foreign-key behavior remain intact.

`ScanService` still creates scans without `project_id`. That is intentional until the Stage 5 project-scan adapter; the nullable column keeps the existing target-based path working.

## 3. Migration and backfill result

### Empty database

`0002` upgrades to head without creating a synthetic legacy user or project.

### Existing `0001` database

The test database contained two scans with the same target and two findings. After upgrade:

- One inactive `legacy` user was created with an unusable password hash and no email.
- One local project was created for the shared target.
- Both scans received that project’s `project_id`.
- Both scans retained their UUID IDs and were assigned `scan_type = "full"`.
- Both findings remained present.

The backfill groups existing scans by the stored target string and does not read scan files or copy scan evidence into metadata. The historical target is retained in `projects.repository_path`; no new API exposes it in this stage.

### Downgrade and re-upgrade

Downgrade to `0001` removed `project_id`, `scan_type`, and all new tables. Both scans and both findings survived. Re-upgrade restored the schema, preserved both scans and findings, and left no scan with a null `project_id`.

### Constraints

The migrated schema has unique indexes for `users.username`, `users.email`, `auth_refresh_tokens.token_hash`, `projects(owner_id, repository_path)`, and `github_integrations(owner_id, github_user_id)`. The `scans.project_id` foreign key references `projects.id` with `ON DELETE CASCADE`; inserting a project with a nonexistent owner raises `sqlite3.IntegrityError` when SQLite foreign keys are enabled.

## 4. Verification results

| Gate | Result |
|---|---|
| `python -m ruff check app tests` | **PASS** |
| `python -m ruff format --check` on the five Stage 1 files | **PASS** |
| `.venv/Scripts/python.exe -m mypy` | **PASS** — 32 source files |
| `python -m pytest -o addopts='' -q` | **PASS** — 75 passed, 13 warnings, 6.02s |

The 75 tests are the original 70 tests plus five Stage 1 tests:

- `test_project_ownership_relationships_and_cascade`
- `test_new_tables_are_created_by_metadata`
- `test_empty_database_upgrades_to_head`
- `test_migrated_unique_constraints_and_foreign_keys`
- `test_legacy_backfill_and_reversible_downgrade`

The 13 warnings are dependency deprecations and the existing Alembic `path_separator` warning; none are test failures.

### Repository-wide formatting note

`python -m ruff format --check .` still reports two pre-existing unformatted files:

- `apps/backend/app/services/reports.py`
- `apps/backend/tests/test_reports.py`

Neither file was modified in Stage 1. All Stage 1 files pass the format check. This is recorded as pre-existing formatting drift, not a Stage 1 failure.

## 5. Scope confirmation

- No authentication endpoints, password/JWT/CSRF implementation, or session routes were added.
- No frontend files were changed; the Phase 0D frontend baseline remains the relevant frontend evidence.
- No Git commit, branch, push, merge, reset, or stash was performed.
- No deployment or production database operation was performed.
- The Stage 0 external archive remains the recovery checkpoint.

## 6. Rollback

The migration is reversible with `alembic downgrade 0001_initial`. Tests prove that scans and findings survive both downgrade and re-upgrade. For a real database, take a backup first, as required by the plan.

## 7. Remaining dependency

Stage 1 deliberately does not assign `project_id` to new scans. Project-centric scan creation, ownership enforcement, authentication, and GitHub integration remain later stages and are not authorized by this report. This report supersedes the Stage 0 “not authorized” checkpoint; the Stage 0 preservation report remains a historical snapshot.
