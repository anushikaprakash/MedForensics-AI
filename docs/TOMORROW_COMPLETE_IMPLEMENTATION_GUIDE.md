# MedForensics AI — complete implementation and demonstration guide

Prepared from the current source tree and local demonstration database on 19 October 2026. The project is a **synthetic academic healthcare digital-forensics platform**. It does not use real patient data, decide guilt, make clinical decisions, or claim production hospital approval.

## 1. The whole application in one picture

```text
Synthetic evidence source
  |-- manual file upload
  |-- authenticated Meridian Digital Twin package/stream
  |-- virtual Edge telemetry
  `-- authorized forensic acquisition
                |
                v
       preserved original bytes
                |
          SHA-256 integrity
                |
          format-specific parser
                |
          normalized events
                |
       deterministic timeline
                |
       +--------+---------+
       |                  |
       v                  v
 explicit rules      MFAI-Core v3
 findings            seven-class suggestion
       |                  |
       +--------+---------+
                |
       specialist forensic tools
                |
       investigator review and claims
                |
       versioned final report
                |
       PDF/manifest SHA-256 verification
```

The central design rule is traceability. A conclusion must lead back through stored results and normalized events to a preserved evidence item. The software keeps deterministic rule findings, machine-learning suggestions, third-party tool output, and human conclusions separate.

## 2. What runs when the app starts

The main entry point is `run.py`. It loads `.env`, calls the Flask application factory, and starts MedForensics on `127.0.0.1:5077`. The application factory in `app/__init__.py` loads configuration, initializes SQLAlchemy, migrations, login management, CSRF protection and rate limiting, registers the blueprints, installs central security hooks, and prepares storage directories.

Meridian is a separate Flask application started by `run_meridian.py` on `127.0.0.1:5088`. It has its own database. MedForensics connects to it through authenticated HTTP; the two applications do not share database tables.

Use the supported launcher from PowerShell:

```powershell
cd "C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI"
.\scripts\windows\stop_medforensics_demo.cmd
.\scripts\windows\start_medforensics_demo.cmd
```

The launcher starts both services, waits for `/health` on both ports, writes logs under `logs/startup`, and opens MedForensics. If a service is already listening, it avoids launching a duplicate.

Useful checks:

```powershell
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:5077/health
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:5088/health
Get-Content .\logs\startup\medforensics_startup.log -Tail 30
Get-Content .\logs\startup\meridian_startup.log -Tail 30
```

There is no public registration. An administrator creates accounts:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
```

The current local configuration enables the frozen MFAI-Core v3 bundle and final demonstration features. The optional hosted language-model assistant is a separate subsystem and is disabled in this local configuration.

## 3. Technology stack

| Layer | Implementation |
|---|---|
| Web application | Python Flask application factory and blueprints |
| Pages | Server-rendered Jinja templates |
| Browser behavior | Vanilla JavaScript; no SPA framework |
| Styling | Shared monochrome CSS design system |
| Database | SQLAlchemy models, SQLite for the local demo |
| Schema changes | Flask-Migrate/Alembic migrations |
| Authentication | Flask-Login, server sessions, scrypt password hashes |
| Request protection | Flask-WTF CSRF, rate limiting, role/case authorization hooks |
| Evidence/artifacts | Contained local filesystem storage plus database metadata |
| Local classifier | NumPy feed-forward neural network, MFAI-Core v3 |
| Reports | Versioned HTML/PDF/JSON/manifest artifacts |
| Specialist tools | Autopsy, Volatility 3, TShark, Wireshark, YARA and ExifTool adapters |

The database stores identity, metadata, relationships, hashes, status and analysis history. Large original files and generated artifacts stay in protected filesystem roots. Analysis does not rewrite the preserved original.

## 4. Login, roles and authorization

Every browser page except the login, static files and narrowly defined service APIs passes through a central request hook before the route runs.

The hook performs these checks:

