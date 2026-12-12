# MedForensics08 portable source package

This folder contains the complete MedForensics source tree needed for code review, development, testing, and a fresh local installation. It was exported from the working project on October 27, 2026 without copying machine-specific state.

## Start on another Windows computer

1. Copy the entire `medforensics08` folder to the other computer.
2. Install Python 3 and select **Add Python to PATH** during installation.
3. Connect to the internet for the first dependency installation.
4. Double-click `START_MEDFORENSICS.cmd`.
5. When prompted on the first run, create the administrator account.
6. The application opens at `http://127.0.0.1:5077`.

The setup script creates `.venv`, `.env`, the local database, and runtime storage on the destination computer. Later runs reuse those files. From PowerShell, the equivalent command is:

```powershell
Set-Location "C:\path\to\medforensics08"
powershell.exe -ExecutionPolicy Bypass -File ".\SETUP_AND_RUN.ps1"
```

Use `-SkipInstall` after dependencies are installed when you want a faster restart:

```powershell
powershell.exe -ExecutionPolicy Bypass -File ".\SETUP_AND_RUN.ps1" -SkipInstall
```

## Organized source layout

| Path | Purpose |
|---|---|
| `app/` | Supported Flask application, UI templates, CSS, services, security, investigations, evidence, tools, MFAI integration, and reports |
| `migrations/` | Versioned database schema migrations |
| `self_ai/` | MFAI training/inference source, evaluation code, and frozen model bundles |
| `tools/` | Development, validation, forensic-worker, and dataset utility source code |
| `tests/` | Automated application and workflow tests |
| `scripts/` | Windows launchers and release/demo verification scripts |
| `docs/` | Architecture, deployment, demonstration, research, and validation documentation |
| `sample_data/` | Small safe test fixtures used by documented workflows |
| `research_evidence/` | Versioned evaluation evidence used to reproduce MFAI results |
| `requirements*.txt` | Reproducible Python dependency definitions |
| `run.py`, `serve.py`, `wsgi.py` | Development, local Waitress, and WSGI entry points |
| `medforensics/`, `templates/`, `static/` | Retained versioned prototype/reference source documented by the repository history |

## Deliberately excluded

The export does not contain Git internals, the original virtual environment, `.env` secrets, local SQLite databases, uploaded evidence, generated reports, logs, backups, pytest caches, test sandboxes, temporary files, old output folders, or workstation-installed third-party forensic binaries. Those items are generated locally, private, reproducible, or operating-system specific.

The application itself starts without the third-party forensic executables. Their adapters and integration code are included. If a tool is not installed on the destination computer, MedForensics marks it unavailable instead of preventing the website from opening. Configure optional tool paths in the destination `.env` file.

`SOURCE_MANIFEST.sha256` records the SHA-256 hash of every file supplied in this package so the source copy can be checked after transfer.
