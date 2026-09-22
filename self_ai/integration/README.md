# MedForensics Integration Boundary

Phase 14 provides a local, feature-flagged adapter between existing MedForensics normalized events and the frozen Phase 13 MFAI inference engine. Deterministic findings and MFAI predictions remain separate. The adapter never trains, refits preprocessing, modifies evidence, verifies claims, overrides rules, writes database rows, or adds UI behavior.

See `self_ai/docs/MEDFORENSICS_INTEGRATION_ADAPTER.md` for the complete contract.
