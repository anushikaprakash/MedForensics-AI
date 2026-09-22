"""Validation and safe-path rules for research operations."""

import re
from pathlib import Path

from .constants import AI_MODES, DATASET_SIZES, REPLAY_MODES

SCENARIO_CODE_RE = re.compile(r"^SCN-[A-Z]+-\d{3}$")


class ResearchValidationError(ValueError):
    pass


def validate_configuration(*, name, seed, run_count, dataset_size, ai_mode, replay_mode):
    clean_name = " ".join(str(name or "").split())
    if not 3 <= len(clean_name) <= 160:
        raise ResearchValidationError("Experiment name must contain 3 to 160 characters.")
    if not -(2**31) <= int(seed) < 2**31:
        raise ResearchValidationError("Seed must be a signed 32-bit integer.")
    if not 1 <= int(run_count) <= 10:
        raise ResearchValidationError("Number of runs must be between 1 and 10.")
    if dataset_size not in DATASET_SIZES:
        raise ResearchValidationError("Select a supported dataset size.")
    if ai_mode not in AI_MODES:
        raise ResearchValidationError("Select a supported AI mode.")
    if replay_mode not in REPLAY_MODES:
        raise ResearchValidationError("Select a supported replay mode.")
    count = DATASET_SIZES[dataset_size]
    if count and count * int(run_count) > 25000:
        raise ResearchValidationError("This configuration exceeds the safe 25,000-event run budget.")
    return clean_name


def safe_output_directory(root: Path, output: str | Path | None, scenario_code: str, seed: int) -> Path:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = Path(output).resolve() if output else (root / scenario_code / f"seed_{seed}").resolve()
    if not target.is_relative_to(root):
        raise ResearchValidationError("Research output must remain inside the configured research-data directory.")
    return target


def safe_artifact_directory(root: Path, relative_path: str | None) -> Path:
    if not relative_path or Path(relative_path).is_absolute():
        raise ResearchValidationError("The research artifact location is invalid.")
    target = (root.resolve() / relative_path).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ResearchValidationError("The research artifact location is unsafe.")
    return target

