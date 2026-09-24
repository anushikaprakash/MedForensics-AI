# MedForensics AI — user guide

Final research interface, 24 September 2026. Synthetic academic investigation only.

## Start here

MedForensics preserves evidence, extracts events, builds a timeline and helps an investigator compare explicit rules, a local trained classifier and specialist forensic tools. It produces reviewable records and reports; it does not autonomously prove an incident or monitor a real hospital.

Open the running application at <http://127.0.0.1:5077/login>. Use your issued account. Do not open a template HTML file directly. If unreachable, start `run.py` from the project directory as described in `FINAL_OPERATION_GUIDE.md`; changing the URL does not start a server.

Select **How It Works** after login. Its ten-step guide explains each stage's purpose, recorded status and where to click. **System Map** connects the same layers. **Demonstration Mode** expands source/export/import into eleven steps and highlights the next unfinished core step. Choose **Investigation context → Show this case**. These guides read real records; opening one never completes an analysis.

## Cases

A case holds one investigation's evidence, people, events, findings, claims, analysis history and reports.

1. Select **Cases → Create New Case**.
2. Enter a meaningful title and synthetic hospital, choose incident type, status and priority, and save.
3. Open the case's **Overview** for stored progress and the suggested next step.
4. Navigate with **Case Workspace**: Overview, Evidence, Events, Timeline, Findings, AI Insights, Forensic Tools, Claims, Custody / Provenance, Reports.

**Manual case:** you know about an incident and create an investigation. This is supported now.

**Incident-generated case:** authenticated monitoring of the separate synthetic Meridian application creates a transparent candidate and an investigator converts it into a case. Real EHR, SIEM, Active Directory and medical-device gateway connectors are **not configured**.

Role and assignment permissions apply. Administrators manage users/access. Investigators operate writable assigned cases. Reviewers and auditors see permitted functions. Archived cases remain read-only. Hidden write controls do not grant permission through a direct URL.

## Evidence: upload or Meridian import

**Manual:** Case → **Evidence → Upload Evidence**. Select a synthetic file and provide type/source/description. Select **Upload evidence**, then **View** on its row.

**Meridian:** **Meridian Workflow → Open Meridian** opens a separate application (normally port 5088) with its own login. Generate and finish a synthetic scenario, then export its evidence package. Back in MedForensics, choose **Import Meridian Package**, select the ZIP and **Create New Investigation** or an existing writable case. Select **Validate and import package**. Inspect the import receipt and resulting case.

The importer checks package identity, archive limits/member names, manifest and artifact SHA-256 values. Protected scenario labels and ground truth stay outside inference inputs. An arbitrary ZIP is not a valid Meridian package.

On Evidence Detail, inspect the source, recorded SHA-256 and **Evidence audit trail**. Select **Verify Integrity** to compare current preserved bytes with that hash. Verified means matching bytes; Missing or Mismatch requires investigation. Never substitute originals to make verification pass.

Some historical development tool runs refer to originals no longer in local storage. Their records remain, but cannot prove current byte integrity. Upload current authorized synthetic files as **new evidence**, then create new runs for a demo. Do not overwrite history.

## Parsing and events

On compatible Evidence Detail, select **Parse Evidence**, then inspect **Events**, parsing counts/history and warnings. Parsers convert supported CSV/JSON/TXT/LOG sources into shared fields: timestamp, actor, action, device and source reference. Review unresolved times.

PCAPs, memory dumps and disk images are not ordinary log-parser inputs: use compatible forensic tools. Unsupported content is not evidence of an incident. Open event references to inspect their source links. Search/category/severity/source/order filters narrow the view without modifying originals.

## Timeline and deterministic detection

1. Open **Timeline → Build Timeline** after parsing; later runs use **Rebuild Timeline**. Inspect sequence, uncertainty, source links, notes and bookmarks.
2. Open **Findings** (sidebar **Analysis**), run detection and **View** a finding. Inspect rule ID, reasons, supporting events, severity and time range.
3. Review the finding and record notes/conclusion.

Rules use explicit deterministic conditions; MFAI uses learned weights. Outputs remain separate. Zero triggered rules can be valid. New evidence may make an older timeline/detection/report stale: rebuild deliberately, retaining history.

## MFAI: training and use

**Model Information** shows enabled/verified/disabled state and release identity. **Training History** compares recorded hashes connecting dataset manifest, configuration, candidate comparison, selected weights, pre-test freeze, one-time evaluation and application bundle. It never trains or reads locked-test rows.

| Recorded v3 item | Value |
|---|---|
| Source | Meridian Dataset v3.0.0, synthetic |
| Train / validation / robustness / locked test | 24,200 / 6,400 / 3,200 / 4,800 |
| Total / candidates | 38,600 / 6 |
| Selected candidate | C32_WEIGHTED |
| Architecture / parameters | 41 → 32 → 16 → 8 → 7 / 2,071 |
| Locked accuracy / macro F1 | 85.35% / 88.03% |
| Balanced accuracy / normal false-positive rate | 93.99% / 34.79% |

These are synthetic held-out metrics, not live dashboard accuracy or real-hospital validation. Training date was not separately recorded: the page distinguishes dataset generation and final evaluation dates. v3 is frozen. Do not retrain it or reuse its locked test for tuning; future research needs a separately versioned dataset/model and new untouched holdout.

### Run and review

