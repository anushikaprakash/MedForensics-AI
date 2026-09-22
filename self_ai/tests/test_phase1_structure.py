"""Phase 1 structure, isolation, and premature-artifact safeguards."""

import ast
import json
from pathlib import Path


SELF_AI_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = SELF_AI_ROOT.parent

REQUIRED_DIRECTORIES = (
    "docs",
    "config",
    "data/raw",
    "data/processed",
    "data/train",
    "data/validation",
    "data/test",
    "src",
    "models",
    "checkpoints",
    "experiments",
    "metrics",
    "integration",
    "tests",
)

REQUIRED_DOCUMENTS = (
    "README.md",
    "docs/SELF_AI_SPECIFICATION.md",
    "docs/FROM_SCRATCH_POLICY.md",
    "docs/MATHEMATICAL_DESIGN.md",
    "docs/DATASET_POLICY.md",
    "docs/REPRODUCIBILITY_POLICY.md",
    "docs/MODEL_ARTIFACT_POLICY.md",
    "docs/AI_RESEARCH_LOG.md",
    "config/README.md",
    "data/README.md",
    "src/README.md",
    "integration/README.md",
)

TRAINED_ARTIFACT_SUFFIXES = {".npz", ".npy", ".pt", ".pth", ".ckpt", ".h5", ".keras"}
DATASET_SUFFIXES = {".csv", ".json", ".jsonl", ".ndjson", ".parquet", ".tsv"}
FORBIDDEN_IMPORT_ROOTS = (
    "openai",
    "transformers",
    "sentence_transformers",
    "tensorflow_hub",
    "torch",
    "sklearn",
)


def test_required_phase1_directories_exist():
    missing = [path for path in REQUIRED_DIRECTORIES if not (SELF_AI_ROOT / path).is_dir()]
    assert not missing, f"Missing required directories: {missing}"


def test_required_phase1_documents_exist_and_are_non_empty():
    missing = [path for path in REQUIRED_DOCUMENTS if not (SELF_AI_ROOT / path).is_file()]
    empty = [path for path in REQUIRED_DOCUMENTS if (SELF_AI_ROOT / path).is_file() and not (SELF_AI_ROOT / path).read_text(encoding="utf-8").strip()]
    assert not missing, f"Missing required documents: {missing}"
    assert not empty, f"Empty required documents: {empty}"


def test_from_scratch_policy_prohibits_pretrained_models():
    policy = (SELF_AI_ROOT / "docs/FROM_SCRATCH_POLICY.md").read_text(encoding="utf-8").lower()
    assert "pretrained" in policy
    assert "forbidden" in policy
    assert "external inference" in policy or "remote inference" in policy


def test_research_log_contains_phase1_entry():
    log = (SELF_AI_ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "Phase 1 — Architecture and Compliance Foundation" in log
    assert "No dataset was generated" in log
    assert "No training occurred" in log


def test_only_authorized_baseline_phase9_phase11_and_phase12_parameter_artifacts_exist():
    artifacts = [path for path in SELF_AI_ROOT.rglob("*") if path.is_file() and path.suffix.lower() in TRAINED_ARTIFACT_SUFFIXES and path.parent != SELF_AI_ROOT / "data" / "processed"]
    allowed = {
        SELF_AI_ROOT / "baselines" / "linear_softmax_v1" / "weights.npz",
        SELF_AI_ROOT / "checkpoints" / "phase9" / "best_checkpoint.npz",
        SELF_AI_ROOT / "experiments" / "phase9" / "initial_parameters.npz",
        SELF_AI_ROOT / "experiments" / "phase9" / "reproducibility_weights.npz",
        SELF_AI_ROOT / "models" / "model_v1_candidate" / "weights.npz",
        SELF_AI_ROOT / "models" / "model_v1_optimized_candidate" / "weights.npz",
        SELF_AI_ROOT / "models" / "model_v1_explainable_candidate" / "weights.npz",
        SELF_AI_ROOT / "release" / "mfai_core_v1" / "weights.npz",
        SELF_AI_ROOT / "release" / "mfai_core_v1" / "verified_inference_bundle" / "weights.npz",
        SELF_AI_ROOT / "metrics" / "final_test_v1" / "final_test_predictions_v1.npz",
    }
    allowed.update(
        SELF_AI_ROOT / "experiments" / "phase11" / candidate_id / "weights.npz"
        for candidate_id in ("A1", "A2", "A3", "A4", "A5", "A6", "selected_reproduction")
    )
    unexpected = [path for path in artifacts if path not in allowed]
    assert not unexpected, f"Unexpected trained artifacts found: {unexpected}"
    if artifacts:
        assert (SELF_AI_ROOT / "baselines/linear_softmax_v1/training_manifest.json").is_file()
        assert (SELF_AI_ROOT / "models/model_v1_candidate/training_manifest.json").is_file()
        assert (SELF_AI_ROOT / "checkpoints/phase9/best_checkpoint_metadata.json").is_file()


def test_no_generated_training_dataset_exists():
    data_root = SELF_AI_ROOT / "data"
    datasets = [path for path in data_root.rglob("*") if path.is_file() and path.suffix.lower() in DATASET_SUFFIXES]
    if not datasets:
        return
    manifest_path = data_root / "dataset_manifest.json"
    assert manifest_path.is_file(), f"Unmanifested dataset files found: {datasets}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["dataset_version"] == "1.0.0"
    assert manifest["synthetic_only"] is True
    assert manifest["total_samples"] > 0
    assert manifest["model_training_performed"] is False


def test_no_obvious_external_ai_dependency_was_introduced():
    dependency_files = [
        path for path in SELF_AI_ROOT.rglob("*")
        if path.is_file() and (path.name.startswith("requirements") or path.name in {"pyproject.toml", "Pipfile", "poetry.lock"})
    ]
    allowed_dependency_files = {SELF_AI_ROOT / "requirements.txt"}
    assert not [path for path in dependency_files if path not in allowed_dependency_files]
    if dependency_files:
        requirements = (SELF_AI_ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        assert "numpy==" in requirements and "matplotlib==" in requirements
        assert not any(name in requirements for name in FORBIDDEN_IMPORT_ROOTS)

    found = []
    for path in SELF_AI_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported = [node.module.split(".", 1)[0]]
            else:
                continue
            found.extend(name for name in imported if name in FORBIDDEN_IMPORT_ROOTS)
    assert not found, f"Forbidden external-AI imports found: {found}"


def test_phase1_structure_is_isolated_from_existing_application():
    assert SELF_AI_ROOT.parent == REPOSITORY_ROOT
    assert SELF_AI_ROOT != REPOSITORY_ROOT / "app" / "self_ai"
    assert not (REPOSITORY_ROOT / "app" / "self_ai").exists()
    assert not (SELF_AI_ROOT / "src" / "app").exists()
