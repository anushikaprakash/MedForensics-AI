# MFAI-Core v4 candidate comparison

Selection used **VALIDATION_V4 only**. All values below are from the same 420-sequence validation partition and common training budget.

| Model | Params | NORMAL P | NORMAL R | NORMAL F1 | Anomaly macro R | Macro F1 | Balanced acc. | Corr. P | Corr. R | Corr. F1 | False merge | False split | ms/sequence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| LSTM | 3,311 | 1.0000 | 0.9667 | 0.9831 | 0.9806 | 0.9788 | 0.9786 | 0.8571 | 1.0000 | 0.9231 | 1.0000 | 0.0000 | 0.0422 |
| GRU | 2,519 | 0.9667 | 0.9667 | 0.9667 | 0.9833 | **0.9811** | **0.9810** | 0.9943 | 0.9667 | **0.9803** | 0.0333 | 0.0333 | 0.0227 |
| TCN | 2,507 | 0.6667 | 1.0000 | 0.8000 | 0.7778 | 0.7932 | 0.8095 | 0.8571 | 1.0000 | 0.9231 | 1.0000 | 0.0000 | **0.0194** |
| Transformer Encoder | 1,979 | 0.7973 | 0.9833 | 0.8806 | 0.5139 | 0.5701 | 0.5810 | 0.9913 | 0.9528 | 0.9717 | 0.0500 | 0.0472 | 0.0562 |

## Decision

GRU won because it passed the preferred NORMAL-recall gate and had the best macro F1, balanced accuracy, anomaly macro recall, and correlation F1 without the LSTM/TCN false-merge collapse. It also used fewer parameters and lower latency than LSTM.

The TCN reached 100% NORMAL recall but lost too much NORMAL precision and anomaly recall. The Transformer correlation head was strong, but its seven-class performance collapsed. Those results are preserved rather than hidden.

## Frozen locked-test result

| Metric | Result |
|---|---:|
| Accuracy | 0.9952 |
| Macro precision | 0.9953 |
| Macro recall / balanced accuracy | 0.9952 |
| Macro F1 | 0.9952 |
| NORMAL precision | 0.9836 |
| NORMAL recall | 1.0000 |
| NORMAL false-positive behavior | 0.0000 |
| Anomaly macro recall | 0.9944 |
| Correlation precision | 0.9971 |
| Correlation recall | 0.9694 |
| Correlation F1 | 0.9831 |
| Event-membership F1 | 0.9134 |
| False merge rate | 0.0167 |
| False split rate | 0.0306 |
| Median detection point | 6 events / about 120 seconds |

The locked result is one immutable synthetic evaluation. The external blind result controls the readiness verdict and currently prevents promotion.
