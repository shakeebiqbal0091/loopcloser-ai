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

### Proposed decisions (not yet approved)

| Decision | Proposed selection | Record |
|---|---|---|
| Database | PostgreSQL | ADR-005 |
| MCP server | Separate `loopcloser-mcp` service; Python, official MCP SDK, Streamable HTTP for remote use | ADR-006 |
| External actions | Not executed without explicit, action-specific approval | ADR-007 |
| Initial model provider | Groq, behind a provider abstraction | ADR-008 |
| Scheduling | APScheduler initially | ADR-009 |
| Vector database | Not required in MVP | ADR-010 |

### Baseline selections without an ADR yet (also not yet approved)

| Decision | Baseline selection |
|---|---|
| Backend | Python / FastAPI |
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

## Status terminology

- **Confirmed:** explicitly selected by the project owner.
- **Proposed:** recommended baseline awaiting review.
- **Deferred:** deliberately excluded from the initial release.
- **Open:** requires a decision before the relevant implementation milestone.

## Important implementation boundary

These documents define requirements only. They do not create a repository, code, cloud resources, OAuth applications, database schemas, deployments, or connected accounts. No implementation is authorized merely by reviewing these documents.
