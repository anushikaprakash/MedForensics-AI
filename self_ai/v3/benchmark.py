"""Non-tuning local performance measurement on the ROBUSTNESS partition."""
from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

from self_ai.v3.feature_contract import build_feature_records
from self_ai.v3.inference import MFAICoreV3
from self_ai.v3.loaders import load_development_partition


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release" / "mfai_core_v3"
OUTPUT = Path(__file__).resolve().parent / "phase5" / "performance.json"


def run() -> dict:
    rows, labels = load_development_partition("robustness")
    records = build_feature_records(rows[:100], [item["group_key"] for item in labels[:100]])
    started = perf_counter(); engine = MFAICoreV3(RELEASE); load_ms = (perf_counter() - started) * 1000
    started = perf_counter(); engine.predict_feature_records(records[:1]); single_ms = (perf_counter() - started) * 1000
    started = perf_counter(); engine.predict_feature_records(records); hundred_ms = (perf_counter() - started) * 1000
    started = perf_counter(); engine.predict_feature_records(records[:25]); bounded_ms = (perf_counter() - started) * 1000
    result = {"scope": "local research measurement; not enterprise throughput", "hardware": "user local Windows host; NumPy CPU", "model_load_ms": round(load_ms, 3), "single_event_with_explanation_ms": round(single_ms, 3), "hundred_event_with_explanations_ms": round(hundred_ms, 3), "bounded_25_event_batch_ms": round(bounded_ms, 3), "model_cache": "process-local and keyed by configured bundle path/version", "partition": "ROBUSTNESS diagnostic; no tuning"}
    OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__": print(json.dumps(run(), sort_keys=True))

