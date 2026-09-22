# MFAI-Core Data Leakage Policy

Data leakage occurs when model development receives information that would not be legitimately available for a new event, or when validation/test information influences training. Leakage can create impressive but false performance that will not generalize.

## Non-negotiable prohibitions

1. A scenario instance, incident ID, replay, or derived group must not occur in multiple splits.
2. Exact or near-duplicate samples must not cross splits.
3. Sample/event IDs must not encode class or scenario.
4. Filenames and paths must not become model inputs or encode target classes in exported model data.
5. Target labels, label IDs, annotation basis, and ground-truth fields must never enter `features`.
6. Scenario code/name/category, attack name, incident type, expected findings, or known incident classification must not enter `features`.
7. Rule-engine final decisions, rule IDs, findings, finding confidence/category, or claim results must not enter `features`.
8. Normalization parameters must use training data only; validation/test statistics are forbidden.
9. Feature selection must not use final-test performance.
10. Hyperparameters, thresholds, early stopping, or architecture must not be tuned on the final test set.
11. Pretrained embeddings/tokenizers and external AI-derived runtime features are forbidden.

## Scenario-grouped split

The atomic key is `scenario_instance_id`, defined by family, generator/scenario version, seed, and instance/replay lineage. All events from one instance remain together. Parent/replay and equivalent regenerated instances must share a partition. A deterministic seeded group allocator will target 70% train, 15% validation, and 15% test while approximately stratifying by scenario family and event-level label. Exact event percentages may vary because groups are indivisible.

The final test group list and hashes become locked when generated. Test labels remain unavailable to feature/architecture/hyperparameter decisions until final evaluation. Any unlock requires a new dataset version and documented invalidation of earlier test claims.

## Metadata versus input

Dataset records physically separate `features` from `target`, `provenance`, `split`, and `versions`. Only `features` is supplied to the model. Metadata is retained for audit, grouping, reconstruction, and error analysis after appropriate evaluation—not concatenated into the vector.

## Duplicates and near-duplicates

Phase 3 must calculate canonical hashes for the full source event and ordered feature vector; enforce unique `sample_id`; detect duplicate source-event IDs; and reject scenario-instance membership across splits. Exact cross-split duplicates are blocking. Identical feature vectors with different legitimate events are counted and reviewed: within-split copies may be retained only when independently generated and documented; cross-split copies trigger source/scenario lineage review and are moved as a group or removed before locking.

Near-duplicate checks remain transparent and lightweight: canonicalized observable-field fingerprints, scenario lineage, seed/replay relationships, and high-similarity field tuples. Heavy learned similarity or embeddings are forbidden. Decisions and counts must enter the dataset manifest.

## Leakage audit gates

Before release: verify feature names/sources against the prohibited list; assert partition-disjoint scenario/source IDs; audit duplicates; fit preprocessing on train only; freeze its parameters; inspect training-only feature/label contingency tables for deterministic proxies; hash split membership; lock test artifacts; and record all checks. A failed gate blocks dataset release rather than being waived silently.
