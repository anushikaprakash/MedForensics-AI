# Security Incident Response Guide

## Purpose

This guide defines a minimum response process for suspected compromise, unauthorized access, integrity mismatch, credential exposure, audit anomaly, backup failure, or unsafe deployment state affecting MedForensics AI. Organization policy, legal counsel, privacy officers, and regulatory obligations take precedence.

## Roles

- **Incident lead:** coordinates severity, decisions, timeline, and closure.
- **System owner:** controls application, host, configuration, and recovery.
- **Forensic investigator:** preserves and analyzes relevant technical records without modifying source evidence.
- **Privacy/compliance/legal representatives:** determine notification, healthcare-data, employment, legal-hold, and regulatory duties.
- **Communications owner:** manages approved internal and external communications.

Avoid assigning a potentially implicated account holder as the sole incident decision-maker.

## 1. Detect and Triage

Record the UTC detection time, reporter, affected environment, observed behavior, case/evidence/report references, suspected accounts, and current service state. Relevant indicators include repeated login failures, unexpected role/assignment changes, denied cross-case requests, unknown downloads, security audit gaps, evidence/report hash mismatch, backup mismatch, exposed secrets, debug exposure, or host compromise.

Do not place passwords, cookies, API keys, protected health information, or raw evidence in tickets or chat messages. Use approved protected channels.

## 2. Preserve

- Restrict access to authorized responders.
- Preserve application/reverse-proxy/OS logs, the current database, security audit export, configuration metadata without secret values, verified backup manifests, and affected file hashes.
- Create working copies; do not analyze the only copy.
- Record collector, time, source, method, hash, storage location, and transfers.
- Do not regenerate reports, reparse evidence, rebuild timelines, or edit findings merely to investigate a security incident; those actions can change derived state.

Application audit records help reconstruction but are not a remote immutable log. Corroborate them with host, proxy, identity, and network records.

## 3. Contain

Choose proportionate containment while preserving evidence:

- Disable an affected non-final account, reassign sole-owned cases first, and reset its credentials.
- Rotate an exposed `SECRET_KEY` or AI credential through the approved secret process. A secret-key change invalidates all browser sessions.
- Block direct application access, malicious sources, or compromised hosts at the trusted network boundary.
- Stop Waitress if ongoing activity threatens confidentiality or integrity.
- Disable AI if its credential or data boundary may be affected.
- Do not delete suspicious accounts, audit events, backups, evidence, or reports during initial containment.

If the final Administrator is implicated, follow an out-of-band recovery procedure with system-owner approval; do not weaken the last-administrator safeguard through an ad hoc web change.

## 4. Analyze Scope and Impact

Determine:

- Authentication success/failure and session timeline
- Account, role, activation, password-reset, and case-assignment changes
- Cases and direct/indirect record identifiers accessed
- Evidence/report downloads and integrity verification results
- Changes to case metadata, derived runs, reviews, or reports
- Audit completeness and any database/host-level access outside the application
- Secrets, personal data, protected health information, or regulated records involved
- Backup availability, integrity, age, and filesystem coverage

An evidence/report/backup mismatch is an alert, not automatic proof of malicious alteration. Preserve both the expected hash and observed bytes, investigate storage and operational causes, and avoid silently replacing the recorded hash.

## 5. Eradicate and Recover

- Remove the verified cause, patch affected components, rotate compromised credentials, and review every privileged account.
- Restore only from a separately verified backup under the offline process in `DEPLOYMENT.md`.
- Apply reviewed migrations and run `security-check` before restart.
- Validate authentication, case isolation, role matrix, CSRF, headers, audit recording, evidence/report downloads, evidence/report hashes, database integrity, and backups.
- Compare case/evidence/event/timeline/finding/claim/report counts and approved fingerprints to the preserved pre-incident baseline.
- Increase monitoring during a documented observation period.

## 6. Notify and Close

Privacy, legal, compliance, and communications owners determine notification obligations and timing. Preserve decision records even when notification is not required. Do not make independent breach or attribution claims from application audit records alone.

Closure requires documented scope, root cause, affected assets and people, containment/recovery actions, integrity validation, residual risk, approvals, and follow-up owners/dates.

## Post-Incident Improvement

Update the threat model, tests, runbooks, monitoring, training, access reviews, backup restore evidence, and architecture decisions. Track actions to completion. Security fixes must retain case isolation and must not rewrite original evidence or obscure historical investigative/audit records.
