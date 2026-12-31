# Securebox

![Securebox — Read repository files → Flag a risky line → Review the proposed edit](docs/motion/workflow.svg)

**Python · FastAPI · PostgreSQL · Next.js · TypeScript**

Securebox reads your code, shows what is unsafe, and helps you fix it. People sign up, add a
GitHub repository or a ZIP file, and get a private report with leaked secrets, risky code,
personal data and packages with known vulnerabilities. Securebox never runs the code that it reads.

**[What does a verified fix prove?](ENGINEERING_DECISIONS.md)** · [Architecture](docs/ARCHITECTURE.md) · [Run locally](#run-it-on-your-computer) · [Tests](#tests) · [CI runs](https://github.com/Vishwa-manikandan/Secure-Box/actions/workflows/ci.yml)

Follow a proposed change from a finding to a downloadable patch. The original repository stays unchanged.

## What it does

- **Accounts.** Sign up, confirm the email address, reset a lost password, delete the account.
  Everyone sees only their own projects, scans and fixes.
- **Projects.** Import a public GitHub repository, connect a token for private ones, or upload a
  ZIP. Get the latest version and scan again with one button.
- **Scans.** 36 checks run in the background with live progress. The report lists every file
  that was not read, and why. Export as Markdown, JSON or SARIF.
- **Packages.** The versions in your lockfiles and manifests are looked up in the
  [OSV](https://osv.dev) database. The report names each known vulnerability and the version that
  fixes it.
- **False alarms.** Ignore a finding with a reason. It then stays out of counts, scores, reports and
  later scans until you bring it back.
- **Comparison.** Each scan shows what is new, fixed or back since the last one.
- **Fixes.** For findings with a safe one-line change, Securebox suggests a patch. After you
  approve it, it changes a private copy, scans that copy again and gives you a patch file. Your
  repository stays as it is. Other findings come with steps to follow.
- **Dashboard.** Security score, urgent findings, fixes that wait for you, and recent scans.
- **List of accounts.** If you want, the operator's Google Sheet shows who signed up (see below).

## Limits to know about

- Apart from the package check, the checks match patterns. They can raise false alarms and they
  miss logic errors.
- "Verified" means that a new scan no longer finds the problem. Your own tests do not run.
- The package check needs exact versions, so commit your lockfile. It covers npm, PyPI, Go,
  crates.io, RubyGems, Packagist and Maven (`pom.xml`).
- The API keeps its scan queue and its sign-in limits in memory, so run **one** API process.

## What leaves the server

To find packages with known vulnerabilities, Securebox sends their **names and versions** to
[osv.dev](https://osv.dev), a public database run by Google. Code, file names and account data are
never sent. If osv.dev cannot be reached, the scan still finishes and its report says that packages
were not checked. Set `SECUREBOX_PACKAGE_CHECK_ENABLED=false` to turn this off.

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

You need a server with Docker (2 GB of memory is a good start) and a domain that points to it. Open
ports 80 and 443.

```bash
git clone https://github.com/Vishwa-manikandan/Secure-Box.git && cd Secure-Box
sh infra/new-env.sh scan.example.com you@example.com
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

The first command after the download writes `.env.production` with fresh random keys. The second one
starts the web app, the API, PostgreSQL and [Caddy](https://caddyserver.com), which gets and renews
the HTTPS certificate. Then open `https://scan.example.com` and create your account. Keep a copy of
`.env.production` in a safe place: without its keys, stored GitHub tokens cannot be read.

**Email.** Fill in the `SECUREBOX_SMTP_*` values and `SECUREBOX_MAIL_FROM` with the details of your
mail provider, and run the last command again. People can then confirm their address and reset a lost
password themselves. Send yourself a test:

```bash
alias sbx='docker compose -f docker-compose.prod.yml --env-file .env.production'
sbx exec api python -m app.manage test-email you@example.com
```

Without email, you reset a password with `sbx exec api python -m app.manage reset-password
person@example.com`.

**Only for your team?** Set `SECUREBOX_REGISTRATION_ENABLED=false` after everyone has signed up.

**Back up** the database and the stored code, best every night:

```bash
sbx exec -T db pg_dump -U securebox -Fc securebox > securebox.dump
sbx exec -T api tar -C /data -czf - . > securebox-code.tgz
```

Restore them with:

```bash
sbx stop api
sbx exec -T db pg_restore -U securebox -d securebox --clean --if-exists < securebox.dump
sbx run --rm -T --no-deps api tar -C /data -xzf - < securebox-code.tgz
sbx start api
```

**Update** with `git pull`, then the `up` command. The API changes the database by itself. Back up
first.

**Your own setup instead of this one:** run both images behind a web server that handles HTTPS, never
expose the API, and set `SECUREBOX_ENVIRONMENT=production`. The API refuses to start with unsafe
production settings. [`.env.example`](.env.example) explains every setting.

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
