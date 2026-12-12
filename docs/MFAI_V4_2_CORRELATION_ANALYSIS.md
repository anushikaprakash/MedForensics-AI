# MFAI V4.2 Correlation Analysis

V4.2 separates incident classification from correlation. A balanced relational-evidence forest determines whether a sequence is related, while the GRU supplies correlation subtype and event membership. Inputs include actor, host, source, and session context together with behavioral sequence summaries. Temporal proximity alone is not a sufficient relation signal.

## Development validation

| Measure | Result | Preferred target | Pass |
|---|---:|---:|---|
| Precision | 94.30% | >=85% | Yes |
| Recall | 99.54% | >=90% | Yes |
| F1 | 96.85% | >=87% | Yes |
| False merge | 15.12% | <=10% | No |
| False split | 0.46% | <=10% | Yes |

The frozen related/unrelated threshold is 0.39 and was selected on development validation only. Precision improved over the V4.1 external result, but the development false-merge target was not met.

## One-time final results

| Domain | Precision | Recall | F1 | False merge | False split |
|---|---:|---:|---:|---:|---:|
| MERIDIAN_V42_FINAL | 100.00% | 61.90% | 76.47% | 0.00% | 38.10% |
| LANL_V42_FINAL | n/a | n/a | n/a | 0.00% | 0.00% |
| JUICE_V42_FINAL | 100.00% | 100.00% | 100.00% | 0.00% | 0.00% |
| Combined | 100.00% | 63.96% | 78.02% | 0.00% | 36.04% |

LANL contains no positive correlation cases, so zero-valued precision/recall from the metric implementation are not treated as measured failure there. The combined result shows that V4.2 eliminated eager false merges but became too conservative on the new Meridian simulation, splitting 36.04% of related sequences. This fails the frozen recall, F1, and false-split targets. No threshold was adjusted after evaluation.

Future work needs stronger relational training examples, particularly Meridian chains with partial identity/session evidence, while preserving the new false-merge improvement. The V4.2 artifact must not be promoted.
