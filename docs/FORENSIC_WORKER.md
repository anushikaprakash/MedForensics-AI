# Secure forensic worker

The public MedForensics service is a control plane. It does not claim that Autopsy, Volatility, TShark, YARA, ExifTool, or Wireshark exist on the web host. In `FORENSIC_EXECUTION_MODE=worker`, an investigator queues a case-scoped run and an authorized workstation leases it over HTTPS.

## Security model

- A Render-shell operator registers a worker only against an existing active administrator: `python -m flask --app wsgi:application create-forensic-worker`.
- The command prints a high-entropy bearer token once. Only an HMAC-SHA-256 digest is stored. `revoke-forensic-worker` immediately disables it.
- Each worker has a tool allowlist. Supported remote IDs are `autopsy`, `volatility3`, `tshark`, `yara`, and `exiftool`. Wireshark remains a local desktop companion and the browser cannot supply executables, paths, flags, commands, or scripts.
- A lease binds one worker, job, run, case evidence record, and expected source SHA-256. Evidence and results have configured byte limits. Evidence is downloaded only from an authenticated route.
- The worker verifies the downloaded SHA-256, executes an application-owned adapter with its fixed argument policy and timeout, verifies the source again, and uploads a bounded derived artifact. The server independently verifies the preserved source before accepting the result and records custody/audit events.
- Worker calls use the shared rate limiter. The token must be supplied through `MEDFORENSICS_WORKER_TOKEN`, never committed or placed in a command history.

There is no generic execution, shell, PowerShell, or arbitrary-command endpoint.

## Workstation use

Set `MEDFORENSICS_URL` to the public HTTPS origin and `MEDFORENSICS_WORKER_TOKEN` to the one-time token, then run:

```text
python tools/forensic_worker.py --once
```

For CLI tools, the worker downloads, verifies, analyzes, and uploads one job. The existing local tool-path environment variables select administrator-installed binaries. A result is never described as successful unless the real adapter returns successfully.

For Autopsy, `--once` downloads and verifies the source and writes a handoff manifest. The investigator must operate Autopsy, export a genuine result, and then submit it with:

```text
python tools/forensic_worker.py --submit-autopsy FWJ-REFERENCE export.csv --source-sha256 EXPECTED_HASH
```

Autopsy is not headless and is not remotely automated. The long Autopsy lease defaults to 24 hours and is configurable with `WORKER_AUTOPSY_LEASE_SECONDS`.
