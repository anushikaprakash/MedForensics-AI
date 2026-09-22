# Phase 13 Experiment Guide

## Browser Workflow

1. Sign in as an Administrator and open `/research`.
2. Select **New experiment**.
3. Choose scenario, starting seed, number of runs, dataset size, AI mode, replay mode, and modules.
4. Create the experiment. No metric is shown until execution.
5. Select **Run experiment**. Each repetition uses the next seed and a separate research case.
6. Open the experiment/run pages to inspect raw metrics, confusion matrices, error analysis, limitations, timings, and hashes.
7. Export CSV/JSON or open the separate HTML/PDF research report.
8. Open **Synthetic replay** to advance stored events using simulated time.

## Windows CLI

From `C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI`:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py research-sync-scenarios
.\.venv\Scripts\python.exe -m flask --app run.py research-generate-scenario --scenario SCN-RANSOM-001 --seed 42
.\.venv\Scripts\python.exe -m flask --app run.py research-run-experiment --scenario SCN-RANSOM-001 --seed 42 --name "Ransomware baseline" --ai-mode "Fake Provider"
.\.venv\Scripts\python.exe run.py
```

Scenario generation refuses to replace an existing target. Use `--confirm-overwrite` only after verifying that the exact configured research-data target may be replaced. Output outside `RESEARCH_DATA_FOLDER` is rejected.

## Reproduction

Use the scenario ID, seed, dataset size, application/framework versions, rule/parser/prompt versions, module configuration, and AI mode from `reproducibility_manifest.json`. Compare the regenerated ground-truth and dataset SHA-256 values with the stored hashes before comparing results.

Configured Provider is available through the UI only when external AI is explicitly configured. CLI research execution intentionally offers only Disabled or Fake Provider so an automated command cannot incur paid usage.

