# MedForensics AI v1.0 User Manual

## Safety and Access

Use only synthetic evidence unless an accountable organization has completed independent legal, privacy, security, retention, and deployment approval. Accounts are issued by an Administrator; there is no self-registration. Sign out when finished and never share credentials.

## Roles

- **Administrator:** Manages users, assignments, readiness, audit records, and all cases.
- **Investigator:** Creates cases and performs analysis when assigned as Owner or Contributor.
- **Reviewer:** Reviews assigned cases/findings/verification results according to assignment; cannot perform general investigation mutations.
- **Auditor:** Reviews security audit records and authorized case data according to configuration; does not alter forensic records.

## Complete Workflow

1. **Sign in.** Use the account issued by the Administrator. Change a temporary password when required.
2. **Create a case.** Select **Create Case**, enter synthetic organization/incident metadata, and save.
3. **Upload evidence.** Open the case, select **Upload Evidence**, choose a supported UTF-8 CSV/JSON/TXT/LOG file, and record its type/source/notes.
4. **Verify integrity.** Open the evidence record and run **Verify Integrity**. `Verified` means the current bytes match the original recorded SHA-256 digest.
5. **Parse evidence.** Select **Parse Evidence**. Review the parsed/skipped counts and warnings; parsing independently rechecks the hash.
6. **Review events.** Search/filter by identity, address, source, severity, category, and evidence. Open an event to see its source record and evidence link.
7. **Build the timeline.** Return to the case and select **Build Timeline**. Review confirmed and unresolved-time records. Annotations remain separate from source events.
8. **Run detection.** Select **Run Detection**, inspect rule thresholds and supporting events, then record the investigator status/note/conclusion.
9. **Use AI only when approved.** Open the AI assistant. Treat all output as assistance, verify every reference, and do not interpret it as evidence.
10. **Create claims.** Write one atomic factual statement. Avoid compound, subjective, legal, medical, identity, or intent conclusions.
11. **Verify and review claims.** Inspect elements, score components, supporting/contradictory/context links, gaps, limitations, staleness, and history. Record an investigator decision separately.
12. **Generate a report.** Select sections and preparation metadata. Include AI only when an approved grounded run exists. Verify the PDF hash and review all output formats.
13. **Review audit/export.** Administrators/Auditors can review security activity. Authorized users can export timeline, findings, claims, audit CSV, and report files.

## Interpreting Status

- `Mismatch` or `Missing` evidence must be investigated; never replace the original hash to hide a mismatch.
- Missing/uncertain timestamps remain visibly qualified and are never invented.
- A finding is an investigative lead, not proof.
- Absence of support is an evidence gap, not automatically a contradiction.
- `Unable to Determine` is the correct result for conclusions outside the available deterministic record.
- `Stale` means source context has changed since a derived run/report was created; rerun and review rather than editing history.

## Common Problems

- **Site cannot be reached:** start the application from the project folder with `.\.venv\Scripts\python.exe run.py`, then open `http://127.0.0.1:5077`.
- **PowerShell says `.venv` cannot be loaded:** you are likely in the wrong folder. Use `Set-Location` to the project first and prefix the path with `.\` when invoking directly.
- **AI unavailable:** this is a safe state. Continue with deterministic features.
- **Upload rejected:** confirm supported extension/MIME, UTF-8 text, non-empty content, no binary bytes, and size under 10 MB.
- **Forbidden/not found:** ask an Administrator to check the active case assignment and access level.

## Operational Boundary

Do not expose local storage directories, edit SQLite directly during operation, modify uploaded evidence bytes, share generated reports without authorization, or treat the application as a clinical/legal decision-maker. Follow `DEPLOYMENT.md`, `SECURITY.md`, and `INCIDENT_RESPONSE.md` for controlled operation.
