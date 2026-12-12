# Final Release Prerequisites

## Verified local build

- Windows 10/11
- Python **3.14.4** (the final release/test host); use a supported current CPython compatible with the locked dependencies
- Autopsy **4.23.1**
- Volatility 3 **2.28.0**
- TShark **4.6.4**
- Wireshark **4.6.4**
- YARA **4.5.5**
- ExifTool **13.59**

The external forensic applications are not embedded in the release ZIP. Their integration code, managed YARA rule, default paths, version checks and documentation are included. Missing tools fail safely and never simulate a result.

Verified Windows defaults/overrides:

| Tool | Default expected location | Override |
|---|---|---|
| Autopsy | `C:\Program Files\Autopsy-4.23.1\bin\autopsy64.exe` | `AUTOPSY_PATH` |
| Volatility 3 | `.venv\Scripts\vol.exe` | `VOLATILITY_PATH` |
| TShark | `C:\Program Files\Wireshark\tshark.exe` | `TSHARK_PATH` |
| Wireshark | `C:\Program Files\Wireshark\Wireshark.exe` | `WIRESHARK_PATH` |
| YARA | `tools\forensic_runtime\yara-4.5.5\yara64.exe` | `YARA_PATH` |
| ExifTool | `tools\forensic_runtime\exiftool-13.59\exiftool-13.59_64\exiftool.exe` | `EXIFTOOL_PATH` |

Install/download each tool only from its official distribution under the applicable licence, then use the default path or an environment override. A missing executable is reported as unavailable; persisted historical tool results remain readable.

## Install dependencies

From the extracted `MedForensics-AI` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-production.txt -c requirements-runtime-lock.txt
.\.venv\Scripts\python.exe -m pip check
```

For development and the complete regression suite also install:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -c requirements-runtime-lock.txt
```

No package installation is performed automatically by the application or launcher.

## Database verification

The release includes verified synthetic SQLite copies at `instance/medforensics.db` and `instance/meridian.db`. Before first use:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py db current
.\.venv\Scripts\python.exe -m flask --app run.py db check
```

The expected migration head is `m28a20260928`.

## Windows startup

Normal local demonstration startup:

```powershell
.\scripts\windows\start_medforensics_demo.cmd
```

Open <http://127.0.0.1:5077>. Meridian runs independently at <http://127.0.0.1:5088>. The launcher enables the frozen MFAI-Core v3 local engine. On first local start, both applications safely generate/load the same credential from ignored `instance/local_connector.json`; no manual `set` command is required and the credential is never committed.

Stop only the two local listener processes with:

```powershell
.\scripts\windows\stop_medforensics_demo.cmd
```

Optional current-user Windows login startup:

```powershell
.\scripts\windows\install_autostart.cmd
```

Remove that exact startup shortcut with `remove_autostart.cmd`. The installer does not create a scheduled task, system service, paid resource or public deployment.

## Accounts and safe scope

Use an administrator-issued local account. No public registration or shared default password exists. If an authorized local administrator needs recovery, use the documented masked development-only command in `REPOSITORY_AUDIT_AND_DEMO_REPAIR.md`; do not put credentials in source or documentation.

This release is a synthetic academic research prototype. Do not use real patient data. It is not a clinical device, autonomous incident adjudicator, or production hospital certification.

