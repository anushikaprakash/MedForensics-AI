# Professor demonstration — final research interface

Use synthetic evidence only. Start MedForensics on port 5077 and the separate Meridian application on 5088 using FINAL_OPERATION_GUIDE.md. Keep both running. Open HTTP login, not a template file; never display passwords or secrets on the projector.

## Rehearse first

1. Sign in and select **Feature Status**. Check current MFAI and tool availability: a historical test does not mean a tool or original file is present today.
2. Select **Training History**. Confirm lineage checks and frozen model identity. Do not retrain or evaluate locked-test rows.
3. Prepare a new Meridian package or known synthetic log, plus a genuine PCAP or benign YARA fixture for specialist analysis.
4. Use a dedicated synthetic case. Historical tool originals may be missing; upload fresh authorized fixtures as new evidence, never replacements.
5. Keep a previously generated, clearly labelled synthetic report as fallback. Never present it as an operation just completed live.

## 15–20 minute presentation

| Click | Show | Explain |
|---|---|---|
| How It Works | Ten connected steps with status and links | “This supports investigation from preserved evidence to a traceable report.” |
| Demonstration Mode → Investigation context → Show this case | Your next step | “Progress comes from saved records, not an auto-completed demo.” |
| Meridian Workflow → Open Meridian | Independent source application | “Meridian generates synthetic hospital activity; no patient data is used.” |
| Live Monitoring | Received, normalized, rule and MFAI states | “Authenticated polling crosses an API boundary; the two applications do not share a database.” |
| Incident Inbox → open candidate | Correlation basis and evidence buffer | “Rules and context create the candidate; AI alone cannot. A human decides whether to create a case.” |
| Create Case & Preserve Evidence | Incident-origin case, SHA-256 evidence, events, timeline and findings | “The source window and analysis provenance arrive without manual re-entry.” |
| Generate/finish a Meridian scenario and export its evidence package | Package and manifest | “Ground truth is separate from inference evidence.” |
| Import Meridian Package → choose package/destination → Validate and import package | Receipt and case reference | “The importer validates structure and hashes before preserving files.” |
| Case Workspace → Evidence → View → Verify Integrity | Source SHA-256, result and audit trail | “We rehash preserved bytes. Missing bytes cannot be declared intact.” |
| Parse Evidence → Events | Parsed count, warnings and source links | “Parsing standardizes events, not accusations.” |
| Timeline → Build Timeline | Sequence and source references | “Chronology retains uncertainty and provenance.” |
| Findings → run detection → View | Rule, reasons and supporting events | “Explicit rules are independent of learned predictions.” |
| AI Insights → Analyze Event | Local inference and seven scores | “Our frozen local network uses 41 inputs and no external AI API.” |
| View Predictions → Review AI Result | Event, evidence, context count/cutoff/hash, model identity and sensitivities | “This is a persisted, reviewable result; sensitivities are not causal proof.” |
| Forensic Tools → Use TShark in a case (PCAP), or Use YARA in a case (benign fixture) → Start verified tool workflow | Tool version, captured result and before/after hashes | “A real specialist executable supplies independent analysis.” |
| Review AI Result → select review + note → Save review; review findings/claims too | Human assessment | “AI suggestion is not a confirmed incident. The investigator owns the conclusion.” |
| Custody / Provenance | Connected source and derived records | “Results trace back to their inputs.” |
| Reports → Configure Report → relevant sections → Generate Report | Completed report including stored MFAI and evidence-gap warnings | “The report consumes saved v3 results, without silently rerunning the model.” |
| Report verification and permitted downloads | Integrity result and manifest | “Report integrity and evidence integrity are different checks.” |

An existing timeline uses **Rebuild Timeline**. Use the visible detection action for the case's current state. To prove a fresh operation, show its new run reference/output, not only a dashboard.

## Explain what you built

