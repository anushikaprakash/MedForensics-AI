# MedForensics owner guide

Use only synthetic or explicitly authorized evidence. Start both services with `FINAL_OPERATION_GUIDE.md`, open the application URL, and sign in with an issued account. Never open a template file directly.

## Start here

1. Open **How MedForensics Works** for the investigation sequence.
2. Open **Feature Status** for source-bound implementation status.
3. Open **System Map** for evidence → events → rules/MFAI/tools → report.
4. Open **Demonstration Mode**, select a case, and follow its real next step.

## Monitor hospital

1. Select **Live Monitoring**.
2. Check Meridian Collector status, cursor, queue depth and last success/failure.
3. In the separate Meridian synthetic app generate **Normal Hospital Day** or an incident scenario.
4. Run the bounded monitoring worker. Refresh Live Monitoring to see Received, Normalized, Rules and MFAI states.
5. A normal stream may create no incident; that is a valid control result. Real-hospital connectors remain NOT CONFIGURED.

## View incidents and create a case

1. Select **Incident Inbox** and open an incident ID.
2. Review time range, systems, events, rule findings, MFAI support, severity and correlation basis.
3. Choose **Investigate**, **Dismiss**, **Mark Benign**, or **Create Case & Preserve Evidence**.
4. Case creation freezes the event window, stores it as evidence with SHA-256, links provenance, parses events, builds a timeline, runs rules and stores available MFAI results.
5. The case displays **Origin: Incident**; a user-created case displays **Origin: Manual**.

## Create a manual case and add evidence

1. Select **Cases → Create New Case** and enter synthetic investigation details.
2. Open the case workspace: Overview, Evidence, Events, Timeline, Findings, AI Insights, Forensic Tools, Claims, Custody/Provenance and Reports.
3. Select **Evidence → Upload Evidence**, choose an authorized file and describe its source.
4. Or select **Meridian Workflow**, export a package in Meridian, then **Import Meridian Package** in MedForensics.
5. Open Evidence Detail and choose **Verify Integrity**. Verified means the bytes match the recorded SHA-256.
6. Choose **Parse Evidence** only for CSV, JSON, TXT or LOG. Send PCAP, images, memory and disk evidence to compatible tools.

## Timeline, detection and MFAI

1. Select **Timeline → Build Timeline**; inspect warnings, links, notes and bookmarks.
2. Select **Findings**, run deterministic detection, inspect supporting events, then record review status and notes.
3. Select **AI Insights** and analyze one event or the bounded eligible-event batch.
4. Open a prediction and inspect all seven scores, confidence/flag, explanation, supporting/opposing features, model version/hash, context fingerprint and source evidence.
5. Save **Supported**, **Not supported**, or **Inconclusive** review with a note. Identical analysis is reused; explicit reanalysis has linked lineage.
6. Open **Training History** to verify Dataset v3.0.0, architecture 41→32→16→8→7, 2,071 parameters and the frozen locked evaluation. Do not retrain v3.

## Forensic tools

Open **Forensic Tools**, choose a case and compatible evidence, then start the verified workflow.

- **Autopsy:** prepare handoff, perform genuine desktop ingest, export a supported result and import it with attestation. Launch alone is not completion.
- **Volatility:** use a supported memory image, allowlisted plugin and required symbols.
- **TShark:** use PCAP/PCAPNG/CAP for captured reportable packet output.
- **Wireshark:** interactive PCAP desktop companion; use TShark for persisted decoded output.
- **YARA:** scan an authorized file with managed rules. Zero matches is valid; a match is not automatically malware.
- **ExifTool:** extract available metadata; absent metadata is valid.

Inspect availability/version, compatibility, input/post-run hashes, output, case linkage, authorization, custody and report inclusion.

## Review, custody and report

1. Review findings and MFAI output; create/verify claims only against linked sources.
2. Open **Custody / Provenance** for finding→event→evidence, AI→event→evidence, tool→evidence, incident→case and report links.
3. Open **Reports → Configure Report**, select relevant findings, MFAI and tool sections, and generate.
4. Inspect warnings, download permitted PDF/HTML/JSON/manifest artifacts and choose **Verify PDF Integrity**.
5. Report integrity and evidence integrity are separate checks.

## Audit, health and research

- **Audit:** actor, action, case, result and time for security, MFAI, tools, incidents and reports.
- **Readiness / System Health:** honest database, migration, storage, report, MFAI, collector, Meridian and tool states.
- **Users / Project Administrator:** accounts, roles and assignments.
- **Settings:** the signed-in account.
- **Research & Evaluation:** synthetic datasets and model records. Future v4 requires new Meridian data, Dataset v4, fresh splits and a new untouched locked test.

For class, follow `FINAL_PROFESSOR_DEMO.md`. This is a synthetic research platform, not a clinical decision system or commercial hospital certification.
