# Threat Model

## Scope

This threat model covers the Phase 11 single-instance Flask application, browser sessions, SQLite database, local evidence/report/backup storage, optional AI provider boundary, and administrator CLI. It assumes an authorized organization controls the Windows host and network. It does not claim protection after full host or administrator compromise.

## Protected Assets

- Account credentials, sessions, role and assignment state
- Investigation case metadata and reviewer decisions
- Original evidence bytes, filenames, hashes, and provenance
- Parsed events, timelines, findings, claims, AI records, and generated reports
- Security audit records and backup manifests
- Application secret key, optional AI credentials, and deployment configuration
- Availability and trustworthy operation of the investigation workflow

## Actors

- Authorized Administrator, Investigator, Reviewer, and Auditor
- Unauthenticated network user
- Authenticated user attempting access beyond their assignment
- Compromised or malicious authorized account
- Attacker with a stolen session or password
- Operator making a configuration, migration, or backup mistake
- External AI service when explicitly enabled

## Trust Boundaries

1. Browser to Flask/Waitress over the deployment's HTTP or HTTPS boundary.
2. Flask process to SQLite and controlled filesystem directories.
3. Administrator shell to Flask CLI commands and deployment environment.
4. Application to an optional external AI service with bounded, redacted case context.
5. Reverse proxy to application when forwarded headers are explicitly trusted.
6. Optional local virtual/USB-serial source to the Edge Agent, then the loopback-only MF-EDGE machine endpoint. The device token crosses this boundary; patient/clinical fields and device commands are prohibited.

## Threats and Controls

| Threat | Primary controls | Residual risk / required operation |
|---|---|---|
| Credential guessing and enumeration | Generic failures, scrypt hashes, five-attempt lockout, login rate limiting | Distributed attempts require upstream monitoring and blocking |
| Stolen session | Idle timeout, `HttpOnly`, `SameSite`, production `Secure`, session-version invalidation, POST logout | HTTPS and host security remain mandatory |
| CSRF | Global CSRF protection and POST-only mutations | Operators must not exempt new state-changing routes without review |
| XSS/content injection | Escaped templates, strict CSP, bounded values, controlled report rendering | New renderers and rich content require separate review |
| Clickjacking/MIME confusion | Frame denial and `nosniff` | Reverse proxies must retain headers |
| IDOR / cross-case disclosure | Central indirect case resolver, query scoping, safe not-found denial, assignment tests | Every new case-scoped model/route must be added to the resolver and tests |
| Role escalation | Administrator-only user/assignment routes, backend role matrix, last-admin protection, session invalidation | A compromised Administrator retains broad authority |
| Sole-owner loss | Final-owner downgrade/removal/deactivation protection | Organizational reassignment procedure is still required |
| Evidence/report path traversal | Generated storage names, resolved contained paths, authorized download routes | Host filesystem permissions remain a boundary |
| Evidence tampering | Original SHA-256 retention, explicit Verified/Mismatch/Missing states, provenance links | Hashes are not digital signatures or trusted timestamps |
| Audit secret leakage | Key-based redaction, no request bodies, bounded metadata, safe details | Free-form safe fields still require disciplined callers |
| Audit alteration | No web mutation routes and restricted audit visibility | Database/host administrators can alter local records; remote immutable logging is future work |
| Spreadsheet injection | CSV value neutralization | Export recipients must still treat files as untrusted input |
| Malicious backup reference or tampering | Strict reference format, contained paths, SHA-256/size/manifest/SQLite checks | Local backup confidentiality and off-host retention are operational responsibilities |
| Unsafe production startup | Environment classes, strong-secret validation, debug/CSRF/HTTPS/AI checks, `security-check` | Misconfigured proxy/TLS or OS permissions remain possible |
| Proxy-header spoofing | Forwarded headers ignored by default | Enable only behind a trusted overwriting proxy |
| AI data disclosure or unsupported output | Disabled by default, bounded redaction, source grounding, case scoping, immutable run records | Provider governance and approved data-use agreements remain necessary |
| Denial of service | Upload size limits, login throttling, bounded AI context, Waitress threads | General request throttling, capacity planning, and monitoring are deployment work |
| Edge-token theft/replay | One-time high-entropy token, digest-only storage, constant-time comparison, rotation/revocation, no audit/header logging | Host compromise or token copied outside approved local storage remains high impact |
| Forged edge identity/case | Server maps token to device/case; no client case field; disabled/revoked checks | SHA-256 token authentication is not device attestation or hardware-backed identity |
| Malformed/clinical edge data | Exact MF-EDGE allowlists, recursive prohibited-key rejection, bounded metadata/message/payload, value-free audit reason | Key-based rejection cannot establish semantic absence of every sensitive concept; synthetic-only governance remains required |
| Edge event replay/order manipulation | Per-session integer sequence checks; duplicates/backward values rejected; gaps counted and warned | Network/serial loss can create honest gaps; uptime is not trusted UTC |
| Machine-endpoint CSRF bypass abuse | Exemption only on `/edge/v1/telemetry`; no session auth; bearer token, loopback default, JSON/size/rate/schema checks | Local malware or compromised host remains outside the application trust guarantee |
| Unsafe hardware control | Serial is read-only at application level; no device commands, firmware upload, scanning, Wi-Fi, clinical fields, or control UI | Optional ESP32 firmware and USB behavior remain physically unvalidated |

## Abuse Cases to Retest

- Change a case, evidence, event, finding, claim, run, or report identifier to a record from another case.
- Submit write requests as Viewer, Reviewer, or Auditor and confirm no state changes.
- Attempt to demote/deactivate the final Administrator or remove/downgrade the final Owner.
- Reuse a session after password reset, password change, role change, or account deactivation.
- Submit missing/invalid CSRF tokens, external `next` targets, oversized uploads, traversal-like names, and malformed backup references.
- Tamper with evidence, reports, backup files, and manifests and confirm explicit mismatch behavior.
- Put `=`, `+`, `-`, or `@` at the beginning of exportable fields and verify neutralization.
- Confirm passwords, cookies, tokens, API keys, raw evidence, and storage paths do not appear in audit records or pages.
- Submit missing/invalid/revoked edge tokens, non-local requests, wrong content types, oversized payloads, prohibited clinical keys, duplicate/backward/gapped sequences, and client case fields.

## v1.0 Final Mitigation Status

Phase 12 revalidated Phase 11 controls and added authorization-scoped dashboard aggregation, bounded pagination, a secret-free Administrator readiness view, version traceability, a guarded synthetic demo boundary, a verified database recovery drill, final AI/claim/report validation, dependency separation, and negative release tests. No critical application security defect was identified in the automated and manual release audit.

Residual risks remain material: host/Administrator compromise, single-instance availability, local audit mutability, external-provider governance, coordinated evidence/report recovery, TLS/proxy/OS configuration, monitoring, retention/legal hold, capacity, accessibility certification, and organization-specific privacy/compliance obligations. Production authorization still requires independent review and accountable approval. This status is not a penetration-test result or compliance certification.
