# MFAI Final Acceptance Report

Status: **requested final correction complete; development stopped**

## Governance

- Git checkpoint before the correction: `5824806`.
- Model: `MFAI-Core Final Cross-Domain Sequence Intelligence` (`final-correction-1`).
- Architecture: frozen V4.2 hierarchical GRU plus calibrated cross-domain Extra-Trees normal gate and a separate multi-signal event-link graph/Extra-Trees correlation gate.
- Features: 39.
- Counted parameters: 8,284.
- Frozen model hash: `efd44b2beef7f0cb525a33f3d4e556d136e9fdccc03aec79ce5c3e8038a88b62`.
- Frozen correlation-logic hash: `8a55a7a8214ae42f3dacac89a8a5208d631c665ea02ffc21b30122ced0d535d9`.
- Final access/evaluation count: 1/1.
- Used for selection: no.
- Post-holdout tuning: none.
- Runtime promotion: no; this remains synthetic research decision support requiring human review.

## Milestone comparison

| Milestone | Normal-domain result | Anomaly evidence | Correlation evidence | Status |
|---|---|---|---|---|
| V3 | Sealed internal normal recall 65.21% | Macro recall 93.99% on its event-level locked set | Not applicable | Preserved production baseline |
| V4 | Meridian locked normal 100%; LANL/Juice normal 0% | Strong controlled sequence result; Juice supported attack recall 100% | Controlled F1 98.31% | Preserved, research-only |
| V4.1 | Validation worst-domain normal 64.29%; final LANL/Juice normal 100%; sealed Meridian normal 8.57% | Validation anomaly macro recall 98.65% | External F1 85.71%; sealed Meridian false merge 71.43% | Preserved, research-only |
| V4.2 | Validation Meridian/LANL/Juice normal 60%/100%/100%; fresh finals all 100% | Validation anomaly macro recall 99.10%; Juice attack recall 100% | Final recall 63.96%, F1 78.02%, false split 36.04% | Preserved, not a promotion candidate |
| Final correction | Validation normal 100%/100%/100%; fresh finals 100%/100%/100% | Validation anomaly macro recall 98.20%; final combined 98.95%; Juice attack recall 100% | Final P/R/F1 100.00%/98.86%/99.43%; false merge/split 0.00%/1.14% | All requested gates met; stop development |

## Fresh final partitions

The final partitions were created/opened only after the feature contract, normalizer, gate, GRU, graph, thresholds, sequence policy, calibration, OOD state, runtime sources, and hashes were frozen.

| Partition | Sequences | Normal recall | Normal FPR | Notes |
|---|---:|---:|---:|---|
| New Meridian final | 294 | 100.00% | 0.00% | 42 sequences per governed class; new seed, scenario IDs, identities, hosts, devices, and IP namespaces |
| New LANL final | 14 | 100.00% | 0.00% | Independent day-03 actor+host hash buckets 40–59; normal-only |
| New Juice Shop final | 24 | 100.00% | 0.00% | Sessions 085–108 captured after freeze; 12 normal and 12 suspicious |

Juice supported attack recall is 100.00%. Combined final anomaly macro recall is 98.95%. Combined correlation precision/recall/F1 are 100.00%/98.86%/99.43%, with 0.00% false merges and 1.14% false splits.

## Completion gates

All metric and governance gates recorded in the immutable `FINAL_ACCEPTANCE_REPORT.json` are true. V3, V4, V4.1, and V4.2 remain preserved. The UI freeze check found no diff under `app/templates/` or `app/static/` relative to checkpoint `5824806`.

The complete application, self-AI, sequence, external-adapter, correlation, and final-holdout-governance regression completed with **2,156 passed, 1 intentionally skipped, 0 failures, 0 errors, and 1 pre-existing SQLAlchemy warning**. This verification did not alter the frozen source or one-time evaluation result.

## Limitations

Meridian remains a synthetic feature-level hospital-security simulation. LANL is normal-only enterprise authentication telemetry. Juice Shop is an authorized local security-training application rather than healthcare telemetry. These results do not establish hospital, clinical, legal, regulatory, or production readiness and must not be interpreted as proof of zero false positives or false negatives outside the bounded evaluation.
