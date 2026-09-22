# Research Experiments

## Purpose

This document defines repeatable synthetic experiments that can be conducted with MedForensics AI v1.0. Results should report dataset version, application version, configuration, random/non-deterministic factors, source record counts, and limitations.

## Experiment 1: Parser Completeness

- **Question:** How does structured-field completeness affect normalization confidence?
- **Independent variable:** Presence of timestamp, action, identity, address, source, severity, and category fields.
- **Measures:** Parsed/skipped records, warning count, normalized field coverage, confidence distribution.
- **Control:** Identical fictional event meaning across CSV/JSON/TXT/LOG.

## Experiment 2: Timeline Uncertainty

- **Question:** How visibly and consistently does the timeline handle missing, naive, ambiguous, and timezone-aware timestamps?
- **Measures:** Timestamp status, ordering stability, unresolved count, warnings, and repeated-run fingerprints.
- **Safety:** Never infer a missing timestamp from neighboring events for the expected result.

## Experiment 3: Explainable Detection

- **Question:** Do threshold changes in synthetic event volume produce predictable rule activation?
- **Measures:** Rules triggered, finding fingerprints, severity, supporting-event count, false-positive review notes.
- **Method:** Add/remove one synthetic threshold event while holding all other records constant.

## Experiment 4: Claim Outcome Calibration

- **Question:** Do exact, partial, explicitly conflicting, absent, and unsuitable claims map to the intended five outcomes?
- **Measures:** Outcome, support/contradiction/completeness/confidence scores, link relationships, evidence gaps.
- **Baseline:** The Meridian v1 five-claim set.

## Experiment 5: AI Grounding Robustness

- **Question:** Are invented and cross-case references rejected while valid references are retained?
- **Provider:** Deterministic fake provider only unless an external-provider study is separately approved.
- **Measures:** Retained/rejected status, error/warning counts, reference precision, source mutation fingerprint.
- **Safety:** Verify evidence/events/findings hashes/counts before and after every run.

## Experiment 6: Report Reproducibility

- **Question:** Does unchanged case context produce equivalent structured content and does changed context produce stale status?
- **Measures:** Source snapshot hashes, report versions, reference counts, PDF/HTML hashes, stale result, visual layout.
- **Note:** PDF metadata/time and references can change across generation; compare defined stable fields rather than assuming byte identity.

## Experiment 7: Authorization Isolation

- **Question:** Do dashboard aggregates, list queries, direct IDs, indirect IDs, exports, and downloads exclude an unassigned case?
- **Measures:** HTTP status, response content, database mutation count, security audit denial record.

## Reporting Template

Record hypothesis, synthetic dataset hash/version, setup, exact commands, dependent/independent variables, result, uncertainty, unexpected behavior, security/privacy observations, reproducibility artifacts, and next experiment. Do not generalize synthetic findings to clinical, legal, or real-hospital outcomes.
