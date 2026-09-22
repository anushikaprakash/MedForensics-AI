# MFAI-Core Complete Forward Propagation

## Phase 7 scope and warning

Phase 7 connects the Phase 6 Dense, ReLU, and independently initialized parameter primitives into one complete forward-only path. It converts a batch of 40-feature vectors into seven logits, stable softmax scores, and deterministic canonical class selections.

The parameters are still random. Phase 7 outputs have **no learned forensic meaning** and must not be described as correct predictions, intelligence, evidence, production confidence, or performance. No loss, derivative, gradient, optimizer, update, training loop, trained weight, checkpoint, accuracy, F1, or locked-test evaluation exists.

## 1. Input

The network accepts a non-empty two-dimensional `float64`-compatible batch:

```text
X shape = (N, 40), where N >= 1
```

The width is validated against the canonical feature schema. One-dimensional inputs are rejected rather than broadcast ambiguously. Nonnumeric, empty, NaN, infinite, short, and extra-width inputs fail before forward arithmetic.

## 2. First Dense layer

The first Phase 6 Dense primitive is reused directly:

```text
Z1 = XW1 + b1
X  (N, 40)
W1 (40, 32)
b1 (32,)
Z1 (N, 32)
```

## 3. First ReLU

Our ReLU primitive introduces the first nonlinearity:

```text
A1 = max(0, Z1)
A1 shape = (N, 32)
```

## 4. Second Dense layer

```text
Z2 = A1W2 + b2
A1 (N, 32)
W2 (32, 16)
b2 (16,)
Z2 (N, 16)
```

## 5. Second ReLU

```text
A2 = max(0, Z2)
A2 shape = (N, 16)
```

## 6. Output layer

```text
Z3 = A2W3 + b3
A2 (N, 16)
W3 (16, 7)
b3 (7,)
Z3/logits (N, 7)
```

The seven values in each row are raw logits. They are not probabilities or calibrated confidence.

## 7. Stable softmax

For each row, our implementation calculates:

```text
shifted_z = z - max(z)
P_i = exp(z_i - max(z)) / sum_j exp(z_j - max(z))
```

Subtracting the same maximum from every logit does not change the probability ratios, but it prevents large positive logits from overflowing during exponentiation. In student-friendly terms, we slide all scores down together so the largest becomes zero; their relative differences remain the same, but the computer can exponentiate them safely.

The generic softmax does not hardcode seven columns. The complete MFAI forward path separately validates that its output width matches the seven canonical labels. Every returned row is finite, bounded within `[0,1]`, and sums to one within `1e-12` validation tolerance.

Softmax is not calibrated confidence. Even after future training, calibration would require separate evaluation. In Phase 7 it is less meaningful because every parameter is random. A value such as `0.87` must never be reported as “87% sure an attack occurred.”

## 8. Prediction

The deterministic selection rule is:

```text
predicted_class_id = argmax(P)
```

Class names are loaded from `label_map_v1.json`; none is duplicated in neural source. NumPy `argmax` returns the first maximal index, so a tie deterministically selects the lowest tied canonical ID. Each result explicitly contains `trained: false`, `top_softmax_score`, all ordered label scores, architecture version, and an untrained-score warning.

## 9. Why predictions are currently meaningless

Forward propagation only shows that the equations connect correctly. The weights have never been adjusted using dataset error, so a selected class is an **UNTRAINED DIAGNOSTIC OUTPUT**, not a finding or a claim that the event belongs to that class. The first five training `X` rows are used only for finite/shape/sum smoke testing; their labels are not opened and no correctness comparison occurs.

## 10. Next step

Phase 8 may implement cross-entropy, softmax/loss gradients, Dense gradients, ReLU derivatives, chain-rule backpropagation, and numerical gradient checking after explicit authorization. Phase 8 must not be inferred as complete from the forward cache. The cache merely stores layer inputs, pre-activations, and outputs for later mathematics.

## Manual complete-forward fixture

This tiny `2 -> 2 -> 2` fixture is independent of the production-size architecture:

```text
X = [[1, 2]]

W1 = [[ 1, -2],
      [ 1, -1]]
b1 = [0, 0]

Z1 = XW1 + b1 = [[3, -4]]
A1 = ReLU(Z1) = [[3, 0]]

W2 = [[ 1, 2],
      [-1, 1]]
b2 = [0.5, -0.5]

logits = A1W2 + b2 = [[3.5, 5.5]]
probabilities = [[0.11920292202211755, 0.8807970779778823]]
```

The independently stated expected intermediates and probabilities match the implementation exactly within floating-point tolerance.

## Shape-only trace

The diagnostic trace for five real processed training feature rows is:

```text
input:        (5, 40)
dense_1:      (5, 32)
relu_1:       (5, 32)
dense_2:      (5, 16)
relu_2:       (5, 16)
dense_output: (5, 7)
softmax:      (5, 7)
```

Raw intermediate arrays are not exposed by the normal prediction result. A separate optional cache exists only for mathematical verification and future backpropagation work.

## How I can explain Phase 7 to my professor

> Phase 6 created the layers and reproducible random parameters. In Phase 7, I connected those layers into a complete forward path. Each input event passes through two nonlinear hidden layers and produces seven raw scores. I implemented stable softmax myself to turn those scores into values that sum to one, then map the largest score through the canonical label file. However, the network has not learned anything: backpropagation and training have not happened, so every selected class and softmax score is only untrained mathematical diagnostic output.
