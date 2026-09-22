"""Training-engine exception hierarchy for safe, explicit failures."""


class TrainingError(ValueError):
    """Base class for rejected Phase 9 training operations."""


class TrainingConfigError(TrainingError):
    """Raised when the frozen training configuration is malformed."""


class TrainingDataError(TrainingError):
    """Raised when TRAIN/VALIDATION arrays violate their contracts."""


class OptimizerError(TrainingError):
    """Raised when a gradient-descent update is unsafe or incompatible."""


class CheckpointError(TrainingError):
    """Raised when a checkpoint is malformed, corrupted, or incompatible."""


class TrainingNumericalError(TrainingError):
    """Raised when training encounters a NaN or infinite value."""
