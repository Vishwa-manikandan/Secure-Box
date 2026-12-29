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

- **Read only.** Uploaded and imported code is read as bytes. It is never imported, built or run.
- **Private data.** Each project, scan and fix belongs to one account. Other accounts get "not
  found". Deleting an account deletes its stored code, scans and fixes.
- **Passwords.** Stored with PBKDF2. Repeated failures are blocked for a while, for each account.
- **Sessions.** HTTP-only cookies, short access tokens and single-use refresh tokens. Changes need a
  CSRF token and the right origin.
- **GitHub tokens.** Stored encrypted and never returned. Private repositories that only the
  server's token can read are hidden.
- **Uploads.** ZIP paths, links, sizes and file counts are checked before anything is written.
- **Redaction.** Secret values are masked before they are stored, logged or returned. A suggested
  patch never contains a line with a detected secret.
- **Limits.** File size, file count, findings and scan time are capped. Skipped files are listed.
- **Google Sheet.** Off unless the operator sets it up. It holds names, emails, dates and counts,
  never passwords, tokens, code or findings. Values are stored as plain text, so a name cannot run
  as a formula. The sign-up page tells people about it.
- **Package check.** Sends package names and versions to osv.dev, and nothing else. The operator can
  turn it off.
- **Email links.** Single use, stored as a hash, valid for one hour (password) or three days
  (address). The token is behind the "#" of the link, so servers never see it in an address. The
  answer to "forgot password" is the same for unknown addresses. A new password ends every session.
- **Start-up checks.** Production refuses SQLite, a missing secret key, plain HTTP, server-folder
  scans and test commands for uploaded code.

## Known limits

- The stored project copy holds the original code, including any secrets in it. Protect that disk.
- There is no second factor. People can use the app before they confirm their email address, and
  without a mail server addresses are not confirmed at all.
- Sign-in limits are kept in memory. They reset at a restart and do not span several API processes.
- Checks match patterns, so they can miss problems and raise false alarms.

## Operator checklist

- Follow "Put it online" in the [README](README.md).
- Keep the API off the public internet, behind the web app.
- Encrypt and back up the database and the project folder. Keep a copy of `.env.production` apart from them.
- If you use the Google Sheet, share it with as few people as possible, and keep the service
  account key out of the repository. Google's version history can keep the rows of deleted accounts.
- Close sign-up if the service is only for your team.
