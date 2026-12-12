# MFAI-Core V4.2 Cross-Domain Sequence Intelligence

## Decision

V4.2 is a frozen research milestone, not a production model. It is **not** a promotion candidate. The one-time final evaluation repaired the catastrophic normal-domain trade-off—normal recall was 100% on each new final domain—but final correlation recall was 63.96% and its false-split rate was 36.04%. The model and thresholds were not changed after this result.

## Isolation and provenance

- Model hash: `d110ec9555b56fd7e1351595c7cd96424b0172b6e94a3752a7fd0bb92c36dd1b`
- Model name: `MFAI-Core V4.2 Cross-Domain Sequence Intelligence`
- V3, V4, and V4.1 bundles verified unchanged before training.
- V4, V4.1 Meridian locked, V4.1 LANL final, and V4.1 Juice final results were historical context only.
- Architecture, weights, features, normalizer, sequence policy, thresholds, OOD policy, and calibration were frozen before the V4.2 holdouts were created or opened.
- The final governance record reports one access, one evaluation, no selection use, and no post-holdout tuning.
- No UI file was modified.

## Architecture and development protocol

The model is a 39-input hierarchical GRU with 12 hidden units. Stage 1 is a domain-balanced Extra-Trees NORMAL/SUSPICIOUS gate. Stage 2 uses the GRU representation for six conditional anomaly classes. The seven governed MedForensics scores are reconstructed as `P(NORMAL)=1-P(SUSPICIOUS)` and `P(class_i)=P(SUSPICIOUS)*P(class_i|SUSPICIOUS)`. A separate balanced forest provides the related/unrelated decision while the GRU retains correlation subtype and event-membership outputs.

The serialized candidate has 12,386 fitted numeric parameters. Training used fresh randomly initialized weights, no pretrained model, 24 GRU epochs, 48-sequence minibatches, explicit hard-normal augmentation, and equal sampling pressure across Meridian normal/anomaly, LANL normal, and Juice normal/attack strata. The selected development loss experiment was class-balanced focal loss; the selected feature experiment kept all 39 features with healthcare-indicator masking regularization.

The physical development corpus contains 2,372 sequences (2,080 Meridian, 184 LANL, 108 Juice). Source counts are not equal on disk; balance is enforced by the minibatch and bootstrap samplers so Meridian's larger stored corpus does not control the optimization objective.

## Development validation

| Measure | Result |
|---|---:|
| Meridian normal recall | 60.00% |
| LANL normal recall | 100.00% |
| Juice normal recall | 100.00% |
| Worst-domain normal recall | 60.00% |
| Overall normal recall | 83.72% |
| Anomaly macro recall | 99.10% |
| Macro F1 | 95.44% |
| Correlation precision | 94.30% |
| Correlation recall | 99.54% |
| Correlation F1 | 96.85% |
| False merge | 15.12% |
| False split | 0.46% |
| ECE after temperature scaling | 0.142583 |
| Multiclass Brier score | 0.272703 |

The final serialized fit did not retain the ablation winner's 81.43% Meridian-normal recall when refit with the larger final gate. That instability itself is a negative development finding and is another reason the artifact remains research-only.

## One-time fresh final evaluation

| Domain | Size | Normal recall | Normal FPR | Anomaly macro recall | Macro F1 |
|---|---:|---:|---:|---:|---:|
| MERIDIAN_V42_FINAL | 245 | 100.00% | 0.00% | 77.14% | 79.93% |
| LANL_V42_FINAL | 15 | 100.00% | 0.00% | n/a (normal-only) | 14.29%* |
| JUICE_V42_FINAL | 24 | 100.00% | 0.00% | 33.33%* | 42.86%* |

`*` Seven-class macro metrics include governed classes absent from that domain. On Juice's two supported attack classes, binary attack recall was 100% and class predictions were correct for all 12 controlled attack sessions.

Combined final macro F1 was 83.23% and combined anomaly macro recall was 78.62%. There was no supported-class collapse. Combined correlation precision was 100%, recall 63.96%, F1 78.02%, false merge 0%, and false split 36.04%.

## Holdout construction

- **MERIDIAN_V42_FINAL:** 245 post-freeze feature-level scenario runs, 35 per governed class, seed 4,202,611, new scenario/entity/host/device identifiers, timing shifts, small continuous jitter, and optional interior-event dropout. It uses development templates only and contains no real patient data. This remains simulation, not a new hospital deployment.
- **LANL_V42_FINAL:** 15 normal sequences from LANL day 03 with actor and host hash buckets 20–39, disjoint from the V4.1 final buckets 80–99.
- **JUICE_V42_FINAL:** 24 newly executed loopback sessions 061–084 captured after freeze from OWASP Juice Shop 20.2.0: 12 normal and 12 controlled suspicious sessions.

## OOD and calibration

On controlled validation corruptions, training-feature distance was selected with 100% detection and 0% in-distribution false positives at its frozen threshold. This is not evidence of reliable OOD detection on a genuinely unseen real domain. Temperature scaling reduced validation ECE from 0.431665 to 0.142583 and Brier score from 0.512284 to 0.272703. Isotonic calibration was rejected because class support outside Meridian was too sparse.

## Conclusion

The normal-domain balance objective improved materially on the new final data, but correlation robustness and the instability between ablation selection and final refit are unresolved. V4.2 stays isolated from production, with `PROMOTION_CANDIDATE = FALSE`.
