"""From-scratch multiclass linear softmax classifier with no hidden layer."""

import numpy as np


LOSS_EPSILON = 1e-12


def stable_softmax(logits):
    values = np.asarray(logits, dtype=np.float64)
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("logits must be a finite two-dimensional matrix")
    shifted = values - values.max(axis=1, keepdims=True)
    exp_scores = np.exp(shifted)
    probabilities = exp_scores / exp_scores.sum(axis=1, keepdims=True)
    if not np.isfinite(probabilities).all():
        raise ValueError("softmax produced non-finite probabilities")
    return probabilities


def cross_entropy(probabilities, y, epsilon=LOSS_EPSILON):
    values = np.asarray(probabilities, dtype=np.float64)
    labels = np.asarray(y, dtype=np.int64)
    if values.ndim != 2 or labels.shape != (values.shape[0],):
        raise ValueError("probability and label shapes are incompatible")
    if labels.size == 0 or labels.min() < 0 or labels.max() >= values.shape[1]:
        raise ValueError("labels are empty or outside the probability columns")
    correct = np.clip(values[np.arange(labels.size), labels], epsilon, 1.0)
    return float(-np.log(correct).mean())


def loss_and_gradients(X, y, weights, biases):
    """Compute loss and dW=X.T@dZ, db=sum(dZ), dZ=(P-Y)/N."""
    features = np.asarray(X, dtype=np.float64)
    labels = np.asarray(y, dtype=np.int64)
    W = np.asarray(weights, dtype=np.float64)
    b = np.asarray(biases, dtype=np.float64)
    if features.ndim != 2 or W.shape[0] != features.shape[1] or b.shape != (W.shape[1],):
        raise ValueError("linear parameter shapes are incompatible")
    if labels.shape != (features.shape[0],):
        raise ValueError("label shape is incompatible")
    probabilities = stable_softmax(features @ W + b)
    loss = cross_entropy(probabilities, labels)
    one_hot = np.zeros_like(probabilities)
    one_hot[np.arange(labels.size), labels] = 1.0
    dZ = (probabilities - one_hot) / labels.size
    dW = features.T @ dZ
    db = dZ.sum(axis=0)
    return loss, dW, db, probabilities


class LinearSoftmaxClassifier:
    """A 40-to-7 linear map in release use; dimensions are validated dynamically."""

    def __init__(self, input_width, output_width, seed=260816, initialization_scale=0.01):
        if input_width <= 0 or output_width <= 1:
            raise ValueError("invalid linear classifier dimensions")
        self.input_width = int(input_width)
        self.output_width = int(output_width)
        self.seed = int(seed)
        self.initialization_scale = float(initialization_scale)
        rng = np.random.default_rng(self.seed)
        self.weights = rng.normal(0.0, self.initialization_scale, (self.input_width, self.output_width))
        self.biases = np.zeros(self.output_width, dtype=np.float64)
        self.weight_origin = "randomly initialized locally"

    def logits(self, X):
        features = np.asarray(X, dtype=np.float64)
        if features.ndim != 2 or features.shape[1] != self.input_width:
            raise ValueError("X does not match the model input width")
        return features @ self.weights + self.biases

    def predict_proba(self, X):
        probabilities = stable_softmax(self.logits(X))
        if (probabilities < 0).any() or (probabilities > 1).any():
            raise ValueError("probabilities are outside [0, 1]")
        if not np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-12):
            raise ValueError("probability rows do not sum to one")
        return probabilities

    def predict(self, X):
        return np.argmax(self.predict_proba(X), axis=1).astype(np.int64)

    def fit(self, X_train, y_train, X_validation, y_validation, learning_rate, epochs):
        if learning_rate <= 0 or epochs <= 0:
            raise ValueError("learning rate and epochs must be positive")
        history = []
        for epoch in range(1, int(epochs) + 1):
            _, dW, db, _ = loss_and_gradients(X_train, y_train, self.weights, self.biases)
            self.weights -= learning_rate * dW
            self.biases -= learning_rate * db
            train_probabilities = self.predict_proba(X_train)
            validation_probabilities = self.predict_proba(X_validation)
            history.append({
                "epoch": epoch,
                "training_loss": cross_entropy(train_probabilities, y_train),
                "validation_loss": cross_entropy(validation_probabilities, y_validation),
                "training_accuracy": float(np.mean(np.argmax(train_probabilities, axis=1) == y_train)),
                "validation_accuracy": float(np.mean(np.argmax(validation_probabilities, axis=1) == y_validation)),
            })
        return history


def numerical_gradient_check(epsilon=1e-5, tolerance=1e-7):
    """Finite-difference all parameters of one tiny deterministic fixture."""
    X = np.asarray([[0.2, -0.4, 1.0], [1.1, 0.3, -0.2], [-0.7, 0.8, 0.5], [0.4, 0.1, -0.6]])
    y = np.asarray([0, 2, 1, 2], dtype=np.int64)
    model = LinearSoftmaxClassifier(3, 3, seed=17, initialization_scale=0.03)
    _, analytical_W, analytical_b, _ = loss_and_gradients(X, y, model.weights, model.biases)
    numerical_W = np.zeros_like(model.weights)
    numerical_b = np.zeros_like(model.biases)
    for index in np.ndindex(model.weights.shape):
        original = model.weights[index]
        model.weights[index] = original + epsilon
        plus = cross_entropy(model.predict_proba(X), y)
        model.weights[index] = original - epsilon
        minus = cross_entropy(model.predict_proba(X), y)
        model.weights[index] = original
        numerical_W[index] = (plus - minus) / (2 * epsilon)
    for index in range(model.biases.size):
        original = model.biases[index]
        model.biases[index] = original + epsilon
        plus = cross_entropy(model.predict_proba(X), y)
        model.biases[index] = original - epsilon
        minus = cross_entropy(model.predict_proba(X), y)
        model.biases[index] = original
        numerical_b[index] = (plus - minus) / (2 * epsilon)
    analytical = np.concatenate([analytical_W.ravel(), analytical_b])
    numerical = np.concatenate([numerical_W.ravel(), numerical_b])
    absolute = np.abs(analytical - numerical)
    relative = absolute / np.maximum(1e-12, np.abs(analytical) + np.abs(numerical))
    return {
        "epsilon": epsilon,
        "maximum_absolute_error": float(absolute.max()),
        "maximum_relative_error": float(relative.max()),
        "tolerance": tolerance,
        "passed": bool(absolute.max() <= tolerance),
        "parameters_checked": int(analytical.size),
    }

