# MedForensics AI — Professor Review and Demonstration Guide

## What this review package contains

The package contains the current Flask application source, database migrations, automated tests, synthetic sample evidence, research-model source/artifacts, documentation, virtual Edge utilities, and optional ESP32 sketch.

It intentionally excludes passwords, `.env`, the development SQLite database, uploaded/generated forensic artifacts, backups, virtual environments, caches, and logs. This keeps the review package safe to share and avoids presenting local runtime data as source code.

## How to run a clean review copy

1. Extract the ZIP.
2. Open PowerShell in the extracted `MedForensics-AI` folder.
3. Create and activate no shell environment; use the explicit commands below instead.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
$reviewSecret = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
(Get-Content .env) -replace '^SECRET_KEY=.*$', "SECRET_KEY=$reviewSecret" | Set-Content .env
Remove-Variable reviewSecret
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
.\.venv\Scripts\python.exe -m flask --app run.py prepare-final-demo
.\.venv\Scripts\python.exe run.py
```

Open `http://127.0.0.1:5077/login` after the server starts.

## Five-minute professor demonstration

### 1. Start with the security boundary

Sign in as the Administrator. Explain that the login uses a username, a one-way scrypt password hash, CSRF protection, lockout controls, session checks, and server-side roles. No user self-registration route exists.

### 2. Demonstrate the verified end-to-end feature

Open **Cases** and select **Create New Case**. Enter the following synthetic case:

```text
Title: Synthetic Hospital Ransomware Investigation
Hospital: Meridian Care Hospital (Synthetic)
Incident type: Ransomware
Status: Open
Priority: High
```

Save it. Show that the application generates a case number only after validation, redirects to the saved details page, lists the case, and still displays it after refresh or an application restart. This is the fully verified professor-demo feature.

### 3. Show the forensic evidence flow

Open the prepared synthetic Meridian case, then show the case workflow in this order:

```text
Evidence file
  -> immutable stored bytes + SHA-256 hash
  -> deterministic parser
  -> normalized events linked to the evidence item
  -> timeline reconstruction
  -> deterministic detection findings
  -> claim verification
  -> traceable HTML/PDF/JSON report
```

Useful screens are **Evidence**, **Events**, **Timeline**, **Findings**, **Claims**, **Reports**, and **Evidence Lineage**. Emphasize that all sample records are synthetic and that each downstream result retains a case-scoped source reference.

### 4. Show the additional controlled modules

- **Investigation Command Center:** system status, alerts, case workflow, and safe search.
- **Reports:** generated report versions, hashes, and source references.
- **Digital Twin:** fictional hospital topology and deterministic synthetic attack scenarios; it does not connect to a real hospital.
- **Edge:** virtual loopback-only synthetic telemetry; physical ESP32 validation is pending.
- **Research:** reproducible synthetic scenarios, independent ground truth, metrics, and exports.

### 5. Show proof, not only screens

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m flask --app run.py verify-traceability
.\.venv\Scripts\python.exe -m flask --app run.py final-system-check
```

The latest full validation result is `1688 passed, 1 intentionally skipped`; the skip protects an already-completed one-time locked synthetic MFAI evaluation.

## What the local MFAI-Core model does

`self_ai/` contains an independent local research model. It is not a hosted API and does not use a pretrained external model. The frozen v1 candidate is a small NumPy classifier with architecture `40 -> 24 -> 12 -> 7` and 1,375 parameters.

For a structured synthetic event, the system:

1. extracts a fixed feature vector;
2. normalizes it using stored preprocessing metadata;
3. performs forward propagation through dense layers and softmax;
4. returns an explainable, non-clinical assistance result;
5. records provenance and integrity information.

It is assistance only. It does not create evidence, modify source evidence, make clinical decisions, or produce a verified forensic conclusion.

## How the model was trained and how it can improve

The current v1 research release was trained from scratch using labeled synthetic cybersecurity scenarios. Its repository includes feature generation, preprocessing, neural-network forward/backward propagation, optimization, checkpoints, experiment records, evaluation, integrity checks, and explainability utilities.

Future work should create a separately versioned v2 research track rather than modifying the frozen v1 release. A responsible improvement plan is:

1. expand the synthetic scenario catalog with more benign and adversarial variations;
2. measure error patterns, calibration, false positives, and subgroup behavior;
3. improve feature engineering and explainability only when evaluation supports it;
4. retrain using versioned datasets and fixed train/validation/test splits;
5. preserve hashes, experiment metadata, and reproducibility records;
6. require ethical approval, privacy controls, legal review, and independent validation before considering any de-identified real-world data;
7. keep model output advisory and require investigator review.

Do not claim that current synthetic results prove clinical, legal, real-hospital, or real-incident performance.

## Honest one-minute explanation

“MedForensics AI is a local healthcare digital-forensics platform for synthetic academic investigations. It uses Flask, SQLite, role-based access control, controlled evidence storage, SHA-256 integrity checking, deterministic parsing, timeline reconstruction, explainable detection, claim verification, reporting, and traceability. The end-to-end feature we verified live is Administrator login through case creation and persistent database storage. The AI research component is a small local NumPy model trained from scratch on synthetic scenarios. It is advisory only, and real hospital, patient-data, physical hardware, and clinical validation are outside the current scope.”

## Code map for review

| Area | Primary location |
|---|---|
| Application factory and configuration | `app/__init__.py`, `app/config.py`, `run.py` |
| Authentication and roles | `app/auth/`, `app/admin/`, `app/security/` |
| Cases | `app/cases/`, `app/models.py` |
| Evidence and parsing | `app/evidence/`, `app/events/`, `app/parsers/` |
| Timeline and detection | `app/timeline/`, `app/detection/` |
| Claims and reports | `app/claims/`, `app/reports/` |
| Digital Twin and Edge | `app/digital_twin/`, `app/edge/`, `tools/`, `hardware/` |
| Research and local MFAI-Core | `app/research/`, `app/mfai/`, `self_ai/` |
| Database history | `migrations/versions/` |
| Automated proof | `tests/`, `self_ai/tests/` |

## Scope limits to state clearly

- All demonstration evidence is synthetic.
- No real patient data should be uploaded.
- Live OpenAI integration is disabled unless explicitly configured.
- Physical ESP32 validation is pending.
- The local model is not clinically validated and does not replace an investigator.
