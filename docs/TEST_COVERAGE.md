# Test Coverage

## Method

Coverage is measured with the development-only dependencies in `requirements-dev.txt`:

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

The suite uses temporary SQLite databases and temporary evidence, report, and backup directories. It must not contact a real AI provider or modify the development database.

## Final Result

```text
167 passed in 131.20s (0:02:11)
TOTAL 3957 statements, 3474 covered, 483 missed, 87.793783% (88% displayed)
0 failed, 0 skipped, 0 warnings
```

The final coverage run also functions as a complete regression run. Two standalone-test SQLite engines found during an earlier instrumented run were explicitly disposed in test finalizers; the repeated coverage run completed without `ResourceWarning` output. `app/dashboard.py`, introduced for v1.0, reached 100% line coverage.

## Interpretation

Line coverage is one signal, not proof of correct forensic behavior or security. Release decisions also use end-to-end synthetic validation, negative authorization tests, integrity mismatch tests, migration checks, backup recovery, PDF rendering, dependency checks, and production-like HTTP checks.
