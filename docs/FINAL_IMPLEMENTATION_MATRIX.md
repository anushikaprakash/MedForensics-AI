# Final authoritative implementation matrix

This is the authoritative capability list for the defined synthetic college/research build. A green classification is source-bound to `final_acceptance_receipt.json`; current runtime availability is shown separately in Readiness, System Health, Local MFAI Status, and Forensic Tools.

| Mandatory feature group | Visible | Backend connected | Persistent / authorized | Tested | Final classification |
|---|---|---|---|---|---|
| Authentication, logout, sessions, CSRF, roles, users and case permissions | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Command Center, real counts, recent activity and navigation | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| How It Works, Feature Status, System Map and Demonstration Mode | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Live Monitoring, collector state, stream, queue and failures | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Automatic normalization, deterministic rules and frozen MFAI v3 | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Incident Inbox, detail, disposition and incident-to-case | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Manual and incident-generated case management/workspace | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Evidence upload, Meridian import and preserved telemetry | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| SHA-256 integrity, download and derived artifacts | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| CSV, JSON, TXT and LOG parsing | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Safe generic-parser rejection for PCAP, image, memory and disk inputs | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Normalized events and source context | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Timeline generation, warnings, annotations and linkage | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Deterministic rule families, findings and review | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| MFAI v3 status, inference, seven scores, explanation and review | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| MFAI v3 training proof and locked-test governance | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Autopsy desktop bridge | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Volatility 3 | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| TShark | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Wireshark desktop companion | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| YARA | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| ExifTool | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Claims, custody and evidence/result lineage | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| PDF, HTML, JSON and manifest reports | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Authorization-scoped search | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Audit, readiness and system health | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Research & Evaluation and future-v4 explanation | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Meridian separate app/database, scenarios, packages and feed | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |
| Professor/demo workflow and owner guidance | Yes | Yes | Yes | Yes | VISIBLE + WORKING + TESTED |

## Important interpretation

- Parsing support is deliberately limited to CSV, JSON, TXT and LOG. PCAP, images, memory dumps and disk evidence stay available to compatible forensic tools and are not falsely parsed as logs.
- Incident correlation requires deterministic rule or multi-category severity context. MFAI alone cannot create an incident.
- Tool status means a real adapter/workflow, not that every executable is suitable for a cloud web server. Wireshark and Autopsy remain desktop workflows; the secure worker is the remote execution boundary.
- Real EHR, SIEM, Active Directory and medical-device gateway connectors are **NOT IMPLEMENTED / NOT CONFIGURED** and visibly marked outside the completed synthetic research scope.
- Real-hospital clinical validation, regulation, enterprise HA and autonomous decisions are not claimed.

Mandatory working-but-hidden features: **0**. Mandatory broken features: **0**, subject to the final source-bound receipt remaining valid.
