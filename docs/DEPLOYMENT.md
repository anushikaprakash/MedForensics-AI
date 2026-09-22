# Deployment Guide

> This guide preserves the local/Windows deployment procedure. The primary public deployment is now the Render architecture in [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md). Production configuration rejects SQLite; managed PostgreSQL and the durable mounted-storage boundary are required.

Final Phase 1 update: follow [FINAL_PHASE1.md](FINAL_PHASE1.md) for current dependency constraints, independent Meridian persistence, transactional audit policy and production checks. Production now rejects HTTP requests and requires shared Redis-backed throttling. This guide describes a deployment shape, not a production-readiness certification.

## Supported MedForensics AI v1.0 Deployment Shape

The documented deployment is a single MedForensics AI application instance using Waitress, SQLite, and controlled local storage. It is suitable for production-like validation and authorized low-scale environments after organizational review. It is not a multi-node or high-availability design.

The standalone Meridian application is a second process and remains outside the MedForensics route tree. Evidence-package export/import is the supported boundary. See `LAN_DEMO.md` for trusted-network demonstrations.

## Prerequisites

- Supported Python installation and an isolated virtual environment
- Restricted service account and project directory permissions
- HTTPS reverse proxy for any access beyond local loopback
- Approved locations for the database, evidence, reports, backups, and application logs
- Organization-approved privacy, retention, incident-response, and backup procedures
- No real healthcare data during unapproved development or test activity

## Windows Setup

Run commands from the `MedForensics-AI` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-production.txt -c requirements-runtime-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
```

`create-admin` prompts for the first administrator and a confirmed password. Never create or document a shared default credential.

## Required Production Configuration

Use environment variables or an access-restricted `.env` file that is never committed:

```text
APP_ENV=production
SECRET_KEY=<unique random value of at least 32 characters>
DATABASE_URL=sqlite:///medforensics.db
UPLOAD_FOLDER=<approved absolute evidence directory>
GENERATED_REPORTS_FOLDER=<approved absolute report directory>
BACKUP_FOLDER=<approved absolute backup directory>
FLASK_HOST=127.0.0.1
FLASK_PORT=5077
HTTPS_ENABLED=true
ENABLE_HSTS=true
TRUST_PROXY_HEADERS=false
RATELIMIT_ENABLED=true
RATELIMIT_STORAGE_URI=redis://127.0.0.1:6379/0
AI_ENABLED=false
```

Generate a secret locally; do not paste it into documentation or source control:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

If a trusted reverse proxy terminates TLS, it must overwrite forwarded headers and restrict direct application access. Set `TRUST_PROXY_HEADERS=true` only after that boundary is verified. Enable HSTS only after HTTPS works correctly for the intended hostname.

If AI is enabled, both `OPENAI_API_KEY` and `OPENAI_MODEL` are required. Obtain organizational approval for the provider and data boundary before enabling it.

## Preflight, Migration, and Start

1. Stop application traffic and create the approved pre-change backup.
2. Apply reviewed migrations with `flask --app run.py db upgrade`.
3. Run `flask --app run.py db current` and `flask --app run.py db check`.
4. Run `flask --app run.py security-check`; do not continue on a failure.
5. Start Waitress:

```powershell
.\.venv\Scripts\python.exe serve.py
```

Run Meridian independently in another terminal:

```powershell
$env:APP_ENV="production"
$env:MERIDIAN_HOST="127.0.0.1"
$env:MERIDIAN_PORT="5088"
.\.venv\Scripts\python.exe serve_meridian.py
```

For direct production-like LAN binding, use `0.0.0.0` only on an approved private network. For real deployment, keep Waitress behind an HTTPS reverse proxy and restrict direct backend access.

The Flask development server in `run.py` is for local development only. Do not expose it as the production server.

## Post-Start Validation

- `GET /health` returns HTTP 200 without exposing configuration.
- Unauthenticated requests to `/`, `/cases`, `/audit`, and file routes redirect to sign-in.
- Administrator, Investigator, Reviewer, and Auditor test accounts receive only their documented access.
- Assigned and unassigned direct object URLs enforce case isolation.
- CSRF failures and denied access generate safe audit events.
- Security headers are retained through the reverse proxy.
- `/security/status` shows expected control state without secrets.
- Evidence and report downloads work only for authorized assigned users.
- A backup can be created and independently verified.

## Backup Procedure

Create and verify a database backup:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py create-backup
.\.venv\Scripts\python.exe -m flask --app run.py verify-backup --reference BK-2026-0001
```

Each backup uses SQLite's online backup API and receives a database file plus JSON manifest. Verification checks the reference, file name, size, SHA-256 digest, and `PRAGMA integrity_check`. Copy verified backups to an approved protected/off-host location according to policy.

The built-in command covers the SQLite database only. Back up `uploads/` and `generated_reports/` with an approved filesystem-consistent process and verify restoration of the complete case package.

## Controlled Restore and Rollback

There is deliberately no web restore route. An authorized operator must:

1. Declare a maintenance window and stop Waitress.
2. Preserve the current database and storage state; do not overwrite the only copy.
3. Verify the selected backup and record its reference/hash.
4. Restore to a staging path first and run SQLite integrity checks and migration inspection.
5. Replace the database only under the approved change/incident procedure.
6. Validate users, assignments, audit history, case counts, evidence hashes, report access, and application health.
7. Record the restore, approver, reason, validation, and retained rollback copy outside the restored database.

Application rollback must pair compatible code and schema. Do not downgrade a production database casually; use the approved backup and tested release rollback procedure.

## Operations and Hardening Checklist

- Run the service under a non-administrator OS account with least filesystem privilege.
- Restrict database, evidence, report, backup, `.env`, and log access.
- Use full-disk or volume encryption where required.
- Patch Python, dependencies, the OS, and reverse proxy through controlled maintenance.
- Centralize service logs and monitor authentication failures, access denials, account changes, backup failures, and integrity mismatches.
- Review active accounts, roles, case assignments, and sole-owner cases periodically.
- Test database and filesystem restoration on an approved schedule.
- Define retention, legal hold, deletion approval, report approval/signature, and breach notification procedures before production healthcare data.
