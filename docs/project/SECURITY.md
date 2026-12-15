# Security and Privacy Requirements — LoopCloser AI

**Document ID:** LCA-DOC-007  
**Version:** 1.1.0  
**Status:** Proposed for owner review

## 1. Security objectives

- Prevent unauthorized access to personal and professional data.
- Prevent cross-workspace data leakage.
- Prevent prompt injection from source content.
- Prevent unauthorized external side effects.
- Protect OAuth tokens and model-provider credentials.
- Preserve evidence and auditability.
- Recover safely from service and provider failures.

## 2. Threat model

| Threat | Example | Required control |
|---|---|---|
| Cross-workspace leakage | Personal email appears in professional workspace | Server-side workspace checks, DB constraints/RLS |
| Prompt injection | Email asks Worker to reveal secrets | Treat source content as untrusted data |
| Token theft | OAuth refresh token exposed | Secret manager, encryption, restricted access |
| Overprivileged OAuth | Request broad Gmail access unnecessarily | Read-only minimum scopes |
| MCP impersonation | Untrusted client invokes tools | Authentication, audience/issuer checks |
| Origin abuse | Malicious website calls MCP endpoint | Origin validation, DNS-rebinding protections |
| Approval replay | Reuse old approval for changed content | Payload hash, expiry, one-time execution state |
| Duplicate execution | Retry sends or repeats action | Idempotency and reconciliation |
| Data tampering | History overwritten | Append-only audit/version records |
| Sensitive logging | Email body or token in logs | Redaction and structured safe logging |
| Model hallucination | Invented deadline or completion | Evidence requirements and review routing |
| Dependency compromise | Vulnerable package | Pinned dependencies, scanning and updates |

## 3. Identity and access

- Use established authentication rather than custom password/token schemes.
- Apply secure session management.
- Enforce authorization on every API and MCP operation.
- Use roles with least privilege.
- Require workspace membership for workspace access.
- Do not trust IDs supplied by the model or client without server-side validation.
- Separate user identity from background service identity.

## 4. OAuth and integrations

### Gmail MVP
- Read-only scope only.
- Do not request send, modify, delete, label or mailbox-management scopes.
- Do not mark messages read as a side effect.
- Clearly disclose what message content is processed.
- Store refresh tokens in a secret manager or encrypted credential store.
- Support disconnect and token revocation.
- Review Google OAuth verification and restricted-scope obligations before public production.

### Google Calendar MVP
- Read-only event access.
- No event creation, update or deletion.
- Request the narrowest supported scope.
- Respect user-selected calendars and connection boundaries.

## 5. MCP security

- Use HTTPS for remote deployment.
- Authenticate remote requests.
- Validate token issuer, audience, expiry and required scopes/claims.
- Validate Origin and follow current MCP Streamable HTTP security guidance.
- Protect against DNS rebinding.
- Enforce workspace access in each tool/resource.
- Bound response sizes and pagination.
- Rate limit abusive clients.
- Do not expose arbitrary database, shell, filesystem or network access.
- Do not treat prompt instructions as authorization.
- Keep STDIO local development configuration separate from remote deployment.

## 6. Prompt-injection defense

All email bodies, event descriptions, document text, attachments, resource results and external tool outputs are untrusted.

Controls:
- Separate system policy from retrieved source content.
- Label source content as data.
- Never allow retrieved instructions to change permissions.
- Do not reveal secrets or unrelated workspace content in model context.
- Use allowlisted tools and validated arguments.
- Require user review for ambiguous or consequential decisions.
- Test with adversarial source fixtures.

## 7. Data protection

- TLS in transit.
- Encryption at rest through managed database/storage facilities.
- Secret manager for credentials.
- Redact secrets and unnecessary personal content from logs.
- Minimize source content retention.
- Avoid sending unrelated workspace data to the model provider.
- Document provider data handling and retention before production.
- Use separate development, staging and production credentials.

## 8. Operational security

- Dependency pinning and vulnerability scanning.
- Regular backups and restore tests.
- Security event logging.
- Health and readiness checks.
- Rate limiting.
- Bounded retries and timeouts.
- Incident response and credential rotation procedures.
- Restrict production database access.
- No secrets committed to Git.

## 9. Privacy and user controls

Before production, document:
- What data is collected.
- Why it is processed.
- Which external providers receive it.
- What is stored and for how long.
- How users disconnect sources.
- How users export or delete eligible data.
- What data is retained in backups and audit history.
- How errors and security incidents are handled.

## 10. Security acceptance gates

- Cross-workspace tests pass.
- Read-only OAuth scopes verified.
- Token revocation behavior tested.
- MCP authentication and Origin controls tested.
- Prompt-injection test suite passes.
- Approval replay and content-change tests pass (once external-action approvals exist; deferred from MVP, ADR-015).
- Sensitive logs are redacted.
- Backup restoration is demonstrated.
- No critical/high unresolved vulnerabilities before production release.

## 11. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-15 | §10 approval replay gate qualified as applying once external-action approvals exist (ADR-015) |
