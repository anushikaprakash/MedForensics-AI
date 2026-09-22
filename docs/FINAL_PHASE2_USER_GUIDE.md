# Final development Phase 2 — investigator user guide

This guide describes the existing local synthetic investigation workflow, not a hospital deployment. No default password is supplied. Keep both PowerShell windows running while demonstrating.

## Start MedForensics

Open PowerShell in the project folder (not C:\Windows\System32):

```powershell
Set-Location -LiteralPath 'C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI'
$env:MEDFORENSICS_HOST = '127.0.0.1'
$env:MEDFORENSICS_PORT = '5077'
.\.venv\Scripts\python.exe -B run.py
```

Open http://127.0.0.1:5077/login. The URL only works while the server is running. Do not double-click a template HTML file. If startup fails, read the terminal error; do not repeatedly change ports or start a second copy against the same data.

## Start independent Meridian

In a second PowerShell window:

```powershell
Set-Location -LiteralPath 'C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI'
$env:MERIDIAN_HOST = '127.0.0.1'
$env:MERIDIAN_PORT = '5088'
.\.venv\Scripts\python.exe -B run_meridian.py
```

Open http://127.0.0.1:5088/. Meridian and MedForensics have independent persistence; transfer evidence using the portable ZIP, not a shared database. Defaults are instance/meridian.db and instance/medforensics.db. An explicit database environment override can change this: consult Readiness and [Phase 1 separation instructions](FINAL_PHASE1.md).

For a deliberately fresh, empty synthetic Meridian installation only, stop its server and bootstrap once:

```powershell
.\.venv\Scripts\python.exe -m flask --app run_meridian.py init-db
.\.venv\Scripts\python.exe -m flask --app run_meridian.py create-admin
```

Follow the prompts privately. This is not a production migration procedure. To retain an old shared installation, use the documented deliberate non-overwriting copy path instead. Phase 2 did not initialize, copy or reset your actual databases/accounts.

## Sign in and access

Use an administrator-issued account for that specific application/database. Credentials are case-sensitive; repeated failures can lock an account. There is no public registration and SSO is not configured. Ask the project administrator to manage accounts through Users. Do not reuse credentials printed by disposable QA servers: those accounts exist only in temporary databases.

An administrator can create/edit permitted users, activate/deactivate supported accounts, reset passwords and manage case assignments. Protected account and owner rules remain enforced. Investigators need an assignment; Reviewer/Auditor access is read-only as configured. Missing authorization generally returns 404 to avoid revealing that a record exists.

## Create or select a case

Choose Cases → Create New Case, enter the required case information, and submit. Check the new case reference, then refresh to confirm persistence. Cases supports search, status, priority and lifecycle filters. Open View to reach the central workspace. Edit Case changes supported metadata; use the existing status/lifecycle controls rather than editing database rows.

The workspace links directly to Evidence, Normalized Events, Timeline, Findings, Local AI Insights, Claims, Custody / Provenance and Reports. Archived cases are read-only under the existing policy; closed status and archived state are not interchangeable.

## Generate a Meridian package

Sign in to Meridian, create its synthetic topology with its setup control if it is empty, and open the simulation control page. Choose the normal scenario or SCN-RANSOMWARE-001, configure the synthetic start/time/volume fields, and start the simulation. Inspect the completed session. Use Generate Evidence, then download the evidence package ZIP.

These are generated cybersecurity records, not patient records or actual ransomware execution. Export does not insert a forensic case into MedForensics. The two-app regression tests exercise the same HTTP forms and download routes with separate temporary databases.

## Import evidence

In MedForensics open Evidence → Import Meridian Package. Select the ZIP and choose a new case or a permitted existing case. Submit, then inspect the import result: manifest/artifact validation and hashes must succeed. A failed validation is not a successful import. Open the resulting case and evidence inventory.

For manual intake choose Upload Evidence from a case. Supported text formats are CSV, JSON, TXT and LOG under the configured size/type policy. Do not upload PCAP, memory images, disk images or real patient information expecting them to be parsed.

## Inspect and verify original evidence

The inventory shows source, size, format, SHA-256 disclosure, latest processing status and integrity. Open View. Evidence detail shows metadata, recorded hash, parser history, custody entries and linked findings. Click Verify Integrity and read the outcome: Verified, Mismatch, Missing or Error. Never treat a missing file or mismatch as verified.

Download Original returns retained source bytes; the workflow tests recompute SHA-256 over the download and compare with the recorded upload hash. Hash equality establishes byte consistency against the recorded reference, not the truth of the file's contents. New custody operations record the signed-in operator; old history is not rewritten.

## Parse and inspect events

Choose Parse Evidence on evidence detail. Read completion/error feedback, then View Extracted Events or View Parsing History. Parsing runs and normalized records are persisted. Unsupported/malformed input must be reviewed, not silently substituted with example records.

Normalized Events supports current filters and pagination. Open an event to inspect timestamp, category/action, severity, identity/host/source fields where supplied, and the original evidence link. Missing source fields remain missing.

## Build the timeline

From the case select Timeline. Build Timeline, or Rebuild Timeline when appropriate, and read the result. Review chronological entries, unresolved timestamps/warnings, and source links. Open an entry to use its supported note/bookmark/importance controls. Refresh to verify stored changes. A timeline is a reconstruction from available events, not a complete history of the hospital.

## Run deterministic detection

