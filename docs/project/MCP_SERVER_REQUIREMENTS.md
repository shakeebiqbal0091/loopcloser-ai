# MCP Server Requirements — LoopCloser MCP

**Document ID:** LCA-DOC-004  
**Version:** 1.1.0  
**Status:** Proposed for owner review  
**Service name:** `loopcloser-mcp`

## 1. Purpose and independence

LoopCloser MCP is a separately deployable Model Context Protocol server exposing commitment-management capabilities to the LoopCloser Worker and other authorized MCP clients.

It is a domain service, not merely a wrapper around internal Python functions. It must have its own:
- Service entry point.
- Configuration.
- Authentication and authorization.
- Tool/resource/prompt definitions.
- Validation and error handling.
- Tests.
- Health and observability behavior.
- Deployment configuration and documentation.

It must not depend on the dashboard being online.

## 2. Proposed technical baseline

| Property | Baseline |
|---|---|
| Language | Python |
| SDK | Official MCP Python SDK; pin a reviewed version at implementation |
| Remote transport | Streamable HTTP |
| Remote endpoint | `/mcp` |
| Local development | STDIO may be supported |
| Data store | Shared PostgreSQL through a controlled data-access package or service boundary |
| Validation | Pydantic |
| Authentication | OAuth/bearer or equivalent reviewed remote authentication |
| Authorization | Server-enforced user and workspace permissions |
| Deployment | Independent cloud service |

The exact MCP protocol and SDK versions must be pinned and recorded in an implementation decision. Do not assume a protocol version from an old tutorial.

## 3. Server responsibilities

- Expose domain-level commitment operations.
- Validate all inputs.
- Resolve authenticated principal and workspace authorization.
- Enforce Authority Envelope.
- Preserve audit history.
- Apply idempotency where applicable.
- Return structured, bounded results.
- Avoid exposing secrets or unrestricted database access.
- Provide useful error codes and recovery guidance.
- Support independent tests and client connections.

## 4. Initial tools

### Read and query
- `search_commitments`
- `get_commitment`
- `get_upcoming_commitments`
- `get_overdue_commitments`
- `get_daily_summary`
- `get_weekly_summary`
- `detect_duplicates`

### Internal record operations
- `capture_commitment`
- `update_commitment`
- `change_commitment_status`
- `attach_evidence`

### Review and preparation
- `prepare_followup_text` (renamed from `create_followup_draft`; ADR-016)

`prepare_followup_text` prepares suggested follow-up text with relevant commitment context and source references, and returns it to the caller for human review. It may store a preparation record internally if the approved data design supports it. It must not create an actual Gmail draft, send email, modify Gmail or Calendar, or claim that a message has been drafted or sent externally. A human may review and copy the text manually. Authority level: A2.

### Deferred or future — not exposed in MVP
- `request_action_approval` — deferred (ADR-015)
- `get_approval_status` — deferred (ADR-015)
- `execute_approved_action` — future and disabled

`execute_approved_action` must not be exposed as an active capability in the MVP because no external write integration is in scope. A future implementation requires a separate security review and action-specific approval enforcement.

`request_action_approval` and `get_approval_status` are deferred because no MVP external action requires an approval workflow (ADR-015). They are reconsidered only when a later milestone introduces an external action that genuinely requires them. Deferral does not remove any human review checkpoint: commitment review, completion confirmation (ADR-014) and workspace-transfer review (ADR-013) still apply.

### Tool contract requirements

Every tool must define:
- Purpose and side-effect description.
- Input schema and constraints.
- Output schema.
- Authentication requirements.
- Workspace scope.
- Authority level.
- Idempotency behavior.
- Audit behavior.
- Error cases.

Do not provide generic arbitrary SQL, arbitrary URL fetching, arbitrary shell execution or unrestricted “do anything” tools.

## 5. Initial resources

Proposed resource templates or resources, subject to MCP SDK support and authorization design:

- `loopcloser://workspaces`
- `loopcloser://commitments/active`
- `loopcloser://commitments/overdue`
- `loopcloser://commitments/upcoming`
- `loopcloser://commitments/history`
- `loopcloser://policies/authority`
- `loopcloser://policies/review`
- `loopcloser://reports/daily`
- `loopcloser://reports/weekly`

