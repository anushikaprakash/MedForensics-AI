# Phase 11 Experiment Rationale

## Purpose

Phase 11 is a small, controlled TRAIN/VALIDATION-only comparison. All six new candidates and the selection policy were written before any new candidate training. No candidate may be added after results are visible.

## Phase 10 findings used

Phase 10 independently reproduced A0's synthetic validation loss of `6.672033095699426e-05`, accuracy of `1.0`, macro F1 of `1.0`, zero off-diagonal confusions, zero false positives, zero false negatives, and correct handling of all 185 explicit hard negatives. TRAIN accuracy and macro F1 were also `1.0`; the validation-minus-training loss gap was only `7.812129403902875e-06`. A0 exceeded the frozen linear baseline by only `0.0084918075652085` macro-F1 points and used 1,959 parameters. These findings show no specific class defect, underfitting signal, or visible train/validation divergence that needs repair.

Therefore Phase 11 does not claim to fix an observed weakness. It tests whether A0's result is sensitive to modest, predeclared learning-rate, batch-size, and capacity changes, and whether a smaller model can remain practically equivalent. Perfect synthetic metrics are treated as a shortcut/template warning, not as proof of external validity.

## Candidate rationale

### A1 — learning rate 0.01

A1 changes only the learning rate. It tests whether slower updates produce the same validation behavior with a different loss trajectory. It is a controlled training-sensitivity comparison, not a response to instability.

### A2 — learning rate 0.1

A2 changes only the learning rate. Phase 9 reported finite gradients, finite parameters, smooth convergence, no clipping, and no numerical incident at 0.05, so a bounded two-times comparison is scientifically reasonable. It is not assumed to improve the model and will be stopped safely if the verified trainer detects a non-finite state.

### A3 — 40 → 48 → 24 → 7

A3 changes only hidden-layer widths. Because A0 already has perfect internal classification, additional capacity is not justified as a remedy. It is included solely to test whether extra parameters change validation loss, class behavior, or confidence without improving meaningful performance.

### A4 — 40 → 24 → 12 → 7

A4 changes only hidden-layer widths. Phase 10 found no classification errors, making parsimony the most directly justified architectural question: can a smaller model remain within the predeclared `0.002` macro-F1 tolerance?

### A5 — batch size 32

A5 changes only batch size. It tests the effect of smaller, more frequent updates under the same data, seeds, architecture, learning rate, stopping policy, and mathematical implementation.

### A6 — batch size 128

A6 changes only batch size. It provides the symmetric larger-batch comparison and tests whether fewer updates per epoch change the selected validation checkpoint.

## Fixed controls

All candidates use Dataset v1, identical TRAIN and VALIDATION matrices, identical preprocessing state, feature order, label map, initialization seed `260816`, shuffle seed `260816`, He-normal initialization, our Phase 9 training engine, a 300-epoch maximum, patience 30, and minimum validation-loss improvement `1e-5`. Different architectures naturally produce differently shaped random arrays even with the same seed.

Every new candidate begins from fresh random weights. Warm starts, transfer learning, A0 weights, other candidate weights, baseline weights, automated search, and the locked final test partition are prohibited.

## Frozen selection policy

Validation macro F1 is the primary metric because it gives each of the seven classes equal importance. Candidates within `0.002` of the maximum are treated as practically equivalent; among them, the fewest-parameter candidate is selected. If parameter counts tie, lower validation loss is used, followed by the stable candidate ID. Accuracy or confidence alone cannot select the winner.

Repeated use of VALIDATION makes it part of model development. This is why the final test partition must remain locked for a later explicitly authorized phase.
