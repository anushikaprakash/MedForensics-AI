# Final System Architecture

```text
MERIDIAN synthetic hospital
  -> signed/hash-manifested evidence package
  -> MEDFORENSICS case-scoped import
  -> immutable original evidence + custody receipts
  -> deterministic parsers
  -> normalized events
  -> timeline / transparent rule engine / compatible forensic tools
  -> MFAI-Core v3 inference (separate persisted result)
  -> investigator review
  -> versioned report + integrity manifest
```

## Trust boundaries

1. **Simulator boundary:** Meridian truth metadata remains research-only and is never passed to application inference.
2. **Evidence boundary:** uploaded original bytes are immutable; SHA-256 and custody history identify later access and derived artifacts.
3. **Parsing boundary:** normalized events are deterministic interpretations with raw references, not replacements for source evidence.
4. **Tool boundary:** external tools run only on compatible formats. Desktop bridges require investigator attestation; automated results are hashed and case linked.
5. **AI boundary:** the verified release accepts only the frozen 41-feature contract. Training code and datasets are not part of request-time inference. MFAI output cannot overwrite findings.
6. **Authorization boundary:** every direct/indirect object resolves to its owning case through central permissions. POST operations use CSRF and role/case write or review permissions.
7. **Human boundary:** review state and notes are explicit. The model cannot close a case, accept a finding or assert malicious intent.
8. **Reporting boundary:** reports snapshot stored records and hashes; v3 report generation reuses persisted MFAI results instead of rerunning them.

## Provenance chain

`case -> evidence number/hash -> parser/raw reference -> normalized event -> timeline/finding/tool/MFAI run -> investigator review -> report section/reference -> report hash`.

MFAI run provenance additionally stores model/preprocessing/feature/calibration hashes, context cutoff/snapshot, operator, confidence, explanation and reanalysis lineage.

