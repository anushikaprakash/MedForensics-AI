# MFAI-Core v3 Model Card

MFAI-Core v3 is a seven-class, from-scratch NumPy neural classifier for research-grade healthcare forensic triage. It is an investigator-support tool, not autonomous clinical, legal, or disciplinary decision software.

Training used Dataset v3.0.0 TRAIN only. VALIDATION selected/calibrated the model. ROBUSTNESS was diagnostic. LOCKED_TEST was not accessed when this model state was frozen. Inputs are 41 causal/runtime-computable numeric features. Outputs are calibrated class scores, a predicted class, a validation-derived confidence flag, and local sensitivity explanations. Known limitations include synthetic-data domain shift and elevated false positives on ambiguous normal activity. Human review is mandatory.
