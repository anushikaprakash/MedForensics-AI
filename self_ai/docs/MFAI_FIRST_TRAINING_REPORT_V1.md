# MFAI-Core First Training Report V1

## 1. Objective

Phase 9 performed the first actual training of the self-made MFAI-Core neural network. The goal was to turn the already verified forward pass, cross-entropy loss, and backpropagation mathematics into a deterministic mini-batch training process while preserving the locked final-test boundary.

## 2. From-scratch provenance

The complete parameter path was:

```text
seeded local random initialization
-> our synthetic TRAIN data
-> our NumPy forward pass
-> our categorical cross-entropy loss
-> our analytical backpropagation
-> our plain gradient-descent updates
-> trained MFAI-Core candidate weights
```

No pretrained model, pretrained weight, external model, external dataset, AI API, or Phase 5 baseline parameter was loaded. The Phase 5 baselines were read only as frozen validation-metric references after candidate selection.

## 3. Dataset

Dataset v1 is entirely synthetic. The training partition contains 9,850 rows and the validation partition contains 2,090 rows, each with 40 processed features. With batch size 64, one epoch contains 154 batches; the final batch contains 58 rows. The locked test partition contains 2,060 rows but was not opened by the training package.

Verified inputs:

- TRAIN matrix SHA-256: `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`
- VALIDATION matrix SHA-256: `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`
- preprocessing state SHA-256: `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`
- feature order SHA-256: `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`

## 4. Locked test policy

The locked final test data was untouched. It supplied no training rows, labels, loss, accuracy, F1, prediction, early-stopping decision, checkpoint decision, or tuning signal. The training loader accepts only the explicit TRAIN and VALIDATION artifact paths and the training manifest records every test-use flag as false.

## 5. Architecture

MFAI-Core Event Classifier architecture v1.0.0 is:

```text
40 inputs -> Dense(32) -> ReLU -> Dense(16) -> ReLU -> Dense(7 logits) -> stable softmax
```

The model contains 1,904 weights and 55 biases, for 1,959 trainable parameters. All calculations use NumPy `float64` arrays.

## 6. Training configuration

The configuration was written to `config/training_config_v1.json` before real training and was not changed in response to results.

| Setting | Fixed value |
|---|---:|
| Architecture | `neural_architecture_v1.json`, version `1.0.0` |
| Initialization seed | `260816` |
| Shuffle seed | `260816` |
| Shuffle policy | `default_rng(shuffle_seed + epoch - 1).permutation` |
| Batch size | `64` |
| Learning rate | `0.05` |
| Maximum epochs | `300` |
| Early stopping | enabled |
| Patience | `30` epochs |
| Minimum delta | `1e-5` |
| Selection criterion | lower validation loss |
| Gradient clipping | disabled |

Configuration SHA-256: `59abb48ef2c9d8bcb9d0f8c65249eddef0e5b0679c5acf2b5809a03b2124fcf9`.

## 7. Initialization

Weights were generated locally using He-normal initialization, `W ~ Normal(0, sqrt(2/fan_in))`, and biases began at zero. The seed was `260816`. The deterministic initial parameter artifact SHA-256 was `1021d39831e4dcc7d2af1b6bfda2a48855d5aaff429abdf94a218f5242909078`.

The full untrained losses were `2.0981728338501924` on TRAIN and `2.145433933319256` on VALIDATION. A separate canonical 64-row sanity step reduced loss from `2.7800528000751168` to `1.9231192990791131` without saving the temporary parameters.

## 8. Learning process

Each epoch uses a deterministic permutation of all 9,850 aligned TRAIN rows. Every row appears exactly once per epoch. For each mini-batch, the existing forward pass computes probabilities, the existing Phase 8 loss/backward path calculates gradients, and the new optimizer applies:

```text
W_new = W_old - 0.05 * dW
b_new = b_old - 0.05 * db
```

VALIDATION is evaluated forward-only after the epoch and never updates parameters. Gradient clipping was neither configured nor used. All observed gradients and parameters remained finite.

## 9. Training history

Training completed 282 epochs. After epoch 1, TRAIN loss was `0.12298026443189253` and VALIDATION loss was `0.12403793584408485`; validation macro-F1 was `0.992823345742317`. Validation macro-F1 reached `1.0` at epoch 5. At epoch 252, the selected checkpoint had TRAIN loss `5.890820155309138e-05` and VALIDATION loss `6.672033095699426e-05`, with 1.0 accuracy and macro-F1 on both partitions.

