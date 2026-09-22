# Security Guide

## Phase 15 local edge boundary

The optional edge gateway is disabled in production by default and requires loopback source addresses by default. Only `POST /edge/v1/telemetry` is exempt from CSRF because it does not use browser sessions; it still requires a high-entropy device bearer token, enabled/non-revoked state, strict JSON and MF-EDGE schema, an 8 KB limit, and per-device rate limiting. Browser provisioning and all credential lifecycle actions remain authenticated, Administrator-only, POST-only where state changes, and CSRF protected.

Tokens are shown once, stored as SHA-256 digests, compared in constant time, never returned by exports, and never intentionally logged. The public device reference embedded in the token is not secret. Audit details record only safe reason codes and references. Clinical/patient keys are rejected without logging their values. A compromised local host or stolen token remains a material residual risk; this mechanism is not hardware attestation.

## Purpose and Security Boundary

Phase 11 adds application authentication, backend role and case authorization, security audit records, session safeguards, verified local backups, and deployment checks. These controls improve the development platform's security posture; they are not a compliance certification, legal hold system, digital-signature service, centralized identity platform, or substitute for an organization's risk assessment.

Only authorized personnel may use MedForensics AI. Development remains limited to synthetic evidence. Do not load protected health information until the deploying organization has approved its privacy, retention, access, infrastructure, monitoring, and incident-response controls.

## Identity and Authentication

- Accounts are created by an Administrator through the CLI or administrator interface. There is no self-registration route.
- Passwords use Werkzeug's scrypt password hashing and are never logged, displayed, or exported.
- Passwords are 12–128 characters, reject common or identity-derived values, and require at least three character types or a four-word passphrase.
- Five failed attempts lock an account for 15 minutes by default. The login POST also has configurable Flask-Limiter throttling.
- Login failures use a generic message so account existence and lock state are not disclosed.
- Administrator resets require a temporary password and force a password change at the next sign-in.
- Password changes, role changes, activation changes, and resets increment a session version to invalidate other sessions.

## Authorization Model

Application roles and case access levels are independent. Both are enforced by the backend for direct and indirect object URLs.

| Application role | System capability | Case behavior |
|---|---|---|
| Administrator | User administration, assignments, audit, security status, all application functions | May access all cases without an assignment |
| Investigator | Create cases and perform investigative work | Must be assigned; Owner or Contributor is required to change case-scoped records |
| Reviewer | Review assigned investigation work | Must be assigned; read access plus approved review actions, not general evidence/case mutation |
| Auditor | Review audit history and security posture | Read-only assigned-case access unless a deployment explicitly enables global auditor access |

| Case access | Meaning |
|---|---|
| Owner | Responsible investigator; write access when the application role permits it |
| Contributor | Investigative write access when the application role permits it |
| Reviewer | Read and approved review access |
| Viewer | Read-only access |

The final active Administrator cannot be demoted or deactivated. The final active Owner of a case cannot be removed or downgraded. Sole-owned cases must be reassigned before their owner can be deactivated.

Inaccessible case records return a safe not-found response to reduce record enumeration. The case list is query-scoped to active assignments. Authorization also resolves evidence, event, timeline, finding, claim, verification, AI-analysis, and report identifiers back to their case to prevent indirect object reference bypasses.

## Sessions, Forms, and Browser Controls

- Sessions expire after 30 minutes of inactivity by default.
- Cookies are `HttpOnly` and `SameSite=Lax`; production enables `Secure` cookies when HTTPS is confirmed.
- Logout is POST-only. State-changing forms are globally protected by Flask-WTF CSRF tokens.
- Post-login redirects accept local application paths only.
- Responses set a restrictive Content Security Policy, `nosniff`, clickjacking protection, a strict referrer policy, a restrictive permissions policy, and `no-store` for authenticated/sensitive responses.
- HSTS is emitted only when the deployment confirms HTTPS and explicitly enables HSTS.
- The Flask debugger is not used by the Waitress entry point and production configuration forces debug off.

## Security Audit

Security events use durable `SEC-YYYY-NNNNNN` references and record the actor snapshot, action, category, outcome, optional case and target, request method/path, bounded IP/user-agent context, and safe JSON details. Authentication, authorization denials, account administration, case assignments, forensic mutations, controlled downloads, backup operations, CSRF failures, and throttling are auditable.

Audit serialization recursively redacts keys associated with passwords, secrets, tokens, cookies, authorization headers, and API keys. It never records unrestricted form bodies, raw evidence, hashes used as credentials, session content, or physical storage paths. The web interface provides no audit update or delete route. CSV export prefixes spreadsheet formula characters and is capped at 10,000 filtered rows.

## Evidence and Report Access

Files are served only through case-authorized routes. Physical evidence and generated-report paths are never sent to the browser. Existing SHA-256 evidence and report integrity behavior remains unchanged. Phase 11 security work must not rewrite evidence bytes, replace original hashes, change normalized events, or alter prior findings, verification results, AI runs, or report artifacts.

## Secret and Configuration Handling

- `.env` files, local databases, uploads, reports, backups, and caches are ignored by version control.
- Production requires a unique `SECRET_KEY` of at least 32 characters and refuses insecure startup states.
- AI remains disabled by default. Enabling it requires both an API key and a model.
- Proxy headers are ignored unless `TRUST_PROXY_HEADERS=true` is deliberately configured behind a trusted proxy that overwrites forwarded headers.
- `/security/status` reports control state without displaying secret values.
- Run `security-check` before deployment and after configuration changes.

## Known Residual Risks

- SQLite and in-memory rate-limit storage are suitable for the current single-instance scope, not a multi-node deployment.
- Local filesystem confidentiality depends on operating-system permissions and disk protection.
- The audit log is application append-only, not a remote immutable/WORM log or cryptographically signed ledger.
- Password authentication does not include MFA, single sign-on, or external identity lifecycle management.
- Backups cover the SQLite database. Evidence and generated artifacts require an approved filesystem backup/retention plan as well.
- Application authorization cannot compensate for a compromised host, administrator, database account, or deployment secret.

Report suspected vulnerabilities privately to the project owner. Do not include live credentials, protected health information, or real evidence in a vulnerability report.
