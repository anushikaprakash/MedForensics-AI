# MFAI-Core v2 research lifecycle

Version 2 is independent from frozen MFAI-Core v1. Phase 1 creates a final-Meridian-only,
event-labelled dataset with scenario-run group splits. Dataset v1 and the prior Meridian v1
external evaluation are retained only as historical benchmarks. No v2 model is trained here.

The seven-class taxonomy is retained. Mixed runs are labelled per injected semantic action;
background events remain NORMAL. Ambiguous, conflicting, insider, and exfiltration scenarios
are isolated under `data/robustness` without clean targets.

Reproduce Phase 1 with `python -m tools.build_mfai_v2_dataset`. The command must not be used
to unlock or inspect the locked-test partition during model development.
