"""MFAI-Core v4 temporal sequence research package.

V4 is deliberately separate from the frozen event-level MFAI-Core v3 release.
"""

from .contracts import (
    CORRELATION_STATES,
    EVENT_TYPES,
    INPUT_FEATURES,
    LABELS,
    MODEL_NAME,
    MODEL_VERSION,
    SEQUENCE_LENGTH,
)

__all__ = [
    "CORRELATION_STATES",
    "EVENT_TYPES",
    "INPUT_FEATURES",
    "LABELS",
    "MODEL_NAME",
    "MODEL_VERSION",
    "SEQUENCE_LENGTH",
]