From the case workspace use Run Detection. Analysis opens Forensic Findings and links to evidence/parsing/integrity, local MFAI and claims. Detection uses seven existing deterministic rules. Results show rule, severity, rule-match confidence, supporting events, status and time range. Rule-match confidence is not neural-model accuracy.

Threat Detection aggregates current stored findings from authorized cases. Filter by severity and review state, then open a finding. It is not a live hospital threat feed.

## Review findings

Open a finding, follow the supporting event/evidence links, and use the supported review status, note, bookmark or conclusion controls. Save and refresh. Explain what the evidence supports and what it does not. New detection runs have their own history; current results are distinguished from historical runs.

For the normal-control demonstration expect zero unjustified findings. For the ransomware-like scenario inspect RANSOM-001 and authentication rules where the generated events satisfy them. Do not infer an actual incident merely because a rule fired.

## Enable and use frozen local MFAI v1

Stop MedForensics with Ctrl+C. In the same project PowerShell window:

```powershell
$env:MFAI_ENABLED = 'true'
.\.venv\Scripts\python.exe -B run.py
```

Process environment overrides .env. This enables the existing frozen bundle; it does not train, choose a new model or run locked evaluation. Leave AI_ENABLED unchanged/off: the optional external assistant is a different feature and is not required.

Open a case → Local AI Insights → Local MFAI Status. Verify Enabled and bundle/configuration verification. Return to AI Insights and choose Analyze Event beside a normalized event. The real path builds 40 features, applies frozen preprocessing, runs the existing local neural classifier and presents seven class scores, suggested class, model version, prediction time and source links.

If disabled, the page says so. If bundle/configuration verification fails, it reports unavailability; deterministic workflows remain usable. No synthetic assistant output is substituted.

Scores are softmax outputs, not calibrated incident-truth probabilities. AI suggestion ≠ forensic proof. Event-page/AI Insights predictions are intentionally ephemeral: a fresh GET clears them. Re-run explicitly. Audit receipts persist, but they are not a saved full prediction history. Existing report generation can include its supported bounded MFAI snapshot when explicitly configured; no major AI persistence schema was added.

To return to disabled mode, stop the server, then:

```powershell
$env:MFAI_ENABLED = 'false'
.\.venv\Scripts\python.exe -B run.py
```

This phase enabled MFAI only in temporary TEST configuration; your .env/default flags were not changed.

## Claims, custody and provenance

Choose Claims → Create Claim, enter the supported fields, save and Verify. Inspect the deterministic classification, matching links and explanation. Review or add supported links as needed. This assesses a claim against available records; it cannot prove absolute truth.

Choose Custody / Provenance or Evidence Lineage from a case, or Trace Evidence from an evidence item. Follow finding → event → evidence/source and report references. The evidence detail history identifies actor, operation and timestamp. Audit provides case-scoped records and filters for permitted auditors; unassociated/global receipts remain administrator-only.

## Generate, verify and download reports

Choose Reports → Configure Report. Set title, type, preparer and supported sections; generate and inspect the result. The report list and detail show real stored runs. Download PDF, HTML, JSON and evidence manifest from report detail.

Use Verify PDF Integrity. This rechecks the PDF against its stored SHA-256; it does not claim that every file in the directory was verified. Missing stored artifacts return a safe not-found response. Historical reports are snapshots and may be stale after later case changes; regenerate intentionally when needed.

## Supporting pages and presentation

- Command Center: real authorized case counts, findings and activity; no claimed live uptime or measured AI accuracy.
- Search: case references/titles and supported evidence, event, finding, claim and report metadata; result type/case/source links; maximum 60 results. It does not scan original evidence file contents.
- Readiness/System Health: inspect individual checks and qualifiers. Configured is not operationally verified. No hospital systems are connected.
- Research & Evaluation: existing synthetic experiment results and truthful unmeasured states. Do not run locked model evaluations or regenerate frozen metrics for this phase.
- Edge Lab: existing virtual synthetic device/session and telemetry workflow; physical ESP32 validation is pending and not required here.
- Demo Center: readiness and navigation for existing synthetic inputs. Its preparation command is shown explicitly and does not execute the investigation for you. AI Mode refers to the optional assistant; local MFAI has separate status.
- Users/Project Administrator: the same protected user-management implementation, not duplicate account systems.
- Settings: account details, supported password-change flow, and the existing header theme preference.
- About: release and scope information; no clinical/legal/production certification.
- Present: existing session toggle, not a slideshow builder. Use Exit Presentation to return.
- Sign out: ends the session.

## Suggested 10–15 minute professor demonstration

1. Explain synthetic-only scope and sign in.
2. Show the independently generated Meridian package and import result.
3. Open retained evidence, show SHA-256, verify and download it.
4. Show a parsing run, normalized event and its source link.
5. Build/show the timeline; add a review annotation.
6. Run detection; explain a finding by walking to its original source.
7. Change review status and refresh to prove persistence.
8. Run local MFAI once and explain why its score is a suggestion, not proof.
9. Show claim assessment, custody actor and provenance links.
10. Generate, verify and download a report.
11. Contrast the normal control (zero findings) with the incident scenario.
12. Close with limitations: no external forensic tools yet, no real hospital telemetry, no new training, no immutable evidence vault, and no claim of production readiness.

Do not present the 40-feature web checklist as a measure of forensic accuracy. Phase 3 tool integration and Phase 5 model/persistence work require separate authorization.
