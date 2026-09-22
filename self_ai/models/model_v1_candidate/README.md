# MFAI-Core Phase 9 Candidate

This is the first genuinely trained MFAI-Core neural-network candidate. It is not a final production release.

- Architecture: `40 -> 32 -> 16 -> 7`
- Best epoch: `252`
- Stopping epoch: `282`
- Restored validation loss: `6.672033095699426e-05`
- Restored validation macro F1: `1.0`
- Initial parameter SHA-256: `1021d39831e4dcc7d2af1b6bfda2a48855d5aaff429abdf94a218f5242909078`
- Trained parameter SHA-256: `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`
- Locked test evaluated: `NO`

Weights began with local seeded He-normal random initialization and changed only through our own forward propagation, cross-entropy, backpropagation, and plain gradient-descent update on synthetic TRAIN data. VALIDATION controlled early stopping and best-checkpoint selection. No pretrained model, external dataset, external AI service, or baseline weight was used.

The synthetic dataset has documented shortcut risks. These results do not establish real-hospital validity, clinical safety, forensic proof, calibration, or production readiness.
