# Phase 1B — Real Report Generation Report

**Date:** 2026-11-05 (execution in local workspace)  
**Repository:** `Vishwa-manikandan/Secure-Box` (workspace copy under `repo/`)  
**Scope:** Replace static/implicit report behavior with real report generation from persisted `Scan` and `Finding` records. Frontend and Docker work intentionally **not started**.

## Objective

Implement real report generation supporting **JSON**, **Markdown**, and **SARIF 2.1.0**, generated only from persisted database records, with defense-in-depth secret sanitization and accurate status/coverage representation.

## Changed Files

| File | Change |
|---|---|
| `repo/apps/backend/app/services/reports.py` | **New.** Unified report generator: `generate_json_report`, `generate_markdown_report`, `generate_sarif_report`, `render_report`, and `validate_sarif_structure`. Re-sanitizes all serialized string fields via `core.logging.redact_text`; never trusts stored evidence without sanitization. |
| `repo/apps/backend/app/services/sarif.py` | Replaced implementation with a compatibility wrapper delegating to `services.reports.generate_sarif_report` (preserves `to_sarif` contract). |
| `repo/apps/backend/app/api/routes/reports.py` | **New.** `GET /api/v1/scans/{scan_id}/report?format=json|markdown|sarif|md` using persisted scans only; explicit format allowlist; correct status codes/content types/filenames. |
| `repo/apps/backend/app/api/routes/scans.py` | Existing `GET /api/v1/scans/{scan_id}/sarif` now uses unified `render_report(..., "sarif")` to ensure real generation + re-sanitization while preserving route/content-type/attachment contract. |
| `repo/apps/backend/app/api/router.py` | Registered `reports` router. |
| `repo/apps/backend/app/core/errors.py` | Added `UnsupportedReportFormatError` (`400`, `unsupported_report_format`). |
| `repo/apps/backend/tests/test_reports.py` | **New.** Integration tests for JSON/Markdown/SARIF generation, SARIF structural validity, secret masking across formats, masking idempotence, untrusted DB evidence re-sanitization, empty findings, failed scans, incomplete/partial scans, unknown scan IDs, unsupported formats, filenames/content types, and persisted-only behavior. |

## Architecture / Contract Notes

- The spec referenced paths like `backend/app/api/v1/reports.py` and `backend/app/services/reports/generator.py`; this repository uses `apps/backend/app/api/routes/*` and `apps/backend/app/services/*`. Implementation follows the **existing** layout and preserves existing contracts.
- **Preserved contracts:** `POST/GET /api/v1/scans`, `GET /api/v1/scans/{id}`, `GET /api/v1/scans/{id}/sarif` (still returns `application/sarif+json` attachment; now generated/sanitized through the unified generator).
- **New report route:** `GET /api/v1/scans/{scan_id}/report?format=...` (`json` default; supports `json`, `markdown`, `md`, `sarif`). This provides real generated reports in all required formats.
- Reports are generated from the persisted `Scan` loaded via `ScanService(...).get(scan_id)` (DB-backed). Unknown IDs return `404 scan_not_found`. Unsupported formats return `400 unsupported_report_format` with supported-format details.

## API Response Evidence (runtime, sanitized)

Evidence captured by creating a real scan through the API against a temporary repository containing seeded secret-like strings, then requesting reports. Raw seeded values (`AKIAIOSFODNN7EXAMPLE`, `Zx9!kLm2#Qp7Rt4v`) were **not present** in any report body.

| Request | Status | Content-Type | Content-Disposition | Result |
|---|---:|---|---|---|
| `GET /api/v1/scans/{id}/report?format=json` | 200 | `application/json; charset=utf-8` | `attachment; filename="securebox-{id}.json"` | Real JSON report from persisted scan; sanitized evidence |
| `GET /api/v1/scans/{id}/report?format=markdown` | 200 | `text/markdown; charset=utf-8` | `attachment; filename="securebox-{id}.md"` | Real Markdown report with executive summary, metadata, severity breakdown, coverage/limitations, findings, remediation |
| `GET /api/v1/scans/{id}/report?format=sarif` | 200 | `application/sarif+json` | `attachment; filename="securebox-{id}.sarif"` | Real SARIF 2.1.0 document; `executionSuccessful=true` for completed scan |
| `GET /api/v1/scans/{id}/sarif` (existing route) | 200 | `application/sarif+json` | attachment | Contract preserved; generated content |
| `GET /api/v1/scans/{id}/report?format=xml` | 400 | JSON error | n/a | `{"error":{"code":"unsupported_report_format",...}}` |
| `GET /api/v1/scans/missing/report?format=json` | 404 | JSON error | n/a | `{"error":{"code":"scan_not_found",...}}` |

## Example Sanitized Outputs (excerpts)

### JSON (excerpt)
```json
{
  "scan_id": "…",
  "status": "completed",
  "total": 4,
  "first_finding": {
    "rule_id": "SECRET-AWS-ACCESS-KEY",
    "severity": "critical",
    "file": "app.py",
    "line": 1,
    "column": 22,
    "evidence": {
      "snippet": "AWS_ACCESS_KEY_ID = '[REDACTED]'"
    },
    "remediation": "Revoke the key in IAM, purge it from history and load it from a secret store."
  }
}
```

### Markdown (excerpt)
```markdown
# Securebox Scan Report

## Executive Summary

- **Scan ID:** …
- **Status:** completed
- **Total findings:** 4
- **Completed successfully:** yes

## Scan Metadata
...

## Severity Breakdown
| Severity | Count |
...

## Coverage and Limitations
...

## Findings
### 1. [critical] AWS access key ID (SECRET-AWS-ACCESS-KEY)
- **Location:** `app.py:1:22`
**Sanitized Evidence**
```text
AWS_ACCESS_KEY_ID = '[REDACTED]'
```
**Recommended Remediation**
...
```

