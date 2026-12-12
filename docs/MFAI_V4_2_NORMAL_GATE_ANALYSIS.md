# MFAI V4.2 Normal-Gate Analysis

## V4.1 regression root cause

The V4.1 Meridian regression was not a single-threshold bug. Legitimate Meridian workflows contained isolated high-salience healthcare/device/system indicators and dense temporal activity that overlapped with Meridian anomaly chains. V4.1 balanced by source, but it did not explicitly represent multimodal hard normals. Its shared representation and nonlinear gate therefore over-weighted indicator presence and activity density relative to persistence and relational evidence.

The gate's Meridian-normal distribution was bimodal: one legitimate mode was near normal, while a substantial hard-normal mode saturated near anomaly probability 1.0. LANL and Juice normal scores remained near zero. On development validation, the direct seven-class head recovered 62.86% of Meridian normal sequences and the V4.1 gate recovered 64.29%; the gate changed only nine predictions. That small difference proves the defect was shared representation overlap, not merely the 0.61 gate threshold.

The gate parameter norm was 17.2466 versus 10.0903 for the class head, consistent with a comparatively strong nonlinear gate. Thresholds were not retuned from locked results.

## Most problematic V4.1 features

The positive margin below means Meridian normal was closer to Meridian anomaly than to the mean of external normal domains.

| Rank | Feature | Similarity margin |
|---:|---|---:|
| 1 | same_session_context | 0.722806 |
| 2 | same_source_system_events_10m | 0.458731 |
| 3 | log_time_delta_seconds | 0.434249 |
| 4 | category_authentication | 0.395202 |
| 5 | event_type_authentication | 0.395202 |
| 6 | same_source_context | 0.388003 |
| 7 | events_same_identity_15m | 0.372326 |
| 8 | events_same_ip_5m | 0.362280 |
| 9 | events_same_host_5m | 0.360200 |
| 10 | authentication_success_indicator | 0.301630 |
| 11 | distinct_categories_same_host_15m | 0.234273 |
| 12 | events_same_identity_1m | 0.180849 |

The complete machine-readable audit records mean, median, percentiles, variance, range, zero/default rate, sequence-position mean, and domain prevalence for every final V4.1 feature and every normal development domain in `self_ai/v4_2/research/v4_1_meridian_regression.json`.

## V4.2 response

V4.2 retained the GRU but introduced explicit Stage 1 NORMAL/SUSPICIOUS handling, hard-normal augmentation, domain-stratified bootstrap mass, healthcare-feature masking during development, and a robust cross-domain threshold objective. The frozen gate threshold is 0.335.

The frozen fit achieved 60% Meridian, 100% LANL, and 100% Juice normal recall on development validation. The separate ablation-selected gate reached 81.43% worst-domain normal recall, but that result did not survive final refitting. On the new one-time final sets, normal recall was 100% for all three domains. Because the development instability and correlation failure remain, this is evidence of improvement rather than proof of generalization.
