# MFAI v4 incident correlation

The backend-only sequence correlator converts case-scoped normalized events into reviewable incident hypotheses. It adds no page, route, template, script, or stylesheet.

## Processing flow

```text
RAW EVIDENCE
  -> NORMALIZED EVENTS
  -> MFAI-Core v3 per-event analysis (preserved)
  -> temporal sequence builder
  -> MFAI-Core v4 sequence model
  -> incident correlation hypothesis
  -> persisted event/evidence provenance
  -> deterministic findings and forensic results remain separate
  -> human review
```

The caller must first resolve a case through existing authorization controls. The service then obtains timestamped `NormalizedEvent` rows from that case only, derives the frozen causal 41-feature vectors, sorts them, constructs eligible sequences, performs hash-verified inference, and persists the result atomically.

## Merge and split behavior

Events may join when they are no more than 15 minutes apart and share at least one actor/account, source, destination/host, device, or session relationship. A case ID or evidence file by itself does not merge all activity. Sequence order is stable, the maximum length is 32, and long groups are deterministically chunked.

The benign reference case—one failed login, a successful login, an unrelated record view 89 minutes later, and a normal request hours later—forms three groups instead of one. A connected 12-event chain sharing identity and host remains one group.

## Persistence

`mfai_sequence_runs` stores:

- sequence run ID and case;
- model name, version, immutable hash, and context fingerprint;
- start/end, event count, event IDs, evidence IDs, and involved entities;
- seven class scores and predicted activity class;
- attack-chain probability and correlation state;
- important temporal transitions and confidence;
- review-required flag, operator provenance, and timestamps;
- review state/note/reviewer without mutating the model output.

`mfai_sequence_event_links` stores each normalized event and evidence relationship, sequence position, membership probability, and `YES`/`NO`/`UNCERTAIN` state. Unique constraints prevent duplicate event membership within a run and prevent recomputing the same model/context result.

Human review supports `SUPPORTED`, `NOT_SUPPORTED`, and `INCONCLUSIVE`. The default is `UNREVIEWED`. A sequence signal never automatically declares a confirmed attacker, malicious intent, compromise, or guilt.
