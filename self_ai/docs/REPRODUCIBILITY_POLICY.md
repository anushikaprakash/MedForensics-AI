# Reproducibility Policy

Every future training experiment must record, in a durable manifest or research entry:

- experiment ID
- date and time (including timezone)
- random seed or all relevant seeds
- dataset version and dataset SHA-256 hashes
- feature-schema version
- label-map version
- complete architecture
- all hyperparameters
- learning rate
- batch size
- epoch count
- training metrics
- validation metrics
- final test metrics, where applicable
- Python version
- NumPy version
- source-code revision/commit, if available
- training duration and measurement basis
- model artifact SHA-256 hashes

The record must also identify the execution command, data memberships, configuration, stopping rule, platform information needed to explain material numerical differences, and whether the run completed or failed. Seeds support repeatability but do not justify claiming bit-for-bit identity across unspecified platforms. Missing metadata must be reported, never invented.