1. Confirm that the account is authenticated and active.
2. Compare the session version with the user record so an administrator can invalidate old sessions.
3. Enforce idle-session timeout.
4. Redirect users who must change their password.
5. Resolve indirect objects such as an evidence ID, event ID, finding ID, tool run ID or report ID back to its owning case.
6. Apply the application role and active case assignment.
7. Reject unauthorized mutations, including all mutations on archived cases.

Application roles are Administrator, Investigator, Reviewer and Auditor. Case assignments are Owner, Contributor, Reviewer and Viewer. Administrators have global administration rights. Investigators normally write only to cases where they are Owner or Contributor. Reviewers perform review operations on permitted cases. Auditors inspect permitted records and audit history.

State-changing browser requests use POST and a CSRF token. Security headers restrict framing, content sources, MIME sniffing, referrer data, camera, microphone and geolocation. Login failures use a generic response and are rate-limited. Audit records redact credentials and raw form secrets.

## 5. Shared interface and navigation

The header contains the brand, authorized search, notifications and the account menu. Search returns only records the current user is allowed to see; knowing an object ID does not bypass access control.

The bottom navigation links to Dashboard, Cases, Evidence, Reports and Settings. The selected destination uses a dark pill. Icons come from the same monochrome SVG family. The account settings page stores profile preferences and notification choices per user. Theme and interface density are browser preferences. Three-dot buttons on cards open a small card menu that can collapse or expand the panel.

Notification switches now persist in the user record. Case Updates, Evidence Analysis, Team Activity and System Alerts determine which categories appear in the notification popover. A saved switch changes presentation of notifications; it does not disable forensic processing or security auditing.

## 6. Dashboard

The dashboard is computed from authorized database records every time it is opened. It is not a static picture and does not invent live hospital telemetry.

It presents:

- case counts and active case counts;
- evidence totals;
- open rule findings or alerts;
- recent cases, incidents, evidence and activity;
- case risk/readiness summaries;
- database, storage, model, Meridian connector and tool health.

The system-health result is deliberately conservative. A missing external tool or disconnected Meridian connector can produce “Needs attention” while ordinary case pages still work.

## 7. Cases and investigation state

A Case is the authorization and evidence boundary for one investigation. It owns assignments, evidence, normalized events, timeline runs, detection runs, findings, AI records, claims, tool runs, reports and packages.

Creating a case records a non-reusable public case reference such as `MF-2026-0032`, title, synthetic organization, incident type, status, priority, description, creator and timestamps. The case workspace presents the same records through Overview, Evidence, Events, Timeline, Findings, AI Insights, Forensic Tools, Claims, Custody/Provenance and Reports.

The workflow is computed from stored records. It has ten visible stages:

1. Case created.
2. Evidence collected.
3. Evidence integrity verified.
4. Evidence parsed.
5. Events extracted.
6. Timeline built.
7. Detection completed.
8. Findings reviewed.
9. Claims verified.
10. Report generated.

Each stage can be Not Started, Ready, In Progress, Completed, Stale or Needs Attention. For example, uploading new evidence after a timeline and report were created can make those old products stale. The system retains them as historical versions rather than silently updating history.

Readiness uses eight concrete components: evidence present, integrity verified, parsing complete, current timeline, current detection, findings reviewed, claims reviewed and current report.

Archiving a case makes it read-only; it does not delete the evidence or history. An authorized restore action is audited.

## 8. Start Investigation and connected investigations

The Start Investigation page asks for an investigation title, application name, application URL and connection type. A URL by itself is not treated as authorization.

There are two important modes:

- **Authenticated Meridian connector:** MedForensics performs a bounded health/authentication check, receives authorized synthetic records or a signed package, preserves them as evidence and then runs the normal pipeline.
- **URL only / limited evidence:** the URL is recorded as context, but the application does not scrape, exploit or access an arbitrary target. Analysis remains limited until authorized evidence is supplied.

The connected workspace has five visible areas: Overview, Evidence & Timeline, AI Analysis, Forensic Analysis and Final Report. The Analyze action orchestrates existing services; it does not create a second hidden analysis engine.