The raw epoch-282 validation loss was `5.85478129949501e-05`, but its improvement over the stored checkpoint did not exceed the fixed absolute `1e-5` minimum-delta rule. Therefore it was not selected and epoch 252 was restored. Loss decreased smoothly, accuracies rose to 1.0, and validation macro-F1 remained at 1.0 from epoch 5 onward. No train/validation divergence was observed; the extreme synthetic result is nevertheless a shortcut-risk warning, not evidence of real-world generalization.

## 10. Early stopping

Early stopping was enabled with patience 30 and minimum delta `1e-5`, controlled only by validation loss. Best epoch: `252`. Stopping epoch: `282`. The run stopped due to patience and restored the epoch-252 checkpoint. The restored checkpoint NPZ SHA-256 is `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`; its metadata SHA-256 is `11f3ffe401c37570c086d6249303531be9de0f86b96c5035083c3b3438751b84`.

## 11. Validation metrics

The restored candidate achieved the following validation-only metrics on 2,090 synthetic rows:

| Metric | Value |
|---|---:|
| Loss | `0.00006672033095699426` |
| Accuracy | `1.0` |
| Macro precision | `1.0` |
| Macro recall | `1.0` |
| Macro F1 | `1.0` |
| Weighted F1 | `1.0` |

Every one of the seven validation classes had precision, recall, and F1 of 1.0. The validation confusion matrix was perfectly diagonal with supports `405, 275, 275, 265, 300, 275, 295` in canonical label order. These are internal synthetic validation results only.

## 12. Baseline comparison

All comparison values are from VALIDATION only.

| Metric | Majority | Linear Softmax | MFAI-Core candidate |
|---|---:|---:|---:|
| Accuracy | 0.1937799043 | 0.9904306220 | 1.0 |
| Macro precision | 0.0276828435 | 0.9904242161 | 1.0 |
| Macro recall | 0.1428571429 | 0.9929453263 | 1.0 |
| Macro F1 | 0.0463784712 | 0.9915081924 | 1.0 |
| Weighted F1 | 0.0629105100 | 0.9903975855 | 1.0 |

The candidate exceeds both references on this partition. Because the linear baseline was already near-perfect and the generator has documented feature-label associations, the small numerical advantage must not be treated as evidence of external validity.

## 13. Weight-change evidence

Initial parameter SHA-256: `1021d39831e4dcc7d2af1b6bfda2a48855d5aaff429abdf94a218f5242909078`.

Trained/restored parameter SHA-256: `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`.

The hashes differ. Actual Frobenius/L2 change norms were:

| Parameter | Change norm |
|---|---:|
| `W1` | `4.2004771265980825` |
| `W2` | `3.343250552669015` |
| `W3` | `3.030573975104164` |
| `b1` | `1.0832912079171073` |
| `b2` | `0.6003868236470895` |
| `b3` | `0.3766263175207489` |

Every norm is non-zero, proving that the saved candidate is learned state rather than the initial random state.

## 14. Reproducibility

An identical second run used the same frozen configuration. It reproduced the initial parameters, every epoch's batch order, complete epoch history, best epoch, stopping epoch, final restored weights, validation predictions, validation metrics, and deterministic weight/history/metric artifact hashes exactly. The reproducibility weight SHA-256 is the same `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`.

## 15. Limitations

- Dataset v1 is synthetic, templated, and contains documented shortcut risks.
- Only one initial architecture and one predeclared Phase 9 training configuration were executed; Phase 9 did not tune them.
- Perfect synthetic validation metrics may reflect generator structure and do not establish real-hospital performance.
- The locked final test has not been evaluated.
- Softmax output is not automatically calibrated confidence.
- The candidate has no external validation, clinical-safety claim, forensic-proof status, or production release status.
- The model is not integrated into the main MedForensics application and cannot alter deterministic evidence or findings.

# How I can explain Phase 9 to my professor

Until Phase 8, my neural network could calculate predictions and gradients, but its parameters never changed. In Phase 9, I implemented gradient descent myself. The model starts from random weights, processes mini-batches of our synthetic forensic data, calculates its error, backpropagates that error, and updates each weight. Repeating this process causes the weights to learn patterns from our dataset. No pretrained weights or external model are involved. Validation decides which checkpoint is kept, while the final test data remains locked for a later authorized phase.
