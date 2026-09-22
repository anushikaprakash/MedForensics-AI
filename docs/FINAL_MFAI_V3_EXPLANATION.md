# MFAI-Core v3 Explanation

## Level 1 — Student explanation

MFAI-Core v3 is a small neural network built from scratch with NumPy. It reads 41 numbers describing one forensic event and recent events in the same case. It gives seven scores: normal plus six anomaly types. It never sees the research answer, future events or hidden simulator identifiers. The highest score becomes a suggestion; low confidence asks for closer review. A human must compare that suggestion with original evidence, rules and forensic tools.

Training examples teach the weights. Validation examples choose the candidate, calibrate scores and set confidence. Robustness examples expose weaknesses. A locked final set was opened exactly once only after everything was frozen. The final result is useful but imperfect, especially because normal activity can be flagged too often.

## Level 2 — Engineering explanation

Dataset v3.0.0 contains 38,600 group-isolated synthetic rows. TRAIN/VALIDATION/ROBUSTNESS/LOCKED_TEST contain 24,200/6,400/3,200/4,800 rows. Feature extraction produces cyclical time values, category and identity-presence indicators, event semantics, and trailing same-case counts. Eleven shortcut/redundant inputs were removed and twelve causal context inputs were added. Count values use TRAIN-only `log1p` plus min/max scaling; other partitions transform without refitting.

Six deterministic multilayer perceptrons were trained with He initialization, ReLU, softmax, cross-entropy and hand-written backpropagation/mini-batch gradient descent. Validation macro F1 was primary, with per-class recall, normal false positives, weighted F1, loss and simplicity considered. C32_WEIGHTED (41–32–16–8–7) won and reproduced exactly with its seed. Scalar temperature 1.59 reduced validation ECE from 0.0694 to 0.0229. Confidence 0.78 was selected on validation only.

The inference bundle verifies weights, architecture, feature contract, preprocessing, label map and calibration hashes before loading. Local explanations zero one transformed feature at a time and report the change in the selected score. This is a sensitivity description, not a causal attribution.

## Level 3 — Detailed research architecture

For input vector `x`, each hidden layer calculates `z = xW + b` and `ReLU(z) = max(0,z)`. The output logits are stabilized before softmax. Cross-entropy penalizes low probability on the known TRAIN class; balanced variants apply weights derived only from TRAIN frequency. Backpropagation uses the chain rule to compute weight/bias gradients. Mini-batches update parameters with a fixed learning rate, while VALIDATION loss governs early stopping.

Candidate selection never reads LOCKED_TEST. ROBUSTNESS is diagnostic and identifies domain/challenge behavior. After selection, calibration scales logits by a single validation-fitted temperature. The confidence flag is metadata, not an eighth class. The final freeze hashes model, preprocessing, contract, calibration, labels, evaluation protocol and runtime evaluation sources. The evaluator records access 0→1 and evaluation 0→1 before opening rows, then writes and hashes one immutable report. A second run is refused. Post-test tuning is NONE.

Locked metrics are accuracy 0.8535, macro precision 0.8516, macro recall/balanced accuracy 0.9399, macro F1 0.8803 and weighted F1 0.8505. All anomaly recalls are ≥0.9625. NORMAL recall is 0.6521 (FPR 0.3479), which means benign ambiguous controls are a major failure mode. This is why review and separation from forensic proof are architectural requirements rather than UI disclaimers alone.

