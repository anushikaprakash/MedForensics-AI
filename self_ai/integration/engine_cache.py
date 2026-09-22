"""Thread-safe lazy reuse of the verified Phase 13 inference engine."""

from __future__ import annotations

from pathlib import Path
from threading import RLock
from typing import Callable

from self_ai.src.inference.engine import MFAIInferenceEngine


def _default_factory(bundle_path: Path, inference_config_path: Path):
    return MFAIInferenceEngine.from_bundle(bundle_path, config_path=inference_config_path)


class MFAIEngineCache:
    """Load and verify the immutable engine once without storing request state."""

    def __init__(
        self,
        bundle_path: str | Path,
        inference_config_path: str | Path,
        *,
        factory: Callable[[Path, Path], object] | None = None,
    ):
        self.bundle_path = Path(bundle_path)
        self.inference_config_path = Path(inference_config_path)
        self.factory = factory or _default_factory
        self._engine = None
        self._lock = RLock()
        self.load_count = 0

    def get(self):
        if self._engine is not None:
            return self._engine
        with self._lock:
            if self._engine is None:
                self._engine = self.factory(self.bundle_path, self.inference_config_path)
                self.load_count += 1
            return self._engine

    def reset_for_testing(self) -> None:
        with self._lock:
            self._engine = None
            self.load_count = 0
