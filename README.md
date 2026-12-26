# Securebox

Securebox reads your code, shows what is unsafe, and helps you fix it. People sign up, add a
GitHub repository or a ZIP file, and get a private report with leaked secrets, risky code,
personal data and outdated packages. Securebox never runs the code that it reads.

## What it does

- **Accounts.** Sign up, sign in, change the password, delete the account. Everyone sees only
  their own projects, scans and fixes.
- **Projects.** Import a public GitHub repository, connect a token for private ones, or upload a
  ZIP. Get the latest version and scan again with one button.
- **Scans.** 43 checks run in the background with live progress. The report lists every file
  that was not read, and why. Export as Markdown, JSON or SARIF.
- **Comparison.** Each scan shows what is new, fixed or back since the last one.
- **Fixes.** For findings with a safe one-line change, Securebox suggests a patch. After you
  approve it, it changes a private copy, scans that copy again and gives you a patch file. Your
  repository stays as it is. Other findings come with steps to follow.
- **Dashboard.** Security score, urgent findings, fixes that wait for you, and recent scans.
- **List of accounts.** If you want, the operator's Google Sheet shows who signed up (see below).

## Limits to know about

- The checks match patterns. They can raise false alarms and they miss logic errors.
- "Verified" means that a new scan no longer finds the problem. Your own tests do not run.
- The package check knows a small built-in list of advisories. It is not a full vulnerability
  database.
- There is no email. Addresses are not confirmed, and a lost password is reset by the operator
  (see below).
- The API keeps its scan queue and its sign-in limits in memory, so run **one** API process.

## Run it on your computer

You need Python 3.12 or newer and Bun 1.2 or newer.

```bash
# API
cd apps/backend
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --port 8000

# Web app, in a second terminal
cd apps/frontend
bun install
bun run dev
```

Open <http://localhost:3000> and create an account. No settings are needed. To change some, copy
[`.env.example`](.env.example) to `.env`; it explains each one.

Or with Docker: `docker compose up --build`, then open the same address.

## Put it online

1. Run PostgreSQL, and a web server that handles HTTPS in front of the web app. Do not expose
   the API; only the web app needs to reach it.
2. Set these values for the API:

   | Setting | Value |
   | --- | --- |
   | `SECUREBOX_ENVIRONMENT` | `production` |
   | `SECUREBOX_SECRET_KEY` | A random value of 32 characters or more |
   | `SECUREBOX_DATABASE_URL` | `postgresql+psycopg://user:password@host/database` |
   | `SECUREBOX_APP_ORIGIN`, `SECUREBOX_CORS_ORIGINS` | Your address, such as `https://scan.example.com` |
   | `SECUREBOX_PROJECTS_ROOT`, `SECUREBOX_WORKSPACE_ROOT` | Folders on a private, backed-up disk |
   | `SECUREBOX_GITHUB_CREDENTIALS_KEY` | A Fernet key, if people may connect private repositories |

3. Set `SECUREBOX_API_URL` for the web app.
4. Run `alembic upgrade head`, then start both. The API refuses to start with unsafe production
   settings or an old database schema.

To close sign-up after your team has joined, set `SECUREBOX_REGISTRATION_ENABLED=false`. To reset
a lost password, run this on the server:

```bash
python -m app.manage reset-password person@example.com
```

## See your users in a Google Sheet

This is optional. One tab of a sheet then lists every account: ID, name, email, status, sign-up
and last sign-in dates, number of projects and scans, and whether GitHub is connected. Passwords,
tokens, code and findings are never sent.

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project and turn on
   the **Google Sheets API**.
2. Create a **service account** and download a **JSON key** for it. Keep that file private.
3. Create a Google Sheet. Share it, as **Editor**, with the email address of the service account.
4. Set these values for the API, then start it again:

   | Setting | Value |
   | --- | --- |
   | `SECUREBOX_GOOGLE_SHEET_ID` | The link of the sheet, or its ID |
   | `SECUREBOX_GOOGLE_SERVICE_ACCOUNT` | The path of the JSON key file, or its content on one line |

5. Check it at once with this command. It says what is wrong if Google refuses:

```bash
python -m app.manage sync-sheet
```

Securebox makes a tab named `Users` and checks for changes every minute. If Google is down, people
can still sign up, and the sheet catches up later. A deleted account disappears from the tab. The
database stays the source, so do not edit that tab; use other tabs for your notes. Google keeps old
versions of a sheet, so a removed row can still be in its version history. The sign-up and settings
pages tell people about the list.

## Upgrade

**From a version before accounts:** migration 0006 deletes stored fix suggestions, because the
old format could hold secrets from the scanned code. Scans and projects from before accounts
existed have no owner, so nobody sees them. Import those projects again.

## How it is built

```text
Browser ── Next.js web app ── FastAPI ── PostgreSQL or SQLite
           /api/securebox/*    /api/v1/*   private folder with each person's code
```

- `apps/frontend`: Next.js 16, React 19, Tailwind CSS
- `apps/backend`: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, LangGraph

[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) explains the parts and the main decisions. With the
API running, its reference is at <http://127.0.0.1:8000/docs>. [`SECURITY.md`](SECURITY.md) covers
how data is protected.

## Tests

```bash
cd apps/backend
ruff format --check . && ruff check . && mypy && pytest

cd apps/frontend
bun run typecheck && bun run lint && bun run build
bunx playwright install chromium     # once
bun run test:e2e                     # set SECUREBOX_E2E_GITHUB=1 to include a live import
```

`pytest` skips three PostgreSQL tests unless `SECUREBOX_TEST_POSTGRES_URL` points to an empty
database.

## License

Apache License 2.0, see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
