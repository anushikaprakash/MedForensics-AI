# Phase 3 Professor Demonstration Guide

## Start and sign in

From the project directory run:

```powershell
.\.venv\Scripts\python.exe run.py
```

Open `http://127.0.0.1:5077/login`, sign in with an administrator-issued account, open an authorized synthetic case, and choose **Forensic Tools**. Use only synthetic evidence.

## What can be demonstrated now

1. Upload the synthetic PCAP from `sample_data/phase3_forensic_tools/synthetic_network.pcap`. Show its recorded SHA-256, select TShark, run analysis, and open the run detail. Point out the decoded endpoint/protocol record, tool version, unchanged source hash, derived-result hash, operator, and custody trail.
2. Upload `yara_marker.txt`, run YARA, and show the benign managed-rule hit. Upload `yara_clean.txt`, repeat, and show the zero-hit clean control. This proves the page is not returning a constant result.
3. Upload `synthetic_metadata.png`, run ExifTool, and show the known Author and Description returned by the actual executable without modifying the image.
4. Generate a report for the same case. Show the concise external-tool section and artifact/provenance references instead of dumping raw output.
5. Use search and the run-detail page to demonstrate case-scoped retrieval. Sign in as an unassigned user during a controlled test to demonstrate denial without revealing another case’s identifiers.

## Autopsy completed controlled round trip

1. Open case `MF-2026-0018`, evidence `EV-2026-0052`, and run `FTR-2026-000002`.
2. Show that the source hash is still `02a7039d…2a7e` and the status is **Completed**.
3. Show source tool **Autopsy**, version **4.23.1**, operation **Logical Files analysis**, and operator **admin**.
4. Open derived artifact `FTR-2026-000002-A02`, stored as `autopsy-report.html`. Its independently calculated SHA-256 is `706fe384…585d` and its size is 586 bytes.
5. Show the custody trail: integrity verification, handoff preparation, investigator-attested export import, round-trip verification, run completion, and report/provenance association.
6. Open MedForensics report `RP-2026-0021` and show its concise Autopsy reference and verified PDF hash `3affa42c…a779`.

This run came from a real Autopsy 4.23.1 desktop case and genuine HTML report. It is not synthetic substitute output. Present the integration as a **working desktop bridge**; do not describe it as a fully headless service.

## Volatility completed controlled run

The acceptance record uses the official Volatility Foundation public regression corpus v0.0.1 (kept outside the repository). Open case `MF-2026-0017`, evidence `EV-2026-0051`, and run `FTR-2026-000001`. Show Volatility 3 2.28.0, allowlisted plugin `linux.pslist`, 133 normalized rows, matching source/post SHA-256 `8ce57b7c…80bc`, derived artifact `FTR-2026-000001-A01` with SHA-256 `11aff911…b2ec`, four custody events, and the linked hashed report. The project does not bundle the 512 MiB image.

## Wireshark companion

For a PCAP/PCAPNG, use the desktop companion action to inspect the same preserved capture interactively. TShark is the captured and reportable automation path. Wireshark must not modify or inject traffic.

## Explanation for the professor

MedForensics does not replace these programs. It controls who can analyze which preserved evidence, verifies integrity, invokes or hands off to the specialist program, captures derived output, links it to one case, records provenance and custody, and projects concise results into a report. “AI” assistance remains separate from deterministic and external-tool output; no MFAI training occurs in this phase.
