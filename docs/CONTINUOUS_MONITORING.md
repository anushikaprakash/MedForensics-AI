# Continuous synthetic monitoring and incident handling

## Boundary

Meridian and MedForensics remain separate Flask applications with separate databases. Meridian is a fictional hospital simulator. MedForensics is the investigation platform. No claim is made that this is a real hospital deployment.

```text
Meridian synthetic scenario
  -> token-authenticated observable-event API
  -> bounded MedForensics collector queue
  -> immutable JSON evidence batch + SHA-256
  -> existing JSON parser and normalized events
  -> existing deterministic rule engine
  -> frozen MFAI-Core v3 inference (eligible timestamped events)
  -> transparent incident correlation
  -> Incident Inbox
  -> human confirmation
  -> incident-origin case + frozen evidence window
```

The API never exposes ground truth, expected labels, passwords, tokens, or clinical data. The shared token is supplied through `MERIDIAN_MONITORING_TOKEN` and must be at least 24 characters. It is never stored in the database or displayed in the interface.

## Collector providers

The provider contract is implemented by `MeridianCollector`. The following future providers are intentionally visible as **NOT CONFIGURED**:

- EHR audit events
- SIEM/firewall events
- Active Directory / Windows authentication events
- Medical-device gateway events

These are extension points, not claims of integration.

## Queue, batching, and retention

- `MONITORING_BATCH_SIZE` defaults to 25 and is capped at 100 per poll.
- `MONITORING_QUEUE_MAX` defaults to 500 and activates `BACKPRESSURE` rather than accepting unlimited pending rows.
- The `monitoring-worker` CLI performs network access and analysis outside web request threads.
- `MONITORING_RETENTION_HOURS` defaults to 72. Expired uncorrelated rows are deleted. Rows linked to an incident are frozen.
- Errors are recorded per collector/event as safe summaries. A failed batch is not described as processed.

Start both independent applications and the worker:

```powershell
$env:MERIDIAN_MONITORING_TOKEN = '<same-random-secret-in-both-processes>'
$env:MERIDIAN_BASE_URL = 'http://127.0.0.1:5088'
$env:MFAI_ENABLED = 'true'
$env:MFAI_MODEL_VERSION = 'v3'
.\.venv\Scripts\python.exe run_meridian.py
.\.venv\Scripts\python.exe run.py
.\.venv\Scripts\python.exe -m flask --app run.py monitoring-worker
```

For one bounded cycle, use `monitoring-worker --once`. For the controlled synthetic acceptance scenario, use `monitoring-demo`; add `--confirm-case` only when an active local Administrator is intentionally performing the human-confirmation step.

## Correlation policy

MFAI output alone can never create an incident. Correlation version 1.0 requires either a High/Critical deterministic finding or multiple High/Critical events across distinct activity categories. It records rule identifiers, source diversity, severity context, MFAI support, and the exact decision basis. Normal behavior remains in the rolling buffer unless deterministic context meets the candidate threshold.

Automatic critical case creation is disabled by default. The interface requires an Administrator or Investigator to choose **Create Case & Preserve Evidence**. Dismiss and Mark Benign are explicit human dispositions.

## Case preservation

One-click case creation records an Incident origin and preserves the linked event window as JSON evidence through the ordinary evidence service. It records the SHA-256 digest, time range, source systems, incident reference, collection mechanism, uploader, and custody action. It then uses the ordinary parser, timeline, rule engine, and eligible frozen-v3 inference services. Autopsy, Volatility, TShark, YARA, and ExifTool are never launched automatically; the investigator chooses a compatible acquired artifact from the case.

## MFAI status

MFAI-Core v3 is **TRAINED**, **FROZEN**, and **LOCKED-TEST EVALUATED** only when all local provenance checks pass. Monitoring never retrains it and never reads locked-test rows. The measured synthetic normal false-positive rate is 34.79%, which is why human confirmation is mandatory.
