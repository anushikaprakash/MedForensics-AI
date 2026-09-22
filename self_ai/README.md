# MFAI-Core

> MFAI-Core is a locally developed forensic event-classification system for MedForensics AI. Its first neural candidate was initialized, trained, validated, and serialized locally using a synthetic healthcare cybersecurity dataset. No pretrained model or external AI inference service was used.

## Purpose and scope

MFAI-Core is a from-scratch local classifier that assists investigators by categorizing one normalized MedForensics forensic event. Phase 15 connects the controlled Phase 14 adapter to authenticated event review and an optional, separately labeled report section while retaining the deterministic pipeline as an independent analytical system.

The first model is **MFAI-Core Event Classifier v1**, with 40 canonical inputs and seven canonical event categories. Phase 13 assembles the verified Phase 12 bundle, canonical Phase 3 extraction, frozen Phase 4 preprocessing, our neural forward path, Phase 12 explanation, provenance, and runtime hashing into one strict local inference engine.

## Current status

> Phase 16 — MFAI-Core v1 is frozen and complete. The one authorized locked-test evaluation is persisted, the release and research-evidence packages are hash-verified, and the real MedForensics synthetic workflow has been revalidated. No further MFAI-Core v1 model development is permitted.

`MFAI_ENABLED` defaults to `false`. When enabled, the adapter lazily reuses the verified Phase 13 engine, builds trailing context only from the same case and evidence scope, and returns separate `deterministic`, `mfai`, `comparison`, and `safety` sections. Missing or corrupt bundles, unsafe inputs, preprocessing incompatibility, and numerical failures return MFAI unavailable without a fake prediction. Phase 15 adds a POST-only event action, safe view projection, audit events, and optional report section; it adds no prediction table, training, refit, or locked-test evaluation.

The engine verifies and loads the 17-file explainable bundle once, accepts only a strict normalized-event dictionary, explicitly validates same-scope prior context, rejects future-event leakage, and refuses invalid input or numerical failures without defaulting to NORMAL. Seven synthetic fixtures run through the CLI locally. A known VALIDATION event reproduced its Phase 4 processed vector with maximum absolute difference `0.0`; direct forward prediction and Phase 12 explanation parity both passed. These functional demonstrations are not model-performance evaluation.

Input gradient, gradient × input, individual occlusion, and grouped occlusion explain the predicted-class pre-softmax logit. Category one-hot values are not assigned a fabricated neutral reference; cyclical time and severity features are handled as valid groups. Six examples selected by a frozen validation-only policy produced finite explanations, mean top-five method Jaccard agreement `0.7936507936507936`, and mean local stability Jaccard `1.0` under the narrow continuous-feature perturbation diagnostic. These are descriptions of model behavior, not causal or forensic conclusions.

All seven reference/candidate configurations achieved validation macro F1 `1.0`. Under the frozen practical-equivalence rule, A4 (`40 -> 24 -> 12 -> 7`) was selected because its 1,375 parameters were the fewest in the equivalent pool. Its independent repeat reproduced the complete training history, best/stopping epochs, weights, validation predictions, metrics, and deterministic artifact hashes exactly. It is an optimized research candidate, not a production release.

Phase 10 independently recomputed the Phase 9 TRAIN and VALIDATION metrics from the saved best weights, matched every stored metric exactly, reproduced the complete evaluation twice, and verified the candidate SHA-256 remained `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`. Perfect synthetic validation results are reported with explicit template/shortcut-risk warnings and are not a real-world validity claim.

Phase 9 established the following historical training milestone:

> Phase 9 — MFAI-Core completed its first genuine from-scratch neural-network training run using our own forward propagation, cross-entropy, backpropagation, mini-batching, gradient descent, validation monitoring, and best-checkpoint restoration.

Phase 8 established the following historical mathematics-only milestone:

> Phase 8 — MFAI-Core cross-entropy loss and full analytical backpropagation were implemented and numerically verified using finite-difference gradient checking. At that milestone gradients could be calculated but were not yet applied, so no neural-network training had occurred.

Phase 7 established the following historical forward-only milestone:

> Phase 7 — Complete MFAI-Core forward propagation was implemented using our own Dense, ReLU, and stable Softmax mathematics. At that milestone its parameters remained randomly initialized and no neural-network training had occurred.

Phase 6 established the mathematical foundation. At that milestone, no neural-network training had occurred.

Dataset v1 contains 14,000 synthetic event records. Phase 16 accessed the 2,060-row locked test partition once, after configuration and model freeze, and recorded 1.0 accuracy/macro-F1 and cross-entropy `0.000074632826`. This is a synthetic in-distribution result, not real-world validity. The access log records one completed attempt; the evaluator must not be rerun. Phase 5 baselines, Phase 9 A0, and the Phase 11 A4 selected candidate remain frozen.

## From-scratch requirement

Our team defines the labels, synthetic dataset, preprocessing, features, architecture, forward pass, loss, backpropagation, gradient updates, training, evaluation, serialization, and future local inference. Trainable parameters begin with deterministic random initialization. Pretrained intelligence and external inference are prohibited; see [FROM_SCRATCH_POLICY.md](docs/FROM_SCRATCH_POLICY.md).

## Safety boundaries

- AI predictions are investigator-assistance output, not forensic proof.
- Deterministic evidence integrity remains authoritative.
- Original evidence must never be modified; MFAI-Core consumes only derived/normalized data.
- Rule-based findings and any future AI predictions must remain visually and logically separate.
- Confidence is not a probability of guilt, identity, intent, negligence, harm, liability, or diagnosis.
- Human investigator review is required, with traceable model and dataset provenance.

## Directory overview

- `docs/`: specification, mathematical design, governance policies, training/evaluation reports, and research log.
- `config/`: versioned feature, label, scenario, dataset-record, neural-architecture, training, evaluation, experiment, explanation, and inference contracts.
- `data/`: raw/split Dataset v1 and processed TRAIN/VALIDATION/locked-test matrices with manifests and state.
- `src/`: isolated dataset generation, preprocessing, baselines, neural mathematics, training, evaluation, controlled experiments, Phase 12 explainability/integrity tools, and the Phase 13 local inference engine.
- `baselines/`: serialized majority and linear-softmax baseline artifacts, separate from MFAI-Core model artifacts.
- `models/`: hashed Phase 9 reference, Phase 11 optimized-candidate, and Phase 12 explainable-candidate bundles; none is a production release.
- `checkpoints/`: the best-validation Phase 9 checkpoint and verified metadata.
- `examples/`: synthetic Phase 13 normalized-event/context CLI fixtures; never performance evidence.
- `experiments/`, `metrics/`: fixed experiment inputs, reproducibility artifacts, validation-only results/explanations, scientific plots, and mathematical/integrity/inference diagnostics.
- `integration/`: the Phase 14 feature-flagged adapter, context builder, lazy engine cache, separated result/comparison contract, failure isolation, audit metadata, and the Phase 15 explanation-only fallback.
- `release/`: the final freeze/access records and hash-verified `mfai_core_v1` research release.
- `research_evidence/final/`: a hash-indexed evidence package that intentionally excludes raw datasets.
- `tests/`: cumulative Phase 1–16 structural, mathematical, training, evaluation, experiment, explanation, integrity, inference, release, application-integration, isolation, and compliance tests.

## Current development-phase status

MFAI-Core v1 release `1.0.0` is complete. Phase 15 still exposes `DualEngineOrchestrator.analyze_event(...)` through `app/mfai/` without creating an MFAI database model. The final release preserves transient, separate MFAI output and ships the exact weights, schema, preprocessing, manifests, metrics, reports, hashes, model card, reproducibility guide, dependency inventory, and verified inference bundle.

## Earlier development-phase summary

Phases 1–3 established and generated Dataset v1. Phase 4 created validated numerical matrices, Phase 5 established frozen baselines, Phase 6 built the neural foundation, Phase 7 assembled complete forward propagation, Phase 8 verified loss and backpropagation, Phase 9 trained the first candidate, Phase 10 evaluated it scientifically, Phase 11 selected A4, and Phase 12 added explainability/provenance/bundle integrity. The current Phase 13 local-inference state is described above.
