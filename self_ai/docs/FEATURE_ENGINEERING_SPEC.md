# Feature Engineering Specification v1

The canonical list is `config/feature_schema_v1.json`. It contains exactly 40 ordered numerical inputs. No preprocessing is implemented in Phase 2.

## Source boundary

Features use fields that exist on `NormalizedEvent`: `event_timestamp`, `source_system`, `event_category`, `event_action`, `actor`, `username`, `ip_address`, `device_id`, `hostname`, `severity`, and `description`. Context counts use only normalized events from the same synthetic scenario instance and a trailing time window. Evidence filenames, raw references, event numbers, scenario identity, ground truth, finding/rule output, case incident type, and model target are excluded.

## Feature groups

| Orders | Group | Source and transformation | Missing handling | Rationale / leakage control |
|---|---|---|---|---|
| 1–7 | Time | Hour and weekday sine/cosine; after-hours; weekend; timestamp missing | Cyclic values become 0 only with `timestamp_missing=1` | Avoid raw timestamp memorization and preserve cycles. |
| 8–16 | Event category | One-hot existing categories; unsupported/missing values map to `category_other` | Explicit other bucket | No artificial ordinal relationship. Category is observable but cannot define target alone. |
| 17–22 | Severity | Six one-hot values | Explicit `severity_unknown` | No assumed equal spacing; generation must vary severity within classes. |
| 23–28 | Context presence | Presence of username, actor, IP, hostname, device; RFC1918 IP flag | Absence is 0 and separately visible via presence flags | Raw identities/addresses are never input, preventing memorization. |
| 29–34 | Observable action indicators | Controlled, versioned vocabulary over category/action/description for authentication failure/success, blocked connection, scheduled/authorized context, configuration change, availability failure | No match/missing is 0 | Uses evidence characteristics, not attack/scenario names. High-risk indicators require benign counterexamples. |
| 35–40 | Local activity context | Same-identity auth failures, same-IP network volume, host breadth, EHR rate, file-change rate, and source activity density in documented trailing windows | 0 if required identity/time is absent | Captures patterns without importing rule decisions. Context never crosses scenario instances. |

## Categorical encoding

Categories and severities are one-hot encoded. Integer codes such as Authentication=1 and Network=2 are forbidden because those names have no numerical order. Unknown values use explicit catch-all flags rather than an arbitrary known category. No embedding—pretrained or learned—is part of v1 preprocessing.

## Temporal mathematics

For UTC-normalized hour `h`, `hour_sin = sin(2πh/24)` and `hour_cos = cos(2πh/24)`. For Python weekday `d` in 0–6, `weekday_sin = sin(2πd/7)` and `weekday_cos = cos(2πd/7)`. Off-hours are 22:00 through 04:59, matching existing EHR rule documentation. Naive timestamps retain the parser's limitation; missing/unusable timestamps set cyclic values and calendar flags to 0 plus `timestamp_missing=1`.

## Numerical normalization

Counts first use `log1p(count)` to reduce domination by large bursts, then min-max scaling. Min/max values are fitted exclusively on the training partition after scenario-grouped splitting. Validation and test values use frozen training parameters and are clipped only under a later documented policy. Zero is semantically absence for these counts. No means, standard deviations, minima, or maxima exist in Phase 2.

## Controlled vocabulary governance

Action indicators will use an explicit versioned vocabulary implemented in Phase 3. Matching must be case-insensitive and constrained by event category/context. It must not contain scenario names, target names, incident classifications, expected finding IDs, or filenames. Changes require a feature-schema version decision and tests.

## High leakage-risk features

`category_malware`, `category_configuration_change`, `configuration_change_indicator`, and `availability_failure_indicator` can become target proxies if synthetic generation is simplistic. Phase 3 must include benign/negative controls, vary severity/action combinations, audit per-feature/label contingency tables using training data only, and reject any feature deterministically identical to a target. The features describe observable event semantics; authorization and event-level annotations remain independent.

## Rejected inputs

- Raw event ID, reference key, filename, source scenario code/name, case title, and incident type: identity or class leakage.
- Ground-truth label/class, expected findings, rule IDs, finding category, or final rule decision: direct target leakage.
- Raw username, IP, hostname, device ID, source-system name: synthetic-instance memorization and excessive cardinality; only presence/context aggregates are retained.
- Parser name/version, raw reference, parsing status, created-at time, parser confidence: pipeline/provenance signals rather than event behavior; risk of generator/split fingerprinting.
- Exact free text, bag-of-words, tokenizer outputs, pretrained embeddings: excessive complexity, brittle scenario phrases, and pretrained intelligence prohibition.
- Source filename/type one-hot: filenames and evidence bundles strongly identify canonical scenarios.
- Known/unknown account or device and privileged-account flags: the existing normalized event contract does not authoritatively provide inventories/privilege state.
- Bytes transferred, port, record count, file count/extension: not present as structured normalized fields. Context counts are derived only from actual event sequences.
- Rule confidence, finding status, timeline grouping, scenario difficulty: downstream or metadata leakage.
