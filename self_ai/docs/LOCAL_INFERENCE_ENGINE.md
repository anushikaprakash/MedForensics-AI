# MFAI-Core Local Inference Engine

## 1. Purpose

Phase 13 turns the frozen Phase 12 explainable candidate into one production-style **local research inference path**. It accepts one strictly validated normalized-event dictionary, applies the exact Phase 3 feature extractor and Phase 4 preprocessing state, uses the verified Phase 11 A4 neural weights through the existing Phase 7 forward path, and returns a versioned prediction with explanation, provenance, integrity, and safety metadata.

This is not main-application integration and not a production-release claim. The Flask routes, database, evidence parser, deterministic rules, findings, reports, UI, and optional external-AI boundary remain unchanged.

```text
Normalized event
  -> explicit same-scope prior context
  -> canonical Phase 3 feature extraction
  -> 40 raw features
  -> log1p counts + frozen Phase 4 min-max state
  -> verified A4 Dense/ReLU/Softmax forward path
  -> seven model softmax scores
  -> local Phase 12 explanation
  -> provenance + canonical hashes + safety metadata
```

## 2. Input contract

The Phase 13 public contract is a JSON-compatible dictionary, not a raw log, arbitrary feature vector, database query, or model-ready matrix. Required fields are:

- `event_timestamp`: a non-empty timezone-aware ISO-8601 UTC value using `Z` or `+00:00`;
- `event_category`: one of Authentication, Network, File Activity, Medical Device, EHR Access, System, Malware, Configuration Change, or Other;
- `severity`: Informational, Low, Medium, High, Critical, or Unknown;
- `description`: a string.

Optional string-or-null observables are `source_system`, `event_action`, `actor`, `username`, `ip_address`, `device_id`, and `hostname`. `source_event_id` provides safe traceability, while `context_scope_id` binds explicit prior context. Unsupported keys, non-string values, invalid IP addresses, missing timestamps, unsupported categories/severities, NaN, and infinity are rejected. Raw evidence and target/ground-truth fields are never accepted.

The dictionary-only boundary is deliberate. A Phase 14 integration adapter may map an authorized MedForensics `NormalizedEvent` record to this contract without moving ORM or Flask behavior into MFAI-Core.

## 3. Prior-event context

`predict_event(event, prior_events=[...])` accepts an explicit list/tuple of normalized-event dictionaries. If context is non-empty, current and prior events must have the same non-empty `context_scope_id`. Every context timestamp must be earlier than or equal to the current timestamp. Future events, duplicate source-event IDs, duplicate un-ID'd records, malformed events, cross-scope context, and mapping/string values in place of the list are rejected.

Phase 3's temporal convention is preserved exactly: elapsed time is inclusive from zero to the trailing boundary, and the current event is included by the canonical extractor. Therefore a context-free event has zero prior history, while a matching current event can still contribute one to its applicable count. The windows remain 15 minutes for same-identity authentication failures, 10 minutes for same-IP network/EHR/source-system activity, and 5 minutes for same-host file activity. Older supplied context is ignored by those canonical windows. Context is sorted deterministically before extraction.

## 4. Feature extraction

Phase 13 imports `self_ai.src.data_generation.features.extract_features`; it does not implement a second extractor. The adapter converts the supported event dictionary into the same internal shape used in Dataset v1 generation. It produces exactly the 40 names in the verified feature schema and feature order.

Category/severity one-hot handling, cyclic hour/weekday encoding, presence features, private-IP parsing, controlled text indicators, and all six sequential counts are therefore the training implementations. A known validation record reproduced its stored raw features exactly.

## 5. Frozen preprocessing

The adapter imports the Phase 4 ordered-vector builder and `TrainOnlyMinMax.transform`. Sequential counts first receive the canonical `log1p` transform, then the six saved training minima/maxima from the verified bundle. `fit` is never called. State is deep-copied once at engine construction, hash-checked before/after calls, and never updated.

The saved policy is preserved: a future valid count outside the training range may produce a scaled value below zero or above one. Phase 13 does not clip and does not refit.

Validation sample `MFAI-EVT-00000041` produced a Phase 13 vector of shape `(40,)`; the stored Phase 4 vector also had shape `(40,)`; maximum absolute difference was `0.0`.

## 6. Bundle integrity

`MFAIInferenceEngine.from_bundle(...)` calls the strict Phase 12 loader exactly once. Before any prediction it verifies all 17 required files, declared SHA-256 values, JSON contracts, feature schema/order, dimensions, finite weights/biases, architecture, label map, preprocessing/processed manifests, dataset lineage, Phase 11 selection/training controls, explanation configuration, and locked-test declarations.

Only verified artifacts are cached. The engine then marks every weight and bias NumPy array read-only and records in-memory parameter/preprocessing hashes. Temporary-copy tests prove rejection of changed weights, feature order/schema, preprocessing state, label map, architecture, bundle manifest, and missing artifacts. The real bundle is never corrupted.

## 7. Forward propagation

The inference package orchestrates the existing `MFAINetwork.forward` implementation. Dense layers, ReLU, logits, stable Softmax, probability validation, and first-index `argmax` mapping are not reimplemented. One event is internally shaped `(1, 40)` and produces logits/scores shaped `(1, 7)`.

