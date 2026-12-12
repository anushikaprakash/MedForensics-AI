# MFAI-Core V4 Domain-Shift Analysis

## Executive finding

The primary failure was not a bad seven-class decision threshold. V4 learned the support and sparsity pattern of its synthetic Meridian tensor. Its training generator filled most of the first 41 features with small random non-zero values, added class ramps, and clipped the complete tensor to `[0,1]`. The LANL and Juice Shop adapters instead emitted sparse, semantically meaningful indicators and, in some cases, unbounded raw counts. With no fitted normalization layer, the synthetic training support itself became an implicit domain signature.

This historical result is preserved verbatim in substance: **Although MFAI-Core v4 achieved 99.52% locked-test macro F1 on the controlled sequence benchmark, its first blind external evaluation showed 0% NORMAL recall on both LANL normal sequences and Juice Shop normal sessions, demonstrating severe distribution shift.**

The immutable V4 model hash remains `bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce`. Its original external report was not rewritten.

## Audit method

The audit compared active events from Meridian `TRAIN_V4`, `VALIDATION_V4`, and `LOCKED_TEST_V4`, the historical LANL sample, and the historical Juice normal and suspicious sessions. For every one of the 53 V4 inputs it records minimum, maximum, mean, median, standard deviation, percentiles 1/5/25/50/75/95/99, missing rate, zero rate, unique count, and out-of-training-range percentage.

Distribution comparisons use KS distance, Jensen-Shannon divergence, PSI, standardized mean difference, and out-of-range rate. Binary, count, and continuous features are identified rather than judged by a single statistic. The complete machine-readable evidence is in [`domain_shift_audit.json`](../self_ai/v4_1/research/domain_shift_audit.json).

## Top ten shifted inputs

Many features tie at the maximum aggregate shift score because V4 synthetic training made them almost continuously non-zero while external adapters correctly emitted semantic zeros. The stable lexical tie-break is shown below.

| Rank | Feature | Max shift | Mean external shift | Main interpretation |
|---:|---|---:|---:|---|
| 1 | `after_hours` | 1.000 | 1.000 | synthetic clock convention |
| 2 | `availability_failure_indicator` | 1.000 | 1.000 | absent event family externally |
| 3 | `category_configuration_change` | 1.000 | 1.000 | domain-specific event mix |
| 4 | `category_ehr_access` | 1.000 | 1.000 | healthcare-only category |
| 5 | `category_file_activity` | 1.000 | 1.000 | domain-specific event mix |
| 6 | `category_medical_device` | 1.000 | 1.000 | healthcare-only category |
| 7 | `category_system` | 1.000 | 1.000 | domain-specific event mix |
| 8 | `configuration_change_indicator` | 1.000 | 1.000 | absent event family externally |
| 9 | `device_changes_same_device_30m` | 1.000 | 1.000 | count/support mismatch |
| 10 | `device_id_present` | 1.000 | 1.000 | adapter missingness proxy |

## Hidden domain signals

No explicit Meridian, LANL, Juice, origin, or dataset flag was present. Nevertheless, the model could infer source from:

- dense random low-valued synthetic inputs versus sparse external inputs;
- presence/missingness flags for user, host, IP, and device;
- absolute clock conventions and after-hours frequency;
- raw event counts, host/IP cardinality, and source diversity;
- HTTP-only versus EHR/device-only event-type combinations;
- sequence-length distributions and event-count scale;
- default/unknown category behavior.

These were accidental domain proxies. No label leakage or final-holdout leakage was found in the feature construction.

## Normalization audit

V4 had no learned numerical normalizer. Meridian synthetic tensors were clipped wholesale to `[0,1]`; external adapter values were passed directly. Consequently, “training normalization” was effectively the Meridian generator's range and density. External raw counts could exceed the training maximum, while meaningful external zeros produced extreme z-scores when the synthetic training variance was tiny. The audit records each external feature's z-score distribution, rate outside ±3σ, rate outside the Meridian training minimum/maximum, clipping behavior, and missing-value behavior.

V4.1 uses no fitted cross-domain z-score. Selected temporal counts use the fixed semantic transform `log1p(count) / log1p(32)`, followed by `[0,1]` clipping; binary indicators and the existing log-delta retain their semantic scale. Final holdout statistics never influence this transform.

## Development-only ablation

All nine requested ablations used train-only standardization and a pooled mean/max/length ridge probe, not the final GRU. Final holdouts remained sealed.

| Ablation | Features | Macro F1 | Meridian normal recall | LANL normal recall | Juice normal recall |
|---|---:|---:|---:|---:|---:|
| A all current sequence inputs | 53 | 0.9572 | 0.6286 | 1.0000 | 1.0000 |
| B remove identity/cardinality | 34 | 0.9577 | 0.6286 | 1.0000 | 1.0000 |
| C remove absolute network scale | 47 | 0.9477 | 0.6286 | 1.0000 | 0.6667 |
| D temporal + behavioral | 39 | 0.9571 | 0.6286 | 1.0000 | 1.0000 |
| E 41 event inputs | 41 | 0.9572 | 0.6286 | 1.0000 | 1.0000 |
| F 41 + delta | 42 | 0.9572 | 0.6286 | 1.0000 | 1.0000 |
| G 41 + safe type + delta | 49 | 0.9572 | 0.6286 | 1.0000 | 1.0000 |
| H G + V3 probabilities | 63 | 0.9570 | 0.6286 | 1.0000 | 1.0000 |
| I G without V3 probabilities | 49 | 0.9572 | 0.6286 | 1.0000 | 1.0000 |

D was retained because it removes direct source proxies, does not depend on V3 predictions, and preserves explicit temporal behavior. The weak Meridian-normal separation was not hidden; it later reappeared on the sealed internal set.

## External development construction

LANL uses separate day/time blocks plus disjoint SHA-256 actor and host bucket cohorts: day 1 buckets 0–59 for train, day 2 buckets 60–79 for validation, and sealed day 3 buckets 80–99 for final. Counts are 92/90/9 sequences and 2,225/2,852/65 events respectively.

The authorized local OWASP Juice Shop v20.2.0 capture contains 60 normal and 60 suspicious complete sessions (950 events). Session numbers 001–036 per stratum are train, 037–048 validation, and 049–060 final: 72/24/24 total sessions. Final records were mechanically separated by session ID and were not inspected during development. Checksums, licensing, sources, and limitations are in [`source_manifest.json`](../research_evidence/mfai_v4_1_external/source_manifest.json).

Authoritative sources: [LANL Unified Host and Network Data Set](https://csr.lanl.gov/data/2017/) and [OWASP Juice Shop v20.2.0](https://github.com/juice-shop/juice-shop/releases/tag/v20.2.0).

## Conclusion

The original V4 external failure was caused by representation and support mismatch, compounded by domain imbalance—not by a single bad threshold. V4.1 fixes the observed LANL/Juice normal collapse, but its sealed Meridian internal regression proves that the revised representation is not yet domain-general. It remains a research artifact.
