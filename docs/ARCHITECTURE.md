# Architecture

## Parts

```text
apps/frontend (Next.js 16)
  src/proxy.ts                 sends visitors without a session to sign in
  src/app/(auth)               sign in, sign up, password reset, email confirmation
  src/app/(app)                dashboard, projects, scans, fixes, rules, settings
  src/app/api/securebox/[...]  same-origin proxy to the API
apps/backend (FastAPI)
  api/routes                   auth, github, projects, scans, reports, remediations, overview, rules
  services                     accounts, projects, storage, scans, comparison, fixes, reports,
                               user sheet, email, ignored findings
  scanners                     file discovery, rules, secrets, personal data, packages
  remediation                  patch planner and private workspace
  db, migrations               SQLAlchemy models and Alembic
  manage.py                    operator commands
```

The browser talks only to the web app. The proxy passes cookies to the API, so one build works in
any environment (`SECUREBOX_API_URL` is read at runtime).

## Sessions

- `sb_access`: a signed 15-minute token. The API also checks its session row on every request, so
  signing out works at once.
- `sb_refresh`: a random single-use token, stored as a hash and sent only to `/api/securebox/auth`.
  Using an old one ends the whole session family.
- `sb_csrf`: readable by the page, which repeats it in `X-CSRF-Token` for every change. Changes also
  need the right `Origin`.

The page renews the session before the access token ends. Tabs take turns with a browser lock,
because a refresh token works only once.

## Ownership

Projects, scans and fixes have an `owner_id`. Every query filters on it, and another person's item
answers 404. Code is stored under `projects_root/u{owner}/`.

A repository that is readable only with the server's own GitHub token counts as not found.
Otherwise anyone could import the operator's private code.

## Scan

1. A project scan is stored as `queued`. A database constraint allows one active scan per project.
2. A worker thread claims it, finds the files and matches the rules. Python comments and JavaScript
   line comments do not raise risky-code findings. They still raise secret findings.
3. Snippets are redacted before anything is stored.
4. Package versions from lockfiles and manifests are looked up in OSV in batches. A manifest is left
   out when its lockfile was read. If OSV fails, the scan goes on and a note says so.
5. Findings, counts and coverage are written in one transaction.

A scan that was running when the API stopped is marked as failed at the next start.

The score of a scan is `100 × 60 / (60 + penalty)`. A critical finding adds 40, high 15, medium 5
and low 1. The dashboard shows the average over the latest finished scan of each project.

## Fixes

The planner changes one line, and only when the result is a complete replacement. It refuses lines
that hold a secret. The database stores that line, a digest of the file and the diff. The diff
leaves out nearby lines that hold secrets.

After approval, the project is copied to a private workspace. The digest must match, the line is
changed, and the copy is scanned again. The fix is `verified` when the finding is gone and nothing
new appeared.

A package fix raises the version in the manifest. Before it counts as verified, the new version is
looked up as well, so a fix cannot replace one vulnerable version with another.

## Ignored findings

A person's choice is stored for the project, not for one scan. It is matched by rule, path and code,
so it survives when lines move. For secrets it is matched by the value's fingerprint, and for packages
by the advisories: a new secret or a new advisory is a new problem and shows up again.

## Email

Emails go out on a thread of their own. A request for a known address therefore takes as long as one
for an unknown address, which would otherwise reveal who has an account.

## Many projects and findings

Lists are paged in the database: projects, scans, fixes and the findings of a scan. A page needs the
same number of queries however much an account holds; `tests/test_heavy_accounts.py` checks that.

## Google Sheet

If it is set up, one thread builds the list of accounts every minute. When the list differs from the
last one written, it replaces the whole tab. There is no queue of changes that could be lost or
applied twice, and requests never wait for Google. After a failure it waits longer each time, up to
15 minutes.

## Decisions

- **Background threads, not a separate queue.** It keeps the setup to two processes. The cost is
  that only one API process may run. Move to a shared queue before adding more.
- **Regular expressions, not data-flow analysis.** They are fast and easy to review. The cost is
  false alarms and missed logic errors.
- **Next.js 16, not 15.5.** On 15.5.28 and 15.5.31, about 1 in 8 page changes after a button press
  hung when a `loading.tsx` was present (15 of 120). Without one, 2 to 9 percent of large pages failed
  to match their HTML on a slow connection (React error 418). On 16.5.3 neither happened in 122 page
  changes and 684 page loads. Do not go back to 15.5.
- **Rules decide, AI explains.** If AI is enabled, it only rewrites the explanation of
  a fix.
