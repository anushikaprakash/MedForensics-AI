# Final Development Phase 5 Results

## Scientific outcome

MFAI-Core v3.0.0 was trained from scratch on Dataset v3.0.0 under governed separation. C32_WEIGHTED (41–32–16–8–7) was selected using VALIDATION, reproduced exactly, calibrated on VALIDATION and frozen before LOCKED_TEST. LOCKED_TEST was accessed/evaluated exactly once (1/1). Post-test tuning: **NONE**.

| Evaluation | Accuracy | Macro F1 | Weighted F1 | Balanced accuracy / macro recall | NORMAL FPR |
|---|---:|---:|---:|---:|---:|
| Validation | 0.8625 | 0.8947 | 0.8650 | 0.9454 | 0.3309 |
| Robustness diagnostic | 0.9250 | 0.9360 | 0.9262 | 0.9464 | 0.1250 |
| One-time LOCKED_TEST | 0.8535 | 0.8803 | 0.8505 | 0.9399 | 0.3479 |

Locked anomaly recalls: authentication 0.9958, network 0.9688, EHR 0.9625, file/ransomware 1.0000, device configuration 1.0000, availability 1.0000. NORMAL recall is 0.6521; false positives on benign ambiguous controls remain the primary limitation.

## Governance evidence

- Model identity: `e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`.
- Locked report SHA-256: `79104ea93c02e9a5f41ad3e288c330c3611bdeb4aa88d94e9b9f3975ecfd8539`.
- Final release manifest SHA-256: `37da0500c13fbeeb02d2430731ba63633d0b45ab04d9f18c3e3504b1a8f2ca51`.
- Feature/preprocessing/calibration/labels/weights/evaluation protocol and runtime evaluator sources were frozen and hashed before access.
- The ordinary loader rejects `locked_test`, `locked`, `test`, `final_test`, `holdout`, `all` and `full`.

## Application result

MedForensics can load v3 by configuration while retaining historical v1 and v2 artifacts. v3 predictions persist with case/event/evidence scope, frozen artifact hashes, context cutoff/snapshot, seven scores, calibrated confidence, explanations, operator and review state. Identical analysis is reused; explicit reanalysis creates lineage. Reports consume persisted results. Model/hash failure refuses inference without weakening deterministic analysis.

## Post-lock acceptance scenarios

Sixteen fixed synthetic probes were executed after the one-time evaluation with zero model changes; 15 matched their expected research behavior. Network anomaly plus approved-monitoring control, EHR anomaly plus authorized-volume control, ransomware activity, device anomaly plus maintenance control, availability incident plus scheduled-maintenance control, a routine normal case and four event-level multi-stage stages matched. The standalone repeated-login probe returned NORMAL with low confidence 0.6943 instead of AUTHENTICATION_ANOMALY; the multi-stage authentication probe did identify AUTHENTICATION_ANOMALY but also required review. This miss is retained in `self_ai/v3/phase5/FINAL_ACCEPTANCE_SCENARIOS.json` and confirms that confidence/review handling is operationally necessary.

## Performance

On the local Windows/NumPy CPU environment: verified model load 6.773 ms, one explained event 2.298 ms, 25-event bounded batch 49.881 ms and 100 explained events 208.185 ms. Candidate development completed locally in approximately 30 seconds in this run; individual candidate durations were not instrumented and are not invented. Speed is not a quality claim.

## Honest classification

**ADVANCED RESEARCH / COLLEGE PROTOTYPE.** It is not validated for autonomous clinical/security decisions, is not proof of malicious intent and has not been validated on real hospital production data.

## Final verification seal

- Full suite: **2,054 passed, 1 skipped, 0 failed, 0 errors, 1 warning** in 1,165.42 seconds.
- Phase 2 regression: **WORKING / 40**; 18 automated matrix tests passed.
- Phase 3 forensic-tool regression: 19 tests passed.
- Security/configuration regression: 104 tests passed.
- Final online backup: `BK-2026-0007`, verified by manifest, byte count, SHA-256 and SQLite integrity.
- Database: `PRAGMA quick_check=ok`, zero foreign-key violations, Alembic head `i22a20260921`, no pending upgrade operations.
- Final release manifest SHA-256: `37da0500c13fbeeb02d2430731ba63633d0b45ab04d9f18c3e3504b1a8f2ca51`.
- Locked report SHA-256: `79104ea93c02e9a5f41ad3e288c330c3611bdeb4aa88d94e9b9f3975ecfd8539`.
- Release tooling refuses any candidate rebuild after the immutable locked report exists; verification is the safe command-line default.

## Live-data integrity limitation

The historical development database records six representative Phase 3 tool runs whose original uploaded files are no longer present in current `uploads` storage. Their expected hashes remain recorded, but missing bytes cannot be re-hashed and were not fabricated or silently restored. Phase 3's isolated regression suite passes using controlled temporary originals and verifies pre/post-run hashes. For a professor demonstration of those tools, import authorized synthetic originals as new evidence and create new tool runs; never overwrite the historical records.