## 9. Evidence intake and integrity

Evidence can enter through a manual synthetic upload, validated Meridian import, virtual Edge batch or authorized forensic acquisition.

For a manual upload, the server:

1. Validates the form, extension, size and case permission.
2. Allocates a unique evidence reference such as `EV-2026-0080`.
3. Generates a random contained storage filename rather than trusting the uploaded filename as a path.
4. Streams the file to controlled storage.
5. Computes SHA-256 in chunks while handling the bytes.
6. Stores the original filename as metadata, plus size, source, type, uploader and integrity state.
7. Adds an append-only evidence audit event.

“Verify Integrity” reads the currently preserved bytes, computes SHA-256 again and compares it with the intake hash. The outcome is Verified, Mismatch or Missing. A matching hash proves that the current bytes match the originally recorded bytes; it does not prove that the source told the truth or that collection outside the application was lawful.

Deletion is controlled: the file is quarantined, the database transaction is attempted, and the file is restored if the transaction fails.

A Meridian ZIP import validates archive-member paths and limits, verifies the manifest and the SHA-256 of every artifact, and keeps synthetic ground-truth labels outside the inference inputs.

## 10. Parsing and normalized events

The normal parser path supports CSV, JSON, TXT and LOG evidence. Packet captures, memory images and disk images go to specialist forensic tools instead.

Before parsing, the service verifies that the evidence file exists and still matches its recorded hash. It then creates a versioned ParsingRun and maps each accepted record into shared fields such as:

- timestamp and timestamp quality;
- source system and category;
- action and description;
- actor/username;
- IP address, device and host;
- severity;
- source-record reference;
- parser confidence, status and warnings.

Results are staged before replacement. If a new parse fails, the transaction rolls back and the previously successful normalized events remain available. The application shows malformed or missing timestamps rather than inventing a time.

## 11. Timeline reconstruction

Building the timeline creates a versioned TimelineRun and TimelineEntry records. Confirmed timestamps are ordered chronologically; unresolved timestamps are kept visible after timestamped events. A stable internal identifier breaks ties so the same source state produces the same order.

Timestamp states include Confirmed, No Timezone, Estimated and Missing. Entries retain their source event link. Investigators can add notes, bookmarks and importance without modifying the source event. Rebuilding creates another run and preserves the earlier timeline.

## 12. Deterministic detection rules

The rule engine reads normalized events and creates versioned DetectionRun and ForensicFinding records with rule ID, explanation, severity, confidence factors, time range and explicit supporting-event links.

The implemented rule families are:

| Rule | Trigger summary |
|---|---|
| `AUTH-001` | At least 5 failed logins in 10 minutes for the same username/IP/host; 10 or more raises severity. |
| `AUTH-002` | At least 3 failures followed by a success within 15 minutes for the same identity and network/host context. |
| `RANSOM-001` | Explicit encryption/ransom indicators or ordered correlated ransomware-like stages within 5 minutes. |
| `EHR-001` | High-volume EHR activity, off-hours activity, or explicit abnormal/bulk access indicators. |
| `DEVICE-001` | Explicit medical-device configuration, firmware, calibration, mode or access-control change. |
| `NETWORK-001` | Concentrated blocked connections or fan-out to several hosts from the same source IP in a short window. |
| `SYSTEM-001` | Explicit offline, unavailable or disconnected system events within a short window. |

A rule failure is contained so one broken rule does not convert other analysis into success. Findings require valid source events. A finding states observable conditions; it does not prove intent, patient impact, legal liability or guilt. An investigator records a separate review decision.

## 13. MFAI-Core v3

MFAI-Core v3 is a local classifier implemented with NumPy. It is not ChatGPT and does not require the optional hosted AI assistant.

For one timestamped event, the runtime builds 41 numerical features from the target event and a trailing 30-minute same-case context window ending at that event. It excludes future records, simulator labels, generator identifiers and other answer shortcuts.

The frozen architecture is:

```text
41 inputs -> 32 ReLU -> 16 ReLU -> 8 ReLU -> 7 softmax scores
```

It has 2,071 learned parameters. The seven output classes are:

1. `NORMAL`
2. `AUTHENTICATION_ANOMALY`
3. `NETWORK_ANOMALY`
4. `SUSPICIOUS_EHR_ACCESS`
5. `FILE_RANSOMWARE_ACTIVITY`
6. `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`
7. `SYSTEM_AVAILABILITY_INCIDENT`

Training used synthetic Meridian Dataset v3.0.0: 24,200 training rows, 6,400 validation rows, 3,200 robustness rows and 4,800 locked-test rows, for 38,600 total. Six candidate networks were compared. The selected candidate was `C32_WEIGHTED`. Validation fitted a temperature of 1.59 and a confidence threshold of 0.78. The locked test was opened once after the design was frozen.

Recorded locked metrics are 85.35% accuracy, 88.03% macro F1, 93.99% balanced accuracy and 34.79% normal false-positive rate. The high normal false-positive rate is a documented limitation and a major reason the model cannot act autonomously.

At runtime the bundle verifies hashes for the weights, architecture, feature contract, preprocessing, labels and calibration. A successful MFAIAnalysisRun stores:

- target event and evidence references;
- all seven scores and selected class;
- calibrated confidence and confidence flag;
- model/preprocessing/calibration/contract hashes;
- context cutoff, count and fingerprint;
- supporting and opposing feature sensitivities;
- operator and timestamp;
- human review state and note.

An identical event, model and context request reuses the existing result. “Explicit reanalysis” deliberately creates another linked version. Merely viewing a result or generating a report never reruns the classifier.

Feature sensitivities are calculated by perturbing an input and observing the selected score. They explain model behavior; they are not causal proof. A human marks the result Supported, Not supported or Inconclusive after comparing the source evidence, rule findings and tool output.

## 14. Optional hosted AI assistant

The optional assistant is a separate, disabled-by-default subsystem. If configured, it receives a bounded, redacted set of same-case structured records. Its response must pass a schema and all cited references must resolve to the same case. Failure returns an honest unavailable/error state.

The assistant does not control hashing, parsing, timelines, deterministic detection, claims, access control or reporting. Do not describe MFAI-Core v3 as an LLM and do not claim that the disabled hosted assistant is running.

## 15. Claims and human conclusions

A Claim is a proposition entered by an investigator. The verifier breaks it into required elements, searches same-case evidence-derived records, and keeps support, contradiction and missing information distinct.

Its scoring considers completeness, source diversity, temporal proximity, evidence integrity and parser quality. Possible system results include Supported, Partially Supported, Contradicted, Insufficient Evidence and Unable to Determine.

Absence of a supporting record is not automatically contradiction. Correlation is not proof of causation, diagnosis, liability or guilt. The investigator’s review is stored separately so the automated result is never overwritten by the human conclusion.

## 16. Specialist forensic tools

MedForensics coordinates specialist applications; it does not pretend to replace them. Compatibility is selected from evidence category and extension:

| Tool | Evidence/use | Workflow |
|---|---|---|
| Autopsy | Disk and logical file-system evidence | Prepare a desktop handoff, analyze in Autopsy, export a supported report, import and attest the result. Launch alone is not completion. |
| Volatility 3 | Memory images | Run an allowlisted plugin with the required operating-system symbols and capture output. |
| TShark | PCAP/PCAPNG/CAP | Perform command-line packet decoding and persist reportable output. |
| Wireshark | PCAP/PCAPNG/CAP | Open a read-only desktop inspection with `-r`; use TShark for captured report output. |
| YARA | Supported files | Apply managed rules. A match is an indicator, and zero matches is valid. |
| ExifTool | Files/media metadata | Extract available metadata and preserve warnings for unsupported content. |

