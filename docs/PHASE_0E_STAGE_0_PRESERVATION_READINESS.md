# SECUREBOX PHASE 0E — STAGE 0 PRESERVATION AND MIGRATION READINESS

**Date:** 2026-11-10
**Stage:** Stage 0 — Preservation and migration readiness
**Status:** **PASS** for preservation/readiness; **Stage 1 NOT AUTHORIZED**
**Canonical checkout:** `repo/` on `main`
**Canonical HEAD:** `4c66e965ca9c69fea93573ea35e45aa9bd22d43d`
**Recovery reference:** `recovery-phase1-backend/` on `recovery/phase1-backend` at `49aced311f528397e3bf550f4ce3014d1af141c7`

## 1. Outcome

Stage 0 established a recoverable snapshot of the canonical implementation before structural migration:

| Gate | Status | Evidence |
|---|---|---|
| Canonical working tree preserved | **PASS** | Verified archive and SHA-256 manifest |
| Archive extracts cleanly | **PASS** | 148/148 files extracted and hash-verified |
| Restore drill | **PASS** | Restored source passed Ruff, mypy (32 files), and 70 tests |
| `0002` reversibility reviewed | **PASS WITH CONDITIONS** | Additive schema + documented downgrade/backup requirements |
| Legacy scan backfill reviewed | **PASS WITH CONDITIONS** | Inactive legacy owner and project grouping defined; execution not tested |
| Auth/ownership regression coverage reviewed | **PASS WITH CONDITIONS** | Test matrix defined; implementation not started |
| `0002` migration executed | **NOT RUN** | No database changes authorized |
| Stage 1 authorized | **BLOCKED** | Separate owner authorization required |

Stage 0 does not authorize Stage 1. No implementation, migration, branch, commit, push, merge, reset, stash, or repository cleanup operation was performed.

## 2. Preservation checkpoint

### 2.1 Archive

| Item | Value |
|---|---|
| Archive | `preservation/securebox-pre-stage1-20261110T105403Z.tar.gz` |
| Archive SHA-256 | `17fdc1226c13ac986b1ce3d4f8ef28cfa21ac04d3f6a9e921156d910cdd96eec` |
| Manifest | `preservation/securebox-pre-stage1-20261110T105403Z.sha256` |
| File list | `preservation/securebox-pre-stage1-20261110T105403Z.files.txt` |
| Included files | 148 |
| Verified files | 148/148 |
| Archive size | 232 KiB |
| Integrity result | **PASS** |
| External archive | `C:\Users\Vishwa\Securebox-Preservation\securebox-pre-stage1-20261110T105403Z.tar.gz` |
| External verification | **PASS** — byte-identical copy, checksum valid, 148/148 manifest files |

The archive contains the canonical source, tests, migrations, documentation, CI definitions, Docker configuration, dependency manifests, and environment example. Selected checks passed for:

- `repo/apps/backend/app/db/models.py`
- `repo/apps/frontend/src/lib/api.ts`
- `repo/apps/backend/tests/test_scans_api.py`
- `repo/docs/PHASE_0E_MIGRATION_IMPLEMENTATION_PLAN.md`

**Restore drill (2026-11-10T105850Z): PASS.** The archive was extracted into an isolated directory; all 148 checksums matched. From the restored backend source, Ruff passed, mypy passed on 32 source files, and all 70 tests passed. The frontend build was not rerun from the restored tree because dependency directories are excluded; source integrity is covered by the manifest.

**Storage location:** The durable copy is stored outside the workspace at `C:\Users\Vishwa\Securebox-Preservation\`. It contains the archive, external checksum, manifest, file list, restore instructions, and metadata. The workspace copy at `preservation/` remains as a local convenience copy. The external copy was confirmed byte-identical and re-verified by extraction and checksum.

### 2.2 Exclusions

The archive intentionally excludes regenerable or local-only content:

- `repo/.git/`
- `repo/apps/backend/.venv/`
- `repo/apps/frontend/node_modules/`
- `repo/apps/frontend/.next/`
- `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`
- `playwright-report/`, `test-results/`
- local `*.db`, `*.sqlite`, `*.sqlite3`, and `*.log` files

The canonical Git history remains in `repo/.git` and was not modified. The recovery worktree was read for status/HEAD only and was not archived or changed.

### 2.3 Current state recorded

| Item | Value |
|---|---|
| Branch | `main` |
| HEAD | `4c66e965ca9c69fea93573ea35e45aa9bd22d43d` |
| Canonical status entries | 13 |
| Recovery HEAD | `49aced311f528397e3bf550f4ce3014d1af141c7` |
| Recovery status entries | 56 |

The 13 canonical entries remain the pre-existing `README.md` modification and untracked root, `apps/`, `docs/`, `infra/`, and workflow/config files. No Git state was changed to create the archive.

### 2.4 Restore procedure

Restore into a separate directory first; do not overwrite the canonical tree without explicit approval:

```bash
WORKSPACE=/c/Users/Vishwa/.config/freebuff-desktop/local-projects/d18f9d22-4aec-47e9-a753-d5a94df1bef2
ARCHIVE="$WORKSPACE/preservation/securebox-pre-stage1-20261110T105403Z.tar.gz"
MANIFEST="$WORKSPACE/preservation/securebox-pre-stage1-20261110T105403Z.sha256"
RESTORE=/tmp/securebox-stage0-restore