Resource responses must be bounded, paginated where appropriate, workspace-scoped and safe to expose to the requesting client.

## 6. Initial prompts

- `review_my_day`
- `review_my_week`
- `find_forgotten_commitments`
- `prepare_followups`
- `resolve_commitment_conflicts`
- `review_completion_evidence`

Prompts guide interaction but do not grant authority. A prompt cannot override server policy or approve a side effect.

## 7. Authentication and authorization

- Authenticate remote clients.
- Validate token issuer, audience, expiry and required claims.
- Do not accept arbitrary user/workspace identifiers as proof of identity.
- Derive or validate workspace access server-side.
- Enforce authorization on every tool and resource request.
- Validate Origin for Streamable HTTP deployments and follow current MCP security guidance.
- Protect against DNS rebinding and unauthorized browser origins.
- Use TLS for remote traffic.
- Keep local STDIO configuration separate from remote production authentication.
- Never put long-lived secrets in tool arguments.

## 8. Data access

The MCP server may access only data required for the requested capability. It must:
- Use parameterized queries.
- Enforce workspace filters in the data-access layer.
- Avoid returning full source message bodies unless specifically needed and authorized.
- Apply pagination and result limits.
- Avoid leaking data through errors, resource URIs or timing.
- Preserve transaction boundaries for multi-step state changes.

## 9. Error model

Use stable machine-readable error categories, such as:
- `UNAUTHENTICATED`
- `FORBIDDEN`
- `WORKSPACE_ACCESS_DENIED`
- `VALIDATION_ERROR`
- `NOT_FOUND`
- `CONFLICT`
- `APPROVAL_REQUIRED`
- `APPROVAL_EXPIRED`
- `POLICY_DENIED`
- `RATE_LIMITED`
- `DEPENDENCY_UNAVAILABLE`
- `INTERNAL_ERROR`

`APPROVAL_REQUIRED` and `APPROVAL_EXPIRED` are reserved for future external-action approval workflows and are not returned by MVP tools (ADR-015). They must not be used to represent missing human confirmation for commitment completion, workspace transfer, commitment review or other MVP human checkpoints; those decisions remain governed by the human-review contracts and appropriate policy restrictions.

Errors must not expose stack traces, tokens, SQL, secrets or private data.

## 10. Reliability

- Idempotency key for create operations where retries are possible.
- Optimistic concurrency/version checks for material updates.
- Bounded timeouts.
- Safe retry only for operations known to be idempotent.
- Health/readiness endpoints outside the MCP protocol where appropriate.
- Structured logs with correlation IDs.
- Metrics for request count, latency, errors and denied operations.
- Graceful shutdown and database connection cleanup.

## 11. Acceptance tests

1. MCP Inspector connects to local server.
2. Remote authorized client connects over Streamable HTTP.
3. Tools are discoverable and schemas are valid.
4. Resources are discoverable/readable by authorized clients.
5. Prompts are discoverable.
6. Invalid arguments are rejected.
7. Unauthenticated requests are rejected.
8. Unauthorized workspace access is rejected.
9. Repeated idempotent capture does not duplicate a record.
10. Concurrent stale updates are detected.
11. The deferred and future tools (`request_action_approval`, `get_approval_status`, `execute_approved_action`) are absent from MVP tool discovery and cannot be invoked (ADR-015). Human review checkpoints are unaffected by this test.
12. Errors do not leak sensitive information.
13. Server can be deployed independently from dashboard/API.
14. A second MCP client can use the server without relying on private Worker internals.
15. `prepare_followup_text` returns text only and causes no Gmail or Calendar side effect (ADR-016).

## 12. Documentation deliverables

- Server setup guide.
- Environment variable reference.
- Authentication and authorization guide.
- Tool catalogue with input/output examples.
- Resource catalogue.
- Prompt catalogue.
- Local Inspector test guide.
- Remote deployment guide.
- Security and troubleshooting guide.
- Versioning and compatibility policy.

## 13. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-15 | §4 `create_followup_draft` renamed `prepare_followup_text`; approval tools deferred; §9 approval error codes reserved; §11 tests 11 and 15 (ADR-015, ADR-016) |
