# MFAI-Core Neural-Network Mathematical Foundation

## Phase 6 scope

Phase 6 defines and verifies the reusable mathematics for **MFAI-Core Event Classifier v1**. It does not assemble a complete network prediction path, calculate probabilities, implement loss or gradients, train parameters, create a checkpoint, or evaluate performance. The diagnostic parameters are transient random fixtures and are discarded.

The versioned architecture is `neural_architecture_v1.json`, version `1.0.0`. Its input and output widths are validated against the canonical feature schema and label map rather than treated as independent assumptions. All Phase 6 numerical arrays use `float64` because this small educational dataset can afford the memory and the precision will support later mathematical and gradient checks.

## 1. Why a neural network is being added

The Phase 5 linear-softmax baseline uses one linear decision surface per class. It is a valuable scientific reference, but a single linear transformation cannot represent every nonlinear interaction between time, category, context, and activity-count features. The neural architecture adds hidden layers and ReLU nonlinearities so later training can learn interactions. It is not claimed to be optimal, intelligent, clinically valid, or forensically conclusive.

## 2. Architecture

The selected foundation is:

```text
40 inputs -> Dense(32) -> ReLU -> Dense(16) -> ReLU -> Dense(7 logits)
```

It is small enough for local CPU work, easy to reproduce and explain, nonlinear, clearly different from the Phase 5 zero-hidden-layer baseline, appropriate for the 9,850-row training partition, and sized for the seven canonical classes. Architecture experiments and complete forward propagation belong to later phases.

## 3. Neuron idea

A neuron first combines its input values using adjustable weights, then adds an adjustable bias. A whole Dense layer performs these neuron calculations together as matrix arithmetic. At this phase, those adjustable values contain no learned knowledge.

## 4. Dense equation

For batch matrix `X`, weight matrix `W`, and bias vector `b`, our Dense primitive computes:

```text
Z = XW + b
```

If `X` has shape `(N, input_size)`, `W` has shape `(input_size, output_size)`, and `b` has shape `(output_size,)`, then `Z` has shape `(N, output_size)`. The bias is broadcast across rows only after the code explicitly validates every shape and finite value.

A manually verifiable fixture is:

```text
X = [[1, 2]]
W = [[3, 4],
     [5, 6]]
b = [1, 1]

XW + b = [[1*3 + 2*5 + 1, 1*4 + 2*6 + 1]]
        = [[14, 17]]
```

## 5. ReLU

The hidden activation is implemented elementwise as:

```text
ReLU(z) = max(0, z)
```

Thus `[-5, -1, 0, 2, 9]` becomes `[0, 0, 0, 2, 9]`. ReLU makes the eventual network nonlinear while preserving the input shape. Phase 6 implements only this forward primitive, not its derivative.

## 6. Random initialization

Each Dense weight matrix is generated independently by our code with He-normal initialization:

```text
scale = sqrt(2 / fan_in)
W ~ Normal(0, scale)
b = 0
```

The implementation uses `numpy.random.default_rng(seed)` and requires an explicit seed. ReLU can set negative signals to zero, so He scaling helps keep activation magnitude within a reasonable range across layers. In simpler terms, the rule chooses random starting weights at a size suited to how many values enter a neuron.

The Phase 6 diagnostic seed is `260816`. Reusing a seed number does not reuse Phase 5 state: the neural initializer reads no baseline artifact and generates new arrays with a different formula and architecture.

## 7. Why weights start randomly

No prior intelligence exists in MFAI-Core. Random, independently generated values prevent every neuron in a layer from starting with the same weights and later learning the same behavior. The seed makes that random start reproducible for verification; it does not make the values trained or pretrained.

## 8. Why biases begin at zero

Weights already differ randomly, so zero biases are a simple neutral starting offset. Training in a later phase will be allowed to adjust them. Zero bias does not mean the full neuron outputs are identical because the weight combinations differ.

## 9. Parameter shapes

| Layer | Weight shape | Bias shape | Activation after layer |
|---|---:|---:|---|
| `dense_1` | `(40, 32)` | `(32,)` | ReLU |
| `dense_2` | `(32, 16)` | `(16,)` | ReLU |
| `dense_output` | `(16, 7)` | `(7,)` | None; produces logits |

The parameter container keeps these NumPy arrays and `input_size`, `output_size`, and `layer_name` directly visible. Invalid dimensions, nonnumeric arrays, NaN, and infinity are rejected before arithmetic.

## 10. Parameter count

The count utility calculates each value from the architecture layers:

```text
Weights = 40*32 + 32*16 + 16*7 = 1,904
Biases  = 32 + 16 + 7             =    55
Total                                  1,959
```

These are trainable parameter locations in the future network, but none has been trained in Phase 6.

## 11. Future forward propagation

Phase 7 may assemble the three Dense transformations and two ReLU activations, then convert the seven final logits into probabilities with stable softmax:

```text
softmax(z_i) = exp(z_i - max(z)) / sum_j exp(z_j - max(z))
```

Subtracting the row maximum reduces unnecessary exponential overflow. This formula is documented here only; the Phase 6 neural package contains no softmax function and no end-to-end prediction method.

## 12. Future loss and backpropagation

Later authorized phases may calculate multiclass cross-entropy, ReLU derivatives, Dense gradients, and the chain rule, then verify gradients before any learning. Phase 6 contains no backward method, optimizer, epoch loop, update rule, or training history.

## 13. From-scratch compliance

Python and NumPy provide storage, deterministic random numbers, and matrix arithmetic only. Our source owns the architecture validation, He formula, parameter contracts, Dense equation, ReLU equation, and numerical safeguards. No TensorFlow, Keras, PyTorch, JAX neural library, sklearn neural network, pretrained model, pretrained weight, external dataset, or external AI API is used. Phase 5 baseline weights remain frozen and separate.

## How I can explain this to my professor

> The network currently has no learned knowledge. We defined a 40-to-32-to-16-to-7 architecture ourselves and initialize its weights with reproducible random values using the He mathematical rule. Our Dense primitive performs the equation `XW + b` with NumPy arrays, and our ReLU primitive introduces nonlinearity by replacing negative values with zero. The Phase 5 baseline weights are not reused. Training, complete forward prediction, softmax probabilities, loss, and backpropagation have not happened yet; later phases will add and verify those pieces before the synthetic forensic data can adjust the weights.
