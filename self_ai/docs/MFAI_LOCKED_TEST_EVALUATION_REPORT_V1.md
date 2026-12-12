# MFAI Locked-Test Evaluation Report v1

## Protocol
The final candidate, preprocessing, schema, labels, baselines, explanations, and metric definitions were frozen first. The test partition was accessed once at 2026-08-24T13:42:23.830576Z under evaluation config hash `5af8e90f8e7a30cc0f67c84c2447feecfd6b52cdb7cd1f7053c37467c563ecf0`. Attempt count: 1. Calibration fitting, learning, selection, threshold tuning, and post-test model development were prohibited.

## Results
Accuracy 1.000000, macro-precision 1.000000, macro-recall 1.000000, macro-f1 1.000000, weighted-f1 1.000000, and cross-entropy 0.000074632826 on 2060 records. Mean top softmax score was 0.999925382342; diagnostic ECE was 0.000074617658. All seven class precision, recall, and F1 values were 1.0. There were no errors or confusion pairs. All 170 hard-negative normal examples were correctly classified.

## Integrity
Weights before and after: `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. Preprocessing after: `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`. Model modified after access: false. Raw prediction artifact: `01bd92bef8cd8c56e34f7b7b1ddc4f706d3e6ad4effa844b78ea9506d5af9e06`. A repeat evaluation is forbidden.

## Interpretation
The result supports reproducible performance on this locked, synthetic, in-distribution partition. It does not demonstrate real-world performance, calibrated probability, causal explanation, forensic truth, clinical safety, or legal validity.

## How I can explain Phase 16 to my professor
I closed model selection before looking at the test result, wrote down every metric and comparison in advance, recorded the first and only test access, and verified that model hashes did not change afterward. The model classified every synthetic test event correctly, but I explicitly treat that as evidence about this generator and split—not proof it will work perfectly in hospitals. I packaged the exact model, manifests, reports, hashes, and integration checks so another reviewer can audit what happened without reopening the test set.