Before a run, the adapter verifies the evidence hash. CLI tools are launched with an argument array rather than a shell string, with timeouts and output limits. After completion, the original is hashed again. The run stores actual tool version, operation, status, summary, captured/normalized results, operator, start/end times and pre/post hashes. Derived artifacts receive their own hashes and custody events.

The current workstation detects Autopsy 4.23.1, Volatility 3 2.28.0, TShark 4.6.4, Wireshark 4.6.4, YARA 4.5.5 and ExifTool. ExifTool is detected, but its current version probe has returned an operating-system error, so verify it before relying on a live ExifTool demonstration.

An unavailable tool, incompatible file or failed command remains unavailable/failed. The UI must never create a fake successful run.

## 17. Forensic acquisition

The acquisition page creates an evidence-preserving RAW/DD image from an **authorized uploaded source file or existing image**. It does not perform unrestricted device exploitation.

The user selects a case and source, supplies a source description, chooses a compatible evidence type and format, and confirms authorization. The service then:

1. stages and contains the supplied source;
2. records the source hash and size;
3. reads the source sequentially;
4. writes a byte-for-byte RAW/DD image;
5. computes an independent image hash;
6. rehashes the source after reading;
7. compares source/image sizes and hashes;
8. records acquisition events and an `ACQ-...` reference;
9. creates a normal Evidence record only after verification succeeds.

The workflow never formats, mounts, deletes or writes back to the supplied source. Physical raw-device capture is not enabled. E01 is offered only when a supported acquisition tool is detected; RAW/DD is the verified built-in path.

## 18. Reports

Reports are versioned projections of records already stored in the case. Generating a report does not rerun parsing, detection, MFAI or external tools.

The generator snapshots the included record state, assigns an `RP-YYYY-NNNN` reference and case version, renders into a temporary directory, computes hashes, then atomically promotes the completed output. If generation fails, previous reports remain intact.

The connected final forensic PDF has these 18 numbered sections:

1. Executive summary
2. Incident details
3. Evidence inventory
4. Forensic acquisition
5. Metadata analysis
6. Incident timeline
7. Deterministic detection
8. MFAI event analysis
9. MFAI sequence analysis
10. Attack-chain correlation
11. Forensic tool analysis
12. Tool status graph
13. Evidence distribution graph
14. Multi-tool correlation
15. Human investigator review
16. Chain of custody/provenance
17. Final investigator conclusion
18. Report integrity

Charts are derived from stored data. A missing result is shown as unavailable; the renderer does not invent content to fill a section. Output can include PDF, HTML, JSON and a manifest with references and SHA-256 values.

The final PDF cannot contain its own final hash because inserting that hash would change the PDF bytes. Therefore, the completed PDF hash is stored in the database and external manifest. “Verify report” rehashes the file and returns Verified, Mismatch or Missing.

## 19. Investigation packages and provenance

An investigation package exports selected metadata and derived results by default, not unrestricted original evidence. The package writer uses safe ZIP member names, hashes each member, creates a manifest, then hashes the final ZIP. Package verification checks both the final archive and its members.

Provenance pages walk actual database relationships from evidence to events, findings, MFAI records, tool artifacts, claims and reports. Broken or cross-case links appear as warnings; the system does not fabricate a repair. Evidence audit events, global security audit records, tool custody events and report history provide complementary traceability.

## 20. Meridian Digital Twin and monitoring

Meridian is a separate fictional hospital environment. It generates deterministic synthetic identity, EHR, network, device and availability telemetry. It does not simulate real patients, physiology, treatment or control of a medical device.

MedForensics authenticates to Meridian with the configured connector token and polls through HTTP. Collector state records the cursor so polling can resume. Incoming monitoring records are normalized; rule/MFAI correlation may produce an IncidentCandidate. A human must convert that candidate into a case. Candidate links retain source monitoring events, findings and MFAI records.

“Live monitoring” means the local synthetic Meridian source. It is not a connection to a real EHR, SIEM, Active Directory or clinical-device gateway.

## 21. Database record map

The main persisted record families are:

