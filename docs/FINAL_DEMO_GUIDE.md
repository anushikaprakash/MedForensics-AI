# Final HOD Demonstration Guide

## Purpose and Timing

This 10–15 minute demonstration presents the complete synthetic workflow without claiming real-world healthcare validation. Use only the Meridian Care Hospital synthetic dataset. Keep the browser at `http://127.0.0.1:5077` and sign in with an Administrator-issued account.

Before presenting:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py prepare-final-demo
.\.venv\Scripts\python.exe -m flask --app run.py final-system-check
.\.venv\Scripts\python.exe -m flask --app run.py demo-readiness
```

Do not display the one-time Edge token, `.env`, console secrets, database paths, or real personal information.

## Demonstration Sequence

1. **Login and Command Center (1 minute).** Open `/login`, sign in, and show `/investigation`. Explain that all totals are authorization-scoped and record-derived.
2. **Open the synthetic case (1 minute).** Select the Meridian ransomware case. Point out the synthetic label, ten workflow stages, readiness explanation, health panel, and alerts.
3. **Evidence and SHA-256 (1 minute).** Open Evidence. Show the evidence reference, source metadata, immutable stored-byte policy, original SHA-256, and integrity verification. Do not claim that hashing proves truth; it detects byte changes relative to the recorded hash.
4. **Parsing and normalized events (1 minute).** Use Parse Pending Evidence if needed. Show that event timestamps, source references, confidence, and warnings come from the selected synthetic records.
5. **Timeline (1 minute).** Build or open the latest timeline. Explain stable ordering, explicit timestamp quality, history, and stale-state behavior.
6. **Explainable detection (1 minute).** Run or open detection. Open a finding and show its rule identifier, severity, explanation, and supporting event links.
7. **Evidence lineage (1 minute).** Open Lineage. Trace a finding and a claim back through events and evidence. Explain that missing links produce warnings rather than fabricated repairs.
8. **Grounded AI (45 seconds).** Show the AI page. If disabled, explain that the complete deterministic workflow still works. If using the approved fake provider in a test, show that references are validated and AI content is not original evidence.
9. **Claim verification (1 minute).** Open a claim and its latest run. Explain support, contradiction, completeness, confidence, evidence gaps, stale snapshots, and the separate investigator review.
10. **Forensic report and package (1 minute).** Generate/open a report, show PDF/JSON/manifest references and verification, then show Investigation Packages and the metadata/results-only ZIP hash.
11. **Audit and security (45 seconds).** Show case/security audit history. Mention authentication, role plus case authorization, CSRF, session controls, safe downloads, backups, and security headers.
12. **Digital Twin (45 seconds).** Show the synthetic hospital topology and scenario-driven telemetry. It is a safe evidence source, not a clinical simulator.
13. **Virtual Edge (45 seconds).** Show the virtual source, gateway status, and evidence-batch provenance. State clearly: `Physical Hardware Validation: PENDING`; no ESP32 is required.
14. **Research & Evaluation (45 seconds).** Show stored experiments and only measured metrics. Missing metrics must read `Not Yet Measured`.
15. **Conclusion (30 seconds).** Return to About or System Architecture. Summarize the evidence-to-report chain, synthetic boundary, human-review requirement, and remaining validation needs.

## Safe Presenter Statements

- “The system preserves source bytes and records SHA-256 hashes; it does not prove that the source itself was truthful.”
- “Rules are deterministic and explainable, but they can produce false positives or false negatives.”
- “AI is optional assistance and cannot decide guilt, diagnosis, or legal outcome.”
- “The Digital Twin, Edge data, hospital, accounts, and evidence are synthetic.”
- “No real patient data, hospital system, clinical device, or external network is required.”
- “The next activity is comprehensive final validation and defect remediation, not Phase 17.”

## Recovery During the Demonstration

- If the site is not reachable, run `.\.venv\Scripts\python.exe run.py` from the project directory and confirm port `5077` is free.
- If prerequisites are missing, rerun `prepare-final-demo`; it is idempotent.
- If AI is disabled, continue normally and present the safe disabled state.
- If physical hardware is unavailable, use the Virtual Edge path; this is the validated path.
- If a workflow output is stale, use that state to explain reproducibility, then rebuild only the required stage.
