# Meridian Care Hospital v1.0 Demo Guide

## Purpose

This guide demonstrates the complete product using a fictional organization, accounts, systems, addresses, and events. No real patient data, employee credentials, protected health information, or real hospital identity is present.

## Prepare

```powershell
Set-Location "C:\path\to\MedForensics-AI"
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
.\.venv\Scripts\python.exe -m flask --app run.py setup-demo
.\.venv\Scripts\python.exe run.py
```

Open `http://127.0.0.1:5077`. The `setup-demo` command is development/testing only, explicit, idempotent, and creates the case plus seven raw evidence files through the real validation/storage service. It does not silently pre-populate derived analysis by default.

## Recommended 12-Minute Demonstration

1. Sign in and show the authorization-scoped dashboard, v1.0 identity, status cards, and recent activity.
2. Open **Meridian Care Hospital Ransomware Investigation** and explain the database-derived progress stages.
3. Open the evidence inventory; show seven sources, SHA-256 hashes, and `Verified` integrity.
4. Parse each evidence item. Explain deterministic format handling and source-record references.
5. Open events, search `nurse_04` or `192.168.10.45`, and filter Authentication/High.
6. Build the timeline; highlight failed logins, login success, network spread, EHR access, file activity, device configuration, and service unavailability.
7. Run detection. Show the seven rule IDs and open one finding to trace supporting events back to evidence.
8. Show AI disabled as a safe state, or use the explicitly configured deterministic fake mode only for technical validation.
9. Create/verify the five provided atomic claims and compare Supported, Partially Supported, Contradicted, Insufficient Evidence, and Unable to Determine.
10. Record investigator review without changing the system result.
11. Generate a Full Forensic Investigation Report; preview/download PDF/JSON/manifest and verify the PDF hash.
12. Show the audit trail and conclude with limitations/human-review requirements.

## Optional Prebuilt Validation State

When demonstration time is limited, create all deterministic derived records explicitly:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py setup-demo --complete --with-fake-ai
```

This mode calls the same parsing, timeline, detection, claim, AI-fake, reporting, and integrity services used by the application. It never makes a real API call and does not hard-code findings.

## Expected Results on a Fresh Demo Database

- 1 Meridian demo case
- 7 verified evidence items
- 24 timestamped normalized events
- 7 findings: `AUTH-001`, `AUTH-002`, `EHR-001`, `RANSOM-001`, `DEVICE-001`, `NETWORK-001`, `SYSTEM-001`
- 5 claims, one in each outcome class
- 1 versioned report package with Verified PDF integrity

Existing demo cases remain immutable and may contain historical prior runs; the command reuses current successful runs rather than overwriting them.

## Presentation Boundaries

State clearly that all data is fictional; SHA-256 detects change but is not a digital signature; correlation does not prove causation; AI output is not evidence; and v1.0 is not certified for healthcare, legal, clinical, privacy, or regulatory compliance.
