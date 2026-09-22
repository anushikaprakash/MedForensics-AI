"""MFAI-Core neural mathematics through verified, read-only backpropagation."""

from .activations import relu_backward, relu_forward
from .backward import BackwardPassResult, LossBackwardResult, backward_propagation, loss_and_backward
from .architecture import (
    DenseLayerSpec,
    NeuralArchitecture,
    ParameterCounts,
    count_parameters,
    load_architecture,
    load_canonical_architecture,
    parameter_shapes,
)
from .dense import dense_backward, dense_forward
from .forward import ForwardCache, ForwardResult, LayerForwardState, forward_propagation
from .initializers import (
    INITIALIZATION_METHOD,
    he_scale,
    initialization_statistics,
    initialize_architecture_parameters,
    initialize_dense_parameters,
)
from .gradient_check import directional_sanity_check, numerical_gradient_check
from .gradients import DenseBackwardResult, GradientSet, LayerGradients
from .losses import (
    LOSS_EPSILON,
    categorical_cross_entropy,
    one_hot_targets,
    softmax_cross_entropy_gradient,
    validate_target_ids,
)
from .parameters import DenseParameters
from .network import MFAINetwork
from .prediction import CanonicalLabelMap, PredictionResult, load_label_map
from .softmax import stable_softmax, validate_probabilities

__all__ = [
    "DenseLayerSpec",
    "DenseBackwardResult",
    "DenseParameters",
    "ForwardCache",
    "ForwardResult",
    "BackwardPassResult",
    "LossBackwardResult",
    "GradientSet",
    "LayerGradients",
    "LOSS_EPSILON",
    "INITIALIZATION_METHOD",
    "NeuralArchitecture",
    "MFAINetwork",
    "ParameterCounts",
    "PredictionResult",
    "CanonicalLabelMap",
    "count_parameters",
    "dense_forward",
    "dense_backward",
    "backward_propagation",
    "loss_and_backward",
    "categorical_cross_entropy",
    "one_hot_targets",
    "softmax_cross_entropy_gradient",
    "validate_target_ids",
    "numerical_gradient_check",
    "directional_sanity_check",
    "forward_propagation",
    "he_scale",
    "initialization_statistics",
    "initialize_architecture_parameters",
    "initialize_dense_parameters",
    "load_architecture",
    "load_canonical_architecture",
    "load_label_map",
    "parameter_shapes",
    "relu_forward",
    "relu_backward",
    "stable_softmax",
    "validate_probabilities",
    "LayerForwardState",
]
