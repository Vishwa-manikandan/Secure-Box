# Securebox

Securebox is an AI-powered code security and skill intelligence platform.

## Product Vision
Build a professional platform that enables developers to:
- Scan entire software repositories for security risks.
- Detect exposed API keys, credentials, tokens, passwords and confidential information.
- Identify vulnerabilities and insecure code.
- Review code using AI.
- Generate and apply controlled code fixes.
- Verify fixes through tests and subsequent scans.
- Create, manage, inspect and validate AI agent skills.

## Architecture
- **Frontend**: Next.js, TypeScript, Tailwind CSS, shadcn/ui.
- **Backend**: Python, FastAPI, Pydantic, LangGraph.
- **Database**: SQLite (initial), PostgreSQL (abstraction ready).
- **Testing**: Pytest, Playwright.
- **Deployment**: Docker.

## Getting Started

### Backend Setup
1. `cp .env.example .env` and set `SECRET_KEY` to a random value
2. `cd backend`
3. `python -m venv .venv`
4. `source .venv/bin/activate` (or `.venv\Scripts\activate` on Windows)
5. `pip install -r requirements.txt`
6. `uvicorn app.main:app --reload`

Public GitHub repositories can be scanned right away. For private ones, set
`GITHUB_TOKEN` in `.env` to a fine-grained token with read-only "Contents" access.

The database tables are created on first start. Run the tests with `pytest`.

The API has no sign-in and can scan any folder its user can read. Keep it on
`localhost` (the default) and do not expose it to a network.

### Frontend Setup
1. `cd frontend`
2. `npm install`
3. `npm run dev`, then open http://localhost:3000 and add a repository

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## Security
See [SECURITY.md](SECURITY.md) for details.
