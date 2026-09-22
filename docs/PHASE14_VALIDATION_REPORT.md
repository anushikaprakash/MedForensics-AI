# Phase 14 Validation Report

Status: **Passed on 2026-08-12**.

## Validation scope

- schema and migration continuity from Phase 13;
- idempotent bounded topology;
- deterministic generation for all seven scenarios;
- same-seed reproduction and different-seed variation;
- lifecycle controls and no wall-clock delays;
- automatic/manual ingestion, hashing, parsing, provenance, timeline, detection, reporting;
- replay preservation and export integrity;
- role/case authorization, CSRF, audit, and cross-session isolation;
- no network access or real device integration;
- full regression suite.

## Results

- Migration: `e13a20260812 -> f14a20260812`, current head confirmed.
- Setup command: first run `created=True`; second run `created=False`; no session started.
- Phase 14 focused tests: 27 passed.
- Complete suite: 213 passed, 0 failed, 0 skipped in 317.48 seconds.
- Controlled normal run: `SIM-NORMAL-001`, 7 telemetry records, hashed evidence batches, 7 parsed events, 7 timeline entries, zero findings, fully traceable, PDF report created.
- Controlled ransomware run (pre-final scenario enrichment): 20 telemetry records, five hashed evidence batches, 20 parsed events, 20 timeline entries, four findings, fully traceable, PDF report created. Final scenario enrichment was then covered by the focused tests and final regression suite.
- PDF QA: both controlled reports rendered to PNG; all pages inspected through contact sheets, with the synthetic warning visibly present in the executive summary and no clipping/overlap found.
- Safety scan: no network transport, packet generation, external URL, subprocess execution, or real-device protocol implementation exists in `app/digital_twin`.
- Browser runtime validation: `/digital-twin` redirects to the styled login page, and a real CSRF-protected POST now returns the generic sign-in failure rather than a server error. The root cause was a Flask-WTF time-limit type mismatch; configuration now supplies seconds and a dedicated integration test covers it.

The implementation uses no new dependency and makes no external network request.