Runtime guards require finite features, logits, and softmax values; exactly seven outputs; row sum one within `1e-12`; and a class ID present in the verified label map. Any failure aborts the call.

## 8. Prediction result

The top-level result schema is `1.0.0` with five sections:

- `prediction`: class ID/name, top model softmax score, and all seven scores in label-map order;
- `explanation`: compact supporting/opposing features and occlusion summary, or an explicit unavailable record;
- `provenance`: model, bundle, data, feature, preprocessing, label, explanation, inference-config, source, and runtime identifiers;
- `integrity`: input/context/computation/record hashes plus verified runtime checks;
- `safety`: investigator-use limitations.

Scores are called **model softmax scores** or **confidence-like scores**. The result explicitly says they are not guaranteed calibrated probabilities.

## 9. Explanation

Explanation is enabled by default in the frozen config and can be disabled per call. The adapter directly reuses Phase 12 input gradient, gradient × input, valid grouped/individual occlusion, static feature descriptions, ranking, and agreement mathematics. It explains the predicted-class pre-softmax logit, not forensic truth.

The default human-facing result includes at most five supporting features, three opposing features (the Phase 12 frozen limit), five occlusion entities, and method agreement. Full 40-value gradient arrays remain optional technical diagnostics and are disabled by default. A validation parity test matched the direct Phase 12 supporting/opposing rankings, occlusion results, unavailable groups, and predicted class exactly.

## 10. Provenance

Every successful result contains:

`prediction_id`, `prediction_timestamp`, `source_event_id`, context source-event IDs, `model_name`, `model_version`, `model_weight_hash`, `bundle_name`, `bundle_version`, `bundle_manifest_hash`, `architecture_version`, `dataset_version`, `dataset_manifest_hash`, `feature_schema_version`, `feature_schema_hash`, `feature_order_version`, `feature_order_hash`, `preprocessing_version`, `preprocessing_state_hash`, `label_map_version`, `label_map_hash`, `training_manifest_hash`, `selection_manifest_hash`, `explanation_version`, `inference_config_version`, and `inference_config_hash`.

Values come from the verified bundle/config and their actual files. The local/external-AI flags are explicit.

## 11. Integrity hashes

`input_event_hash` is SHA-256 over canonical sorted-key JSON of the model-observable normalized event only. It does not include a prediction. `context_hash` similarly covers the sorted observable prior context. The deterministic UUIDv5 prediction ID uses the weight hash, event hash, context hash, and result schema—not a target or predicted class.

`computation_contract_hash` covers prediction and explanation fields. `prediction_record_hash` covers the complete canonical result before that hash field is inserted; verification removes only the nested hash and recomputes. Canonical JSON forbids NaN/Infinity.

## 12. Failure handling

The engine raises controlled errors for invalid configuration, normalized input, context, bundle integrity, and numerical output. It never returns a fabricated prediction after failure and never defaults invalid data to NORMAL. CLI failures write a small JSON error to stderr, return exit code 2, and produce no prediction on stdout.

## 13. Safety limitations

- This system assists investigators; it is not forensic proof.
- It does not establish guilt, intent, negligence, harm, liability, or a legal conclusion.
- It is not a clinical system or diagnosis.
- Dataset v1 is synthetic and templated; demonstrations are not accuracy evaluation.
- Softmax scores are not automatically calibrated.
- Explanations describe local model behavior and are not causal.
- Phase 13 does not authorize real patient data, hospital connectivity, or public deployment.
- Human review and original-evidence integrity remain essential.

## 14. No external AI requirement

Inference uses local Python, NumPy, the project's own preprocessing, the project's own Dense/ReLU/stable-Softmax implementation, the locally trained A4 weights, and the project's Phase 12 explanation code. It makes no network request and imports no OpenAI, cloud inference, external embedding, Hugging Face, TensorFlow, Keras, PyTorch, or sklearn model.

## 15. No retraining during inference

Phase 13 imports no trainer, optimizer, or learning/backward module. It creates no trained weight artifact, calculates no training loss, applies no gradient update, changes no architecture, and refits no preprocessing statistic. Weight-file, in-memory parameter, and preprocessing hashes remain identical before and after repeated inference.

## CLI demonstration

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m self_ai.src.inference.engine --bundle self_ai/models/model_v1_explainable_candidate --input self_ai/examples/inference/example_01.json
```

The CLI accepts only a wrapper explicitly marked `"synthetic": true`, verifies the bundle, and prints the structured JSON result. Seven fixtures exist under `self_ai/examples/inference/`. Their themes organize functional demonstrations only; observed predictions must not be converted into an accuracy claim.

## How I can explain Phase 13 to my professor

> In the previous phases I built and trained the model. In Phase 13 I created the actual local inference pipeline. A normalized forensic event is converted into exactly the same 40 features used during training, transformed using the original training-only preprocessing values, and passed through my verified neural-network weights. The system then returns a prediction, explanation, model version, and SHA-256 provenance. It refuses to run if the model or preprocessing files have been modified.
