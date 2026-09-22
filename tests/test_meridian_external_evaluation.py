"""Safety and artifact-contract tests for the external Meridian evaluation."""
import ast, json
from pathlib import Path

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.inference.engine import MFAIInferenceEngine

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "research_evidence/meridian_external_v1"
RELEASE = ROOT / "self_ai/release/mfai_core_v1"

def load(name): return json.loads((OUTPUT/name).read_text(encoding="utf-8"))

def test_frozen_model_and_canonical_contract_load():
    engine = MFAIInferenceEngine.from_bundle(RELEASE/"verified_inference_bundle",
                                              config_path=ROOT/"self_ai/config/inference_config_v1.json")
    architecture = engine.bundle.network.architecture
    assert (architecture.input_features, *architecture.hidden_widths,
            architecture.output_classes) == (40, 24, 12, 7)
    assert len(engine.preprocessing.feature_names) == 40
    assert engine.preprocessing.state["fitted_on"] == "training partition only"

def test_evaluator_cannot_train_or_refit():
    source = (ROOT/"tools/run_meridian_external_evaluation.py").read_text(encoding="utf-8")
    imports = {node.module or "" for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)}
    assert not any("training" in name or "final_test" in name for name in imports)
    assert ".fit(" not in source and "preprocessing_refit" not in source

def test_outputs_use_valid_labels_versions_and_exclude_ambiguous():
    labels = {row["name"] for row in json.loads((RELEASE/"label_map.json").read_text(encoding="utf-8"))["labels"]}
    rows = load("event_predictions.json")
    assert all(row["predicted_label"] in labels for row in rows)
    assert all(row["model_version"] and row["feature_schema_version"] and row["preprocessing_version"] for row in rows)
    assert all("expected_label" not in row for row in rows if row["evaluation_status"] == "AMBIGUOUS")
    assert all("scenario" not in row and "ground_truth" not in row for row in rows)

def test_release_hashes_are_unchanged_and_results_are_external_only():
    manifest = load("evaluation_manifest.json")
    assert manifest["no_training"] and manifest["no_threshold_tuning"]
    assert manifest["frozen_hashes_before"] == manifest["frozen_hashes_after"]
    assert all(sha256_file(RELEASE/name) == digest for name, digest in manifest["frozen_hashes_after"].items())
    assert OUTPUT.is_relative_to(ROOT/"research_evidence") and not OUTPUT.is_relative_to(RELEASE)