“The application organizes cases, preserves originals, normalizes events, reconstructs timelines, runs explainable rules, coordinates external tools, stores local AI predictions and human reviews, and generates traceable reports. Our own local MFAI network was trained on synthetic Meridian data. Autopsy, Volatility, TShark/Wireshark, YARA and ExifTool are third-party forensic tools we integrated, not tools we invented.”

## Show training without source code

Open **Model Information → Training History**:

- Dataset v3.0.0: 24,200 training, 6,400 validation, 3,200 robustness, 4,800 locked-test samples; 38,600 total.
- Six candidates; C32_WEIGHTED selected. Architecture 41 → 32 → 16 → 8 → 7; 2,071 parameters.
- One-time locked test: 85.35% accuracy, 88.03% macro F1, 93.99% balanced accuracy, **34.79% normal false-positive rate**.
- Hash checks connect manifest, configuration/candidate/weights, freeze, evaluation and application bundle.
- The final evaluation date is recorded; a separately unrecorded training date is not invented.

Say: “This is a synthetic research prototype, not validated autonomous hospital defense. Normal false positives and occasional missed anomalies require review. The page checks release records without training or opening locked-test rows.”

## Likely questions

**Is this ChatGPT?** No. MFAI is a local small neural network with a frozen bundle. The optional assistant is separate.

**How do you know it ran?** Show run reference, event/evidence links, seven scores, timestamp, operator, model hash and context fingerprint. Repeating identical analysis reuses its result; explicit reanalysis is separate.

**Is it always correct?** No. Show false-positive metrics and counterexamples. The existing acceptance record includes a repeated-login probe classified NORMAL; do not hide it or promise a particular live prediction.

**Is there live hospital monitoring?** There is authenticated continuous monitoring of the separate synthetic Meridian environment. Real EHR, SIEM, Active Directory and medical-device gateway connectors are explicitly not configured; this is not a hospital deployment.

**Does launching Autopsy prove completion?** No. Show handoff, real desktop ingest, genuine export and imported receipt. Wireshark is an interactive companion; TShark captures reportable output. Demonstrating every tool live takes longer than this presentation.

**How will it improve?** Use authorized representative data, investigate false positives/misses, strengthen features and independent validation, then version a new model/dataset with a fresh untouched holdout. Preserve frozen v3. Design any future hospital connector explicitly.

## Safe recovery

### Saved live verification example (23 September 2026)

The local case **MF-2026-0019 — Phase A live verification - synthetic 2026-09-23** was created through the authenticated browser, not by inserting pretend results. Find it through Cases, or select it in Demonstration Mode.

- Authentication evidence EV-2026-0057: uploaded original, verified SHA-256, six normalized events.
- Timeline TL-2026-0019; detection DR-2026-0014 with two findings.
- Six persisted MFAI predictions. MFAI-2026-000007 was inspected and reviewed as INCONCLUSIVE for the UI acceptance exercise. It predicted NORMAL; this is not concealed or relabelled as an anomaly.
- YARA FTR-2026-000008: one benign managed-rule marker match.
- TShark FTR-2026-000009 and ExifTool FTR-2026-000010: actual completed CLI workflows on repository synthetic fixtures.
- The generated “Phase A live synthetic verification report” is available under the case's Reports. Its PDF passed Verify PDF Integrity and downloaded as a valid PDF (21,440 bytes in this run).

The example demonstrates operation, not a completed incident investigation: not every finding/prediction has a substantive review, and specialist evidence does not automatically become parsed log events. Rehearse fresh actions if you want to claim a live result during the presentation. The browser receipt is `outputs/closure-a/live-workflow.json`.

- Unreachable site: check process/port before changing configuration.
- Rejected login: use the issued account; avoid repeated guesses or disabling security.
- Unavailable model: show Local MFAI Status; do not claim success or bypass verification.
- Missing/unsupported evidence: choose a fresh compatible synthetic source and explain.
- Unavailable tool: show its status and, if useful, a clearly identified historical report.
- Unexpected prediction: inspect scores/context/source and record an honest review.

Full guide: FINAL_USER_GUIDE.md. Use the dated Phase A verification receipt for test counts, not an older phase's numbers.
