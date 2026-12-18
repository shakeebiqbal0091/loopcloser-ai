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
| M2b decisions and authorization | Minimal source records; review opening; capture requirements; review workflow authorized | ADR-025 |
| Authentication provider | Auth0 | ADR-026 |
| Human account model and access tokens | Google sign-in through Auth0; owner-run provisioning and identity linking, never by email; RS256 access tokens for the REST API; MFA required by policy but not technically enforced on the Auth0 Free plan | ADR-027 |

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
10. `BACKUP_AND_RECOVERY.md` — local database backup, integrity check, restore and recovery test record (M2).

## Run locally (M2a walking skeleton + M2b review workflow + M2 sign-in)

Requires Docker Desktop (running) and uv. The application and database run on this computer only; signing in uses your Auth0 development tenant (ADR-026, ADR-027).

1. In the repository root, create a git-ignored `.env` file containing `POSTGRES_PASSWORD=<a local-only password>`, then start the local database from there: `docker compose up -d --wait`
2. In `backend/`, copy `.env.example` to `.env`, replace `CHANGE_ME` with the same password, and set `LOOPCLOSER_AUTH_ISSUER` and `LOOPCLOSER_AUTH_AUDIENCE` to your Auth0 tenant's issuer and the REST API identifier. These two values are not secrets. Without them the API refuses to start.
3. Create the tables: `uv run alembic upgrade head`
4. Create your account, either new with `uv run python -m loopcloser.admin provision-user --email <email> --display-name <name> --timezone <IANA zone>`, or by keeping the existing development user (`uv run python -m loopcloser.devtools seed` prints its User id). Nobody can sign in yet: an account only becomes usable once a sign-in identity is linked to it.
5. Get a freshly issued access token for the REST API: set `LOOPCLOSER_AUTH_DOCS_CLIENT_ID` to the Client ID of the Auth0 single-page application whose callback is `http://127.0.0.1:8000/docs/oauth2-redirect` (not a secret), start the API (step 6), open `/docs`, click **Authorize**, and sign in under **Auth0** with Google. The sign-in uses PKCE and requests no refresh token. `uv run python -m loopcloser.admin check-token` shows a token's issuer, audience, algorithm, key ID, expiry and subject and whether the API accepts it, without showing the token. Within 15 minutes, link it to your account once: `uv run python -m loopcloser.admin link-identity --user-id <User id>`. The command reads the token as hidden input; never save or paste it anywhere else. It validates the token, shows the account and its workspaces, and asks you to type the User id again. It links the token's issuer and subject (never your email) and records an audit event.
6. Start the API: `uv run uvicorn loopcloser.api.main:app --host 127.0.0.1 --port 8000 --no-access-log` (the access log is off so that sign-in details carried in request addresses, such as the one-time code returned to `/docs/oauth2-redirect`, are not written to the development console; this does not prevent every possible exposure of a token and does not replace the application's own rule never to log tokens), open `http://127.0.0.1:8000/docs`, click **Authorize**, paste an access token, then try the endpoints.
7. Optional: add fake review data (one automatically captured `detected` commitment and one Candidate, in the Personal workspace): `uv run python -m loopcloser.devtools demo-review`. It contacts no Gmail account and no AI model.

Review endpoints (M2b):

| Endpoint | What it does |
|---|---|
| `GET /workspaces/{ws}/review-items?open=true` | The review queue. Open items include deferred ones; `open=false` lists all |
| `GET /workspaces/{ws}/candidates` and `GET …/candidates/{id}` | Possible commitments found by the Worker, with confidence, uncertainty and review state |
| `POST /workspaces/{ws}/candidates/{id}/decisions` | `promote` (creates a `confirmed` commitment), `not_a_commitment` (explanation required) or `defer` |
| `POST /workspaces/{ws}/commitments/{id}/review-decisions` | For `needs_review`: `confirm`, `reject_or_cancel` or `defer`. For `detected`: `confirm` or `reject_or_cancel` (explanation required); both steps are recorded |

Moving a commitment to `needs_review` opens its review. Confirming or rejecting under review is done only through review decisions, never the transitions endpoint. Automatic capture and Candidate creation belong to the Worker actor only and have no HTTP endpoint; the Gmail connection, source item and Worker Run records are local test records with no credentials (ADR-025).

Run the automated tests (they use the separate `loopcloser_test` database): `uv run pytest`

Code layout in `backend/src/loopcloser/`: `domain/` holds the shared business rules (statuses, transitions, actor authority, derived overdue) with no database or web code, so the MCP server can reuse them; `persistence/` holds the tables; `services/` applies the rules to stored records; `api/` is the FastAPI layer. Migrations are in `backend/migrations/`.

Every request needs a valid Auth0 access token for the REST API (RS256, checked issuer, audience, expiry and subject). Machine tokens are refused. The token's identity must be linked to an enabled LoopCloser account; this is checked on every request, never cached. Missing or invalid tokens get 401; an unlinked identity gets 403 `account_not_provisioned`, and a disabled account gets 403 `account_disabled`. Account administration is owner-run only, with no API endpoint: `uv run python -m loopcloser.admin --help` (`provision-user`, `link-identity`, `unlink-identity`, `disable-user`, `enable-user`, `show-user`). The former `X-Dev-User` development identity has been removed (ADR-027). MFA is required by policy but not technically enforced on the Auth0 Free plan: keep Google 2-Step Verification on, and Auth0-enforced MFA is required before a second user or M8, whichever comes first (ADR-027 #3).

## Status terminology

- **Confirmed:** explicitly selected by the project owner.
- **Proposed:** recommended baseline awaiting review.
- **Deferred:** deliberately excluded from the initial release.
- **Open:** requires a decision before the relevant implementation milestone.

## Important implementation boundary

These documents define requirements only; reviewing them authorizes nothing. Implementation is authorized one milestone at a time by the project owner. M2 — Backend and Database Foundation was approved by the project owner on 2026-12-18 (`DEVELOPMENT_ROADMAP.md`). No later milestone is authorized: M3 — Independent MCP Server starts only with explicit owner approval. The only external service in use is the owner's Auth0 development tenant with its Google sign-in, for local development sign-in (ADR-026, ADR-027); no cloud resources, deployments or other OAuth applications or connected accounts are authorized.
