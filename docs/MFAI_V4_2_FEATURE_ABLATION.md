# MFAI V4.2 Feature and Loss Ablation

All results below use development validation only. Candidate selection prioritizes worst-domain normal recall and then useful anomaly discrimination; no historical or V4.2 final holdout influenced the choice.

## Feature subsets

| Candidate | Features | Worst-domain normal recall | Anomaly macro recall | Macro F1 |
|---|---:|---:|---:|---:|
| A — current 39 | 39 | 62.86% | 99.10% | 95.74% |
| B — temporal/behavioral | 15 | 57.14% | 43.45% | 45.39% |
| C — temporal + safe categories | 29 | 80.00% | 80.23% | 81.30% |
| D — temporal + relational | 19 | 58.57% | 51.29% | 51.51% |
| E — without healthcare categories | 34 | 61.43% | 82.26% | 77.02% |
| F — healthcare masking regularization | 39 | **81.43%** | **88.19%** | **90.93%** |
| G — random feature masking | 39 | 64.29% | 97.23% | 94.78% |

Candidate F was selected. Removing healthcare features discarded useful stage-2 evidence, while retaining them with training-time masking offered the best robustness trade-off. The final contract therefore remains 39 features, preserving MedForensics compatibility and medically meaningful indicators.

## Loss and gate strategies

The GRU multi-task objective was held constant while deterministic balanced/focal bootstrap proxies changed the hierarchical gate's sampling pressure.

| Strategy | Worst-domain normal recall | Anomaly macro recall | Macro F1 |
|---|---:|---:|---:|
| A — ordinary weighted cross entropy | 88.57% | 80.87% | 86.89% |
| B — domain-balanced weighted cross entropy | 64.29% | 99.10% | 95.86% |
| C — focal loss | 98.57% | 85.40% | 90.80% |
| D — class-balanced focal loss | **100.00%** | **98.20%** | **98.66%** |
| E — two-stage gate + seven-class classifier | 62.86% | 98.65% | 95.45% |
| F — joint domain-balanced normal gate | 62.86% | 98.41% | 95.31% |

Strategy D was selected for the final development pass. These are candidate-comparison results, not the metrics of the separately fitted frozen artifact. The latter achieved 60% Meridian normal recall on development validation, revealing refit variance that must be addressed in future research.

## Safe augmentation

Development-only augmentation covered healthcare-indicator masking, general feature masking, small continuous jitter, sequence cropping/event dropout, and hard-normal profile variants. Labels were preserved. Fifteen hard-normal profiles represented failed-login recovery, high-activity EHR/file/device/system workflows, enterprise authentication bursts and service activity, plus rapid but benign application use. The intent was to teach that intensity, novelty, and multi-event behavior are not sufficient attack evidence.

## Domain diagnostic

A temporary nearest-centroid domain classifier on normal sequences scored 98.26% using raw sequence summaries and 95.35% using governed model outputs. Domain fingerprints therefore remain strong. The reduction is real but small; no medically relevant feature was destroyed merely to lower this diagnostic. The classifier is not serialized into product inference.
