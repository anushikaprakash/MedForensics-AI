# Phase 15 End-to-End Integration Validation

## Scope

Phase 15 connects the already frozen Phase 14 dual-engine adapter to two existing MedForensics workflows: authenticated normalized-event review and optional forensic-report generation. `MFAI_ENABLED` remains false by default. No prediction is stored in the database, no evidence/finding/claim is changed, and deterministic analysis remains authoritative and independently visible.

## Runtime flow

Synthetic evidence is stored and hashed by the existing evidence service, parsed by the existing parser, represented as `NormalizedEvent`, ordered by the existing timeline engine, and evaluated by the existing deterministic rules. An authorized investigator may then POST an event-analysis request. The app service finds only current rule findings and timeline links, invokes `DualEngineOrchestrator`, sanitizes the Phase 14 result, and renders separate deterministic, MFAI, and comparison cards.

The report option is a separately named section: **MFAI-Core AI-Assisted Event Analysis — Not a Verified Finding**. It is opt-in, bounded to ten events by default, and absent from the report form while MFAI is disabled. It is never inserted under verified findings or claims.

## Authorization and auditing

The event endpoint deliberately remains under the existing `events` blueprint. Existing authentication, POST write authorization, case resolution from `event_id`, assignment/RBAC checks, and CSRF protection therefore apply without a parallel authorization implementation. Requested, completed, and failed outcomes use the existing append-only security audit service. Audit details contain stable reason/model/prediction identifiers only, never event text, score arrays, or attribution arrays.

## Investigator presentation contract

The UI calls the top score a **model softmax score; confidence-like and not necessarily calibrated**. It shows descriptions of up to five supporting and opposing features and never sends raw attribution values, indices, complete score vectors, technical gradients, or occlusion arrays to the template. `VERIFIED` is displayed only when the Phase 13 model bundle reports verified and the Phase 14 integration record hash recomputes successfully.

## Failure policy

- Feature off: no MFAI UI, route returns not found, no bundle initialization.
- Missing/corrupt/incompatible bundle or invalid input: MFAI unavailable; deterministic workflow continues.
- Base numerical failure: MFAI unavailable and no default/fake class.
- Explanation-only numerical failure: retry through the same frozen Phase 13 API with explanation disabled; retain a hash-valid prediction and mark explanation unavailable.
- Integrity failure: no prediction is shown.
- Audit write failure: analysis remains isolated, matching the existing audit service policy.

## Validation evidence

The real synthetic Meridian path validates storage hash, parsing, normalized events, current timeline, deterministic detection, MFAI classification/explanation, safe presentation, comparison, and optional report output. Ten Phase 3 synthetic families cover normal operations, authorized hard negatives, authentication, network, EHR, ransomware/file, device configuration, availability, incomplete evidence, and conflicting/mixed evidence. Missing bundle, corrupt hash, preprocessing mismatch, invalid input, numerical failure, and explanation failure are covered across the Phase 13–15 regression suites.

Measured ten-event local functional runtime: one bundle initialization, mean 13.428 ms/event, maximum 51.269 ms/event. This is a workstation diagnostic, not a production SLA or an accuracy claim.

## Immutability and scientific boundaries

Before/after snapshots cover evidence hashes, event fields, deterministic findings, claim status/text, model weight hash, and preprocessing-state hash. The locked final test matrices/labels are not loaded or evaluated. No training, optimizer step, model update, preprocessing fit, external AI, pretrained model, or external dataset is used in Phase 15.