- identity/access: User, CaseAssignment and SecurityAuditLog;
- investigation: Case and ConnectedInvestigation;
- source: Evidence and EvidenceAuditLog;
- normalization: ParsingRun and NormalizedEvent;
- chronology: TimelineRun and TimelineEntry;
- rule analysis: DetectionRun, ForensicFinding and FindingEventLink;
- machine learning: MFAIAnalysisRun, MFAISequenceRun and links;
- optional assistant: AIAnalysisRun, AIInsight and AIReference;
- reasoning: Claim, ClaimElement, VerificationRun, record links and review;
- reports: ReportConfiguration, ReportGenerationRun, sections and references;
- tools: ForensicToolRun, ForensicToolArtifact and custody events;
- acquisition: ForensicAcquisition and acquisition events;
- exchange: Meridian import records and InvestigationPackage;
- monitoring: CollectorState, MonitoringEvent, IncidentCandidate and links;
- remote execution: ForensicWorker and ForensicWorkerJob.

Run/version tables are intentional. They preserve what the system knew and produced at a point in time.

## 22. Best demonstration data currently in the local database

The current local database contains 33 cases, 154 evidence records, 1,162 normalized events, 30 timeline runs, 45 detection runs, 101 rule findings, 697 MFAI event runs, 37 tool runs, 34 claims, 37 report runs and 8 connected investigations.

Use `MF-2026-0032` as the richest current end-to-end case: it has evidence, events, a finding, many MFAI receipts, four tool runs and multiple reports. Use `MF-2026-0033` as a benign control because it has evidence/events/tool results but no deterministic finding. The dedicated **Professor Demo** page also has fixed shortcuts to known historical demonstration records.

Do not say that a visible count is hard-coded. Explain that it is a projection of the currently authorized database records.

## 23. Recommended 15-minute demonstration

### Before the audience arrives

1. Start both services with the launcher.
2. Confirm both `/health` endpoints return HTTP 200.
3. Log in and keep the password private.
4. Open `http://127.0.0.1:5077/professor-demo` in one tab.
5. Open case `MF-2026-0032` in a second tab.
6. Confirm the Meridian connector and the forensic tool you plan to show are available.
7. Avoid editing or deleting prepared case records during the presentation.

### Presentation sequence

1. **Dashboard:** “These are authorization-scoped stored counts and current component states.”
2. **Cases & Detected Incidents:** distinguish incident candidate, connected investigation and case.
3. **Case Overview:** show the ten-stage workflow and explain Completed versus Stale.
4. **Evidence Detail:** show source metadata, recorded SHA-256 and click Verify Integrity.
5. **Events:** show normalized fields and the link back to the evidence record.
6. **Timeline:** show deterministic ordering and an unresolved timestamp if available.
7. **Finding:** open a deterministic rule result and point to rule ID plus supporting events.
8. **MFAI:** show all seven scores, model hash, context fingerprint, feature sensitivities and human review.
9. **Forensic Analysis:** show one completed tool run, actual version and matching pre/post hash.
10. **Final Report:** show included sections, open/download the PDF and click Verify Integrity.
11. **Audit/Provenance:** end by showing that each output is linked to source records and operator actions.
12. **Meridian:** if time permits, open port 5088 and explain that it is a separate synthetic source connected over authenticated HTTP.

Use prepared records for a reliable presentation. If you run a new operation live, point out the newly allocated run/reference ID so the audience can see that the action created a new auditable record.

## 24. A two-minute explanation you can memorize

“MedForensics AI is a local synthetic healthcare digital-forensics platform. A case is the authorization boundary. When evidence enters, the application preserves the original bytes, calculates SHA-256 and records provenance. Supported logs are parsed into normalized events, then a deterministic timeline orders those events without inventing missing times. Explicit versioned rules produce source-linked findings. Separately, MFAI-Core v3 converts one event and its previous 30 minutes of case context into 41 features and seven classification scores. It is a frozen NumPy neural network, not a language model, and every prediction stores the exact model hash and context fingerprint. Specialist tools such as TShark, Volatility, YARA and Autopsy operate through verified adapters that hash the input before and after. A human reviews findings, AI suggestions and claims. Finally, the report generator projects the stored records into a versioned PDF and manifest and verifies the final file with SHA-256. Every stage keeps history and links back to the source. The validated scope is a local synthetic academic demonstration, not autonomous or production clinical use.”

