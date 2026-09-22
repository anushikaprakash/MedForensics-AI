"""MFAI-Core neural-mathematics exception hierarchy."""


class NeuralNetworkError(ValueError):
    """Base class for rejected neural-network inputs or contracts."""


class ArchitectureValidationError(NeuralNetworkError):
    """Raised when a versioned neural architecture is malformed or incompatible."""


class TensorValidationError(NeuralNetworkError):
    """Raised when a tensor has an invalid rank, dtype, or size."""


class ShapeValidationError(TensorValidationError):
    """Raised when otherwise valid tensors have incompatible shapes."""


class NumericalValidationError(TensorValidationError):
    """Raised when a tensor contains or produces NaN or infinity."""


class ParameterValidationError(NeuralNetworkError):
    """Raised when Dense parameters violate their transparent contract."""


class ProbabilityValidationError(TensorValidationError):
    """Raised when softmax probabilities violate their numerical contract."""


class PredictionValidationError(NeuralNetworkError):
    """Raised when prediction labels and probability columns are incompatible."""


class ForwardValidationError(NeuralNetworkError):
    """Raised when a complete forward path is structurally incompatible."""


class TargetValidationError(NeuralNetworkError):
    """Raised when integer class targets violate their canonical contract."""


class LossValidationError(NeuralNetworkError):
    """Raised when categorical cross-entropy inputs or policy are invalid."""


class GradientValidationError(NeuralNetworkError):
    """Raised when analytical gradient values or shapes are invalid."""


class GradientCheckError(NeuralNetworkError):
    """Raised when a finite-difference check would be mathematically unreliable."""
