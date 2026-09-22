# MFAI-Core Backpropagation Mathematics

## Scope

Phase 8 adds the mathematics needed to measure classification loss and calculate a gradient for every parameter in the untrained `40 -> 32 -> 16 -> 7` MFAI-Core network. It does not apply those gradients. There is no optimizer, learning-rate rule, mini-batch loop, epoch loop, trained weight file, checkpoint, or performance evaluation.

All operations are implemented directly with Python and NumPy. No neural-network framework or automatic differentiation is used.

## 1. Forward reminder

For a batch `X` of `N` rows, the canonical forward path is:

```text
Z1 = X W1 + b1
A1 = ReLU(Z1)
Z2 = A1 W2 + b2
A2 = ReLU(Z2)
Z3 = A2 W3 + b3
P  = softmax(Z3)
```

The forward cache retains copies of each layer input and pre-activation. Backpropagation reads that cache; it does not change it or the parameters.

## 2. One-hot targets and cross-entropy

Canonical targets are integer class IDs. We convert each ID `y_i` into a one-hot row `Y_i` with one value equal to 1 and every other value equal to 0. IDs must be integers in `[0, C-1]`.

For probabilities `P` and `N` samples, mean categorical cross-entropy is:

```text
L = -(1/N) sum_i log(P[i, y_i])
```

Only the selected correct-class probabilities are clipped to `[1e-12, 1]` when evaluating the logarithm. This protects `log(0)` without changing the probability values used by the analytical derivative.

A manually checkable example is:

```text
P = [[0.80, 0.20],
     [0.25, 0.75]]
y = [0, 1]

L = -0.5 * (log(0.80) + log(0.75))
  = 0.2554128119 approximately
```

## 3. Combined softmax and cross-entropy derivative

Softmax output classes are coupled, so they cannot be differentiated as independent scalar probabilities. Combining the softmax Jacobian with mean cross-entropy simplifies the derivative with respect to the output logits to:

```text
dZ3 = (P - Y) / N
```

The division by `N` occurs exactly here. Dense backward does not divide by `N` again.

## 4. Dense backward

For a Dense layer `Z = X W + b` and upstream derivative `dZ`, the implemented derivatives are:

```text
dW = X.T @ dZ
db = sum(dZ, axis=0)
dX = dZ @ W.T
```

The shape contract is:

```text
X:  (N, input_size)       dX: (N, input_size)
W:  (input_size, output_size)
dW: (input_size, output_size)
b:  (output_size,)        db: (output_size,)
dZ: (N, output_size)
```

Every returned gradient is copied into a transparent `float64` NumPy container and validated for exact shape and finite values.

## 5. ReLU derivative

The convention is:

```text
dReLU/dz = 1 when z > 0
dReLU/dz = 0 when z <= 0
dZ = dA * (Z > 0)
```

At exactly zero, the selected derivative is 0. This explicit convention is important because ReLU is not differentiable at zero.

## 6. Chain rule through the complete network

Starting from the output and moving backward:

```text
dZ3 = (P - Y) / N
dW3 = A2.T @ dZ3
db3 = sum(dZ3, axis=0)
dA2 = dZ3 @ W3.T

dZ2 = dA2 * (Z2 > 0)
dW2 = A1.T @ dZ2
db2 = sum(dZ2, axis=0)
dA1 = dZ2 @ W2.T

dZ1 = dA1 * (Z1 > 0)
dW1 = X.T @ dZ1
db1 = sum(dZ1, axis=0)
dX  = dZ1 @ W1.T
```

The generic implementation reverses the versioned architecture rather than hardcoding the layer widths, but it enforces this same three-layer path for the canonical v1 contract.

## 7. Full MFAI gradient path and shapes

```text
loss
  -> dZ3 (N,7)
  -> dW3 (16,7), db3 (7,), dA2 (N,16)
  -> dZ2 (N,16)
  -> dW2 (32,16), db2 (16,), dA1 (N,32)
  -> dZ1 (N,32)
  -> dW1 (40,32), db1 (32,), dX (N,40)
```

The `GradientSet` contains, in forward layer order, one named pair of `d_weights` and `d_biases` for each Dense layer plus `d_input`.

## 8. Why gradients matter

A gradient states how sensitively the loss changes with a small change to a parameter. Its sign indicates the local direction of increase; its magnitude indicates local sensitivity. A future optimizer can use these values to propose learning steps, but a gradient by itself is not training and does not contain learned forensic knowledge.

## 9. Why weights do not change yet

Phase 8 verifies the derivative engine before authorizing any learning procedure. Backward propagation returns separate arrays and leaves `W1/b1`, `W2/b2`, `W3/b3`, input `X`, and labels `y` unchanged. The directional sanity check creates temporary parameter copies, evaluates both directions, and discards them. Nothing is serialized.

This separation makes a wrong derivative discoverable before it could corrupt model state. Actual parameter updates, optimization, epochs, validation monitoring, checkpoints, and first neural training belong to Phase 9.

## 10. Numerical gradient checking

The tiny deterministic diagnostic network is `3 -> 4 -> 3 -> 2`, uses seed `260817`, and has a three-row batch. Representative values from every `W` and `b` are checked with the central difference:

```text
numerical = [L(theta + epsilon) - L(theta - epsilon)] / (2 * epsilon)
epsilon = 1e-5
```

The reported errors are:

```text
absolute_error = |analytical - numerical|
relative_error = |analytical - numerical|
                 / max(1e-12, |analytical| + |numerical|)
```

The pass tolerance is `relative_error < 1e-5`. The observed maximum relative error is `5.2623507172499466e-11`, and the maximum absolute error is `2.261224540944795e-11`.

To treat the ReLU kink honestly, the checker rejects the fixture if any hidden `|Z|` is less than or equal to `10 * epsilon = 1e-4`. The selected fixture's minimum hidden absolute pre-activation is `0.1751220559618726`, safely outside that region. Parameters perturbed for finite differences are restored in a `finally` block.

The directional diagnostic uses temporary copies with step `1e-4`:

```text
loss(theta - step * gradient) = 0.9288547030205571
loss(theta)                   = 0.9290830395474994
loss(theta + step * gradient) = 0.9293114466954201
```

This ordering is consistent with the calculated gradient. No updated parameter was saved.

## How I can explain backpropagation to my professor

The network first calculates seven output scores and compares the correct class score distribution with a one-hot answer using cross-entropy. Softmax and cross-entropy simplify together, so the first derivative is `(P-Y)/N`. From there, each Dense layer sends one derivative toward its weights, one toward its biases, and one backward toward the previous layer. ReLU blocks that backward signal wherever its original input was zero or negative.

I did not ask a framework to differentiate the network. I implemented each equation, checked exact shapes, and compared the results with independent finite differences. The analytical and numerical values agree far inside the selected tolerance. I also verified that moving temporary copies a tiny distance against the gradient lowers the toy loss. The original model remains randomly initialized and unchanged, so no neural-network training has occurred.

## Limits

These checks establish internal mathematical consistency for the tested implementation. They do not establish model accuracy, calibrated confidence, clinical validity, forensic proof, real-hospital generalization, or safe runtime integration. Dataset v1 remains synthetic, and no validation or locked-test label was used in Phase 8 gradient work.