## 25. Questions you are likely to be asked

**What part is AI?**  
MFAI-Core v3 is the local learned classifier. The optional hosted assistant is separate and disabled. Hashing, parsing, timeline ordering, rule detection, authorization, claims and report generation are deterministic application logic.

**Is MFAI a large language model?**  
No. It is a 41→32→16→8→7 feed-forward network implemented with NumPy and containing 2,071 parameters.

**Did you train on real patient data?**  
No. The dataset and operational demonstration data are synthetic.

**How do you prove a file was not changed?**  
SHA-256 is recorded at intake and recomputed on demand and around tool runs. Matching hashes show byte identity; they do not prove source truth.

**Why have both rules and AI?**  
Rules provide explicit known thresholds and are easy to audit. MFAI can recognize learned combinations. Keeping them separate lets the investigator compare two different kinds of evidence-derived assistance.

**What does confidence mean?**  
It is classifier calibration/threshold metadata or a deterministic quality score for a specific subsystem. It is not probability of guilt or proof that an incident occurred.

**What happens when the AI is wrong?**  
The original prediction remains stored. A reviewer records Not supported or Inconclusive with a note. The system does not rewrite history to hide the error.

**Why is the normal false-positive rate high?**  
Ambiguous benign synthetic events remain difficult for the frozen model. The 34.79% locked-test normal false-positive rate is disclosed, which is why human review is mandatory.

**Does a URL let the app investigate another system?**  
No. A URL is context only. Connected access requires the configured authorized Meridian connector or supplied preserved evidence.

**Does the report rerun the AI?**  
No. It reads persisted, versioned results so the report is reproducible.

**Can reports or evidence be edited in place?**  
Original evidence is not rewritten. New analysis/report versions are created; old versions remain historical records.

**Is this production-ready for a hospital?**  
No. The verified scope is local, synthetic and academic. Production would require PostgreSQL, managed identity, TLS, secure cookies, Redis-backed rate limiting, centralized monitoring, durable protected storage, backups/recovery, privacy/legal/clinical review, external validation and organizational authorization.

## 26. Failure behavior to explain honestly

- Missing evidence becomes Missing; it is not marked verified.
- A hash mismatch blocks trustworthy parsing/tool processing.
- Unsupported formats remain unsupported.
- Failed parsing preserves the last successful event set.
- Missing timestamps remain unresolved.
- A rule can produce no findings, which is valid.
- Low-confidence MFAI remains a suggestion and requires review.
- An unavailable external tool remains unavailable.
- A failed report build does not replace previous reports.
- A disconnected Meridian connector does not become a fake live feed.
- Unauthorized requests receive a denial before the case route executes.

## 27. Preflight and recovery commands

Verify the database migration and MFAI bundle:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db current
.\.venv\Scripts\python.exe -m self_ai.v3.release verify
```

Create a database backup before changing demo data:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py create-backup
.\.venv\Scripts\python.exe -m flask --app run.py list-backups
```

Run the full test suite if you have enough time:

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests self_ai\tests -q -p no:cacheprovider
```

If a page looks old after frontend changes, press `Ctrl+F5`. If a service fails, inspect the startup logs. Do not start repeated copies of `run.py`; stop both services with the stop script and use the launcher again.

## 28. Scope statement

The honest final claim is: **MedForensics AI demonstrates a complete, traceable digital-forensics workflow over synthetic healthcare-security data, with evidence integrity, deterministic analysis, a reproducible local classifier, specialist-tool orchestration, human review, auditing and versioned reports.** It does not establish clinical, legal, hospital, privacy-regulatory or real-world forensic certification.
