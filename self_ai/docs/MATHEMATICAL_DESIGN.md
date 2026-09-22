# Mathematical Design (Planned, Not Implemented)

No algorithm in this document is implemented in Phase 1. Exact dimensions and hyperparameters will be selected scientifically in later phases.

## Planned pipeline

```text
Structured Forensic Event
        ↓
Custom preprocessing
        ↓
Numerical feature vector
        ↓
Dense Layer → ReLU → Dense Layer → ReLU → Output Layer → Softmax
        ↓
7-class prediction
```

## Feature vector, weights, and biases

**Technical:** A single event will become a row vector `x` under a versioned feature schema. A batch forms matrix `X`. Each dense layer has a weight matrix `W` and bias vector `b`, with compatible dimensions determined later.

**Student-friendly:** The event will be converted into an ordered list of numbers. Weights say how strongly numbers influence neurons; biases let neurons shift their activation threshold.

## Dense transformation

**Technical:** Each dense layer computes `Z = XW + b`, broadcasting `b` across batch rows.

**Student-friendly:** Multiply inputs by adjustable weights, add a small adjustable offset, and pass the resulting scores onward.

## ReLU

**Technical:** Hidden activations use `ReLU(z) = max(0, z)` elementwise. Its backpropagated derivative is zero where the recorded pre-activation is non-positive and one where it is positive, subject to a documented convention at zero.

**Student-friendly:** Negative values become zero; positive values pass through. During learning, only active positive paths pass a gradient backward.

## Output logits and stable softmax

**Technical:** The output layer produces seven logits. Probabilities will use the stable formulation `p_i = exp(z_i - m) / Σ_j exp(z_j - m)`, where `m = max_j(z_j)` for each sample, preventing unnecessary exponential overflow.

**Student-friendly:** The final raw scores are shifted safely, exponentiated, and divided by their sum so the seven values add to one.

## Multiclass cross-entropy

**Technical:** For true class index `y`, per-sample loss is `L = -log(P_y)`, with batch aggregation and numerical safeguards specified before implementation.

**Student-friendly:** The model is penalized when it gives the correct class a low probability. Better probability on the correct answer means lower loss.

## Gradients and backpropagation

**Technical:** We will derive gradients for loss with respect to logits, weights, biases, and prior activations, apply the chain rule in reverse layer order, and validate analytical gradients against independently computed numerical checks where practical.

**Student-friendly:** Starting from the error, we work backward to measure how each weight and bias contributed. Those measurements tell us what to adjust.

## Gradient descent

**Technical:** Parameters will be updated conceptually as `parameter_new = parameter_old - learning_rate × gradient`. Optimizer details are not selected in Phase 1.

**Student-friendly:** Move every adjustable value a small distance in the direction that should reduce the error.

## Random initialization

**Technical:** Trainable weights must originate from a recorded deterministic pseudorandom seed and a later documented distribution/scaling rule. Bias initialization will also be specified. No pretrained values may enter initialization.

**Student-friendly:** Training begins with reproducible random numbers created by us, never knowledge copied from another model.

## Epochs and batches

**Technical:** A batch is a selected subset used for one gradient calculation/update; an epoch is one planned pass through the training membership. Batch ordering, shuffling seed, size, and epoch count must be recorded.

**Student-friendly:** We learn from small groups of examples. Completing all training examples once is an epoch; multiple epochs allow repeated improvement.

## Validation concept

**Technical:** Training membership updates parameters. A disjoint validation membership guides scientific model/hyperparameter choices without gradient updates. A held-out test membership is used only for final applicable evaluation. Split provenance and leakage controls are mandatory.

**Student-friendly:** The model learns from one group, is checked during development on another, and receives a final fair test on examples it did not train on.
