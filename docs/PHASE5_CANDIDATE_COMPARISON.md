# MFAI-Core v3 Candidate and Evaluation Plan

This plan was frozen before the first v3 epoch and before any LOCKED_TEST access.

## Scientific partition policy

- TRAIN (24,200): preprocessing fit, class-weight derivation, and weight optimization only.
- VALIDATION (6,400): early stopping, candidate selection, temperature calibration, and confidence-threshold selection only.
- ROBUSTNESS (3,200): diagnostic reporting only; it cannot select, calibrate, or tune the model.
- LOCKED_TEST (4,800): inaccessible until every final artifact and the evaluation protocol are frozen; exactly one evaluation is permitted.

## Frozen candidate family

| Candidate | Hidden layers | Weighting | Seed |
|---|---:|---|---:|
| A24_UNWEIGHTED | 24, 12 | None | 350101 |
| A24_WEIGHTED | 24, 12 | TRAIN-balanced | 350101 |
| B32_UNWEIGHTED | 32, 16 | None | 350102 |
| B32_WEIGHTED | 32, 16 | TRAIN-balanced | 350102 |
| C32_WEIGHTED | 32, 16, 8 | TRAIN-balanced | 350103 |
| D48_WEIGHTED | 48, 24, 12 | TRAIN-balanced | 350104 |

All candidates use deterministic He initialization, ReLU hidden units, a seven-class softmax output, from-scratch NumPy mini-batch gradient descent, batch size 256, learning rate 0.03, at most 80 epochs, patience 12, and minimum validation-loss improvement 0.00001.

## Selection protocol

Candidates are ranked by validation macro F1, minority mean recall, lower normal false-positive rate, weighted F1, lower loss, then lower parameter count. A selected candidate is trained an exact second time to prove same-seed reproducibility. Calibration is scalar temperature scaling on VALIDATION only. The confidence boundary is validation-derived metadata requiring investigator review; it is not an eighth label.

## Feature decision

The final contract has 41 runtime-computable inputs. Eleven raw candidates are removed: six constants, four source severity encodings, and the redundant private-IP flag. Twelve temporal/context features are added. Context is bounded to the same case and present/past events. No label, generator family, seed, semantic role, run identifier, or future event is available to the model.

## Recorded results

| Candidate | Validation accuracy | Macro F1 | Weighted F1 | Normal FPR | Robustness macro F1 |
|---|---:|---:|---:|---:|---:|
| A24_UNWEIGHTED | 0.8497 | 0.8757 | 0.8506 | 0.2684 | 0.9458 |
| A24_WEIGHTED | 0.8270 | 0.8737 | 0.8273 | 0.3977 | 0.9355 |
| B32_UNWEIGHTED | 0.8664 | 0.8888 | 0.8658 | 0.2531 | 0.9420 |
| B32_WEIGHTED | 0.8253 | 0.8675 | 0.8266 | 0.4215 | 0.9384 |
| C32_WEIGHTED | 0.8625 | **0.8947** | 0.8650 | 0.3309 | 0.9360 |
| D48_WEIGHTED | 0.8173 | 0.8545 | 0.8147 | 0.4121 | 0.9428 |

Final candidate: **C32_WEIGHTED**. It has the highest validation macro F1 and 0.9914 mean recall across the six anomaly classes. Its anomaly recalls are 0.9875, 0.9844, 0.9891, 1.0000, 0.9984, and 0.9891. The tradeoff is a 0.3309 normal false-positive rate on the intentionally difficult validation normal controls, principally ambiguous network/availability-like normal sequences. This limitation is retained and disclosed, not hidden or tuned against LOCKED_TEST.

The exact selected training run repeated bit-for-bit with the same seed. Validation-only temperature scaling selected 1.59 and reduced ECE from 0.0694 to 0.0229. The validation-only high-confidence boundary is 0.78, with 0.8045 coverage and 0.9309 selective accuracy.