mkdir -p "$RESTORE"
tar -xzf "$ARCHIVE" -C "$RESTORE"
(cd "$RESTORE" && sha256sum -c "$MANIFEST")
```

The archive stores paths rooted at `repo/`, so the restore produces `$RESTORE/repo/...`. The Git directory and local environments are not in the archive; restore those from the existing checkout or recreate the environment after restoring source.

## 3. Readiness review

### 3.1 Can migration `0002` be reversed without losing existing data?

**Verdict: PASS WITH CONDITIONS.**

The planned `0002` is additive:

- New tables: users, auth sessions, refresh tokens, projects, GitHub integrations.
- Existing `scans` gains nullable `project_id` and `scan_type`.
- Existing `findings` is unchanged.
- Existing scan UUIDs and finding rows are not rewritten.
- Downgrade drops only the new tables/indexes/columns; it must not drop `scans` or `findings`.

Conditions before execution:

1. Back up the database before upgrade; downgrade is not a substitute for a backup.
2. Test upgrade from `0001` with real scan/finding rows.
3. Test downgrade to `0001` and re-upgrade.
4. Use SQLite batch operations for the foreign-key/column changes and verify PostgreSQL-compatible DDL.
5. Treat auth/session/GitHub data as intentionally discarded by downgrade; do not promise recovery of credentials or ownership state from a downgrade.
6. Never run downgrade against production without a tested restore path.

The design is reversible for existing scans/findings; it is not a full data-preservation guarantee for newly introduced auth, project, or GitHub metadata.

### 3.2 Can legacy scans be backfilled safely?

**Verdict: PASS WITH CONDITIONS.**

The planned backfill:

- Creates an inactive `legacy` user with an unusable password hash and no login path.
- Groups existing scans by normalized target.
- Creates one local project per target for that legacy owner.
- Sets `project_id` on every legacy scan.
- Creates no legacy user when the database has no scans.
- Keeps legacy rows invisible to new authenticated users.

Conditions before execution:

1. Define normalization without resolving paths that may no longer exist. Use the stored target string plus a deterministic local-path normalization; do not call `realpath()` during migration.
2. Preserve the existing `target` and `target_name`; derive a safe display name without exposing absolute paths in responses or reports.
3. Test empty database, existing scans, duplicate targets, single-file targets, missing targets, and null/empty legacy values.
4. Enforce one project per `(owner_id, repository_path)` and make backfill idempotent.
5. Confirm no raw secret evidence is copied into project names or metadata.
6. Keep the legacy owner inactive; never create a shared/anonymous owner for migrated rows.

This is a safe design direction, but the exact normalization and test matrix must be implemented and verified in Stage 1.

### 3.3 Do authentication and ownership tests prevent regressions throughout migration?

**Verdict: PASS WITH CONDITIONS.**

The plan requires:

- Production mode rejects `auth_required=false`.
- Test mode may use an explicit unauthenticated fixture, but production auth tests remain mandatory.
- Login, refresh rotation, CSRF, logout, and password-change revocation are tested end to end.
- Access JWTs are checked against the active session on every request.
- Cross-user 404 coverage exists for projects, scans, findings, reports, SARIF, and GitHub connections.
- Reports and SARIF run the same ownership check as their canonical scan route.
- Target-adapter scans cannot bypass project ownership.
- The original 70 tests remain a floor; new tests are additive.

Conditions before Stage 1 is accepted:

1. Add a production-settings test that fails if auth can be disabled or cookies can be insecure.
2. Add a test-only unauthenticated fixture without weakening production behavior.
3. Add two-account isolation tests before any route is exposed to the frontend.
4. Add logout/revocation tests before treating cookie auth as complete.
5. Add report/SARIF alias ownership tests before the compatibility alias is enabled.
6. Keep the existing 70 tests passing after every stage.

No auth or ownership implementation exists yet; these are readiness conditions, not completed tests.

## 4. Stage 0 gate

| Item | Status |
|---|---|
| Preservation archive | **PASS** |
| Archive integrity and restore verification | **PASS** |
| External archive copy | **PASS** — `C:\Users\Vishwa\Securebox-Preservation` |
| Restore drill | **PASS** — Ruff, mypy, and 70 tests from restored source |
| Reversibility design review | **PASS WITH CONDITIONS** |
| Legacy backfill design review | **PASS WITH CONDITIONS** |
| Auth/ownership regression review | **PASS WITH CONDITIONS** |
| Migration `0002` execution | **NOT RUN** |
| Stage 1 authorization | **BLOCKED** |
| Overall Stage 0 readiness | **PASS — implementation still blocked** |

## 5. Stage 1 entry conditions

Stage 1 may begin only after:

- The owner explicitly authorizes Stage 1.
- The archive and checksum remain available and unchanged.
- **Confirmed:** the external archive copy exists at `C:\Users\Vishwa\Securebox-Preservation` and matches the canonical checksum.
- The target database is backed up.
- The test database is separate from any production data.
- The first change is limited to `0002`, model/schema updates, and migration tests.
- The original 70 tests, Ruff, mypy, frontend typecheck/build, and migration up/down/re-upgrade gates pass.

No Stage 1 schema or code change has started.
