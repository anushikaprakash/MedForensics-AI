# MFAI-Core v4 Sequence Intelligence

Status: **RESEARCH CANDIDATE — NOT PROMOTED**

MFAI-Core v4 asks two questions over a chronological event window:

1. Which of the seven governed activity classes best describes the sequence?
2. Do the events form no attack, a possible chain, or a correlated attack chain?

It also estimates per-event incident membership. These are investigatory signals that require human review; they are not findings of intent, guilt, or confirmed compromise.

## Input and sequence policy

- 41 unchanged, causally computable MFAI-Core v3 event features.
- One normalized log time-delta value.
- Seven one-hot safe event types.
- Four same-actor/host/source/session context indicators.
- Total: 53 features per event.
- Events are ordered by ascending timestamp with stable event-ID tie breaking.
- A sequence may join on any shared actor, source, destination/host, device, or session within 15 minutes.
- Evidence ID alone does not merge unrelated activity.
- Sequences are capped at 32 events; longer groups are deterministically chunked and shorter groups are zero-padded with a mask.

Dataset identity, ground-truth scenario/run identifiers, labels, synthetic seeds, usernames, hosts, and source namespaces are not model features. The leakage audit found no group overlap across partitions and no source-identity feature.

## Dataset v4

| Partition | Sequences | Use |
|---|---:|---|
| TRAIN_V4 | 1,400 | Fitting only |
| VALIDATION_V4 | 420 | Architecture, calibration, and threshold selection |
| ROBUSTNESS_V4 | 280 | Diagnostic only; not selection |
| LOCKED_TEST_V4 | 420 | One-time evaluation after freeze |

Each partition uses independent scenario, run, actor, host, source, and session namespaces. TRAIN_V4 includes legitimate hard negatives such as isolated failed logins and other suspicious-looking events without a correlated chain.

## From-scratch candidates

LSTM, GRU, TCN, and Transformer Encoder candidates were implemented in local NumPy. Every weight was randomly initialized. No pretrained model, embedding, checkpoint, cloud model, or foundation model was used. Each candidate used the same partitions, 53-feature representation, hidden size 12, 28 epochs, batch size 64, and seeded training policy. The three supervised heads predict the seven classes, correlation state, and per-event membership.

The output heads use exact analytic gradients. Encoder parameters use local simultaneous perturbation stochastic approximation; the recorded change norms confirm that every encoder parameter group changed during fitting.

## Frozen candidate

- Winner: GRU
- Parameters: 2,519
- Model identity: `bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce`
- Bundle: `self_ai/v4/release_candidate/`
- Frozen material: architecture, weights, preprocessing/feature contract, sequence policy, thresholds, class mapping, membership threshold, temperature calibration, and runtime source hashes.
- LOCKED_TEST_V4 access before freeze: 0.
- LOCKED_TEST_V4 access/evaluation after freeze: 1/1.
- Post-test tuning: none.

The GRU won by validation-only multi-objective ranking: the NORMAL-recall gate, macro F1, balanced accuracy, anomaly macro recall, correlation F1, and then simplicity. ROBUSTNESS_V4, locked-test labels, and external data did not select the model.

## One-time locked result

The synthetic locked test was strong: 100% NORMAL recall, 0% project-protocol NORMAL false-positive behavior, 0.9952 macro F1, 0.9952 balanced accuracy, and 0.9831 correlation F1. Median time to detection was six events, estimated at 120 seconds.

This result is not evidence of real-world readiness. The sealed blind external evaluation produced 0% benign recall on both the bounded LANL normal-selection protocol and local Juice Shop normal sessions. V4 is therefore not promoted and requires further research. No retraining occurred after the external result.
