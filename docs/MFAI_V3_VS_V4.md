# MFAI-Core v3 and v4

| Concern | MFAI-Core v3 | MFAI-Core v4 Sequence Intelligence |
|---|---|---|
| Unit of analysis | One normalized event plus causal context | A chronological related-event sequence |
| Core question | What does this event resemble? | What does this sequence resemble, and is it one incident? |
| Input | 41 frozen event features | 41 v3 features + time delta + event type + causal context = 53/event |
| Architecture | 41 → 32 → 16 → 8 → 7 MLP | Frozen 2,519-parameter GRU with three heads |
| Outputs | Seven-class event score | Seven-class sequence score, correlation state, event membership |
| Parameters | 2,071 | 2,519 |
| Model identity | `e331531e…237d7` | `bca23460…44ce` |
| Status | Frozen historical baseline and existing integration | Separate research candidate; not promoted |

V3 remains intact: its architecture, weights, model hash, dataset, training history, evaluation, inference records, and application integration were not overwritten or retrained. V4 does not rename or replace it.

The correlation engine is a third layer, not another classifier: it constructs legitimate temporal groups, runs V4, records event/evidence membership and provenance, deduplicates identical contexts, and waits for human review.

V4 performed very strongly on its synthetic locked test but failed benign recognition on the initial external blind evaluations. Therefore V3 remains the application baseline and V4 remains research-only.
