"""Application error types and the shared JSON error contract."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for errors that are safe to return to an API client."""

    status_code: int = 400
    code: str = "bad_request"

    def __init__(self, message: str, *, details: Any | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class ScanTargetError(AppError):
    """The requested scan target is invalid or outside the allowed roots."""

    status_code = 400
    code = "invalid_scan_target"


class ScanNotFoundError(AppError):
    status_code = 404
    code = "scan_not_found"


class UnsupportedReportFormatError(AppError):
    status_code = 400
    code = "unsupported_report_format"


class ScanExecutionError(AppError):
    """The scan started but failed while running."""

    status_code = 500
    code = "scan_failed"


class DuplicateScanError(AppError):
    """A scan for the same target is already queued or running."""

    status_code = 409
    code = "duplicate_scan"


class ScanNotCancellableError(AppError):
    """The scan already finished and cannot be cancelled."""

    status_code = 409
    code = "scan_not_cancellable"


class AuthenticationRequiredError(AppError):
    status_code = 401
    code = "authentication_required"


class InvalidCredentialsError(AppError):
    status_code = 401
    code = "invalid_credentials"


class InvalidTokenError(AppError):
    status_code = 401
    code = "invalid_token"


class CSRFInvalidError(AppError):
    status_code = 403
    code = "csrf_invalid"


class SessionRevokedError(AppError):
    status_code = 401
    code = "session_revoked"


class EmailAlreadyRegisteredError(AppError):
    status_code = 409
    code = "email_already_registered"


class RegistrationDisabledError(AppError):
    status_code = 403
    code = "registration_disabled"


class TooManyAttemptsError(AppError):
    status_code = 429
    code = "too_many_attempts"


class WeakPasswordError(AppError):
    status_code = 422
    code = "weak_password"


class LocalScanDisabledError(AppError):
    status_code = 403
    code = "local_scan_disabled"


class UploadError(AppError):
    """The uploaded archive is invalid, unsafe or too large."""

    status_code = 400
    code = "upload_failed"


class RemediationNotFoundError(AppError):
    status_code = 404
    code = "remediation_not_found"


class RemediationFindingNotFoundError(AppError):
    status_code = 404
    code = "finding_not_found"


class FindingNotDismissibleError(AppError):
    status_code = 409
    code = "finding_not_dismissible"


class LinkInvalidError(AppError):
    """A link from an email is wrong, used or too old."""

    status_code = 400
    code = "link_invalid"


class EmailDisabledError(AppError):
    status_code = 503
    code = "email_disabled"


class DuplicateRemediationError(AppError):
    """A remediation was already proposed for this finding."""

    status_code = 409
    code = "duplicate_remediation"


class RemediationStateError(AppError):
    """The requested transition is not allowed in the current state."""

    status_code = 409
    code = "invalid_remediation_state"


class RemediationError(AppError):
    """The remediation could not be prepared or applied safely."""

    status_code = 400
    code = "remediation_error"


class ProjectNotFoundError(AppError):
    status_code = 404
    code = "project_not_found"


class ProjectNotScannableError(AppError):
    status_code = 400
    code = "project_not_scannable"


class ProjectScanActiveError(AppError):
    """A scan of this project is queued or running, so files must not move."""

    status_code = 409
    code = "project_scan_in_progress"


class NoBaselineScanError(AppError):
    """No earlier completed scan is available for comparison."""

    status_code = 409
    code = "no_baseline_scan"


class ComparisonUnavailableError(AppError):
    """The two scans cannot be compared, or one of them is incomplete."""

    status_code = 409
    code = "comparison_unavailable"


class GitHubDisabledError(AppError):
    status_code = 503
    code = "github_disabled"


class GitHubImportError(AppError):
    """The repository could not be downloaded or extracted safely."""

    status_code = 400
    code = "github_import_failed"


class GitHubRepositoryNotFoundError(AppError):
    status_code = 404
    code = "github_repository_not_found"


def error_body(
    code: str,
    message: str,
    *,
    request_id: str | None = None,
    details: Any | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        payload["details"] = details
    payload["requestId"] = request_id
    return {"error": payload}
