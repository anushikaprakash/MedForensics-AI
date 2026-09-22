# MedForensics Integration Adapter

## 1. Purpose

Phase 14 connects the frozen Phase 13 local MFAI-Core inference engine to MedForensics through a controlled backend adapter. MFAI-Core is a second analytical method. It does not replace the evidence → normalized events → timeline → deterministic rules → findings → claims → reports workflow.

The integration is transient and storage neutral. It adds no database table, route, API endpoint, report field, or user-interface element. Phase 15 may validate a minimal user-facing connection only after this boundary is accepted.

## 2. Architecture

```text
MedForensics NormalizedEvent
          |
          +-------------------------------+
          |                               |
          v                               v
Timeline + deterministic rules    MFAIMedForensicsAdapter
          |                               |
          v                               v
Independent findings              Phase 13 verified inference
          |                               |
          +---------------+---------------+
                          v
              separated result contract
             deterministic | mfai | comparison | safety
```

Phase 14 only maps the existing event object to the strict Phase 13 dictionary contract. It does not contain a second feature extractor, preprocessing implementation, neural network, predictor, or explanation engine. `MFAIInferenceEngine.predict_event(...)` remains the single inference path.

## 3. Deterministic authority

The deterministic detection service remains unchanged and authoritative for its own findings. Phase 14 receives deterministic findings as caller-owned input and produces a compact snapshot in the `deterministic` result section. It never changes rule thresholds, invokes a finding update, alters a claim status, or merges an MFAI class into a deterministic classification.

Agreement is descriptive only. Rule/AI agreement rate is not ground-truth accuracy because the rule engine is another analytical system, not ground truth.

## 4. MFAI role

MFAI output is investigator assistance. It is not forensic proof, a clinical diagnosis, a legal conclusion, a guilt or intent determination, attribution, negligence, patient-harm, malpractice, or criminal finding. The output exposes the Phase 13 class, MFAI softmax score, local explanation, provenance, and integrity metadata separately from deterministic findings.

Softmax values are labelled confidence-like model scores that are not necessarily calibrated probabilities. The adapter never converts them into a probability that an attack occurred.

## 5. Context building

`MedForensicsContextBuilder` queries only `NormalizedEvent` rows with the current event's `case_id` and `evidence_id`. This conservative scope prevents cross-case and cross-evidence contamination. It selects events in the trailing 15-minute maximum window, excludes the current event, rejects future events, and sorts by UTC timestamp and event reference. Phase 13 then applies its exact feature-specific 5-, 10-, and 15-minute rules.

No session means documented zero-history inference. The builder never fabricates context. Missing event scope, missing timestamps, and timestamps explicitly marked `No Timezone` or `Estimated` make MFAI unavailable. SQLite may reload a timezone-aware `DateTime` without a `tzinfo`; because MedForensics parsers normalize aware inputs before storage, Phase 14 treats a naive timestamp as UTC only when the parsing status is not explicitly unresolved. This bridge policy is frozen in `integration_config_v1.json` and is a documented local limitation.

The adapter passes only approved normalized fields. It excludes raw references, parser internals, evidence filenames, evidence paths, and evidence bytes.

## 6. Failure isolation

MFAI is fail closed and the deterministic workflow is fail open with respect to MFAI:

```text
missing/corrupt/incompatible model, unsafe input/context,
preprocessing failure, numerical failure, or unexpected exception
                              |
                              v
                 mfai.available = false
                 no fallback prediction
                              |
                              v
             deterministic result remains available
```

Only a stable reason code is returned. Raw exception text and local paths are not exposed. Phase 13 still refuses invalid inference; Phase 14 catches that refusal at the integration boundary so it cannot interrupt the existing investigation.

## 7. Agreement and disagreement

The transparent mapping is `self_ai/config/deterministic_mfai_mapping_v1.json`:

| Deterministic rule | MFAI class |
|---|---|
| `AUTH-001` Repeated Failed Logins | `AUTHENTICATION_ANOMALY` |
| `AUTH-002` Failed Logins Followed by Success | `AUTHENTICATION_ANOMALY` |
| `RANSOM-001` Possible Ransomware File Activity | `FILE_RANSOMWARE_ACTIVITY` |
| `EHR-001` Abnormal EHR Access | `SUSPICIOUS_EHR_ACCESS` |
| `DEVICE-001` Medical Device Configuration Change | `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY` |
| `NETWORK-001` Suspicious Network Activity | `NETWORK_ANOMALY` |
| `SYSTEM-001` System/Service Unavailability | `SYSTEM_AVAILABILITY_INCIDENT` |

An unknown rule is never guessed and remains `NOT_COMPARABLE`. Implemented states are:

- `AGREE`: all comparable deterministic findings expect one class and MFAI returned it.
- `PARTIAL_AGREEMENT`: multiple different comparable classes exist and MFAI matched at least one.
- `DISAGREE`: comparable mappings exist but MFAI matched none; neutral manual review is recommended.
- `NOT_COMPARABLE`: no meaningful versioned mapping exists.
- `DETERMINISTIC_ONLY`: MFAI is disabled while deterministic output is available.
- `MFAI_ONLY`: no deterministic result is available while MFAI assistance is available.
- `MFAI_UNAVAILABLE`: MFAI was enabled but safely failed.

No state declares either system correct.

## 8. Integrity and provenance

The integrated MFAI section preserves Phase 13 `prediction`, `explanation`, `provenance`, `integrity`, and `safety` objects. Traceability includes the MedForensics event reference plus the canonical model input hash, context hash, prediction ID, prediction-record hash, model weight hash, bundle hash, dataset version/hash, feature-schema hash, feature-order hash, preprocessing hash, label-map hash, explanation version, and inference-configuration hash.

The integration record adds a non-circular SHA-256 over its separated JSON-compatible contract. Model-bundle verification occurs before prediction, and the cached engine checks immutable runtime parameter and preprocessing state before and after inference.

## 9. Feature flag

`MFAI_ENABLED` is independent of the existing optional provider flag `AI_ENABLED` and defaults to `false` in both application configuration and `.env.example`.

When disabled, the adapter does not load or verify model artifacts; it returns the deterministic snapshot, `mfai.available=false`, reason `FEATURE_DISABLED`, and comparison `DETERMINISTIC_ONLY` where a deterministic result exists. When enabled, the configured local bundle and Phase 13 configuration are verified lazily. This supports controlled rollout, regression isolation, investigation continuity when model files are missing, and independent disablement of local AI.

`MFAIEngineCache` uses a lock for one-time loading, stores no event or request context, and provides an explicit testing reset. The shared engine is read only.

## 10. Audit logging

Phase 14 creates compact, storage-neutral metadata for requested, completed, failed, and disabled analyses. Successful metadata contains the case/event reference, model version/hash, and prediction ID. Failure metadata contains a stable reason code. It never includes event descriptions, raw evidence, paths, scores arrays, or attribution arrays.

An optional callback lets a future authorized app service translate these records into the existing MedForensics audit convention. Callback failure is isolated. Phase 14 deliberately does not persist audit or MFAI records because there is no user-facing authorized request boundary yet.

## 11. Evidence immutability

MFAI consumes derived normalized fields only. The integration has no evidence write API, file path, deletion operation, or database commit. The Phase 14 diagnostic hashed a synthetic evidence file before and after all scenarios; both SHA-256 values were `b1ccf4bbd62ef214745207161ec7ab9f9393acb453853f3e1ec06931a8c2d06d`.

The diagnostic also confirmed normalized-event identity, deterministic input snapshots, model weight SHA-256 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`, model parameter state, and preprocessing SHA-256 `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e` remained unchanged.

## 12. Safety constraints

The frozen integration configuration enforces:

```text
ai_can_override_rules = false
ai_can_create_verified_claims = false
ai_can_modify_evidence = false
training_allowed = false
preprocessing_refit_allowed = false
locked_test_inference_allowed = false
persist_results = false
ui_integration = false
```

Every result states investigator assistance only, forensic proof false, clinical diagnosis false, and legal conclusion false. The adapter cannot create guilt, intent, negligence, harm, malpractice, murder, attacker identity, diagnosis, or liability conclusions.

## 13. Limitations

- This is a backend integration boundary, not Phase 15 end-to-end UI, persistence, reporting, access-control, or user-workflow validation.
- The same-case/same-evidence context rule is intentionally conservative and may omit relevant events in other evidence sources.
- Naive SQLite timestamp recovery relies on the parser status policy described above.
- MFAI was trained and validated on controlled synthetic data; no real hospital, patient, legal, clinical, or external forensic environment is validated.
- Agreement measures method consistency, not truth or model accuracy.
- A storage-neutral audit callback is not the same as persisted, user-attributed application audit logging.
- No locked-test predictions, explanations, or metrics were generated in Phase 14.

## How I can explain Phase 14 to my professor

I did not replace my original forensic detection system with AI. I integrated MFAI-Core as a second independent analysis layer. The existing rule engine still creates its own deterministic findings, while my AI produces a separate event classification and explanation. The application backend can report whether the two methods agree or disagree without treating agreement as proof. If the AI is disabled, fails, or its model file is missing or corrupted, the deterministic forensic workflow continues normally. The AI cannot overwrite evidence, findings, claims, or forensic conclusions.