### SARIF (excerpt)
```json
{
  "version": "2.1.0",
  "runs": [{
    "tool": {"driver": {"name": "Securebox", "rules": [ ... ]}},
    "invocations": [{"executionSuccessful": true, "properties": {"scanStatus": "completed"}}],
    "results": [{
      "ruleId": "SECRET-AWS-ACCESS-KEY",
      "level": "error",
      "message": {"text": "AWS access key ID in app.py"},
      "locations": [{"physicalLocation": {"artifactLocation": {"uri": "app.py"}, "region": {"startLine": 1, "startColumn": 22, "snippet": {"text": "AWS_ACCESS_KEY_ID = '[REDACTED]'"}}}}]
    }],
    "properties": {"scanStatus": "completed", "isComplete": true}
  }]
}
```

## Security Checks

- **Defense-in-depth sanitization:** All serialized string fields pass through `redact_text` (core logging redaction patterns) before JSON/Markdown/SARIF output. Stored snippets/evidence are not trusted.
- **Re-sanitization verified:** Tests inject unmasked secret-like evidence into persisted findings and confirm no raw secret appears in JSON/Markdown/SARIF responses.
- **Masking idempotence:** Already-masked `[REDACTED]` evidence remains stable across repeated report generation.
- **No fabricated findings:** Reports load scans by ID through persisted records; unknown IDs rejected.
- **Format allowlist:** Only `json`, `markdown`/`md`, `sarif` accepted.
- **Filenames:** Derived from scan ID only (`securebox-{scan_id}.*`), no internal filesystem paths.
- **Accurate status representation:** Failed/incomplete (`partial`) scans render as incomplete; SARIF `invocations[].executionSuccessful` is `false` for non-completed scans and `scanStatus` is recorded.

## Test Results

Commands run from `repo/apps/backend` using the project venv:

```text
.venv/Scripts/python.exe -m pytest tests/test_reports.py tests/test_sarif.py tests/test_scans_api.py
26 passed in 2.23s

.venv/Scripts/python.exe -m pytest
70 passed in 2.82s

.venv/Scripts/python.exe -m compileall -q app tests
(exit 0)
```

New report test coverage includes: JSON report matching persisted scan, Markdown required sections, SARIF structure/validity and scan match, existing SARIF route contract, secret masking across all formats, masking idempotence, untrusted DB evidence re-sanitization, empty findings, failed scan accuracy, incomplete/partial status representation, unknown scan ID rejection (all formats + SARIF route), unsupported format rejection, filenames/content types, and persisted-only generation.

## Status

| Check | Status | Notes |
|---|---|---|
| JSON report generation from persisted records | **PASS** | Includes scan metadata, status/timestamps, coverage/summary, findings (severity/rule/file/line), sanitized evidence, scanner engines. |
| Markdown report generation from persisted records | **PASS** | Executive summary, metadata, severity breakdown, coverage/limitations, findings/descriptions/locations/remediation. |
| SARIF 2.1.0 report generation | **PASS** | Tool/driver metadata, rules, results, severity levels, artifact locations, physical line/column, sanitized snippets/evidence. |
| SARIF schema/structural validity | **PASS (structural)** | Validated with `validate_sarif_structure` (required 2.1.0 shape: version, runs, driver name/rules, results, ruleId, message.text, locations/physicalLocation/artifactLocation.uri, region.startLine when present). Full JSON Schema validation via `jsonschema` was **NOT RUN** because `jsonschema` is not installed in the environment; no dependency added without approval. |
| Secret masking across all formats | **PASS** | Raw seeded secrets absent from JSON/Markdown/SARIF; unmasked DB evidence re-sanitized. |
| Failed/incomplete scan representation | **PASS** | Failed and `partial` states represented as incomplete in JSON/Markdown/SARIF. |
| Unknown scan / unsupported format handling | **PASS** | 404 `scan_not_found`; 400 `unsupported_report_format`. |
| Correct content types and filenames | **PASS** | Verified for json/markdown/md/sarif and existing `/sarif` route. |
| Existing scan/SARIF integration tests | **PASS** | `test_sarif.py` and `test_scans_api.py` pass; full backend suite 70 passed. |
| Python compilation | **PASS** | `compileall -q app tests` exit 0. |
| Authentication/authorization on report routes | **NOT RUN / NOT IMPLEMENTED** | Inherits current API gap (scan/report endpoints have no auth). Must be addressed before production exposure. |
| Frontend report UI | **NOT RUN** | Out of scope for this milestone. |
| Docker/CI report checks | **NOT RUN** | Out of scope for this milestone. |

## Remaining Limitations

- **No auth/authorization:** Report endpoints are unauthenticated, consistent with current scan endpoints. Add authentication and project/scan ownership checks before production use.
- **Synchronous/report-on-read:** Reports are generated on request from persisted records (good for accuracy), but large scans may benefit from caching/pre-generation; not required now.
- **SARIF full-schema validation dependency:** Structural validator is in place; optional full-schema validation against the official SARIF 2.1.0 JSON Schema can be added if `jsonschema` is approved as a dependency.
- **Project model absent:** `project_id` is included as `null` in JSON metadata because the current schema has no project linkage; preserve/add linkage when project CRUD is implemented.
- **Secret detection quality:** Existing scanner over-match/false-positive concerns remain outside report-generation scope.
- **No `PARTIAL` enum in API contract yet:** Tests exercise `partial` status representation; a formal versioned API status model can be introduced in a controlled change.

## No Commit / No Push

No git commit or push was made, per instruction. Changes are in the local workspace only.