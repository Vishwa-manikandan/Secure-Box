# Security Policy

## Supported versions

Securebox is pre-1.0. Security fixes are applied to the `main` branch only.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub Security Advisories:

<https://github.com/Vishwa-manikandan/Secure-Box/security/advisories/new>

Include the affected endpoint or module, reproduction steps, impact, and any suggested
mitigation. Do not include real credentials in the report. You can expect an initial response
within a few business days; this is a volunteer project, so no formal SLA is offered.

Please do not open a public issue, pull request or discussion for an undisclosed
vulnerability.

## Security model

Securebox is a local-first developer tool. The trust boundary is the API process:

- **Read-only scanning.** Repository files are read as bytes and analyzed with regular
  expressions. Code is never imported, executed, built or run through a shell.
- **Containment.** A scan target is resolved with `realpath` and compared (case-normalized)
  against every configured scan root. `..`, absolute paths outside the roots and symlink
  escapes are rejected before discovery.
- **Redaction.** Secret matches are masked before persistence. The raw value is not stored,
  logged or returned by any endpoint. Snippets are additionally bounded in length.
- **Bounded work.** File size, file count, finding count and wall-clock limits prevent
  resource exhaustion. Skipped files are reported with reasons; nothing is silently ignored.
- **Configuration guards.** Production startup rejects SQLite, wildcard CORS and a missing or
  short `SECUREBOX_SECRET_KEY`.
- **Transport and headers.** Mutating requests accept JSON only; responses are `no-store` and
  carry `nosniff`, `no-referrer`, frame-deny and no-permissions headers.

## Known limitations

- There is no authentication or multi-tenancy yet. Do not expose the API to untrusted users.
- Detection is pattern-based. It is intentionally conservative but can produce false
  positives and will miss logic flaws, taint flows and business-logic issues. AI review is a
  later phase and is not implemented.
- The SQLite default is for local development. Use PostgreSQL and a properly sized disk for
  shared deployments.
- Scan roots are an operator decision. Grant the narrowest directory that covers the
  repositories you intend to scan, and keep the mount read-only in containers.

## Operator hardening

- Set `SECUREBOX_ENVIRONMENT=production`, a unique `SECUREBOX_SECRET_KEY` of at least 32
  characters, an explicit `SECUREBOX_CORS_ORIGINS` list and a PostgreSQL URL.
- Run behind TLS termination with authentication in front of the API.
- Mount scanned repositories read-only (the Compose file does this by default).
- Keep the API container non-root (the provided image does) and apply updates promptly.
