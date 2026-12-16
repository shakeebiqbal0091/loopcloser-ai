# LoopCloser AI — Project Documentation

**Documentation baseline:** 1.0.0  
**Status:** Proposed for review — not yet approved for implementation  
**Date:** 2026-12-14

## Purpose

LoopCloser AI is a personal and professional commitment-management Worker. It captures responsibilities from authorized sources, preserves evidence and history, monitors deadlines, prepares follow-ups, and requests human approval for externally visible actions.

## Architecture decision status

The authoritative status of every decision is recorded in `DECISIONS.md`. This section summarizes it.

### Working design baseline (ADR-012)

This documentation set is approved as the working design baseline and starting point for M1 — System Design. That approval is **not** final architecture or technology approval: proposed choices below remain proposed until the project owner approves them individually, and any departure from the baseline requires owner approval and a recorded decision.

### Confirmed decisions

| Decision | Selection | Record |
|---|---|---|
| Initial workspaces | Personal and Professional | ADR-001 |
| Architecture | Modular application with an independently deployable MCP server | ADR-002 |
| Gmail | Read-only | ADR-003 |
| Deployment | Cloud deployment, with local development | ADR-004 |
| Milestone order | M0–M8 as defined in `DEVELOPMENT_ROADMAP.md` | ADR-011 |
| Database | PostgreSQL | ADR-005 |
| Backend | Python / FastAPI, with Pydantic validation | ADR-024 |
| M1 completion and M2a authorization | M1 complete; local walking skeleton authorized | ADR-024 |

### Proposed decisions (not yet approved)

| Decision | Proposed selection | Record |
|---|---|---|
| MCP server | Separate `loopcloser-mcp` service; Python, official MCP SDK, Streamable HTTP for remote use | ADR-006 |
| External actions | Not executed without explicit, action-specific approval | ADR-007 |
| Initial model provider | Groq, behind a provider abstraction | ADR-008 |
| Scheduling | APScheduler initially | ADR-009 |
| Vector database | Not required in MVP | ADR-010 |

### Baseline selections without an ADR yet (also not yet approved)

| Decision | Baseline selection |
|---|---|
| Dashboard | Next.js / TypeScript |
| Calendar | Read-only in MVP |

## Document index

1. `PROJECT_BRIEF.md` — purpose, users, scope, outcomes and success measures.
2. `AUTHORITY_ENVELOPE.md` — permissions, boundaries and execution policy.
3. `REVIEW_CONTRACT.md` — extraction, review, lifecycle and verification rules.
4. `MCP_SERVER_REQUIREMENTS.md` — server capabilities, tools, resources, prompts and security.
5. `ARCHITECTURE.md` — components, boundaries, flows and deployment.
6. `DATABASE_DESIGN.md` — proposed entities, relationships and data invariants.
7. `SECURITY.md` — security, privacy, threat controls and operational requirements.
8. `DEVELOPMENT_ROADMAP.md` — milestones, gates, testing and definition of done.
9. `DECISIONS.md` — architecture decision records and unresolved decisions.

## Run locally (M2a — local walking skeleton)

Requires Docker Desktop (running) and uv. Everything runs on this computer only.

1. In the repository root, create a git-ignored `.env` file containing `POSTGRES_PASSWORD=<a local-only password>`, then start the local database from there: `docker compose up -d --wait`
2. In `backend/`, copy `.env.example` to `.env` and replace `CHANGE_ME` with the same password.
3. Create the tables: `uv run alembic upgrade head`
4. Create the development user and its Personal and Professional workspaces: `uv run python -m loopcloser.devtools seed`
5. Start the API: `uv run uvicorn loopcloser.api.main:app --host 127.0.0.1 --port 8000`
6. Open `http://127.0.0.1:8000/docs`, click **Authorize**, enter `dev-user@loopcloser.local`, then try the endpoints.

Run the automated tests (they use the separate `loopcloser_test` database): `uv run pytest`

Code layout in `backend/src/loopcloser/`: `domain/` holds the shared business rules (statuses, transitions, actor authority, derived overdue) with no database or web code, so the MCP server can reuse them; `persistence/` holds the tables; `services/` applies the rules to stored records; `api/` is the FastAPI layer. Migrations are in `backend/migrations/`.

The `X-Dev-User` development identity is local-only: it is off by default, and the app refuses to start if it is enabled outside a development or test environment or with a database that is not on this computer (ADR-024 #7).

## Status terminology

- **Confirmed:** explicitly selected by the project owner.
- **Proposed:** recommended baseline awaiting review.
- **Deferred:** deliberately excluded from the initial release.
- **Open:** requires a decision before the relevant implementation milestone.

## Important implementation boundary

These documents define requirements only; reviewing them authorizes nothing. Implementation is authorized one milestone at a time by the project owner: currently M2a — local walking skeleton (ADR-024). No cloud resources, OAuth applications, deployments or connected accounts are authorized.
