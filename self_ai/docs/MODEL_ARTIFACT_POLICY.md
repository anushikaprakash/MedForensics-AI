# Model Artifact Policy

## Planned model bundle

The future conceptual structure is:

```text
models/
└── model_v1/
    ├── weights.npz
    ├── model_config.json
    ├── feature_schema.json
    ├── label_map.json
    ├── training_manifest.json
    ├── metrics.json
    └── artifact_hashes.json
```

No model bundle or weights exist in Phase 1. Weight files may be written only after an actual compliant training run; placeholder or fabricated weights and metrics are forbidden.

## Integrity and compatibility

- Every finalized artifact must have a SHA-256 digest in a canonical integrity manifest.
- Loading must verify every expected file before inference.
- The declared architecture and parameter names/shapes must match the loader's supported model version.
- The exact feature-schema version, ordering, types, and dimensions must be validated.
- The label map must be validated for version, unique indices, expected output size, and approved labels.
- Dataset, code, experiment, and training provenance must be traceable through the training manifest.
- Missing, extra where disallowed, malformed, corrupted, hash-mismatched, or incompatible artifacts must be rejected with a safe diagnostic; they must never be silently repaired or partially loaded.
- Artifact verification never proves model correctness or forensic truth; it establishes bundle integrity and compatibility only.