1. Open the case's **AI Insights → Analyze Event** for a timestamped event. **Analyze Eligible Case Events** runs a bounded batch of newest timestamped case events (default 25, capped at 50 by configuration), not just the table page.
2. Select **View Predictions**, then a run reference or **Review AI Result**.
3. Inspect input/source, seven scores, confidence flag, feature sensitivities, model version/hash, operator and context cutoff/count/fingerprint.
4. Compare source evidence, rule findings and tool outputs. Choose Supported, Not supported or Inconclusive, explain why, and select **Save review**.

The network converts an input and its same-case 30-minute context window ending at the event timestamp into 41 numbers and seven class scores. Context includes the target and may include events at the cutoff. Historical receipts store context count/hash, not individual context IDs; the current events view is not a reconstruction of an earlier snapshot.

An identical event/model/context request reuses its stored result. **Explicit reanalysis** creates a new record, linking an identical-context predecessor when present. Reading results or generating a v3 report does not rerun/retrain the model. Unresolved timestamps are excluded from batch analysis and explained on individual requests.

| Class | Meaning |
|---|---|
| NORMAL | Routine or insufficiently suspicious activity |
| AUTHENTICATION_ANOMALY | Suspicious authentication behavior |
| NETWORK_ANOMALY | Suspicious network behavior |
| SUSPICIOUS_EHR_ACCESS | Abnormal healthcare-record access |
| FILE_RANSOMWARE_ACTIVITY | Mass file activity resembling ransomware behavior |
| MEDICAL_DEVICE_CONFIGURATION_ACTIVITY | Suspicious medical-device configuration behavior |
| SYSTEM_AVAILABILITY_INCIDENT | Service/application availability disruption |

**AI suggestion ≠ confirmed incident.** Scores are not probabilities that a person is guilty. Perturbation sensitivities describe model behavior, not causal proof. The normal false-positive rate is a material limitation. The optional **AI Assistant** has separate configuration and is not needed for local MFAI inference.

## Forensic tools

**Forensic Tools** shows current host status/version, formats, instructions and **Use … in a case** buttons. Select a case, preserved evidence and operation, then **Start verified tool workflow**. Evidence Detail shows compatible tools and preselects its evidence/tool.

| Tool | Suitable evidence | What to do |
|---|---|---|
| Autopsy | Disk images / supported logical files | Prepare handoff, perform real desktop ingest, export a supported report, then **Import and link result** with attestation. Launch alone is not completion. |
| Volatility 3 | Supported memory image | Choose an allowlisted plugin with required OS symbols; inspect captured output. Invalid dumps fail safely. |
| TShark | PCAP/PCAPNG/CAP | Decode the preserved capture and inspect captured packet/network results. |
| Wireshark | PCAP/PCAPNG/CAP | Interactive desktop inspection; use TShark for captured reportable output. |
| YARA | File | Run managed rules; a match is not automatically malware and zero matches is valid. |
| ExifTool | File, especially supported media | Extract available metadata; unsupported metadata can produce warnings. |

Inspect status, version, operator, input/post-run hashes, derived artifacts, normalized result preview and custody. Originals are not replaced by output. Extension compatibility is a first gate; content and integrity still matter. Missing tools, worker-only deployments and disabled execution must not be simulated as success.

## Human review, claims and provenance

**Claims** records propositions and verifies them against available sources. Inspect verification output and add investigator review; automated scores do not turn a proposition into fact.

**Custody / Provenance** traces source-to-result links. Evidence Detail has an append-only activity trail, tools have custody events, and authorized users can inspect **Audit**. Recorded history does not certify current availability of every original.

## Reports

After review, **Reports → Configure Report**. Enter title/purpose/preparer and relevant sections. Include **MFAI-Core Event Analysis — Not a Verified Finding** when saved analyses are relevant. Select **Generate Report**.

Inspect the completed report and evidence-gap warnings. Download permitted PDF/HTML/JSON/manifest artifacts and verify report integrity. Report integrity differs from evidence integrity. A stale report describes an earlier snapshot: generate a new version instead of editing it.

## Other navigation

- **Command Center:** stored summaries/activity, not fabricated hospital telemetry.
- **Threat Detection:** stored rule-driven findings. Use **Live Monitoring** for the real synthetic Meridian stream and **Incident Inbox** for correlated candidates.
- **Search:** authorized references/titles; cannot bypass assignments.
- **Feature Status:** capability registry, dated closure verification and separate current runtime checks. PARTIAL means not yet proven by its closure receipt; NOT IMPLEMENTED is explicit.
- **Readiness / System Health:** application checks and deployment requirements.
- **Research & Evaluation / Edge Lab:** configured synthetic research/evidence workflows; role and feature flags apply.
- **Users / Project Administrator:** administrator account and assignment management. **Settings:** profile/password. **About:** scope/limitations.
- **Demo Center:** administrator preparation/readiness. **Demonstration Mode:** case-scoped walkthrough available to authorized users.

## Empty or unavailable steps

No evidence: upload synthetic files or import Meridian. No events: inspect parser support/warnings. No timeline: parse and build it. No prediction: Analyze Event. No tool output: select compatible preserved evidence and inspect run status. No report: review then Configure Report. Missing permissions: request an assignment. No model: inspect Local MFAI Status/Training History; never weaken verification.

Presentation script: `FINAL_PROFESSOR_DEMO.md`. Dated audit evidence: `FINAL_CLOSURE_A_REGISTRY.md` and its referenced artifacts.
