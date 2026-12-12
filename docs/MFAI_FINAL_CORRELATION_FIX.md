# MFAI Final Correlation Correction

Status: **frozen final correction; no post-holdout tuning**

## Root cause

The V4.2 final correlation result had 63.96% recall, 78.02% F1, and 36.04% false splits. The failure was not a lack of anomaly classification accuracy. Real chain members were separated when relationship evidence was partial: session identifiers disappeared, only one of actor/host/source remained, a normal-looking success event sat between suspicious stages, or a chunk contained a short/single terminal segment. A probability gate over whole-sequence summaries did not explicitly preserve pairwise links or bridge events.

The fresh development stress set deliberately removed two relationship channels from positive chains and added close, shared-context legitimate negatives. Ten residual development false splits were inspected individually after selection. Their scores ranged from 0.3145 to 0.5785 against the frozen 0.58 threshold. Eight were Meridian and two were Juice Shop. Nine had no session overlap, all ten had no detected bridge event, and four had fully disconnected components or a single-event terminal component. Maximum Meridian time gaps were 8.44–9.30 minutes, while the two Juice gaps were below 0.09 minutes, proving that time proximity alone was not the separating signal.

| Sequence | Domain | Score | Length | User / host / source mean | Components |
|---|---|---:|---:|---|---|
| SIM-2027-000126-000 | Meridian | 0.3145 | 7 | 0.86 / 0.86 / 0.00 | 7 |
| SIM-2027-000139-000 | Meridian | 0.5576 | 7 | 0.00 / 0.86 / 0.86 | 6+1 |
| SIM-2027-000139-025 | Meridian | 0.5116 | 1 | 0.00 / 0.00 / 0.00 | 1 |
| SIM-2027-000122-019 | Meridian | 0.5435 | 8 | 0.00 / 0.00 / 0.75 | 1+1+1+1+1+1+1+1 |
| SIM-2027-000135-000 | Meridian | 0.5312 | 7 | 0.86 / 0.00 / 0.86 | 7 |
| SIM-2027-000130-000 | Meridian | 0.5302 | 7 | 0.00 / 0.86 / 0.00 | 1+1+1+1+1+1+1 |
| SIM-2027-000125-000 | Meridian | 0.5571 | 7 | 0.00 / 0.00 / 0.86 | 1+1+1+1+1+1+1 |
| SIM-2027-000125-001 | Meridian | 0.5785 | 8 | 0.88 / 0.00 / 0.00 | 2+1+1+1+1+1+1 |
| JUICE-040 | Juice | 0.5178 | 7 | 0.86 / 0.86 / 0.00 | 7 |
| JUICE-046 | Juice | 0.5178 | 7 | 0.86 / 0.00 / 0.86 | 7 |

The 39-feature contract does not contain literal destination, resource, or evidence identifiers. The final graph uses the causally available host/source/session combinations as a bounded resource relationship proxy and documents that limitation rather than inventing identifiers.

## Final method

For each adjacent event pair, the frozen link policy combines temporal proximity, identity overlap, host overlap, source overlap, session overlap, a resource proxy, category compatibility, and causal order. It does not require every signal. Connected components preserve high-confidence links. A bridge rule links failed authentication through a successful authentication to later EHR, network, or file activity when actor/session/source context supports the relationship, even if the middle event looks normal in isolation.

A separate Extra-Trees correlation graph consumes link maxima/means, relationship-channel means, bridge presence, largest-component ratio, normalized sequence length, and the normal-gate suspicious probability. Its decision is separate from the seven-class prediction.

## Window and event-cap comparison

Development-only comparison covered 10, 15, 20, and 30 minutes with maximum sizes 32, 48, and 64. The selected policy is 10 minutes / 32 events with threshold 0.58. It met all five gates without merging everything:

| Development correlation measure | Result |
|---|---:|
| Precision | 99.76% |
| Recall | 97.69% |
| F1 | 98.71% |
| False merge | 0.58% |
| False split | 2.31% |

## Immutable final result

The post-freeze combined final holdout achieved 100.00% precision, 98.86% recall, 99.43% F1, 0.00% false merges, and 1.14% false splits. No threshold or code was changed after this result.
