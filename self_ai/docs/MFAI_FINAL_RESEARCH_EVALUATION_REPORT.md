# MFAI Final Research Evaluation Report

## 1. Research objective
Build a transparent, local, from-scratch classifier for synthetic MedForensics event triage while preserving scientific traceability and strict claim boundaries.

## 2. Model-development methodology
Sixteen gated phases separated specification, deterministic data generation, preprocessing, baselines, neural implementation, training, validation-only experiments, explainability, local inference, integration, end-to-end validation, and final locked evaluation.

## 3. Synthetic dataset
The versioned corpus has 14,000 records: 9,850 train, 2,090 validation, and 2,060 locked test records across seven classes.

## 4. Leakage controls
Scenario-group and replay-group split overlaps are zero. Training, validation monitoring, early stopping, candidate selection, explanation configuration, and integration decisions excluded locked-test labels and performance. A pre-test contamination audit found no previous predictions or metrics.

## 5. Model architecture
Candidate A4 is a 40-24-12-7 MLP with 1,375 parameters and local NumPy forward computation.

## 6. From-scratch implementation
Initialization, dense layers, ReLU, softmax, cross-entropy, backpropagation, mini-batch optimization, metrics, and explanation computations are project code. No pretrained components, deep-learning frameworks, hosted APIs, or external AI are used by MFAI-Core.

## 7. Baselines
Frozen majority and Phase 5 linear-softmax baselines were evaluated under the same locked-test metric definitions.

## 8. Training
Random initialization used seed 260816, batch size 64, learning rate 0.05, best epoch 252, and early stopping at epoch 282.

## 9. Validation results
The selected candidate achieved validation loss 0.000066768227 and validation macro-F1 1.000000.

## 10. Controlled Phase 11 experiments
Candidate A4 was chosen using validation evidence only; model selection then closed before Phase 16.

## 11. Explainability
Local predicted-logit gradient-times-input and safe occlusion diagnostics expose behavior without claiming causality. Six test explanations were selected after evaluation by the frozen rule; all final predictions were correct, so no error explanations existed.

## 12. Model integrity and provenance
Versioned manifests bind dataset, feature order, preprocessing, architecture, labels, training, selection, explanations, and weights with SHA-256.

## 13. MedForensics integration
The feature-flagged adapter preserves deterministic findings and evidence, keeps MFAI claims separately sourced, enforces RBAC, and degrades safely when AI is unavailable.

## 14. Locked-test protocol
Configuration and freeze manifests were written before access. One authorized execution accessed the locked partition at 2026-08-24T13:42:23.830576Z; attempt count is one. No later training, tuning, thresholding, architecture selection, or evaluator rerun is permitted.

## 15. Final locked-test results
On 2060 synthetic records: accuracy 1.000000, macro-precision 1.000000, macro-recall 1.000000, macro-F1 1.000000, weighted-F1 1.000000, and cross-entropy 0.000074632826. The confusion matrix is perfectly diagonal with supports 330, 320, 275, 265, 300, 275, and 295.

## 16. Baseline final comparison
Majority accuracy was 0.160194 and macro-F1 0.039450. Linear-softmax accuracy was 0.986408, macro-F1 0.987339, and cross-entropy 0.234363. MFAI-Core outperformed both on this synthetic partition.

## 17. Confusion and error analysis
There were zero test errors, no confusion pairs, and zero normal-to-suspicious, suspicious-to-normal, or suspicious-to-wrong-suspicious cases. All 170 hard negatives were correctly classified as normal.

## 18. Validation-to-test generalization
Validation and test accuracy and macro-F1 were both 1.0; test cross-entropy was 0.000074632826. This consistency is in-distribution synthetic evidence only.

## 19. Limitations
Synthetic construction can produce strong class separability and shortcut correlations. The evaluation does not measure real clinical networks, novel attacks, cross-hospital shift, adversarial robustness, causal validity, fairness on patient or staff populations, or operational impact. Softmax scores were not calibrated.

## 20. Future work
Independent multi-site real-data validation under governance; prospective drift evaluation; stress tests for missing/noisy fields; adversarial and privacy review; calibration using a future dedicated calibration set; and comparison with independently implemented models without reopening this test set.

## 21. Final conclusion
MFAI-Core v1 satisfies its synthetic research protocol and integration contract. It is a frozen investigator-assistance research artifact, not forensic proof, a clinical diagnosis, or a legal conclusion.
