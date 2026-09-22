# MFAI-Core Dataset v1 Preprocessing Report

## Release and source integrity

- Preprocessing version: `1.0.0`
- Dataset version: `1.0.0`
- Feature schema/order version: `1.0.0`
- Feature count: 40
- Command: `.venv\Scripts\python.exe -m self_ai.src.preprocessing.pipeline`
- Fitted on: training partition only (9,850 samples)
- Validation: 2,090 samples, transformed with frozen state
- Locked test: 2,060 samples, transformed with frozen state and not used for fitting or optimization

Phase 3 train, validation, and test hashes were verified before reading records. They matched `c082a164...`, `5e230361...`, and `2d7754fb...` respectively.

## Feature transformations

- `hour_sin`, `hour_cos`, `weekday_sin`, `weekday_cos`: verified against `sin(2π value/period)` and `cos(2π value/period)`; Monday is weekday 0.
- Category features 8–16: validated exactly-one-active one-hot encoding.
- Severity features 17–22: validated exactly-one-active one-hot encoding.
- Thirty schema-designated binary features: validated strictly as 0 or 1.
- Six trailing count features: validated non-negative, transformed with `log1p`, then min-max scaled using training values only.
- All remaining features: ordered float conversion with no fitted transform.

No sample ID, target, scenario identifier, annotation reason, ground truth, rule output, or provenance field enters `X`.

## Training-fitted count parameters

| Feature | Train min after `log1p` | Train max after `log1p` | Constant |
|---|---:|---:|---|
| `same_identity_auth_failures_15m` | 0.0 | 2.995732273553991 | No |
| `same_ip_network_events_10m` | 0.0 | 2.4849066497880004 | No |
| `distinct_hostnames_same_ip_10m` | 0.0 | 0.6931471805599453 | No |
| `ehr_access_events_same_identity_10m` | 0.0 | 2.8903717578961645 | No |
| `file_change_events_same_host_5m` | 0.0 | 2.0794415416798357 | No |
| `same_source_system_events_10m` | 0.0 | 3.091042453358316 | No |

If a future training feature is constant, its normalized value maps to `0.0` in every split without removing the column.

## Out-of-range audit

Validation has zero values below or above all training count ranges. Test has one `distinct_hostnames_same_ip_10m` value above the training maximum and zero below-range values. It is retained above 1 after transformation; no clipping or refitting occurred.

## Matrix and numerical validation

| Split | X shape | y shape | NaN | Infinity | Invalid labels | Duplicate sample IDs |
|---|---|---|---:|---:|---:|---:|
| Train | `(9850, 40)` | `(9850,)` | 0 | 0 | 0 | 0 |
| Validation | `(2090, 40)` | `(2090,)` | 0 | 0 | 0 | 0 |
| Test | `(2060, 40)` | `(2060,)` | 0 | 0 | 0 | 0 |

Invalid binary values and one-hot violations: 0. All-zero training features: none. Constant training features: none. `timestamp_missing` is at least 99% one value and is reported as almost constant; it is retained because missing-time behavior is intentional.

## Processed artifact integrity

| Artifact | SHA-256 |
|---|---|
| Train matrix | `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933` |
| Validation matrix | `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835` |
| Test matrix | `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524` |
| Preprocessing state | `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e` |
| Feature order | `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89` |
| Summary | `cfb8dcc8e2b71a3eb7973bd24fb9ba05f51c647842a2a29e6f694b229c5ae7d3` |

The manifest is not self-hashed to avoid circularity. NPZ ZIP metadata is fixed, array order is sorted, and repeated processing produced identical hashes for all matrices, state, and feature order.

## Training-only shortcut audit

No audited feature is deterministically associated with a single label. Strong associations remain: authentication failure 92.71%, connection blocked 92.63%, file activity 92.43%, device configuration 92.63%, availability failure 92.67%, and EHR category 85.95% dominant-label ratios. Malware category is 52.00%. These are feature/label contingency observations—not model accuracy—and remain synthetic-template limitations.

## Limitations

The processed matrices inherit Dataset v1's synthetic templates, repeated coarse observations, and non-real prevalence. Scaling parameters are dataset-specific. Validation/test descriptive statistics were observed only after fitting and did not alter state. No model, prediction, accuracy, F1, or neural-network weight exists.
