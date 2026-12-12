# Final professor demonstration

Use only the local services in this guide. OWASP Juice Shop is an **authorized external validation application** at `http://127.0.0.1:3000`; MedForensics runs at `http://127.0.0.1:5077`.

## Before the presentation

Open PowerShell in the project directory and run:

```powershell
.\scripts\start_final_demo.ps1
.\scripts\verify_final_demo.ps1
```

The second command must end with `DEMO ENVIRONMENT READY`. The pinned Juice Shop image is `bkimminich/juice-shop:v20.3.0`, already cached locally. No internet download or manually entered environment variable is required.

## Live presentation

1. **Start services.** Show the two URLs printed by `start_final_demo.ps1`.
2. **Open Juice Shop.** Visit `http://127.0.0.1:3000` and explain that it is a separate, deliberately vulnerable local application used with authorization.
3. **Open MedForensics.** Visit `http://127.0.0.1:5077`, sign in, and show the Dashboard.
4. **Start Investigation.** Select **Start Investigation**. The form is prefilled with **Juice Shop External Validation**, **OWASP Juice Shop**, and `http://127.0.0.1:3000`.
5. **Verify the connector.** Show **Source Connector Status = CONNECTED**. If needed, select **Retry connection check**. It must finish as `CONNECTED`, `OFFLINE`, `LIMITED`, or `ERROR`; it never remains at `CHECKING`.
6. **Confirm authorization.** Select the authorization checkbox and create the investigation. Explain that arbitrary remote URLs receive limited mode and cannot use this connector.
7. **Collect and analyze.** On Overview, select **Collect & Analyze Live Activity**. MedForensics performs a benign control session and a controlled suspicious session against the local service, recording actual HTTP requests and responses.
8. **Show the case.** Point out the new Investigation ID and Case ID. This run does not reuse a Meridian case.
9. **Show evidence.** Open **Evidence**. Show the two canonical JSON artifacts, SHA-256 values, `Verified` integrity, collection method, provenance, and event links.
10. **Show the timeline.** Explain that source timestamps are sorted chronologically with stable event-ID tie breaking. Each event links to preserved evidence.
11. **Show event MFAI.** Open **AI Analysis**. Show persisted seven-class scores and the frozen event-model hash. Explain that model output is advisory.
12. **Show sequence MFAI.** Open technical sequence details. The benign-only stage uses seven events; the combined stage uses 23 events and the frozen 39-feature contract. Do not promise a label before the model runs.
13. **Explain correlation.** Compare the normal control result with the combined result. The final verified run produced `NO_CORRELATED_ATTACK` for the normal sequence and `CORRELATED_ATTACK_CHAIN` after failed logins, successful login, and rapid requests. These are persisted model results, not hard-coded labels.
14. **Show forensic tools.** Open **Forensics**. YARA runs on compatible JSON evidence. Autopsy, Volatility, TShark, Wireshark, and ExifTool truthfully show **NO COMPATIBLE EVIDENCE** for this HTTP-artifact workflow, while the environment verifier separately confirms all six tools are installed.
15. **Complete human review.** In **AI Analysis**, choose `INCONCLUSIVE` (or another supported decision justified by your review), enter a note, and save it. Explain that the investigator owns the conclusion.
16. **Generate the PDF.** Open **Report** and generate the final forensic PDF. Open Report Details and show the page count, stored SHA-256, and `Verified` state.
17. **Download the PDF.** Select **Download Report (PDF)**. It is a real `application/pdf` file generated from persisted records.
18. **Verify report integrity.** Select **Verify Integrity**. Explain that MedForensics re-reads the finalized PDF; the downloaded-byte hash must equal the stored report hash.

## What to say about the model

“The event classifier and final sequence model are frozen. The sequence model accepts exactly 39 ordered features, verifies its model bundle before inference, and does not receive the Juice Shop source name as a label. Correlation uses separately hash-verified frozen logic. MedForensics preserves the source evidence, stores every prediction and relationship, and requires a human decision.”

## Honest limitations

- The collector uses bounded local HTTP instrumentation because a localhost packet capture is not required for this workflow; no PCAP is claimed.
- No disk or memory image is collected, so Autopsy and Volatility have no compatible evidence in this investigation.
- Juice Shop is an independent validation application, not a hospital or production healthcare system.
- MFAI classifications and correlation are research outputs that require investigator review.

Stop the two demo services afterward with:

```powershell
.\scripts\stop_final_demo.ps1
```
