# MFAI-Core AI Research Log

## Entry: Phase 1 — Architecture and Compliance Foundation

| Field | Record |
|---|---|
| Date | 2026-08-16 (Asia/Calcutta) |
| Phase | Phase 1 of 16 |
| Objective | Establish an isolated, testable MFAI-Core specification, policy, architecture, and research foundation without implementing or training a model. |
| Repository state before work | Existing MedForensics application located in `MedForensics-AI/`, release-candidate documentation reported `1.1.0-rc1` and a historical 271-test baseline. Application code was in `app/`, tests in `tests/`, docs in `docs/`, dependencies in `requirements*.txt`, and no `self_ai/` directory existed. The workspace contained an empty `.git/` directory and was not recognized as a Git worktree. |
| Work completed | Created only the isolated `self_ai/` tree; documented the first model, from-scratch policy, planned mathematics, synthetic-data boundary, reproducibility, artifacts, integration boundary, and Phase 1 structural tests. |
| Files created | `self_ai/README.md`; seven files in `self_ai/docs/`; `config/README.md`; `data/README.md` and five data `.gitkeep` files; `src/__init__.py`; `src/README.md`; `.gitkeep` files in models/checkpoints/experiments/metrics; `integration/README.md`; `tests/__init__.py`; `tests/test_phase1_structure.py`. |
| Files modified | No pre-existing MedForensics files were modified. |
| Architectural decisions | MFAI-Core is a sibling project area inside the application repository, not an application module. Phase 1 has no import or runtime connection to `app/`. Future input is derived normalized data; deterministic findings and AI predictions remain separate. |
| Mathematical design decisions | Planned dense/ReLU/dense/ReLU/output/softmax seven-class pipeline; stable softmax, cross-entropy, manual gradients/backpropagation, gradient descent, and seeded random initialization documented. Dimensions and hyperparameters deliberately remain undecided. |
| Dataset changes | No dataset was generated. Empty reserved directories only were created. |
| Training performed | No model was implemented and no training occurred. |
| Training results | No AI metrics exist. No trained parameters or result claims exist. |
| Validation results | Initial focused run: 7 passed, 1 failed because the dependency test scanned its own marker literals. Corrected and final focused runs: 8 passed in 0.04 seconds. Initial full-suite collection then failed before test execution due to a Python test-package name collision. After namespace correction, the repository-wide suite passed 279 tests in 286.85 seconds: 271 existing MedForensics tests plus 8 Phase 1 tests, 0 failed, and no warnings reported. |
| Tests executed | `.venv\\Scripts\\python.exe -m pytest -q self_ai\\tests\\test_phase1_structure.py` (initial, corrected, and final focused runs); `.venv\\Scripts\\python.exe -m pytest -q` (initial collection attempt and final successful repository-wide run). |
| Errors encountered | First, the dependency safeguard falsely reported prohibited imports. Second, full pytest collection raised `ModuleNotFoundError: No module named 'tests.test_phase1_structure'`. Git inspection also reported that the workspace was not a recognized worktree because available `.git/` metadata was empty. |
| Root cause | Plain substring scanning included the test's own marker strings. The two directories `tests/` and `self_ai/tests/` both had `__init__.py` but `self_ai/` did not, so pytest resolved both as the top-level `tests` package. Separately, Git metadata required for status/diff was absent from the empty `.git/` directory. |
| Fix | Replaced substring scanning with standard-library AST inspection of actual import nodes. Added `self_ai/__init__.py` to give the isolated tests an unambiguous `self_ai.tests` package namespace. No destructive Git reconstruction was attempted. |
| Why the fix mattered | The safeguard detects actual imports, focused and repository-wide tests can coexist, and repository history is not fabricated or altered. |
| Lessons learned | Isolation can be enforced through location, dependency scanning, artifact absence tests, and explicit phase boundaries before implementing any mathematics. |
| Limitations | Feature schema, dataset, architecture dimensions, hyperparameters, implementation, empirical performance, and integration are intentionally unresolved. No real-world validity is claimed. |
| Next phase | Stop after Phase 1. Begin Phase 2 only on explicit instruction, starting with normalized-event and synthetic-environment inspection before versioning the feature schema. |

### Final test record

- Focused command: `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py`
- Focused result: `8 passed in 0.04s`; 0 failed; no warnings reported.
- Repository-wide command: `.venv\Scripts\python.exe -m pytest -q`
- Repository-wide result: `279 passed in 286.85s (0:04:46)`; 0 failed; no warnings reported.
- Existing-app regression coverage: all 271 pre-existing tests were included in and passed as part of the 279-test repository-wide run.

### Phase 1 compliance declarations

- No pretrained model was used.
- No pretrained weights were used.
- No external inference service or external AI API was used.
- No training dataset was downloaded.
- No dataset was generated.
- No model was implemented.
- No training occurred.
- No AI metrics exist.
- No model weights or checkpoints were produced.

## Entry: Phase 2 — Synthetic Dataset, Feature, Label, and Leakage Specification

| Field | Record |
|---|---|
| Date | 2026-08-16 (Asia/Calcutta) |
| Phase | Phase 2 of 16 |
| Objective | Define the complete, machine-readable dataset design for MFAI-Core Event Classifier v1 without generating data or implementing preprocessing/model code. |
| Repository inspection performed | Re-read `self_ai/README.md`, all seven Phase 1 documents, both Phase 1 test files, the full `self_ai/` tree, contributor instructions, and relevant existing application documentation. Phase 1 work was preserved. |
| MedForensics structures inspected | `NormalizedEvent` and related evidence fields in `app/models.py`; CSV/JSON/TXT/LOG parsers, aliases, category/severity normalization, confidence, and timestamps; Phase 13 scenario registry/generator and independent ground-truth serialization; Phase 14 Digital Twin scenario registry, deterministic telemetry generator, telemetry model and scenario runner; seven Phase 7 deterministic detection rules and their thresholds. |
| Work completed | Finalized seven event-level labels; specified 40 features and missing/encoding/normalization rules; defined ten grounded scenario families; specified record/provenance/version structure, planned grouped split, class-balance targets, manifest/hashing plan, duplicate controls, locked test set, and leakage gates; added Phase 2 schema tests. |
| Files created | `config/feature_schema_v1.json`, `config/label_map_v1.json`, `config/scenario_schema_v1.json`, `config/dataset_schema_v1.json`, `docs/DATASET_SPECIFICATION.md`, `docs/FEATURE_ENGINEERING_SPEC.md`, `docs/LABEL_DEFINITIONS.md`, `docs/DATA_LEAKAGE_POLICY.md`, and `tests/test_phase2_dataset_spec.py`. |
| Files modified | `self_ai/README.md`, `self_ai/config/README.md`, and this research log. No existing MedForensics application file was modified. |
| Labels selected | IDs 0–6: `NORMAL`, `AUTHENTICATION_ANOMALY`, `NETWORK_ANOMALY`, `SUSPICIOUS_EHR_ACCESS`, `FILE_RANSOMWARE_ACTIVITY`, `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`, `SYSTEM_AVAILABILITY_INCIDENT`. The ordering proposed in Phase 1 was retained because it aligns with existing normalized categories, Digital Twin activity, and AUTH/NETWORK/EHR/RANSOM/DEVICE/SYSTEM rules. |
| Feature-design decisions | Exactly 40 ordered scalar inputs: seven temporal/missingness values, nine category one-hots, six severity one-hots, six presence/IP-context flags, six controlled observable-action flags, and six trailing-window context counts. Counts use planned `log1p` plus train-only min-max fitting. Raw high-cardinality identities are not inputs. |
| Features rejected | Target/ground truth, scenario and incident names, filenames, expected findings/rule output, raw identifiers, parser/provenance metadata, exact free text/token representations, pretrained embeddings, unavailable privilege/inventory state, and unavailable structured bytes/ports/record/file counts. Reasons were leakage, memorization, unavailable source fields, redundancy, or excessive complexity. |
| Leakage-control decisions | Model receives only `features`; target/provenance/split/version data remain separate. Scenario instances and replays cannot cross partitions. Train alone fits preprocessing. Test membership is locked. Exact/lineage duplicates across splits block release. High-risk observable fields require benign counterexamples and training-only proxy audits. |
| Scenario-splitting design | Deterministic scenario-instance grouping with approximate family/label stratification at 70% train, 15% validation, and 15% locked test. Indivisible groups may make event percentages approximate. |
| Dataset-size plan | Approximately 14,000 events, acceptable initial range 12,000–15,000. Planned label proportions: 22% normal, 14% authentication, 14% network, 13% EHR, 13% file ransomware, 12% device configuration, and 12% availability. These are targets, not actual statistics. |
| Privacy considerations | Synthetic-only; no PHI, patient records, clinical content, real credentials, real confidential logs, external dataset, real device control, or active network data. Raw identities/addresses are excluded from the model vector. |
| Tests run | `.venv\\Scripts\\python.exe -m pytest -q self_ai\\tests\\test_phase1_structure.py`; `.venv\\Scripts\\python.exe -m pytest -q self_ai\\tests\\test_phase2_dataset_spec.py`; `.venv\\Scripts\\python.exe -m pytest -q self_ai\\tests`; `.venv\\Scripts\\python.exe -m pytest -q tests`. |
| Results | Phase 1: 8 passed in 0.05s. Phase 2: 12 passed in 0.06s. Combined self-AI: 20 passed in 0.06s. Existing MedForensics: 271 passed in 282.82s. All runs had 0 failures and no warnings reported. |
| Errors encountered | One combined patch failed cleanly because README Unicode did not match the patch context rendered by the terminal. No partial changes were made. |
| Root cause | The terminal representation and exact stored em-dash text differed in the patch's expected context. |
| Fix | Applied the schema test separately and patched README using exact stored Unicode context. |
| Why the fix mattered | Preserved the existing README and avoided blind overwrite while keeping the Phase 2 status accurate. |
| Lessons learned | Existing scenario names are useful provenance but unsafe model inputs; event-level annotation and mixed-scenario controls are essential. Existing normalized fields support a small transparent vector, while several attractive fields are unavailable or too leaky. |
| Limitations | No data validates class availability, distribution, feature usefulness, proxy risk, or split feasibility yet. `Security`/`Availability` Digital Twin categories normalize to `Other` under the current parser, so observable action vocabulary and context remain important. Planned proportions do not represent real prevalence. |
| Next phase | Stop after Phase 2. Phase 3 may implement and validate a deterministic synthetic dataset generator only after explicit authorization; it must not train a model. |

### Phase 2 compliance declarations

- No training dataset was generated.
- No external dataset was downloaded.
- No model or preprocessing implementation was created.
- No training was performed.
- No model weights or checkpoints were generated.
- No accuracy, F1, class count, or other empirical AI metric was generated.
- No pretrained model, pretrained weight, pretrained embedding, or external AI inference service was used.
- No real patient data was used.

### Final Phase 2 test record

- Phase 1 command: `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py` — `8 passed in 0.05s`.
- Phase 2 command: `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase2_dataset_spec.py` — `12 passed in 0.06s`.
- Combined command: `.venv\Scripts\python.exe -m pytest -q self_ai\tests` — `20 passed in 0.06s`.
- Existing application command: `.venv\Scripts\python.exe -m pytest -q tests` — `271 passed in 282.82s (0:04:42)`.
- Every final run had 0 failures and no warnings reported.

## Entry: Phase 3 — Reproducible Synthetic Dataset Release v1

| Field | Record |
|---|---|
| Date | 2026-08-16 (Asia/Calcutta) |
| Phase | Phase 3 of 16 |
| Objective | Implement and execute a local, reproducible, synthetic-only, event-level labeled dataset generator with grouped splits, integrity, duplicates, leakage validation, and a real Dataset v1 release—without model training. |
| Files inspected | All Phase 1/2 README, policy/specification/research documents, four v1 schemas, Phase 1/2 tests, `NormalizedEvent`, parser normalization/timestamps, Phase 13 scenario registry/generator/ground truth, Phase 14 Digital Twin registry/telemetry/models/runner, and seven deterministic detection rules. |
| Existing synthetic systems reused | Reused MedForensics field/category/severity conventions, safe `SCN-*`/`SIM-*` family taxonomy, deterministic seeded philosophy, authentication/network/EHR/file/device/availability semantics, independent ground-truth separation, and rule thresholds only as semantic references. Existing generators and application code were not modified or called at runtime. |
| New generator architecture | Isolated modules for scenario instances, event-role annotation, causal non-fitted features, group splitting, canonical hashing, duplicate audit, shortcut audit, validation, manifest/report construction, and CLI orchestration. |
| Generator/version/seed | Generator `1.0.0`; annotation `1.0.0`; dataset `1.0.0`; master seed `260816`. Exact full command: `.venv\\Scripts\\python.exe -m self_ai.src.data_generation.generator --seed 260816 --target-samples 14000`. |
| Schema decision | Preserved Dataset Schema v1.0.0 and created backward-compatible v1.1.0. Phase 3 needs raw observable fields so Phase 4 can reproduce features and fit transforms using train only; v1.0.0 prohibited that extra section. Feature Schema v1 remains unchanged. |
| Scenario families and instances | 309 instances: benign operations 18; benign maintenance 18; authentication 35; network 34; EHR 34; ransomware progression 68; device configuration 34; availability 34; incomplete 17; conflicting 17. |
| Actual dataset size/splits | 14,000 total; 9,850 train; 2,090 validation; 2,060 locked test. All are measured from actual records/files. |
| Actual class counts | Normal 2,525; authentication 1,887; network 1,870; EHR 1,802; file ransomware 2,040; device configuration 1,870; availability 2,006. |
| Variation strategy | Seeded time/day/spacing, synthetic identities/assets/addresses, private/reserved external origin, missing optional fields/timestamps, event severity/actions, burst volume, host breadth, scenario source, and mixed ransomware stages. |
| Hard-negative strategy | Isolated failed login; blocked authorized maintenance connection; authorized high-volume EHR review; scheduled device change; scheduled shutdown/recovery; authorized bulk file change; benign malware alert; transient availability false alarm. |
| Annotation method | Independent generator event roles map to one canonical label and retain versioned reason only in target/provenance. Unknown roles raise an error. Scenario names and deterministic rule results do not assign targets. |
| Duplicate audit | 0 duplicate sample IDs, 0 duplicate source-event IDs, 0 exact raw observable+target duplicates, and 0 scenario/replay overlaps. There are 2,100 repeated coarse feature vectors and cross-split feature-vector intersections of 97 train/validation, 127 train/test, and 24 validation/test; these are retained legitimate repeated-looking activity with unique raw/source/scenario identity. |
| Leakage audit | Target, scenario/incident name, ground truth, annotation role/reason, rule output, and pretrained embedding are absent from features. Scenario and replay overlap is zero for all split pairs. Six sequential features use current and prior events only. No preprocessing was fitted. |
| Shortcut-risk audit | Training-free contingency audit covers seven high-risk indicators. After correction, none is deterministic for one label because normal counterexamples exist. Several dominant-label ratios remain 85.85%–93.13%; this synthetic template risk is documented for later phases. |
| Integrity hashes | Raw `e1f0e21f704bae7bd0e200ddb244ca157fd026e814fbfdb36a9c13f5b49c4ada`; train `c082a164d9121690b2c79277b97cbb272903cdd6d9d9723fc88c9700084a4477`; validation `5e23036143f73fa9c1854c367adad91a7bcabac3428ac5c2005ed0428cc027f6`; test `2d7754fbd2b21a1d9eb07657a986886aa8a83e764ab9181a54d90ed97fa65757`. Schema hashes are in the manifest/report. |
| Tests executed/results | Initial Phase 3 run: 12 passed, 2 failed. Corrected run: 14 passed. Shortcut-control run: 14 passed, 1 failed. Corrected run: 15 passed. First final Phase 1/2 rerun exposed lifecycle assertions that still prohibited the now-authorized release (Phase 1: 7 passed/1 failed; Phase 2: 10 passed/2 failed); safeguards were evolved as described below. Final Phase 1: 8 passed; Phase 2: 12 passed; Phase 3: 15 passed; combined self-AI: 35 passed; existing app: 271 passed. |
| Validation results | Machine-readable release validation reports schema valid, synthetic only, 14,000 records, all labels present, zero blocking duplicates/overlaps/leakage fields, and matching hashes. No model metric exists. |
| Errors encountered | (1) Self-AI root helper resolved the repository root, causing schema `FileNotFoundError`. (2) A 900-row fixture was too small for stable per-family split ratios. (3) Initial full generation passed blocking checks but shortcut review found class-exclusive file/malware/availability signals. (4) Substring matching classified `unscheduled` as scheduled, suppressing incident availability indicators. (5) Final Phase 1/2 tests still enforced their pre-Phase-3 “no dataset exists” state and rejected the authorized release. |
| Root causes | Incorrect `Path.parents` index; insufficient fixture groups per ten families; missing benign controls for some semantic indicators; unbounded substring vocabulary matching; phase-boundary safeguards had no lifecycle-aware manifested-release branch. |
| Fixes | Corrected root to `parents[2]`; expanded only the shared fixture to 3,000; added benign file/malware/availability hard negatives and programmatic shortcut audit; changed scheduled/authorized vocabulary to whole-word regex; invalidated the first output and regenerated once with the same seed/target; evolved Phase 1/2 tests to accept only a positive-count, synthetic-only, non-trained, hash-bearing Dataset v1 manifest while still rejecting unmanifested data. |
| Why fixes mattered | Ensured portable schema discovery, scientifically meaningful split testing, reduced trivial shortcuts, and correctly distinguished opposite availability meanings while retaining reproducibility. |
| Lessons learned | Group-count adequacy matters for grouped fixtures; synthetic semantic flags need explicit negative controls; word boundaries are critical; coarse feature duplication differs from duplicate source samples and must be reported rather than blindly deleted. |
| Limitations | Internally templated data, non-real prevalence, dominant semantic correlations, repeated coarse feature vectors, and no external validation. Phase 3 non-fitted counts are raw; Phase 4 must fit transforms from train only. No real-world performance claim is possible. |
| Next phase | Stop. Phase 4 may implement deterministic preprocessing, training-only fitting, serialized preprocessing artifacts, and matrices only after explicit authorization. No neural network training is authorized by this entry. |

### Phase 3 compliance declarations

- Model training performed: NO
- Model weights generated: NO
- Pretrained AI used: NO
- External AI API used: NO
- External dataset used/downloaded: NO
- Real patient data used: NO
- Test set used for model optimization: NO

### Final Phase 3 test record

- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py` — 8 passed in 0.07s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase2_dataset_spec.py` — 12 passed in 0.09s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase3_dataset_generator.py` — 15 passed in 1.34s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests` — 35 passed in 1.27s.
- `.venv\Scripts\python.exe -m pytest -q tests` — 271 passed in 287.90s (0:04:47).
- All final runs had 0 failures and no warnings reported.
## Entry: Phase 4 — Training-Only Preprocessing and Numerical Matrices

| Field | Record |
|---|---|
| Date | 2026-08-16 (Asia/Calcutta) |
| Phase | Phase 4 of 16 |
| Objective | Verify the 40-feature contract, fit transparent count normalization on training only, transform all splits with frozen state, serialize deterministic matrices/state/manifests, and validate leakage/integrity without model training. |
| Source dataset | MFAI Synthetic Forensic Event Dataset `1.0.0`: 9,850 train, 2,090 validation, 2,060 locked test. Source hashes matched before processing. |
| Files inspected | All self-AI documents and schemas; Phase 3 generator, feature, split, duplicate, shortcut, validation, hashing and manifest modules; dataset manifest; validation report; all split structures; representative records; latest research entry. |
| Preprocessing architecture | Modules for cyclical/one-hot encoding validation, scalar transforms, schema-ordered extraction, train-only min-max state, matrix assembly, deterministic NPZ/JSON I/O, numerical validators, and pipeline orchestration. |
| Feature contract/order | Feature Schema `1.0.0`, Feature Order `1.0.0`, exactly 40 features in schema order. Model matrices contain only those numeric columns. |
| Transformations | Verified four cyclic values from observable timestamps; validated category/severity exactly-one one-hot groups; validated 30 binary features; applied `log1p` to six non-negative trailing counts; fitted min-max only on logged training counts; left other values unscaled. |
| Train-fitted parameters | All six logged minima are 0.0. Maxima: auth failures 2.995732273553991; IP network events 2.4849066497880004; distinct hosts 0.6931471805599453; EHR accesses 2.8903717578961645; file changes 2.0794415416798357; source-system events 3.091042453358316. |
| Constant/out-of-range audit | No all-zero or constant training feature. `timestamp_missing` is almost constant and retained. Validation: 0 below/above training ranges. Test: 1 distinct-host value above training maximum, 0 below; retained above 1 without clipping/refitting. |
| Matrix shapes | Train X `(9850,40)`, y `(9850,)`; validation X `(2090,40)`, y `(2090,)`; test X `(2060,40)`, y `(2060,)`. |
| Numerical validation | Across all matrices: 0 NaN, 0 infinity, 0 invalid labels, 0 duplicate sample IDs. Source records produced 0 binary and 0 one-hot violations. |
| Artifact hashes | Train `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`; validation `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`; test `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524`; state `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; order `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`. |
| Leakage and shortcut validation | X excludes target, scenario, annotation, ground truth, rule output, sample ID, and provenance. Test was transformed only, never fitted/optimized. Training-only contingency audit has no deterministic single-label audited feature; strong 85.95%–92.71% dominant ratios remain documented synthetic risks. |
| Reproducibility | A second isolated full run produced identical train/validation/test matrix, preprocessing-state, and feature-order hashes; temporary outputs were removed. |
| Tests executed/results | Initial unit gate: 12 passed/1 failed/2 deselected; second: same; corrected unit gate: 13 passed/2 deselected. Final required suites are recorded below after execution. |
| Errors encountered | (1) Inspection found main Phase 3 validation report contained 700 temporary-test records while dataset/manifest contained 14,000. (2) Two unit assertions used nested `pytest.approx`, unsupported by installed pytest. |
| Root causes | Phase 3 temporary release output redirected data but not metrics, overwriting main validation; assertion helper limitation, not numerical error. |
| Fixes | Isolated metrics beside custom output roots and regenerated identical Dataset v1 content/metadata with unchanged four split hashes; replaced nested approximate assertions with `numpy.testing.assert_allclose`. |
| Why fixes mattered | Restored source validation consistency before fitting and made tests accurately validate numerical arrays without changing preprocessing behavior. |
| Limitations | Synthetic-template correlations persist; preprocessing parameters are Dataset v1-specific; `timestamp_missing` is almost constant; one locked-test count exceeds the train range; descriptive test statistics are audit-only. |
| Lessons learned | Temporary build paths must isolate every side artifact; preprocessing state should be immutable after fit; out-of-range values provide honest distribution evidence; deterministic NPZ requires fixed ZIP metadata. |
| Next phase | Stop. Phase 5 may implement authorized transparent from-scratch baselines only after explicit instruction. Neural-network implementation/training remains unauthorized. |

### Phase 4 compliance declarations

- Neural-network model implemented: NO
- Model training performed: NO
- Model weights generated: NO
- Pretrained model/weights used: NO
- External AI API used: NO
- External dataset used: NO
- Real patient data used: NO
- Test set used to fit preprocessing: NO
- Test set used for optimization: NO

### Final Phase 4 test record

- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py` — 8 passed in 0.09s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase2_dataset_spec.py` — 12 passed in 0.10s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase3_dataset_generator.py` — 15 passed in 1.42s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase4_preprocessing.py` — 15 passed in 0.37s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests` — 50 passed in 1.43s.
- `.venv\Scripts\python.exe -m pytest -q tests` — 271 passed in 249.26s (0:04:09).
- All final runs had 0 failures and no warnings reported.

## Entry: Phase 5 — From-Scratch Baseline Models and Validation Benchmark

| Field | Record |
|---|---|
| Date | 2026-08-16 (Asia/Calcutta) |
| Phase | Phase 5 of 16 |
| Objective | Establish scientifically defensible majority-class and zero-hidden-layer linear-softmax reference benchmarks before implementing the final MFAI-Core neural network. |
| Files inspected | Contributor instructions; all Phase 1–4 self-AI specifications, policies, reports, schemas, research entries, generator/preprocessing source and tests; Dataset v1 and processed manifests/state/order; all processed NPZ structures; relevant main-repository architecture, safety, roadmap, synthetic-data, research, security, limitation, and validation documentation. |
| Input integrity | Processed manifest SHA-256 `8175c73eae197d63ac940102015df978ec74f2b6ae37ea2a0c4bf7390536e601`. Train matrix `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`; validation `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`; locked test `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524`; preprocessing state `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; order `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`. All matched before training. Locked test inspection was limited to X shape `(2060, 40)`; its y array was not read. |
| Baseline architecture | A training-only majority predictor plus `40 -> linear transformation -> 7 logits -> stable softmax`; no hidden layer. Linear parameters: 280 weights + 7 biases = 287 total. |
| Majority calculation | Training counts selected class ID 0 `NORMAL`: 1,790/9,850 (18.172589%). Validation accuracy 0.1937799043; macro precision 0.0276828435; macro recall 0.1428571429; macro F1 0.0463784712; weighted F1 0.0629105100. |
| Linear mathematics | Explicit `Z=XW+b`; row-stabilized softmax; cross-entropy with epsilon `1e-12`; `dZ=(P-Y)/N`; `dW=X.T@dZ`; `db=sum(dZ)`; full-batch plain gradient descent. Metrics and confusion matrices are local NumPy implementations with deterministic zero-division value 0.0. |
| Initialization | Seed `260816`; NumPy `default_rng(seed).normal(0, 0.01)` for W; zero b; parameters randomly initialized locally; no weight loaded. |
| Candidate policy | Written before execution in `experiments/baseline_v1_experiments.json`: learning rates 0.1, 0.05, 0.01; 250 epochs each; no early stopping. Selection: greatest validation macro F1, then lowest validation cross-entropy, then fewer epochs, then declaration order. |
| Experiment 1 | `linear-lr-0.1-e250`: 250 epochs; 1.466846 seconds; train loss 0.2285960445; validation loss 0.2330607287; train accuracy 0.9879187817; validation accuracy 0.9904306220; validation macro F1 0.9915081924. |
| Experiment 2 | `linear-lr-0.05-e250`: 250 epochs; 1.287831 seconds; train loss 0.4368981613; validation loss 0.4474495780; train accuracy 0.9817258883; validation accuracy 0.9866028708; validation macro F1 0.9879997034. |
| Experiment 3 | `linear-lr-0.01-e250`: 250 epochs; 1.428757 seconds; train loss 1.3116731677; validation loss 1.3228275162; train accuracy 0.9774619289; validation accuracy 0.9803827751; validation macro F1 0.9822113918. |
| Selected configuration | `linear-lr-0.1-e250`, selected by the predefined validation-only policy. Selected validation macro precision 0.9904242161; macro recall 0.9929453263; macro F1 0.9915081924; weighted F1 0.9903975855. Test performance remains unevaluated. |
| Gradient check | Tiny 4x3 fixture; epsilon `1e-5`; 12 parameters checked; maximum absolute error `1.4656331703832848e-11`; maximum relative error `1.8134921054393342e-10`; tolerance `1e-7`; PASS. |
| Reproducibility | Repeated selected configuration from the same seed. Weights, biases, 250-epoch history, validation predictions, validation metrics, and deterministic weight/history/metric hashes were identical. Repeated weight hash: `173db803a44c59fb6267a458a2a010f3bd63c4b5997e2bf06ef09966dec6ba89`. |
| Artifact hashes | Majority config `7fab03d163788a6f7a48f71a1fd44ca944b401a120b688607b3541d803bca09d`; majority metrics `b452a9ec8fe0a0256bfac4ce8099c82324ec06a84aa7ea4623a17e5a246cd5e2`. Linear weights `173db803a44c59fb6267a458a2a010f3bd63c4b5997e2bf06ef09966dec6ba89`; config `ac1cbaa9636da7b344b30e0c9ff8e8ea166e48272a109b692e9cba6562cb2b14`; history `98578737ee36db81aa5ccb3dbef0737397b9db04448f31a6ce8890f7d84ad799`; validation metrics `3ef496f3f1f9fc93da0d85c65637294f2e856abf8e12c8f53b10c2bcc3d3d89c`; training manifest `a38539b5f61fc77d307e2cd0b0449282b9e6e0961d667901e615cee3b65359a4`. |
| Visualization artifacts | Training loss, validation loss, training/validation accuracy, and complete seven-class validation confusion-matrix PNGs were generated with Matplotlib 3.11.1. |
| Errors encountered | (1) The first Matplotlib installation attempt could not access the package index under restricted network permissions. (2) The first and one intermediate artifact run reported that Matplotlib could not create its default user cache directory. (3) A README patch failed cleanly because terminal-rendered Unicode did not match the stored em dash. (4) The first research-log insertion used a non-unique final-test anchor and landed before the Phase 4 entry. No training/mathematical failure occurred. |
| Root causes | Network sandboxing correctly blocked downloads until explicit escalation; the default Matplotlib configuration location was outside the writable workspace; an early metadata import initialized Matplotlib before the cache override; terminal encoding altered patch context; multiple historical test records shared the same final sentence. |
| Fixes | Installed the allowed visualization dependency into the project virtual environment after approval; set `MPLCONFIGDIR` to an isolated temporary writable directory before importing plotting code; read the Matplotlib version through package metadata so it does not initialize the library early; used exact stored Unicode; moved the Phase 5 entry behind the uniquely identified Phase 4 test block; regenerated all artifacts cleanly. |
| Why fixes mattered | The dependency action is explicit and reproducible, plotting no longer writes outside the permitted area or emits environment warnings, documentation chronology is correct, prior text was preserved, and training/validation results remain unchanged. |
| Limitations and interpretation | The 99.04% validation accuracy is reported cautiously. Dataset v1 is synthetic and templated, and Phase 3/4 found several 85.95–92.71% dominant feature-label associations. The result may reflect synthetic shortcuts and does not establish general intelligence, real-hospital validity, clinical safety, forensic proof, or legal truth. Linear decision boundaries and event-level features also omit nonlinear and sequence modeling. |
| Lessons learned | A majority reference exposes class-frequency performance; gradient checking is essential before trusting hand-derived learning code; fixed validation-only selection prevents test contamination; high internal validation performance must be interpreted against generator correlations. |
| Next phase | Stop. Phase 6 may implement the from-scratch neural-network mathematical foundation only after explicit authorization. |

### Phase 5 compliance declarations

- Pretrained model used: NO
- Pretrained weights used: NO
- External AI API used: NO
- External dataset used: NO
- Real patient data used: NO
- sklearn ML model used: NO
- TensorFlow/Keras/PyTorch model used: NO
- Final neural-network model implemented: NO
- Baseline training performed: YES
- Baseline parameters generated: YES
- Locked test performance evaluated: NO
- Locked test labels read: NO
- Locked test used for tuning: NO

### Final Phase 5 test record

- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py` — 8 passed in 0.15s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase2_dataset_spec.py` — 12 passed in 0.15s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase3_dataset_generator.py` — 15 passed in 1.83s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase4_preprocessing.py` — 15 passed in 0.50s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase5_baselines.py` — 51 passed in 0.34s.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests` — 101 passed in 2.54s.
- `.venv\Scripts\python.exe -m pytest -q tests` — 271 passed in 370.11s (0:06:10).
- `.venv\Scripts\python.exe -m pip check` — no broken requirements found.
- Every final pytest run had 0 failures; no warnings were reported.

## Entry: Phase 6 — From-Scratch Neural-Network Mathematical Foundation

| Field | Record |
|---|---|
| Date | 2026-08-17 (Asia/Calcutta) |
| Phase | Phase 6 of 16 |
| Objective | Implement and mathematically verify the versioned MFAI-Core neural architecture, transparent parameter containers, independent He initialization, Dense/Affine primitive, ReLU primitive, tensor validation, and architecture diagnostics without assembling or training the complete network. |
| Previous phase status | `PHASE 5 STATUS: PASS` was confirmed from the preceding completion report, the complete Phase 5 research/test record, frozen artifact integrity, and a fresh 51-test Phase 5 gate. The exact status is now also durably present in `BASELINE_BENCHMARK_REPORT_V1.md`. |
| Files inspected | Repository contributor instructions and root structure; every existing `self_ai/docs` document; Phase 1–5 README/config/source/test conventions; canonical feature schema, label map, feature order, processed manifest, preprocessing report, all Phase 4 matrix/state artifacts, Phase 5 baseline source/report/config/manifest/weights/hash records, empty model/checkpoint locations, and dependency declarations. |
| Frozen input integrity | Processed manifest `8175c73eae197d63ac940102015df978ec74f2b6ae37ea2a0c4bf7390536e601`; train matrix `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`; validation matrix `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`; locked-test matrix `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524`; preprocessing state `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; feature order `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`. Every hash matched before and after Phase 6. Only X shapes were read for architecture compatibility; locked-test labels were not read. |
| Architecture selected | `MFAI-Core Event Classifier`, architecture version `1.0.0`: `40 -> Dense(32) -> ReLU -> Dense(16) -> ReLU -> Dense(7 logits)`. Input 40 is validated against the canonical feature schema and output 7 against the canonical label map. The architecture is small, CPU-practical, reproducible, explainable, nonlinear, distinct from the linear baseline, and appropriate for the available 9,850-row training partition; it is not claimed optimal. |
| Parameter shapes | `dense_1`: W `(40, 32)`, b `(32,)`; `dense_2`: W `(32, 16)`, b `(16,)`; `dense_output`: W `(16, 7)`, b `(7,)`. All arrays are transparent NumPy `float64` values with layer metadata. |
| Calculated parameter counts | Programmatic result: 1,904 weights, 55 biases, 1,959 total future-trainable parameters. No count is hardcoded in the calculation utility. |
| Initialization | He normal implemented directly as `scale = sqrt(2 / fan_in)`, `W ~ Normal(0, scale)`, `b = 0`, using an explicitly seeded `numpy.random.Generator`. Diagnostic seed: `260816`. Parameters are independently generated; no saved artifact or baseline state is read. |
| Initialization diagnostics | `dense_1`: shape `(40,32)`, mean `-0.0038495751`, sample standard deviation `0.2198309875`, expected scale `0.2236067977`, 1,280/1,280 finite. `dense_2`: shape `(32,16)`, mean `0.0027376631`, standard deviation `0.2582785831`, expected scale `0.25`, 512/512 finite. `dense_output`: shape `(16,7)`, mean `-0.0443725443`, standard deviation `0.3933470278`, expected scale `0.3535533906`, 112/112 finite. Observed random statistics are treated as broad sample checks, not exact theoretical equality. |
| Reproducibility test | Two complete parameter sets initialized with seed `260816` were exactly identical. Seed `260817` changed weight arrays. Zero biases appropriately remained identical. |
| Baseline independence | The initializer performs no file I/O and imports no baseline module. Phase 5 linear shape `(40,7)` is not any neural weight shape. The baseline `weights.npz` hash remained `173db803a44c59fb6267a458a2a010f3bd63c4b5997e2bf06ef09966dec6ba89`; all other Phase 5 linear artifact hashes also remained unchanged. Baseline weights loaded/copied/used for initialization: NO/NO/NO. |
| Dense verification | Implemented `Z = XW + b` with explicit rank, shape, dtype, empty-batch, and finite checks. Manual fixture `X=[[1,2]]`, `W=[[3,4],[5,6]]`, `b=[1,1]` produced exactly `[[14,17]]`. Non-finite arithmetic output is rejected. |
| ReLU verification | Implemented only `ReLU(x)=max(0,x)`. Fixture `[-5,-1,0,2,9]` produced `[0,0,0,2,9]` with identical shape and finite `float64` output. No derivative/backward method exists. |
| Processed-data compatibility | Actual X shapes: train `(9850,40)`, validation `(2090,40)`, locked test `(2060,40)`. All match architecture input width 40. Canonical label count 7 matches the output-logit width 7. No learning, prediction, probability, or performance calculation occurred. |
| Files created | `config/neural_architecture_v1.json`; ten modular files under `src/neural_network/` (`__init__`, architecture, initializers, parameters, dense, activations, tensor utilities, validators, exceptions, diagnostics); `metrics/neural_architecture_v1_diagnostic.json`; `docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md`; `tests/test_phase6_neural_foundation.py`. |
| Files modified | `self_ai/README.md`, `config/README.md`, `src/README.md`, `src/__init__.py`, `requirements.txt` comment, `docs/BASELINE_BENCHMARK_REPORT_V1.md` status record, and this research log. No main MedForensics application source, parser, finding, evidence, report, database, authentication, route, or UI file changed. |
| Tests | Final fresh runs: Phase 1 `8 passed in 0.15s`; Phase 2 `12 passed in 0.15s`; Phase 3 `15 passed in 1.58s`; Phase 4 `15 passed in 0.39s`; Phase 5 `51 passed in 0.23s`; Phase 6 `86 passed in 0.55s`; complete self-AI suite `187 passed in 3.76s`; main MedForensics suite `271 passed in 424.83s (0:07:04)`. `pip check` reported no broken requirements. All final pytest runs had 0 failures and no warnings reported. |
| Errors encountered | The first Phase 6-focused test run had 83 passes and 2 failures: the adjacency test used strict zip on a three-layer sequence and its two-layer shifted view, and a documentation assertion expected singular text while the accurate sentence used a plural subject. No implementation or mathematical output failed. |
| Root causes | Both failures were defects in newly written test assertions: strict zip requires equal iterator lengths, and the literal grammar expectation did not match the document. |
| Fixes | Used ordinary pairwise zip for the intentional adjacent-layer comparison and aligned the documentation assertion with the stored plural sentence. The corrected Phase 6 suite passed 85/85, followed by all required regressions. |
| Why fixes mattered | The tests now verify the intended mathematical contracts without false failures, while the implementation and documentation remain unchanged by the correction. |
| Limitations | The architecture is an initial educational design and is not proven optimal. Random parameters contain no learned knowledge. The package has no assembled end-to-end forward path, softmax, loss, derivatives, gradients, optimizer, training, trained weights, checkpoint, prediction, or performance result. Dataset v1 remains synthetic and templated with documented shortcut risks and no real-world validity claim. |
| Lessons learned | Schema-derived dimensions prevent silent incompatibility; transparent containers and validation localize shape errors before NumPy broadcasting; deterministic He initialization is reproducible without becoming pretrained state; frozen baseline hashes provide concrete independence evidence. |
| Next phase | Stop. Phase 7 may assemble complete forward propagation and stable softmax only after explicit authorization. It still must not train the network. |

### Phase 6 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Baseline weights reused: NO

MFAI architecture implemented: PARTIAL / FOUNDATION ONLY
Forward network assembled: NO
Loss implemented for MFAI network: NO
Backpropagation implemented: NO
Training performed: NO
Neural-network trained weights generated: NO
Checkpoint generated: NO
Locked test performance evaluated: NO
```

### Final Phase 6 test record

- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py` — `8 passed in 0.15s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase2_dataset_spec.py` — `12 passed in 0.15s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase3_dataset_generator.py` — `15 passed in 1.58s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase4_preprocessing.py` — `15 passed in 0.39s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase5_baselines.py` — `51 passed in 0.23s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase6_neural_foundation.py` — `86 passed in 0.55s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests` — `187 passed in 3.76s`.
- `.venv\Scripts\python.exe -m pytest -q tests` — `271 passed in 424.83s (0:07:04)`.
- `.venv\Scripts\python.exe -m pip check` — no broken requirements found.
- Every final pytest run had 0 failures; no warnings were reported.

```text
PHASE 6 STATUS: PASS
```

## Entry: Phase 7 — Complete From-Scratch Forward Propagation

| Field | Record |
|---|---|
| Date | 2026-08-17 (Asia/Calcutta) |
| Phase | Phase 7 of 16 |
| Objective | Assemble and verify complete read-only MFAI-Core forward propagation using the Phase 6 Dense, ReLU, parameter, initialization, architecture, and validation primitives; implement our own stable softmax and canonical untrained prediction contract without loss, backpropagation, optimization, training, or performance evaluation. |
| Phase 6 gate status | `PHASE 6 STATUS: PASS` was found at the end of the research log. The architecture diagnostic was valid, every frozen Phase 4/5 hash matched, model/checkpoint directories were empty, and a fresh pre-change Phase 6 gate passed 86/86. |
| Files inspected | Contributor instructions; repository/self-AI structure; all Phase 1–6 documentation and current README/config status; complete Phase 6 neural package and tests; architecture configuration and diagnostic; canonical 40-feature order and seven-label map; Phase 4 processed manifest/matrices; Phase 5 baseline softmax for comparison only; baseline manifests/hashes; dependency and model/checkpoint boundaries. |
| Forward architecture | `X -> Dense(40,32) -> ReLU -> Dense(32,16) -> ReLU -> Dense(16,7 logits) -> stable softmax -> canonical argmax selection`. The generic forward engine iterates the validated architecture and therefore also supports the tiny manual fixture. The canonical shape path is `(N,40) -> (N,32) -> (N,32) -> (N,16) -> (N,16) -> (N,7) -> (N,7)`. |
| Dense and ReLU operations | Reused the exact Phase 6 implementations: `Z1=XW1+b1`, `A1=max(0,Z1)`, `Z2=A1W2+b2`, `A2=max(0,Z2)`, `Z3=A2W3+b3`. Intermediate dimensions are checked from the architecture after every operation. |
| Stable softmax | Implemented directly as `shifted_z = z - max(z)` and `P_i = exp(z_i-max(z))/sum_j exp(z_j-max(z))`, independently per row. It is generic over class width. Values `[1000,1001,1002]`, very negative values, equal logits, multiple rows, and shift invariance all passed finite/sum validation. |
| Prediction rule and tie behavior | `numpy.argmax` selects the highest softmax column. Class names are loaded only from `label_map_v1.json`. Ties deterministically use the first maximal index, therefore the lowest tied canonical ID; no random tie breaking occurs. Every result contains `predicted_class_id`, canonical name, `top_softmax_score`, all label scores, architecture version, `trained: false`, and an untrained-score warning. |
| Forward cache | An optional cache stores copies of the network input plus each layer input, pre-activation, output, name, and activation for future Phase 8 mathematics. It remains separate from normal prediction results. No derivative, gradient, or backward method exists. |
| Diagnostic seed and batch | Independent ephemeral network initialized with He normal from seed `260816`. Smoke batch: first five rows of Phase 4 `X_train` only; shape `(5,40)`. Training labels were never opened. Locked test was not used. |
| Forward diagnostic | Logits `(5,7)` and probabilities `(5,7)` were finite; NaN counts 0/0 and infinity counts 0/0. Minimum probability `0.03818977848729873`; maximum probability `0.35636980747919644`; maximum row-sum error `1.1102230246251565e-16`. These are numerical diagnostics, not performance or calibrated confidence. |
| Manual fixture | Tiny `2 -> 2 -> 2` network: `X=[[1,2]]`; `W1=[[1,-2],[1,-1]]`, `b1=[0,0]`; expected/actual `Z1=[[3,-4]]`, `A1=[[3,0]]`; `W2=[[1,2],[-1,1]]`, `b2=[0.5,-0.5]`; expected/actual logits `[[3.5,5.5]]`; expected/actual softmax `[[0.11920292202211755,0.8807970779778823]]`. |
| Reproducibility | Same architecture + seed `260816` + input produced exactly identical logits, probabilities, and prediction result objects. Seed `260817` produced different logits. No Phase 6 diagnostic parameter was loaded or reused. |
| Immutability | Copies of every W and b matched after forward; the input matrix also matched exactly. Source safeguards reject in-place assignments targeting weights/biases in Phase 7 modules. Diagnostic fields `weights_unchanged`, `biases_unchanged`, `parameters_unchanged`, and `input_unchanged` are all true. |
| Real processed-data smoke test | The first five `X_train` rows completed forward propagation with finite `(5,7)` logits and probability rows summing to one. No `y_train`, validation, or locked-test label/output was inspected; no correctness or performance claim was calculated. |
| Files created | `src/neural_network/softmax.py`, `forward.py`, `prediction.py`, and `network.py`; `metrics/neural_forward_v1_diagnostic.json`; `docs/NEURAL_NETWORK_FORWARD_PROPAGATION.md`; `tests/test_phase7_forward_propagation.py`. |
| Files modified | Neural `exceptions.py`, `diagnostics.py`, and `__init__.py`; `config/neural_architecture_v1.json`; `self_ai/README.md`, `src/README.md`, `config/README.md`, and the dependency comment; lifecycle-aware artifact/status tests in Phase 3, Phase 4, and Phase 6; this research log. No main MedForensics application code changed. |
| Tests | Fresh focused results: Phase 1 `8 passed in 0.20s`; Phase 2 `12 passed in 0.18s`; Phase 3 `15 passed in 2.11s`; Phase 4 `15 passed in 0.42s`; Phase 5 `51 passed in 0.27s`; Phase 6 `86 passed in 0.53s`; final Phase 7 `75 passed in 0.51s`; complete self-AI `262 passed in 4.30s`; main MedForensics `271 passed in 400.53s (0:06:40)`. `pip check` reported no broken requirements. Every final pytest run had 0 failures and no warnings reported. |
| Errors encountered | (1) The first Phase 7 test run passed 73 checks but a source immutability test falsely treated a local shape-trace counter increment as a parameter update. (2) The evolved Phase 6 README safeguard expected its old exact “has not been trained” phrase. (3) Phase 3 and Phase 4 historical safeguards rejected any filename containing “prediction,” including the newly authorized source module and bytecode. No Dense, ReLU, softmax, forward, prediction, reproducibility, or immutability calculation failed. |
| Root causes | The first assertion scanned every augmented assignment instead of assignments to parameter attributes. The remaining safeguards encoded earlier lifecycle wording/file absence rather than the lasting prohibition on trained state and serialized prediction artifacts. |
| Fixes | Restricted the in-place-update scan to `.weights`/`.biases`; updated the Phase 6 README assertion to the current explicit no-training language; allowed `.py`/`.pyc` prediction implementation files while continuing to reject serialized prediction outputs. |
| Why fixes mattered | The tests now distinguish authorized Phase 7 source and harmless local counters from prohibited parameter mutation, persisted predictions, trained artifacts, or weakened training boundaries. All earlier mathematical, data, and artifact protections remain active. |
| Limitations | Parameters are random and outputs have no learned forensic meaning. Softmax is not calibrated confidence. The dataset remains synthetic and templated. The network has no loss, derivatives, gradients, backpropagation, optimizer, parameter updates, training loop, trained weights, checkpoint, performance metric, external validation, runtime integration, or real-world forensic validity. |
| Lessons learned | Stable softmax can be verified independently with extreme and shift-invariant fixtures; architecture-driven iteration enables both canonical and tiny manual networks; canonical label loading prevents duplicated class truth; lifecycle tests must protect prohibited artifacts without blocking authorized source evolution. |
| Next phase | Stop. Phase 8 may implement loss and backpropagation mathematics plus numerical gradient checking only after explicit authorization. No training belongs to Phase 8 or this phase. |

### Phase 7 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Baseline weights reused: NO

Complete forward propagation implemented: YES
Stable softmax implemented by us: YES
Prediction mapping implemented: YES

Loss implemented for MFAI: NO
Backpropagation implemented: NO
Optimizer implemented: NO
MFAI training performed: NO
Trained MFAI weights generated: NO
Locked test performance evaluated: NO
```

### Final Phase 7 test record

- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase1_structure.py` — `8 passed in 0.20s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase2_dataset_spec.py` — `12 passed in 0.18s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase3_dataset_generator.py` — `15 passed in 2.11s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase4_preprocessing.py` — `15 passed in 0.42s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase5_baselines.py` — `51 passed in 0.27s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase6_neural_foundation.py` — `86 passed in 0.53s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests\test_phase7_forward_propagation.py` — `75 passed in 0.51s`.
- `.venv\Scripts\python.exe -m pytest -q self_ai\tests` — `262 passed in 4.30s`.
- `.venv\Scripts\python.exe -m pytest -q tests` — `271 passed in 400.53s (0:06:40)`.
- `.venv\Scripts\python.exe -m pip check` — no broken requirements found.
- Every final pytest run had 0 failures; no warnings were reported.
- No main MedForensics application code changed.

```text
PHASE 7 STATUS: PASS
```

## Entry: Phase 8 — From-Scratch Cross-Entropy and Complete Backpropagation

| Field | Record |
|---|---|
| Date | 2026-08-17 (Asia/Calcutta) |
| Phase | Phase 8 of 16 |
| Objective | Implement and verify transparent one-hot targets, mean categorical cross-entropy, the combined softmax/cross-entropy derivative, Dense and ReLU backward primitives, complete three-layer MFAI-Core backpropagation, finite-difference gradient checking, gradient containers, reproducibility, and immutability without applying a gradient or training the neural network. |
| Phase 7 gate status | `PHASE 7 STATUS: PASS` was confirmed at the end of the preceding research entry. A fresh Phase 7 gate passed 75/75. The canonical processed matrix and frozen baseline hashes matched their declarations, and the MFAI model/checkpoint locations remained empty. |
| Files inspected | Contributor instructions; complete Phase 8 specification; Phase 1–7 research, policy, mathematical, preprocessing, baseline, architecture, and forward documentation; the full neural package and earlier tests; canonical architecture/feature/label contracts; processed TRAIN artifact; frozen matrix/baseline manifests and hashes; dependency declaration; empty neural model/checkpoint locations; main test boundary. |
| One-hot target design | Canonical integer IDs are validated as a non-empty one-dimensional integer vector in `[0,C-1]`. A local NumPy `float64` matrix is initialized to zero and exactly one indexed class per row is set to 1. No sklearn encoder is used. |
| Cross-entropy equation | `L = -(1/N) sum_i log(P[i,y_i])`. The function requires finite, two-dimensional, normalized probability rows and matching canonical targets, and returns one finite Python scalar. Manual fixture `[[0.8,0.2],[0.25,0.75]]` with labels `[0,1]` gives approximately `0.2554128119`. |
| Epsilon policy | Fixed `epsilon = 1e-12`. Only selected correct-class probabilities are clipped to `[epsilon,1]` for logarithm evaluation. The analytical output derivative uses the original valid probabilities. |
| Combined softmax/cross-entropy derivative | Implemented directly as `dZ3 = (P-Y)/N`, respecting coupled softmax classes. Numerical logit perturbation independently matches this expression. The batch average occurs exactly here. |
| Dense backward equations | For `Z=XW+b`: `dW=X.T@dZ`, `db=sum(dZ,axis=0)`, and `dX=dZ@W.T`. Dense backward does not divide by `N` again. |
| ReLU derivative | `dZ=dA*(Z>0)`. Negative and zero pre-activations block the gradient; positive values pass it. The selected derivative at exactly zero is 0. |
| Complete chain-rule path | `dZ3 -> dW3/db3/dA2 -> dZ2 -> dW2/db2/dA1 -> dZ1 -> dW1/db1/dX`. The implementation reverses validated architecture/cache entries and returns named, directly inspectable `float64` NumPy gradients. |
| Canonical gradient shapes | `dW1 (40,32)`, `db1 (32,)`; `dW2 (32,16)`, `db2 (16,)`; `dW3 (16,7)`, `db3 (7,)`; `dX (N,40)`. Every shape equals its source parameter/input shape and all values are finite. |
| Diagnostic architecture | Deterministic `3 -> 4 -> ReLU -> 3 -> ReLU -> 2 -> softmax` network; seed `260817`; three fixed input rows; labels `[0,1,0]`; loss `0.9290830395474994`. |
| Finite-difference policy | Central difference `[L(theta+epsilon)-L(theta-epsilon)]/(2*epsilon)` with epsilon `1e-5`. Two highest-magnitude representative elements from each of `W1,b1,W2,b2,W3,b3` are checked. Relative error is `|a-n|/max(1e-12,|a|+|n|)` and must be `< 1e-5`. The loss-only numerical path is independent of analytical backward. |
| Gradient-check results | 12/12 selected values passed. Maximum absolute error `2.261224540944795e-11`; maximum relative error `5.2623507172499466e-11`; tolerance `1e-5`; PASS. Temporary perturbations are restored in `finally`. |
| ReLU boundary handling | The checker rejects a fixture if any hidden `|Z| <= 10*epsilon = 1e-4`, rather than reporting a false failure at ReLU's kink. The selected fixture's minimum hidden absolute pre-activation was `0.1751220559618726`. A deliberate all-zero fixture was correctly rejected. |
| Reproducibility result | Identical architecture, seed `260817`, inputs, and targets produced exactly identical probabilities, scalar loss, `dW1/db1`, `dW2/db2`, `dW3/db3`, and `dX`. |
| Directional sanity result | Temporary-copy step `1e-4`: negative-gradient loss `0.9288547030205571` < base `0.9290830395474994` < positive-gradient loss `0.9293114466954201`. PASS. No temporary parameter was saved. |
| Real training-batch smoke test | First eight rows of the Phase 4 processed TRAIN matrix only: X shape `(8,40)`, y shape `(8,)`, loss `2.5551035918993357`; forward and backward completed; every canonical gradient was finite and shape-valid. No accuracy or other performance metric was calculated. Validation and locked-test labels were not opened. |
| Immutability | Every toy `W1/b1`, `W2/b2`, and `W3/b3` matched its copy after analytical backward, finite differences, and the directional diagnostic. Toy input and label arrays also matched exactly. Parameters changed during backward: NO; input changed: NO; labels changed: NO. |
| Artifacts | Added `docs/BACKPROPAGATION_MATHEMATICS.md` and `metrics/backpropagation_v1_diagnostic.json`. The diagnostic stores equations/policies, actual errors, representative values, canonical smoke shapes/loss, reproducibility, immutability, and explicit no-training flags; it contains no weights or performance metrics. |
| Tests | Fresh phase gates: Phase 1 `8 passed in 0.28s`; Phase 2 `12 passed in 0.26s`; Phase 3 `15 passed in 2.34s`; Phase 4 `15 passed in 0.49s`; Phase 5 `51 passed in 0.32s`; Phase 6 `86 passed in 0.62s`; Phase 7 `75 passed in 0.47s`. Phase 8 pre-log acceptance: `107 passed, 1 deselected in 0.44s`; the deselected check was only the research-entry completion assertion. Main MedForensics: `271 passed in 366.62s (0:06:06)`. Final focused and complete self-AI results are recorded below. |
| Errors encountered | (1) During code review, the first private finite-difference loss helper called the combined loss-and-backward convenience function. Its returned scalar was correct, but that unnecessarily coupled the numerical diagnostic to the analytical path. (2) A combined documentation patch failed cleanly because older README text stores mojibake Unicode punctuation that did not match patch context. No mathematical calculation or test failed. |
| Root causes | The first helper reused a convenient public result instead of the narrow forward/loss path. The documentation mismatch came from historical text encoding, not content or model logic. |
| Fixes | Replaced the numerical helper with direct `network.forward` plus categorical cross-entropy, keeping finite differences independent. Applied documentation changes in smaller patches anchored on stable text and preserved the earlier Phase 7 status as an explicitly historical milestone. |
| Why fixes mattered | Gradient checking now validates backward mathematics through a genuinely separate loss evaluation path, and documentation accurately presents Phase 8 without corrupting historical records. |
| Limitations | Gradients are mathematically verified but never applied. Parameters remain random and have no learned forensic meaning. No optimizer, training loop, trained artifact, validation metric, locked-test metric, calibration, external validation, clinical validity, forensic proof, runtime integration, or real-world generalization is established. Dataset v1 remains synthetic and templated. |
| Lessons learned | Combining softmax and cross-entropy gives a simple, correctly averaged output derivative; one averaging point prevents scaling errors; cached pre-activations are essential for ReLU's derivative; independent finite differences and directional checks provide complementary evidence; explicit kink rejection prevents misleading numerical results. |
| Next phase | Stop. Phase 9 may implement the training engine and first real neural-network parameter updates only after explicit authorization. No Phase 9 work was started. |

### Phase 8 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Baseline weights reused: NO

Cross-entropy implemented by us: YES
ReLU derivative implemented by us: YES
Dense backward implemented by us: YES
Complete MFAI backpropagation implemented: YES
Numerical gradient checking implemented: YES

Optimizer implemented: NO
Parameter updates implemented for training: NO
MFAI training performed: NO
Trained MFAI weights generated: NO
MFAI checkpoint generated: NO
Locked test performance evaluated: NO
```

### Final Phase 8 test record

- Phase 1 — `8 passed in 0.28s`.
- Phase 2 — `12 passed in 0.26s`.
- Phase 3 — `15 passed in 2.34s`.
- Phase 4 — `15 passed in 0.49s`.
- Phase 5 — `51 passed in 0.32s`.
- Phase 6 — `86 passed in 0.62s`.
- Phase 7 — `75 passed in 0.47s`.
- Phase 8 — `108 passed in 0.52s`.
- Complete `self_ai/tests` — `370 passed in 3.57s`.
- Main MedForensics `tests` — `271 passed in 366.62s (0:06:06)`.
- Every completed pytest run had 0 failures and no warnings reported.
- No main MedForensics application code changed.

```text
PHASE 8 STATUS: PASS
```

## Entry: Phase 9 — From-Scratch Training Engine and First Real MFAI-Core Training

| Field | Record |
|---|---|
| Date | 2026-08-17 (Asia/Calcutta) |
| Phase | Phase 9 of 16 |
| Objective | Implement our own strict, deterministic mini-batch training engine around the verified Phase 7/8 network mathematics; perform the first real MFAI-Core parameter updates; monitor VALIDATION; restore the best checkpoint; serialize a candidate; and prove an identical second run without opening the locked test artifact. |
| Phase 8 gate result | PASS. `PHASE 8 STATUS: PASS` was found in the preceding research entry and a fresh entry-gate run passed 108/108. All frozen processed-data and baseline hashes matched before Phase 9 implementation. Initial `models/` and `checkpoints/` artifact counts were zero. |
| Processed-data hashes | TRAIN matrix `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`; VALIDATION matrix `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`; locked-test matrix (hash verification only, never opened by training) `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524`; preprocessing state `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; feature order `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`; processed manifest `8175c73eae197d63ac940102015df978ec74f2b6ae37ea2a0c4bf7390536e601`. |
| Architecture | MFAI-Core Event Classifier v1.0.0: `40 -> Dense(32) -> ReLU -> Dense(16) -> ReLU -> Dense(7 logits) -> stable softmax`; 1,904 weights + 55 biases = 1,959 trainable parameters; NumPy `float64`. |
| Initialization | Locally implemented He normal, `W ~ Normal(0, sqrt(2/fan_in))`, zero biases. Initialization seed `260816`. Initial parameter SHA-256 `1021d39831e4dcc7d2af1b6bfda2a48855d5aaff429abdf94a218f5242909078`. No file or baseline parameter was loaded into initialization. |
| Fixed training configuration | Written before real training to `config/training_config_v1.json`; SHA-256 `59abb48ef2c9d8bcb9d0f8c65249eddef0e5b0679c5acf2b5809a03b2124fcf9`. Shuffle seed `260816`; batch size `64`; learning rate `0.05`; maximum epochs `300`; patience `30`; minimum delta `1e-5`; selection metric lower VALIDATION loss; gradient clipping disabled. The configuration was not changed in response to results. |
| Deterministic shuffling | Epoch `e` uses `numpy.random.default_rng(260816 + e - 1).permutation(9850)`. All aligned TRAIN rows appear exactly once per epoch; 154 batches are produced and the final batch contains 58 rows. Repeated epoch/order results were identical. |
| Exact update equation | For every layer, `W_new = W_old - 0.05*dW` and `b_new = b_old - 0.05*db`. New arrays are validated before assignment; gradients remain unchanged. No clipping, momentum, adaptive optimizer, or framework optimizer is used. |
| Single-step gate | On the first 64 canonical TRAIN rows with seed `260816`, one ephemeral update reduced loss from `2.7800528000751168` to `1.9231192990791131`. Gradients and parameters were finite. Temporary parameters were not serialized. |
| Training execution | Exact command: `.\.venv\Scripts\python.exe -m self_ai.src.training.trainer --config self_ai/config/training_config_v1.json`. TRAIN samples `9,850`; VALIDATION samples `2,090`; 154 batches/epoch. Actual epochs completed `282`; best epoch `252`; stopping epoch `282`; stopped due to patience YES; best checkpoint restored YES. First run duration recorded as `40.52270279999357` seconds; reproduction duration `39.59008759999415` seconds. |
| Loss and metric history | Initial full TRAIN/VALIDATION losses: `2.0981728338501924` / `2.145433933319256`. Epoch 1 losses: `0.12298026443189253` / `0.12403793584408485`; TRAIN/VALIDATION accuracies `0.9895431472081219` / `0.991866028708134`; validation macro-F1 `0.992823345742317`. Validation macro-F1 reached `1.0` at epoch 5. The selected epoch-252 losses were `5.890820155309138e-05` / `6.672033095699426e-05`; both accuracies and validation macro-F1 were `1.0`. The raw epoch-282 validation loss was lower (`5.85478129949501e-05`) but did not exceed the fixed absolute `1e-5` minimum-delta threshold relative to the stored best, so it was not selected. |
| Restored TRAIN metrics | Loss `5.890820155309138e-05`; accuracy `1.0`; macro precision `1.0`; macro recall `1.0`; macro F1 `1.0`; weighted F1 `1.0`. |
| Restored VALIDATION metrics | Loss `6.672033095699426e-05`; accuracy `1.0`; macro precision `1.0`; macro recall `1.0`; macro F1 `1.0`; weighted F1 `1.0`. Every canonical class had precision/recall/F1 `1.0`; supports were `405, 275, 275, 265, 300, 275, 295`; the complete 7x7 confusion matrix was diagonal. No test metric was calculated. |
| Baseline comparison | VALIDATION only. Majority: accuracy `0.1937799043062201`, macro precision `0.02768284347231716`, macro recall `0.14285714285714285`, macro F1 `0.04637847122817063`, weighted F1 `0.06291051001524582`. Linear softmax: accuracy `0.9904306220095693`, macro precision `0.9904242161081067`, macro recall `0.9929453262786596`, macro F1 `0.9915081924347915`, weighted F1 `0.9903975855264903`. MFAI candidate: `1.0` on all five. Baseline weights were never opened by the training engine. |
| Weight-change evidence | Trained/restored parameter SHA-256 `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`, different from initialization. Weight change norms: `||delta W1||=4.2004771265980825`, `||delta W2||=3.343250552669015`, `||delta W3||=3.030573975104164`. Bias norms: `1.0832912079171073`, `0.6003868236470895`, `0.3766263175207489`. Every norm is non-zero. |
| Gradient monitoring and numerical safety | Maximum epoch-mean combined gradient norm `0.6485708881539983`; maximum observed batch gradient norm `1.2739730426191456`. All gradients and parameters remained finite. No numerical issue, NaN, infinity, divergence, clipping, or invalid state occurred. |
| Early-stopping interpretation | Loss decreased smoothly and TRAIN/VALIDATION accuracy and macro-F1 moved together; no train/validation divergence was observed. Stopping reflects the predeclared absolute minimum-delta rule as improvements became smaller, not increasing validation loss. Perfect synthetic validation performance is treated as a shortcut-risk warning rather than a generalization claim. |
| Checkpoint hashes | `checkpoints/phase9/best_checkpoint.npz`: `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`; `best_checkpoint_metadata.json`: `11f3ffe401c37570c086d6249303531be9de0f86b96c5035083c3b3438751b84`. Loading verifies parameter hash, architecture version, training-config hash, array names/shapes/dtypes/finiteness, and uses `allow_pickle=False`. |
| Candidate artifact hashes | `weights.npz` `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`; `model_config.json` `e57eec6a261fb34f6df1b0e6dbd6278793a00ebd0ecd9c13271dcf4a01c9f11b`; `training_manifest.json` `94ce2337b3eef9b04b1b84a0c352c9ac95361d8c5142e4bfbc2c1073bd346e38`; `training_history.json` `a1eccd498e9d8123ee911875457dfeece60edc7533ac2f346e8fe1b79a7b31dd`; `validation_metrics.json` `377272e3459e2264637cdf99a9321de828ad63e87c94578a625e05ae7abfd1c9`; `README.md` `e0222e5f35a29b9804714cae15d6d53bee2609961ad406462cb321c44cd352c9`. `artifact_hashes.json` declares and verifies the six non-circular entries. |
| Reproducibility result | PASS. The second identical run exactly reproduced initial parameters, every epoch batch order, complete epoch history, best epoch, stopping epoch, final/restored weights, VALIDATION predictions, VALIDATION metrics, weight artifact hash, history artifact hash, and metric artifact hash. Reproduction weights/history/metrics were retained under `experiments/phase9/`. |
| Files created | `config/training_config_v1.json`; eleven files under `src/training/` (`__init__.py`, `exceptions.py`, `training_config.py`, `validators.py`, `batching.py`, `optimizer.py`, `early_stopping.py`, `history.py`, `checkpoint.py`, `artifact_io.py`, `trainer.py`); `tests/test_phase9_training.py`; `docs/MFAI_FIRST_TRAINING_REPORT_V1.md`; `experiments/phase9/initial_parameters.npz`, reproducibility weights/history/validation metrics; `checkpoints/phase9/best_checkpoint.npz` and metadata; seven files in `models/model_v1_candidate/`; three PNG plots plus `metrics/training_v1/training_summary_v1.json`. A local Matplotlib cache file is isolated under the Phase 9 metrics directory. |
| Files modified | `config/neural_architecture_v1.json`; `self_ai/README.md`; `src/README.md`; `config/README.md`; `requirements.txt` comment; cumulative lifecycle safeguards in Phase 1–8 test files; this research log. No main MedForensics application code, evidence parser, integrity logic, normalized-event contract, deterministic finding, report, Flask route, UI, database, migration, RBAC, authentication, or external-AI provider code changed. |
| Errors encountered | (1) During immediate review of the first trainer patch, a nonexistent checkpoint import was found and removed before tests. (2) The first pre-training Phase 9 unit gate passed 80 but had one false failure because a compliance source scan interpreted required documentation text saying no pretrained model was used as prohibited code. (3) The first long-running command's terminal session became unavailable after the reproducibility files appeared, before candidate publication could be confirmed; no numerical exception was captured. (4) Two multi-file documentation patches failed atomically because historical README/requirements punctuation had mixed encoding. (5) The first post-training Phase 6/7/8 regression run had one README assertion failure in each suite because the safeguards still expected present-tense untrained wording. |
| Root causes | (1) A stale draft import path. (2) The source scan used an over-broad natural-language token instead of an executable API token. (3) Execution-session telemetry was lost during context compaction; this was operational, not a detected training calculation error. (4) Patch context did not byte-match legacy mojibake punctuation. (5) Historical tests encoded a prior lifecycle state as the current README state. |
| Fixes | (1) Removed the invalid import before any test/training execution. (2) Narrowed the scan to the executable-style `load_pretrained` term; the pre-training gate then passed 81 with nine artifact-dependent tests deselected. (3) Re-executed the exact same frozen command/configuration and captured a successful result; no hyperparameter changed. (4) Used encoding-safe, atomic file-specific patches and preserved historical content. (5) Evolved lifecycle assertions to require explicitly historical Phase 6/7/8 wording while requiring the one authorized Phase 9 candidate/checkpoint; fresh Phase 6/7/8 runs then passed 86/75/108. |
| Why fixes mattered | The import correction made the package loadable; the compliance check now detects code rather than truthful prose; the rerun preserves scientific selection because configuration and seeds were unchanged; documentation updates no longer risk encoding corruption; and cumulative tests protect lasting isolation/provenance rules without falsely prohibiting the authorized training milestone. |
| Tests | Fresh post-artifact results: Phase 1 `8 passed in 0.25s`; Phase 2 `12 passed in 0.26s`; Phase 3 `15 passed in 1.90s`; Phase 4 `15 passed in 0.36s`; Phase 5 `51 passed in 0.34s`; corrected Phase 6 `86 passed in 0.56s`; corrected Phase 7 `75 passed in 0.48s`; corrected Phase 8 `108 passed in 0.56s`; final Phase 9 `90 passed in 0.91s`; final complete self-AI `460 passed in 4.16s`; main MedForensics `271 passed in 366.51s (0:06:06)`; `pip check` reported no broken requirements. No final run reported a warning or failure. |
| Limitations | Dataset v1 is synthetic and templated with known feature-label shortcut risk. One architecture and one predeclared configuration were used; there was no tuning. Perfect internal validation does not establish real-hospital validity, clinical safety, forensic proof, calibration, legal truth, or production readiness. The locked test is unevaluated. Softmax is not automatically calibrated. The candidate is not released or integrated. |
| Lessons learned | A verified gradient is not learning until a controlled update exists; deterministic batch-order hashing makes data order auditable; atomic parameter/checkpoint validation prevents partial state; validation-only early stopping preserves the test boundary; absolute minimum-delta semantics must be explained when raw loss keeps decreasing; extreme synthetic scores demand stronger scientific skepticism, not stronger claims. |
| Next phase | STOP. Do not begin Phase 10 evaluation or Phase 11 hyperparameter experiments without explicit authorization. |

### Phase 9 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Baseline weights reused: NO

Our gradient descent implemented: YES
Our mini-batch training implemented: YES
Our epoch loop implemented: YES
Our early stopping implemented: YES
Our checkpointing implemented: YES

MFAI neural training performed: YES
Trained MFAI candidate weights generated: YES

Locked test performance evaluated: NO
Locked test used for training: NO
Locked test used for tuning: NO
```

```text
PHASE 9 STATUS: PASS
```

## Entry: Phase 10 — Scientific Validation Evaluation and Error Analysis

| Field | Record |
|---|---|
| Date | 2026-08-17 (Asia/Calcutta) |
| Phase | Phase 10 of 16 |
| Objective | Evaluate the frozen Phase 9 candidate scientifically on TRAIN and VALIDATION only; independently verify metrics; analyze every class, confusion/error categories, softmax confidence, calibration bins/ECE, prediction margins, explicit hard negatives, operational subgroups, shortcut subsets, frozen baselines, and reproducibility without training, tuning, calibration fitting, parameter updates, architecture changes, or locked-test inference. |
| Phase 9 gate | PASS. The preceding entry ends `PHASE 9 STATUS: PASS`; a fresh gate passed 90/90. The candidate hash manifest, architecture/feature/label contracts, trained flag, and locked-test declarations validated before inference. |
| Candidate integrity | Candidate `1.0.0-phase9-candidate`; architecture `40 -> 32 -> 16 -> 7`; weight SHA-256 before evaluation `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`. All six parameter arrays loaded with `allow_pickle=False`, correct names/shapes/dtypes, and finite values. |
| Data integrity | TRAIN SHA-256 `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`; VALIDATION SHA-256 `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`; source validation JSONL hash matched the frozen processed manifest; shapes `(9850,40)` and `(2090,40)`; aligned identifiers; finite float64 features; canonical integer labels. The locked final matrix was not opened. |
| Frozen evaluation config | `config/evaluation_config_v1.json`, SHA-256 `f73934a496198d3067f4cd15d0b47a76916ed76b14d57809218b7aefc8c10399`, written before primary analysis. Fixed confidence bins `[0,.5), [.5,.6), [.6,.7), [.7,.8), [.8,.9), [.9,1]`; top-error/low-correct counts 10; low-margin threshold 0.1; metric tolerance `1e-12`; F1 unchanged tolerance `0.005`; subgroup minimum 30. It explicitly prohibits training, updates, and final-test evaluation. |
| Recomputed TRAIN metrics | Loss `5.890820155309138e-05`; accuracy, macro precision, macro recall, macro F1, and weighted F1 all `1.0`. |
| Recomputed VALIDATION metrics | Loss `6.672033095699426e-05`; accuracy, macro precision, macro recall, macro F1, and weighted F1 all `1.0`. The 7x7 confusion matrix was diagonal with supports `405,275,275,265,300,275,295`. Every class had TP equal to support, FP/FN 0, TN equal to total minus support, precision/recall/F1 1.0, and FPR/FNR 0.0. All seven classes tie as strongest and weakest on the three rates; no unique “best” class is claimed. |
| Phase 9 metric consistency | MATCH YES. TRAIN and VALIDATION losses, overall metrics, confusion matrices, and per-class F1 values matched stored Phase 9 artifacts exactly; maximum absolute difference `0.0` within tolerance `1e-12`. |
| Confusion and error analysis | Off-diagonal pairs: none. Total validation errors 0; error rate 0.0; NORMAL→suspicious 0; suspicious→NORMAL 0; suspicious→wrong-suspicious 0. Every suspicious class had FN count/rate 0, no wrong destination, and predicted-NORMAL count 0. All 405 NORMAL examples were correct; suspicious false alarms 0. No representative/high-confidence error could truthfully be listed. |
| Hard negatives | Synthetic provenance identified 185 explicit `hard_negative` validation records, used offline only and never injected into X. All were correctly classified NORMAL. Counts/false positives by event-action subtype: alert validation 25/0; bulk file change 24/0; bulk record view 29/0; config change 20/0; connection blocked 19/0; isolated login failed 17/0; scheduled restart 29/0; service unavailable 22/0. Every subtype false-positive rate was 0.0%. |
| Confidence and margins | Correct top-score mean `0.9999333030161729`, median `0.9999738137950862`; incorrect mean/median unavailable because there were zero errors. Overall minimum `0.9947681387393175`, maximum `0.9999999999944185`. Correct margin mean `0.9998845748846734`, median `0.9999580968174069`; incorrect margins unavailable. No margin was below 0.1. These are softmax scores, not automatically calibrated probabilities. |
| Calibration diagnostic | The first five frozen bins were empty; all 2,090 samples fell in `[0.9,1.0]`, with mean score `0.9999333030161729`, empirical accuracy `1.0`, and gap/ECE `6.669698382710809e-05`. No temperature scaling, Platt scaling, isotonic regression, or other calibration fitting occurred. |
| Baseline comparison | VALIDATION only; frozen baselines were hash-verified and not retrained or modified. Majority accuracy/macro precision/macro recall/macro F1/weighted F1: `0.1937799043062201 / 0.02768284347231716 / 0.14285714285714285 / 0.04637847122817063 / 0.06291051001524582`. Linear: `0.9904306220095693 / 0.9904242161081067 / 0.9929453262786596 / 0.9915081924347915 / 0.9903975855264903`. MFAI-Core: all five `1.0`. MFAI F1 improved over linear for NORMAL `+0.025316455696202556`, AUTHENTICATION `+0.012567324955116588`, and AVAILABILITY `+0.021558872305141086`; the other four classes were exactly unchanged. |
| Linear agreement | Agreement 2,070/2,090 (`99.04306220095694%`); disagreement 20. MFAI correct/linear wrong 20; linear correct/MFAI wrong 0; both wrong differently 0. The linear errors were 20 NORMAL records mapped to authentication or availability, while MFAI classified them correctly. |
| Train-validation gap | Accuracy gap `train - validation = 0.0`; macro-F1 gap `0.0`; loss gap `validation - train = 7.812129403902875e-06`. This shows no visible classification divergence on the internal synthetic partitions, not proof of external generalization. |
| Operational subgroups | After-hours 601 and normal-hours 1,489; weekend 666 and weekday 1,424; private-IP 1,449 and non-private/absent-IP 641; scheduled-authorized 238 and not-scheduled-authorized 1,852. Every subset had accuracy 1.0 and error rate 0.0. Seven-class macro F1 is lower for subsets missing canonical classes and is explicitly accompanied by class-coverage warnings. These are operational subsets, not human demographic groups. |
| Shortcut-risk observations | For seven predeclared class-associated indicators, both absent and present validation subsets had accuracy 1.0 and error rate 0.0. Lower macro-F1 values in narrow present subsets reflect absent true classes under fixed seven-class averaging, not observed errors. This is descriptive only: no causal importance or robustness is claimed, and perfect internal results heighten concern about synthetic templates/shortcuts. |
| Feature error audit | All 40 approved inputs received validation descriptive summaries. Since there were no errors, correct means are populated and incorrect means are null; binary feature=0/1 error rates are 0 where supported. No SHAP, LIME, feature-importance model, or causal claim was used. |
| Reproducibility | PASS. A second independent load/inference/analysis with the same frozen config reproduced predictions and probabilities exactly, plus identical metrics, confusion matrix, confidence bins, error taxonomy, and baseline comparison. Deterministic ordering was used. |
| Immutability | Weight SHA-256 after evaluation `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`, identical to before. In-memory snapshots of W1/b1/W2/b2/W3/b3 also matched exactly. Candidate parameters changed: NO. Baseline parameters changed: NO. |
| Artifacts | Added the modular `src/evaluation/` package, frozen config, `tests/test_phase10_evaluation.py`, `docs/MFAI_VALIDATION_EVALUATION_REPORT_V1.md`, 14 deterministic JSON analysis files, `evaluation_manifest.json`, and six analytical PNGs under `metrics/evaluation_v1/`. The manifest records hashes for every non-manifest evaluation artifact and intentionally excludes its own circular hash. |
| Errors encountered | (1) The first pre-artifact Phase 10 gate failed because fixed-bin interval pairs used `zip(..., strict=True)` with an edge list and its one-element-short shifted copy. (2) The first complete evaluation emitted a module-entry warning because `evaluation/__init__.py` eagerly imported the same module being run, plus one Matplotlib tight-layout warning for the zero-error boxplot. (3) Initial Phase 3/4 regressions each had one lifecycle safeguard failure because the optional aggregate plot name `prediction_margin_distribution.png` matched their filename scan for serialized prediction artifacts. A multi-file README patch also failed atomically when historical mojibake punctuation did not match patch context; it changed no file. |
| Root causes | (1) Strict pairing was inappropriate for adjacent edges. (2) Eager package import duplicated module loading and the plot layout could not satisfy the automatic margins for the zero-error annotation. (3) A diagnostic histogram name contained the token protected by an older artifact safeguard although it stored no per-sample predictions. The documentation failure was text-encoding context only. |
| Fixes | (1) Used ordinary adjacent-edge zip and reran the gate: 77 passed, 27 artifact/log checks deselected. (2) Made the package initializer non-eager and used explicit subplot margins; the exact evaluation command then ran with no warning. (3) Renamed the aggregate plot to `validation_margin_distribution.png`, removed the obsolete regenerable PNG after resolving its exact in-scope path, regenerated all artifact hashes, and reran Phase 3/4 successfully. README edits were applied through smaller encoding-safe patches. |
| Why fixes mattered | Confidence-bin coverage is now mathematically valid; command execution and plots are warning-free; earlier artifact safeguards remain strict without mistaking an aggregate diagnostic for serialized predictions; documentation changes preserve historical content. No hyperparameter, dataset, feature, label, architecture, model weight, or result was changed in response. |
| Limitations | Dataset v1 is synthetic and templated with limited scenario families and known shortcut risk. Only one trained architecture/configuration has been evaluated. Perfect internal performance supplies no error examples and can conceal distribution-shift failures. Softmax is not automatically calibrated. Validation analysis can influence future work, so the final test remains locked. The output is investigator assistance only and supports no clinical, patient-safety, legal, forensic-proof, or real-world validity conclusion. |
| Lessons learned | A scientific evaluation should independently recompute rather than trust stored metrics; a zero-error result still requires explicit empty-case handling; confidence can be diagnostically imperfect even when accuracy is perfect; subset macro averages require class-coverage context; provenance is valuable for offline hard-negative analysis only; extreme synthetic performance is a reason for skepticism, not stronger claims. |
| Tests | Fresh individual gates: Phase 1 `8 passed in 0.46s`; Phase 2 `12 passed in 0.43s`; Phase 3 final `15 passed in 2.04s`; Phase 4 final `15 passed in 0.41s`; Phase 5 `51 passed in 0.40s`; Phase 6 `86 passed in 0.72s`; Phase 7 `75 passed in 0.62s`; Phase 8 `108 passed in 0.81s`; Phase 9 `90 passed in 1.36s`; final Phase 10 `104 passed in 2.57s`; final complete self-AI `564 passed in 6.66s`. Phase 10 pre-log artifact acceptance also passed 103 with only the research-log completion check deselected. Main MedForensics: `271 passed in 364.55s (0:06:04)`. `pip check`: no broken requirements. Every final run had 0 failures and no warnings reported. |
| Files modified | `self_ai/README.md`, `self_ai/src/README.md`, `self_ai/config/README.md`, and this research log. No main MedForensics application source, evidence processing, integrity, normalization, findings, reports, database, authentication/RBAC, Flask route, UI, or external-AI provider code changed. Candidate model, checkpoint, baseline, dataset, feature, and label artifacts were not modified. |
| Next phase | STOP. Phase 11 may design a small predefined TRAIN/VALIDATION-only experiment only after explicit authorization. No Phase 11 work was started. |

### Phase 10 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Model retrained in Phase 10: NO
Parameters updated in Phase 10: NO
Model architecture changed: NO

Validation performance evaluated: YES
Validation error analysis performed: YES
Confidence diagnostics performed: YES
Baseline comparison performed: YES

Locked test inference performed: NO
Locked test performance evaluated: NO
Locked test used for tuning: NO
```

```text
PHASE 10 STATUS: PASS
```

## Entry: Phase 11 — Controlled Hyperparameter Experiments and Candidate Promotion

| Field | Record |
|---|---|
| Date | 2026-08-18 (Asia/Calcutta) |
| Phase | Phase 11 of 16 |
| Objective | Preserve A0; freeze a small six-candidate experiment and a validation-only selection policy before execution; train every new candidate from fresh random parameters with our Phase 9 engine; compare complete validation, class, error, hard-negative, confidence, gap, and complexity evidence; reproduce the selected candidate exactly; and promote one optimized research candidate without opening the locked final test. |
| Phase 10 gate | PASS. The preceding entry ends `PHASE 10 STATUS: PASS`; a fresh gate passed 104/104. A0, its manifest, all declared artifact hashes, the frozen data/preprocessing contracts, and the Phase 10 evaluation manifest were verified before any candidate training. |
| Phase 10 findings used | A0 validation loss `6.672033095699426e-05`, accuracy/macro F1 `1.0/1.0`, seven per-class F1 values of `1.0`, zero off-diagonal confusions, zero errors in all three taxonomy categories, all 185 explicit hard negatives correctly classified NORMAL, ECE `6.669698382710809e-05`, accuracy/macro-F1 gaps `0.0/0.0`, and validation-minus-training loss gap `7.812129403902875e-06`. There was no observed class defect or divergence to repair. Phase 11 therefore tested bounded sensitivity and parsimony; it did not claim that tuning was necessary. |
| Reference A0 | Frozen Phase 9 candidate; `40 -> 32 -> 16 -> 7`; 1,959 parameters; learning rate `0.05`; batch size `64`; 282 completed epochs; best epoch 252; validation loss `6.672033095699426e-05`; validation accuracy/macro F1 `1.0/1.0`; weight-file SHA-256 `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`. The same hash was verified after Phase 11: A0 modified NO and retrained NO. |
| Frozen experiment config | `config/phase11_experiments_v1.json`; SHA-256 `4bd54179dfe2c032de59bddb62280d45e444adf1dda0512d4dc04f2cb585b5a3`. It declared A0 plus A1–A6, controlled variables, seed `260816`, maximum 300 epochs, patience 30, minimum delta `1e-5`, and the complete selection rule before new training. No post-hoc candidate was added. |
| Common data/control hashes | TRAIN `7341b1ae7e030ff7f5eab4320ba62de9b2f5e7398d4b1bc4d97b6e61a4aec933`; VALIDATION `bc4e30a601e64939ed33b06343ae622c647f96057651507599319c5a25a58835`; preprocessing state `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; feature order `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`; feature/label/dataset versions `1.0.0`. Every run used the same matrices, row order contracts, labels, preprocessing state, He-normal initialization policy, early-stopping semantics, and Phase 9 trainer. |
| Selection policy | Primary: highest validation macro F1. Practical tolerance: candidates within `0.002` of the maximum are equivalent. Complexity rule: select the fewest parameters in that pool. If parameter counts tie: lower validation loss, then lexicographically stable candidate ID. Accuracy, confidence, and test metrics cannot select a candidate. Repeated VALIDATION use makes it development data; this is why the final test remains locked. |
| Per-class/error/hard-negative findings | Every A0–A6 candidate had validation F1 `1.0` for all seven canonical classes. Every candidate had NORMAL→suspicious `0`, suspicious→NORMAL `0`, suspicious→wrong-suspicious `0`, total errors `0`, and all `185/185` explicit hard negatives correct with zero false positives. Provenance was used offline for analysis only and never as a model input. These perfect synthetic findings heighten template/shortcut concern and do not establish external validity. |
| Complexity result | A0/A1/A2/A5/A6 each used 1,959 parameters; A3 used 3,319; A4 used 1,375. All seven were inside the frozen macro-F1 equivalence pool. Extra capacity did not improve macro F1, so the predeclared parsimony rule selected A4. |
| Selected candidate | A4. Exact reason: all candidates tied at validation macro F1 `1.0` and were within tolerance, and A4 had the fewest parameters (1,375). Validation loss was not needed to break the complexity decision. A0 remained winner: NO. |
| Parameter provenance | A4 initial random parameter-content SHA-256 `9c6e61439bb8c3d6e26230856b58935a0b73fd4d029aee580b613ab7c77c33e3`; trained parameter-content SHA-256 `11df37829501b5e933bbe9822974a5ca61fe21da716845d21f4e08bcb295d44a`; same NO. Weight-file SHA-256 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. No warm start, transfer, A0 parameter load, peer-candidate parameter load, or baseline parameter load occurred. |
| Selected reproducibility | PASS. The independent A4 repeat exactly reproduced the complete 282-epoch history, best epoch 252, stopping epoch 282, weight bytes/hash, validation predictions, and validation metrics excluding nondeterministic wall-clock duration. Primary/repeat deterministic-core SHA-256 values both equal `8519bf12fa50a8845c69867e80e98d5ff21193f29ce198570bb4c0e6cda9f5b2`. The two full `metrics.json` byte hashes differ only because measured training duration is truthfully retained; selection metrics and reproducibility evidence are identical. |
| Promoted model | `MFAI-Core Optimized Candidate v1`; version `1.0.0-phase11-optimized-candidate`; source A4; `40 -> 24 -> 12 -> 7`; 1,375 parameters; production release NO. Weight hash `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`; training-manifest hash `ee271db9afd4c21dc65693bc36eb1595aef869257b16da8651aae9120ff35742`; selection-manifest hash `76cfa4ad2db922f5c580b1c933cb42ed7b0501e37ea956107d269875790e7eab`. The promoted weight bytes match original A4 and the original candidate artifacts remain unchanged. |
| Candidate A1 artifact hashes | `config.json` `3bbd02d422cfa45881db456aae99c62ae3ca2ecf0e7b100e11e0a56efe305487`; `metrics.json` `1a5feac81464d90f16863b5c16ade0236a5a83c14d4451c2314dc9be34cdfc6f`; `reproducibility_core.json` `7543cb469b81f64194bf4e534f821e39977d84fb558adc7a7c128254269ead7e`; `training_history.json` `b0ec0cb587a8ab8de69e61c8f31744b24b2a93590eb198c4f804b07abc236d7d`; `weights.npz` `0d0bf215ecb34da978d90be0becdcd6539b8a93119dff3ca03bf6d561eb21d4a`. |
| Candidate A2 artifact hashes | `config.json` `a749ce25d03b25cbfccfa5d9bcaad876a98ed63bbd4069576d8569a51fe1d068`; `metrics.json` `4c42de1c41701856d507836730cd25674c663282aa40d38a57da4d78eafbcf97`; `reproducibility_core.json` `e1369407c7b1f30d5bc88a3f3334ec358a734cac42d589eaddf0b9f80d562557`; `training_history.json` `98cddcfd6c1df605e7e58d0f7ff32d8bf5ad5648177ee5b6057d153e3dcfee81`; `weights.npz` `329d3ffc349b2d529fc0e66d6c7a95cd9663e53effd94fed4918f40f43c4db67`. |
| Candidate A3 artifact hashes | `config.json` `ce9328d4cfdb5b48ee9fdde55a885df21723551ae0ddcd6876a1a28c7c6e8813`; `metrics.json` `1875a48fff92108c63b83a90bba59eeea66b11a6706cb976ff2757afb898673f`; `reproducibility_core.json` `d0bb4aad6e3a74ee2528dfa5d798c48d22ce8218dd5311485a879a0d0590799b`; `training_history.json` `cb641189b59b338749df7236a53dda81157933973fd5753796b3052e24fbb312`; `weights.npz` `cf2a25d49946e88c0fb57c4a3f22303f135d2317603497c662cb0d6b29315e44`. |
| Candidate A4 artifact hashes | `config.json` `5478c8cf0e399ad8dc143a9fb060de05c730ffe55ac49f8803783ee75241e09b`; `metrics.json` `96fab9c545b4aa96be22df50cba3b00bc2f6b88970a62dd9edf0e7e83e678164`; `reproducibility_core.json` `8519bf12fa50a8845c69867e80e98d5ff21193f29ce198570bb4c0e6cda9f5b2`; `training_history.json` `b2638f9b5c5917a9d2bf32cc1c5f2430f0031000d643196c1feaafa2d49ce2f5`; `weights.npz` `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. |
| Candidate A5 artifact hashes | `config.json` `e8d17b28f32b2be69208760e4178a3cf61fe4859270cd1e02737fe89f0959ce4`; `metrics.json` `59a037ab2b1f1733b04910e5c4b29301e3ee0dfa752ea96fede12946c8411a71`; `reproducibility_core.json` `328de80cf0dca427a53bfbd73a42fdbd10c15df40ed76699b250e6c4391469e2`; `training_history.json` `766539783483c70b73381f13e3955e413bae28937361b2a9166bd19a7d4d65a7`; `weights.npz` `b69f43f758b52a8be9056fa919a731a556762f5317c3953d6f2a9ede05648f9b`. |
| Candidate A6 artifact hashes | `config.json` `c8d798ac805423121595db1d43598ca9720293d98b8124cfe9592a3bdb19a6b3`; `metrics.json` `30720e337d229d8527d2fbd51793536a30a5940c0657e4281798f84161b5869a`; `reproducibility_core.json` `a94f869adb6f970961a4800435a45c7fc7a9136271434531921446f9ffc66171`; `training_history.json` `1d22e73c1d3005f0d9f8180eb5a8e359ed5ed579c37adf62559b4bc1060268d0`; `weights.npz` `94d65b52b8cc6a4ddf0e0880061f4fa6498fc425ea7d0e62489059b62614b344`. |
| Reproduction artifact hashes | `config.json` `5478c8cf0e399ad8dc143a9fb060de05c730ffe55ac49f8803783ee75241e09b`; `metrics.json` `25f6e6682b5eae20127b2114bcf9acf9a331a2abeff03b90d24b3d433c32808d`; `reproducibility_core.json` `8519bf12fa50a8845c69867e80e98d5ff21193f29ce198570bb4c0e6cda9f5b2`; `training_history.json` `b2638f9b5c5917a9d2bf32cc1c5f2430f0031000d643196c1feaafa2d49ce2f5`; `weights.npz` `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. |
| Files created | `config/phase11_experiments_v1.json`; `docs/PHASE11_EXPERIMENT_RATIONALE.md`; `docs/MFAI_PHASE11_EXPERIMENT_REPORT_V1.md`; six files under `src/experiments/`; `tests/test_phase11_experiments.py`; reference, comparison, selection, reproducibility, manifest, and five plot artifacts under `experiments/phase11/`; six artifacts in each A1–A6 and selected-reproduction directory; and eight promoted artifacts under `models/model_v1_optimized_candidate/`. |
| Files modified | `self_ai/README.md`, `src/README.md`, `config/README.md`; precise cumulative lifecycle allowlists/assertions in Phase 1, 2, 3, 5, 6, 7, and 8 test files; and this research log. No main MedForensics application, evidence handling, parser, normalization, timeline, deterministic finding, claim, report, database, authentication/RBAC, Flask route, UI, or existing external-AI architecture file changed. |
| Errors encountered | (1) Two auxiliary console inspections hit Windows CP1252 decoding/encoding errors on UTF-8 documentation and an arrow character. (2) The first individual-regression wrapper passed literal wildcard paths to pytest, so no tests were collected. (3) Phase 1/2/3/5/6/7/8 lifecycle tests initially rejected the newly authorized Phase 11 weight/model/history artifacts. (4) Windows denied a `Win32_Process` CIM inspection while the long main regression was running. |
| Root causes | (1) Console defaults, not damaged source/artifacts. (2) PowerShell did not expand wildcard arguments for the child Python process. (3) Earlier safeguards intentionally encoded the artifact set known through Phase 9. (4) Process metadata access was restricted in this environment. |
| Fixes | (1) All meaningful file reads used explicit UTF-8 and later output avoided the incompatible console conversion. (2) Resolved exact test filenames with `Get-ChildItem` before invoking pytest. (3) Added only the exact Phase 11 candidate/reproduction weight paths, exact optimized-model bundle, and exact authorized training-history path; arbitrary artifacts remain rejected. (4) Monitored the redirected pytest progress/result instead of requiring process metadata. Temporary runner and regression capture logs were removed after their clean results were recorded. |
| Why fixes mattered | The fixes preserve text fidelity, ensure tests actually execute, evolve lifecycle guards without weakening them, and retain reliable long-run verification without elevated process access. No data split, feature, label, candidate, selection rule, seed, training policy, weight, or reported metric changed in response. |
| Tests | Fresh individual results: Phase 1 `8 passed in 0.27s`; Phase 2 `12 passed in 0.28s`; Phase 3 `15 passed in 1.67s`; Phase 4 `15 passed in 0.35s`; Phase 5 `51 passed in 0.29s`; Phase 6 `86 passed in 0.41s`; Phase 7 `75 passed in 0.36s`; Phase 8 `108 passed in 0.44s`; Phase 9 `90 passed in 0.67s`; Phase 10 `104 passed in 2.07s`; Phase 11 pre-log artifact gate `128 passed, 1 deselected in 0.55s`; complete pre-log self-AI `692 passed, 1 deselected in 6.10s`; main MedForensics `271 passed in 392.80s (0:06:32)`; `pip check` reported no broken requirements. The final Phase 11 and complete self-AI log-aware runs are recorded below. |
| Limitations | Dataset v1 is synthetic and templated with known shortcut risk. VALIDATION was reused across seven configurations and is part of model development. Only six new candidates, modest one-factor changes, and one seed were examined; this is not a robustness study or automated search. Perfect internal classification supplies no observed error examples and does not establish external, real-hospital, clinical, legal, forensic-proof, calibrated-probability, or production validity. The final test remains locked. The promoted artifact is a research candidate only and is not integrated. |
| Lessons learned | A predeclared equivalence/parsimony rule can prefer a smaller model without pretending a tiny loss difference is meaningful; exact seed/history/prediction/weight evidence makes a deterministic rerun auditable; nondeterministic wall-clock timing should be excluded explicitly from deterministic metric equivalence; cumulative artifact guards should authorize exact lifecycle additions; perfect synthetic scores require stronger skepticism rather than stronger claims. |
| Next phase | STOP. Do not begin Phase 12 explainability/provenance work without explicit authorization. No Phase 12 work was started. |

### Phase 11 candidate record

All new candidates used initialization seed `260816`, shuffle seed `260816`, maximum 300 epochs, patience 30, minimum delta `1e-5`, the same TRAIN/VALIDATION/preprocessing/feature/label hashes, and fresh random initialization.

| ID | Architecture | Params | LR | Batch | Epochs | Best | Validation loss | Accuracy | Macro F1 | Initial parameter hash | Trained parameter hash | Weight-file hash |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| A0 | `40 -> 32 -> 16 -> 7` | 1959 | 0.05 | 64 | 282 | 252 | `6.672033095699426e-05` | 1.0 | 1.0 | `1021d39831e4dcc7d2af1b6bfda2a48855d5aaff429abdf94a218f5242909078` | `2b01cf52696801d5e87f652e4e83eb79716594b98be6c716136477b4488c9848` | `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3` |
| A1 | `40 -> 32 -> 16 -> 7` | 1959 | 0.01 | 64 | 300 | 299 | `0.00036576388757537237` | 1.0 | 1.0 | `ac1576b5be5f3b02397ac048746acc88e17a66fb3cac371833dffc1d7236ef67` | `d530f0f69be1688bcf291c6b863b7404278c0889df8b8e45c4479e03bc5b36a5` | `0d0bf215ecb34da978d90be0becdcd6539b8a93119dff3ca03bf6d561eb21d4a` |
| A2 | `40 -> 32 -> 16 -> 7` | 1959 | 0.1 | 64 | 212 | 182 | `4.367027966918377e-05` | 1.0 | 1.0 | `ac1576b5be5f3b02397ac048746acc88e17a66fb3cac371833dffc1d7236ef67` | `514c57ef333298a38af4d746da7b9f0ee050b877b44af97fb245f756b81e9ea7` | `329d3ffc349b2d529fc0e66d6c7a95cd9663e53effd94fed4918f40f43c4db67` |
| A3 | `40 -> 48 -> 24 -> 7` | 3319 | 0.05 | 64 | 280 | 250 | `7.02461459218323e-05` | 1.0 | 1.0 | `a6de493395fa1e272770569663602d6985f1abe5cddbb04a93a6d5e752514a32` | `35b19f79da791b95166a1cb7d03ab31ecf23b710bf60997bb1ce8ececfaec95b` | `cf2a25d49946e88c0fb57c4a3f22303f135d2317603497c662cb0d6b29315e44` |
| A4 | `40 -> 24 -> 12 -> 7` | 1375 | 0.05 | 64 | 282 | 252 | `6.67682270771508e-05` | 1.0 | 1.0 | `9c6e61439bb8c3d6e26230856b58935a0b73fd4d029aee580b613ab7c77c33e3` | `11df37829501b5e933bbe9822974a5ca61fe21da716845d21f4e08bcb295d44a` | `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4` |
| A5 | `40 -> 32 -> 16 -> 7` | 1959 | 0.05 | 32 | 188 | 158 | `5.1269216014596306e-05` | 1.0 | 1.0 | `ac1576b5be5f3b02397ac048746acc88e17a66fb3cac371833dffc1d7236ef67` | `5169f80330da9c6614b98abdaac705a65c201e61095121592c438c0b08cf5366` | `b69f43f758b52a8be9056fa919a731a556762f5317c3953d6f2a9ede05648f9b` |
| A6 | `40 -> 32 -> 16 -> 7` | 1959 | 0.05 | 128 | 300 | 299 | `0.00012312829511758653` | 1.0 | 1.0 | `ac1576b5be5f3b02397ac048746acc88e17a66fb3cac371833dffc1d7236ef67` | `d5742896df9fb666cd681c9b2e0857cf60b56b0b85408b70ad96b0dbf2dd4284` | `94d65b52b8cc6a4ddf0e0880061f4fa6498fc425ea7d0e62489059b62614b344` |

Validation-minus-training loss gaps were A0 `7.812129403902875e-06`, A1 `3.5890300458226994e-05`, A2 `5.200763697208965e-06`, A3 `1.2785422994168813e-05`, A4 `5.244717271272277e-06`, A5 `5.953353455587853e-06`, and A6 `1.4138900190255541e-05`. Accuracy and macro-F1 gaps were zero for every candidate. ECE values were A0 `6.669698382710809e-05`, A1 `0.00036518754847469914`, A2 `4.366028729319016e-05`, A3 `7.02132073187034e-05`, A4 `6.674446176524462e-05`, A5 `5.1255519703641284e-05`, and A6 `0.00012305080546415326`.

### Phase 11 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

AutoML used: NO
Automated hyperparameter search used: NO

All candidates started from random weights: YES
Our training engine used: YES

Train used for parameter updates: YES
Validation used for candidate selection: YES

Locked test inference performed: NO
Locked test metrics calculated: NO
Locked test used for candidate selection: NO
```

### Final Phase 11 test record

- Phase 11 — `129 passed in 0.61s`.
- Complete `self_ai/tests` — `693 passed in 6.25s`.
- Main MedForensics `tests` — `271 passed in 392.80s (0:06:32)`.
- Dependency integrity — `No broken requirements found.`
- No final run reported a failure or warning.
- No main MedForensics application file changed.

```text
PHASE 11 STATUS: PASS
```

## Entry: Phase 12 — From-Scratch Explainability, Provenance, and Model-Bundle Integrity

| Field | Record |
|---|---|
| Date | 2026-08-18 (Asia/Calcutta) |
| Phase | Phase 12 of 16 |
| Objective | Add locally implemented predicted-logit feature attribution, semantically controlled occlusion, deterministic explanation records, complete prediction provenance, non-circular record hashing, an explainable A4 bundle, strict hash/shape/version/lineage loading, and temporary-copy corruption detection without retraining, parameter updates, test inference, or main-application integration. |
| Phase 11 gate | PASS. The preceding entry ends `PHASE 11 STATUS: PASS`; a fresh Phase 11 run passed 129/129. The promoted source identified A4, architecture `40 -> 24 -> 12 -> 7`, validation-only selection, reproducibility, `test_evaluated=false`, and all seven declared artifact hashes. |
| Selected candidate | Phase 11 A4, model version `1.0.0-phase11-optimized-candidate`, architecture version `phase11-a4-v1`, 1,375 parameters. Source weight SHA-256 before Phase 12 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`; after Phase 12 identical. The bundle weight bytes have the same hash. |
| Frozen explanation configuration | `config/explanation_config_v1.json`; SHA-256 `3a0b28f9631cb6371b1f0fb1e82ee49c239af4f5f013ac6d05c28e1314676c60`; frozen at `2026-08-18T09:40:41.047Z` before the validation audit. Primary display method gradient × input; supporting input gradient; secondary safe occlusion; target predicted-class pre-softmax logit; top positive K 5; top negative K 3; agreement K 5; training, updates, test evaluation, and causal claims prohibited. |
| Input-gradient mathematics | For each sample and selected/predicted class `c`, seed the output derivative with one at logit `z_c`, then apply the chain rule directly through the output weight transpose and hidden ReLU masks/weight transposes to obtain `∂z_c/∂x`. Parameter gradients, loss, optimizer, and update code are not used. Fixture `x=[2,-3]` produced expected/actual gradient `[0.5,-2.0]`. |
| Gradient × input mathematics | Signed attribution `a_i = x_i × ∂z_c/∂x_i`. The same fixture produced expected/actual `[1.0,6.0]`. Positive means local support for the selected logit, negative means local reduction, and neither is causal. Display strength `|a_i|/Σ|a|` is stored separately and is explicitly not a probability. |
| Occlusion mathematics | Eligible feature/group effect `z_c(x) - z_c(x with the frozen reference)`. The fixture had original score `7.1`, feature-0-ablated score `6.1`, and expected/actual effect `1.0`. Every perturbation is made on a copy and model parameters are snapshot-checked. |
| Reference-value decisions | Eligible binary indicators use `0` as documented absence. Six normalized sequential counts use `0`, representing no recent count before the training-fitted scaling. Hour sine/cosine are changed together to valid reference `[0,1]` for 00:00; weekday sine/cosine together to valid day-index-0 `[0,1]`. These are comparison points, not neutral absence. Severity changes as a valid group to `severity_unknown=[0,0,0,0,0,1]`. The mandatory category one-hot group has no defensible neutral value, so it is never occluded; no invalid all-zero/multi-hot category is fabricated. |
| Feature descriptions | All 40 canonical features have frozen local descriptions in the explanation configuration. They restate only observable feature semantics and do not generate attacker, intent, guilt, medical-harm, negligence, liability, diagnosis, or causality claims. No runtime LLM is used. |
| Validation explanation audit | Exactly six synthetic VALIDATION examples selected by the frozen policy: three highest-score correct and three lowest-score correct, stable index tie-break, deduplicated. Incorrect high/low buckets requested three each but supplied zero because A4 has no validation errors. Correct examples 6; incorrect 0. No manual cherry-picking and no TRAIN/test explanation artifact. |
| Attribution agreement | Gradient × input and comparable safe-occlusion entities were ranked by absolute magnitude at K=5. Mean overlap count `4.333333333333333`; median `4.5`; mean Jaccard `0.7936507936507936`; median `0.8333333333333333`. Agreement is diagnostic only because the methods measure different local behavior. |
| Stability observations | Only the six continuous normalized-count inputs were perturbed by deterministic epsilon `1e-6`; binary, one-hot, and cyclical dimensions were untouched. All six examples retained the same top-five comparable gradient×input entities: mean and median Jaccard `1.0`. This narrow local result is not a general robustness certificate and does not cover ReLU-boundary or distribution-shift behavior. |
| Example explanation | Synthetic validation index 1189 predicted NORMAL with top softmax score `0.9999999999568636`. Top positive gradient×input features were scheduled-authorized context `7.463353080655208`, informational severity `4.668095034210394`, hostname present `2.7995208554310205`, private IP `2.195819465913119`, and IP present `2.081453453074806`. Top negative features were username present `-0.9780618193527364`, recent same-source-system activity `-0.8426631050785862`, and hour-sine `-0.13655403384373335`. These values explain model behavior only. |
| Model-bundle design | `models/model_v1_explainable_candidate/`, bundle `1.0.0-phase12-explainable-bundle`. It safely copies verified A4 weights/model/training/selection/validation artifacts plus explicit architecture, feature schema/order, preprocessing state, processed/dataset manifests, Phase 11 experiment config, label map, frozen explanation config, bundle manifest, hash manifest, and README. The Phase 11 source is not overwritten. |
| Loader validation | Refuses missing required files; incomplete or mismatching SHA-256 coverage; malformed JSON; wrong/non-finite W1/b1/W2/b2/W3/b3 arrays; architecture/schema/label widths; reordered features; preprocessing/processed-manifest mismatch; dataset/version mismatch; incorrect training/experiment hashes; wrong selection source; and any unlocked test/training declaration. Hash-valid semantic corruption is also rejected. |
| Provenance structure | `prediction_id`, UTC timestamp, model name/version/weight hash, architecture version, training-manifest hash, dataset version/manifest hash, feature-schema version/hash, feature-order version/hash, preprocessing version/state hash, label-map version/hash, explanation-method version, locally-trained flag, and external-AI flag. Prediction UUIDv5 material excludes target/predicted class and incident type. |
| Prediction-record hashing | SHA-256 of UTF-8 canonical JSON using sorted keys, compact separators, and no NaN. `prediction_record_hash` is excluded from the bytes being hashed, avoiding circularity. Tests prove reproducibility and mutation detection. |
| Corruption tests | Valid bundle accepted YES. Temporary copies with altered weights, architecture, feature schema, feature order, preprocessing state, and label map were each rejected YES. Additional unit tests rehashed semantic corruptions and still obtained rejection; rehashed NaN and infinity weights were rejected. Real artifacts were never corrupted. |
| Parameter/input immutability | A4 source weight hash before/after identical. Bundle weight hash identical to A4. All six parameter arrays were compared before/after explanations and unchanged; complete validation input matrix unchanged. Training performed NO; updates performed NO. |
| Critical bundle hashes | `README.md` `a822c2114b838f45997e01f428eb9f2825744df984241dd20905aaac62630d3f`; `architecture.json` `f46e7cbc1dc285e57f5000b236dd13794d08dfd9cf951b1c1c7549c6d1ddc61d`; `bundle_manifest.json` `f40038eb8ed6a0d0c602bdf9844ee5a938c3d67c8753192ce4171de36d8b96bf`; `dataset_manifest.json` `d88e648860c6af630b1d5fa1c1f26bc270cf05ad94bd644d9fa3e29f4baf0bd3`; `explanation_config.json` `3a0b28f9631cb6371b1f0fb1e82ee49c239af4f5f013ac6d05c28e1314676c60`; `feature_order.json` `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89`; `feature_schema.json` `eca9336c5c80f95f57ab0eaf51564d6ffb865c658aed5481813cc2c1c0ad88c4`; `label_map.json` `4a028ae7e44711df69b9553ec7cb76c3f4fcf91f8c7fb93bcda10f4200ac6c51`; `model_config.json` `9592a9ee90bf6f9c8ab14c27539a6d463b6dc34d28d9100ae0262f6986fe1314`; `phase11_experiment_config.json` `4bd54179dfe2c032de59bddb62280d45e444adf1dda0512d4dc04f2cb585b5a3`; `preprocessing_state.json` `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; `processed_manifest.json` `8175c73eae197d63ac940102015df978ec74f2b6ae37ea2a0c4bf7390536e601`; `selection_manifest.json` `76cfa4ad2db922f5c580b1c933cb42ed7b0501e37ea956107d269875790e7eab`; `training_manifest.json` `ee271db9afd4c21dc65693bc36eb1595aef869257b16da8651aae9120ff35742`; `validation_metrics.json` `c782598ef75037ab241e7b843fd489366abe0f0e6e1b053827774bf04bd1954d`; `weights.npz` `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`; `artifact_hashes.json` `561f868a21f6d1bb7389d8c21bcee536a191326878b773316b199412ab4d5145`. |
| Audit artifact hashes | Diagnostic `e9918ad56ca8d26e0cf3e4c78ead64258479d7a69440f0304a377232f9e83985`; audit manifest `8118778c22d1925b97202628170893767975f813e4e2b34b868e267f0d79c481`; integrity report `e4a129063fccf8aa9b6a1f9ecf7ad36fd88c595c2131147d91f14dc4dd0f72f3`; explainability report `07d81096e7edeccc5d77b1c9328f3f159d50fc224f0039a0d076f7ab7a05ecfa`; explanations 01–06: `2b68dca54b48cac333894413301b6e8d2f2a31eed17ef59d80c30ec63d7aa6bf`, `95acc8fb9943d126f80bea44078c79cad29dae374508b3fc2173495f7841dc8e`, `10fdb91f58981a544302006118ac81ca72aa17ce8cc3d09e1ba529a936863140`, `3c4c3ad88c52b278498a891f6615620adeec3d45f6795735d77c701cd644110f`, `55891c1362db546392a09846557d2627af9ab01037661e6d5275e6e35e50eac2`, `709f6b21e449b21a71fda07c5d25841735ca87a579e5ca8a49047920f2a44367`. |
| Files created | `config/explanation_config_v1.json`; twelve modules under `src/explainability/`; `tests/test_phase12_explainability_integrity.py`; 17 files under `models/model_v1_explainable_candidate/`; six explanation JSON records; `metrics/explainability_v1_diagnostic.json`; `metrics/explainability_v1_manifest.json`; `docs/MODEL_INTEGRITY_AND_PROVENANCE_REPORT_V1.md`; and `docs/MFAI_EXPLAINABILITY_REPORT_V1.md`. |
| Files modified | `self_ai/README.md`, `src/README.md`, `config/README.md`; exact Phase 12 weight/model lifecycle allowlists in Phase 1, 2, 3, and 5 tests; and this research log. No main MedForensics parser, evidence/integrity, normalized event, timeline, rule, finding, claim, report, database, route, UI, authentication/RBAC, or external-AI-provider file changed. |
| Errors encountered | (1) Fresh Phase 1/2/3/5 regressions initially rejected the new explainable weight/bundle. (2) One progress-monitor command for the long main regression parsed PowerShell `-and` as a `Test-Path` parameter and failed; the pytest process continued normally. |
| Root causes | (1) Cumulative safeguards intentionally listed only authorized artifacts through Phase 11. (2) The boolean expression lacked parentheses around the first command call. Neither issue involved attribution mathematics, model loading, audit results, or main-application behavior. |
| Fixes | (1) Added only the exact explainable weight and exact 17 bundle paths; arbitrary trained/model artifacts remain rejected. (2) Parenthesized the monitor expression and continued reading the same redirected pytest output. Temporary main-test logs were retained only until the final result was recorded, then removed. |
| Why fixes mattered | Lifecycle safeguards continue detecting unauthorized weights/files while recognizing the traceable Phase 12 copy, and monitoring remained reliable without restarting or altering the main regression. No feature, reference value, example-selection rule, model byte, or result changed in response. |
| Tests | Fresh Phase 1 `8 passed in 0.28s`; Phase 2 `12 passed in 0.27s`; Phase 3 `15 passed in 1.74s`; Phase 4 `15 passed in 0.33s`; Phase 5 `51 passed in 0.20s`; Phase 6 `86 passed in 0.36s`; Phase 7 `75 passed in 0.31s`; Phase 8 `108 passed in 0.34s`; Phase 9 `90 passed in 0.66s`; Phase 10 `104 passed in 1.77s`; Phase 11 `129 passed in 0.45s`; Phase 12 pre-log `157 passed, 1 deselected in 3.29s`; complete pre-log self-AI `850 passed, 1 deselected in 9.30s`; main MedForensics `271 passed in 368.76s (0:06:08)`; `pip check` reported no broken requirements. Final log-aware Phase 12/self-AI results are below. |
| Limitations | Explanations are local, heuristic, reference-dependent, and non-causal. Correlated features may share attribution. ReLU boundaries can change gradients. Category has no simple occlusion result. The fixed audit contains six correct synthetic examples and no error examples because validation had zero errors. Stability probes only six continuous dimensions at one epsilon. Perfect synthetic performance and explanations do not establish external, clinical, patient-safety, legal, calibrated-probability, forensic-proof, or production validity. No locked-test or real-patient evidence was used. |
| Lessons learned | Pre-softmax logits give a transparent derivative target; valid grouped perturbations are preferable to invalid “neutral” encodings; method agreement should be measured rather than assumed; record hashes need an explicit non-circular canonicalization rule; hash checks must be paired with semantic shape/version/lineage validation; integrity establishes consistency, not truth. |
| Next phase | STOP. Do not begin Phase 13 production-style local inference without explicit authorization. No Phase 13 or main-app integration work was started. |

### Phase 12 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

SHAP used: NO
LIME used: NO
External explanation library used: NO

Input-gradient attribution implemented by us: YES
Gradient × input implemented by us: YES
Occlusion attribution implemented by us: YES

Selected MFAI model retrained: NO
Model parameters updated: NO

Model integrity verification implemented: YES
Prediction provenance implemented: YES

Locked test predictions generated: NO
Locked test explanations generated: NO
Locked test performance evaluated: NO
```

### Final Phase 12 test record

- Phase 12 — `158 passed in 3.35s`.
- Complete `self_ai/tests` — `851 passed in 10.12s`.
- Main MedForensics `tests` — `271 passed in 368.76s (0:06:08)`.
- Dependency integrity — `No broken requirements found.`
- No main MedForensics application file changed.

```text
PHASE 12 STATUS: PASS
```

## Entry: Phase 13 — Production-Style Local Inference Engine

| Field | Record |
|---|---|
| Date | 2026-08-19 (Asia/Calcutta) |
| Phase | Phase 13 of 16 |
| Objective | Assemble one strict local single-event inference path from normalized observable input through explicit prior context, canonical Phase 3 feature extraction, frozen Phase 4 preprocessing, verified A4 forward propagation, compact Phase 12 explanation, complete provenance, input/context/computation/record hashes, controlled failures, runtime immutability checks, and a synthetic CLI without retraining, locked-test use, or main-application integration. |
| Phase 12 gate | PASS. The preceding entry ends `PHASE 12 STATUS: PASS`; a fresh gate passed 158/158. The 17-file explainable candidate loaded successfully and reverified architecture, feature schema/order, preprocessing state, label map, training/selection/dataset lineage, explanation config, manifest/hash coverage, finite parameter shapes, and locked-test/no-training declarations before Phase 13 implementation. |
| Selected model bundle | `models/model_v1_explainable_candidate/`; bundle `MFAI-Core Explainable Candidate v1`, version `1.0.0-phase12-explainable-bundle`; A4 architecture `40 -> 24 -> 12 -> 7`; weight SHA-256 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`; bundle-manifest SHA-256 `f40038eb8ed6a0d0c602bdf9844ee5a938c3d67c8753192ce4171de36d8b96bf`. Weight hash before and after Phase 13 was identical. |
| Frozen inference configuration | `config/inference_config_v1.json`; version/result/input contracts `1.0.0`; SHA-256 `c7b771e1c5c22f0dc3f4997ea3ab8a04554c8bc89a4716ecca390e6a332d7095`; explanation default YES; top K 5; integrity strict; probability tolerance `1e-12`; local-only YES; training/refit/test inference NO; optional batch inference deliberately disabled. |
| Engine architecture | `MFAIInferenceEngine.from_bundle(...).predict_event(...)`. Initialization loads config, invokes the Phase 12 strict loader exactly once, caches verified static provenance, loads frozen preprocessing once, marks every weight/bias array read-only, and captures file/in-memory integrity state. Calls reuse those verified objects and perform no artifact reread, fit, training, or update. Flow: normalized dictionary → context adapter → Phase 3 extractor → 40 raw features → Phase 4 ordered/log1p/frozen scaling → existing MFAI forward → seven scores/class → Phase 12 explanation → provenance/integrity/safety result. |
| Input contract | JSON-compatible normalized-event dictionary only; raw logs and arbitrary feature vectors are rejected. Required UTC `event_timestamp`, supported `event_category`, supported `severity`, and string `description`; optional string/null source/action/actor/username/IP/device/host plus safe `source_event_id` and `context_scope_id`. Unsupported fields/types, missing or non-UTC time, invalid IP, category/severity errors, NaN, and infinity are explicit failures. The dictionary choice isolates Phase 13; an authorized ORM mapping belongs to Phase 14. |
| Context contract | `prior_events` is an explicit list/tuple. Non-empty context requires the same non-empty `context_scope_id`; timestamps must be `<=` current; future, duplicate, cross-scope, and malformed context is rejected. Context is deterministically ordered. The canonical inclusive Phase 3 windows and current-event inclusion are unchanged. With no prior events, documented zero-prior-history behavior applies; applicable current-event counts may still equal one. |
| Feature-extraction reuse | Imports `data_generation.features.extract_features` directly, then uses Phase 4 `ordered_unscaled_vector`. No second extractor exists. Category/severity one-hot values, cyclic time, presence/private-IP indicators, controlled vocabulary, and six inclusive sequential windows are the training implementations. Validation record `MFAI-EVT-00000041` reproduced all 40 stored raw features exactly. |
| Training/inference parity | Used VALIDATION index 0 only; no target was required for inference. Stored Phase 4 shape `(40,)`; inference shape `(40,)`; maximum absolute difference `0.0`; exact-array parity YES. Input event hash `fe53e7e331adb4cd479e4300f37b0ac8ffd63bfe2090fb2c83993d5ccc95e9e7`. |
| Frozen preprocessing reuse | Uses bundle preprocessing version `1.0.0`, canonical `log1p`, and `TrainOnlyMinMax.transform` with a deep copy of the saved six training-only min/max entries. `fit` is never called. The saved no-clip/no-refit policy allows a valid future scaled count above one. Preprocessing file SHA-256 before/after `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; canonical in-memory state hash before/after `5024d12c072b5c7c502f2dc1c487cd7ba0eb015cdbf9669ec93df8f17e2df54a`. |
| Prediction parity | For the same VALIDATION vector, direct existing-network logits and Phase 13 logits were exactly equal; all seven direct and engine probabilities were exactly equal; predicted ID was identical. Runtime validates `(1,40)` input, `(1,7)` logits/scores, finiteness, label range, and row sum. Seven synthetic demos had maximum probability-row-sum error `4.440892098500626e-16`. |
| Explanation parity | Default explanation reuses Phase 12 input gradient, gradient × input, safe individual/grouped occlusion, static descriptions, entity ranking, and agreement. Direct Phase 12 and Phase 13 predicted class, top supporting/opposing features, top occlusion effects, and unavailable category-group result matched exactly on the parity sample. Default output is compact; full 40-value technical arrays are config-disabled. Explanations remain local, non-causal investigator assistance. |
| Result contract | Top-level fields: `schema_version`, `prediction`, `explanation`, `provenance`, `integrity`, `safety`. Prediction returns ID/name, top confidence-like model softmax score, and all seven scores in verified label order. Softmax is explicitly not guaranteed calibrated probability. Safety denies forensic proof, clinical diagnosis, and legal conclusion. |
| Provenance structure | Runtime ID/time/source/context IDs; model name/version/weight hash; bundle name/version/manifest hash; architecture version; dataset version/manifest hash; feature-schema version/hash; feature-order version/hash; preprocessing version/state hash; label-map version/hash; training/selection manifest hashes; explanation version; inference-config version/hash; locally trained/local inference flags; external-AI NO. Static file hashes are resolved once from the verified bundle/config rather than manually duplicated per prediction. |
| Input/context hashing | `input_event_hash` is SHA-256 of finite canonical JSON for model-observable normalized-event fields only and excludes predictions/targets. `context_hash` covers deterministically ordered observable prior context. Safe source IDs remain separate provenance. UUIDv5 prediction material uses weight hash + event hash + context hash + result-schema version and excludes class/target/incident type. |
| Prediction-record hashing | `computation_contract_hash` covers prediction plus explanation. `prediction_record_hash` covers the complete canonical structured result before that nested field is inserted. Verification removes only that field and recomputes; tests prove reproducibility and mutation detection. Canonical JSON rejects NaN/Infinity. |
| Integrity/corruption tests | Valid bundle accepted YES. Temporary copies with altered weights, feature schema/order, preprocessing, label map, architecture, bundle manifest, and a missing artifact were rejected before prediction. Hash-valid semantic corruptions were also rejected. Real bundle files were never damaged. Invalid events, future/cross-scope context, and injected non-finite runtime logits produced controlled failures and no prediction. Invalid input never defaulted to NORMAL. |
| Model/preprocessing immutability | Weight-file hash before/after identical. In-memory parameter-state hash before/after `94cacd700652887aa687519d500b47b9769146fa9f55e7bb0a6c56945d02ffc4`; all three weight arrays and three bias arrays unchanged/read-only. Preprocessing file and canonical state hashes before/after identical. Caller event/context unchanged. Repeated fixed bundle/event/context/time reproduced vector, logits, probabilities, class, explanation, event hash, context hash, computation hash, and record hash. |
| Local/offline operation | Local Python + NumPy + our feature/preprocessing/model/explanation/integrity code only. No socket/network client, OpenAI/cloud/external inference, Hugging Face, embedding service, TensorFlow, Keras, PyTorch, sklearn model, pretrained model, pretrained weight, or external dataset was used. |
| CLI demonstrations | Seven explicitly synthetic wrappers under `examples/inference/`, with generic filenames ignored by the model, cover benign, authentication, network, EHR, file, medical-device change, and availability-like functional themes. All seven processed successfully; zero failed. Example predictions are recorded as runtime observations only and never converted into an accuracy/performance claim. CLI verifies the bundle, prints structured JSON, marks investigator assistance, rejects non-synthetic wrappers, and returns error code 2 with no prediction for failure. |
| Diagnostic/manifest | `metrics/inference_v1_diagnostic.json` records 7 processed/7 success/0 failure, finite vectors/logits/scores, max row-sum error, parity, determinism, immutability, and no-training/test/main-integration declarations. `metrics/inference_v1_manifest.json` SHA-256 covers 24 Phase 13 config/source/test/doc/example/diagnostic artifacts and excludes itself to avoid circular hashing. |
| Files created | Twelve modules under `src/inference/` (`__init__`, audit, engine, explanation adapter, input adapter, integrity, predictor, preprocessing adapter, provenance, result, safety, validators); `config/inference_config_v1.json`; `tests/test_phase13_inference.py`; `docs/LOCAL_INFERENCE_ENGINE.md`; seven example JSON files plus examples README; `metrics/inference_v1_diagnostic.json`; and `metrics/inference_v1_manifest.json`. No new weight/checkpoint/model file was created. |
| Files modified | `self_ai/README.md`, `src/README.md`, `config/README.md`, and this research log. No existing Phase 1–12 test or implementation file required modification. No main MedForensics application/parser/evidence/timeline/rule/finding/claim/report/database/route/template/UI/authentication/RBAC/external-AI file changed. |
| Error encountered | The first focused Phase 13 gate had one failing fixture assertion: the test expected authentication failure count 3 but the unchanged canonical extractor returned 2. All other 176 selected tests passed. |
| Root cause | The fixture had current text containing `failed`, one prior containing `failed`, and one prior containing only `denied`. Phase 3's already-frozen sequential authentication count checks for `"fail"` in prior/current text; `denied` supports the separate binary failure indicator but does not satisfy that count vocabulary. The engine correctly preserved the training extractor. |
| Fix | Corrected only the test expectation from 3 to 2 and reran. No extractor, feature, preprocessing value, weight, result, or fixture input changed. |
| Why the fix mattered | Training-serving parity must follow the actual frozen Phase 3 semantics rather than broadening vocabulary during inference to make a test expectation pass. Keeping the implementation unchanged avoided feature skew. |
| Tests | Fresh individual gates: Phase 1 `8 passed in 0.58s`; Phase 2 `12 passed in 0.57s`; Phase 3 `15 passed in 2.71s`; Phase 4 `15 passed in 0.59s`; Phase 5 `51 passed in 0.50s`; Phase 6 `86 passed in 0.90s`; Phase 7 `75 passed in 0.80s`; Phase 8 `108 passed in 0.96s`; Phase 9 `90 passed in 1.33s`; Phase 10 `104 passed in 3.00s`; Phase 11 `129 passed in 1.03s`; Phase 12 `158 passed in 5.07s`; Phase 13 pre-log `183 passed, 1 deselected in 3.73s`; complete pre-log self-AI `1034 passed, 1 deselected in 15.60s`; main MedForensics `271 passed in 421.36s (0:07:01)`; `pip check` no broken requirements; source compileall PASS. Final log-aware Phase 13/self-AI results are recorded below. |
| Limitations | Phase 13 accepts the strict dictionary contract only; ORM mapping remains Phase 14. Context scope is explicitly caller-supplied and will require authorization-aware integration. Missing timestamps are rejected even though the training schema has a missing-time indicator; this is a documented stricter serving contract. Batch inference is disabled. Demonstrations are synthetic and not scientific evaluation. Scores are uncalibrated; explanations are local/non-causal; synthetic validation perfection does not imply real-hospital, clinical, legal, forensic, safety, security, or distribution-shift validity. No locked-test, real patient, hospital, device-control, or public-deployment evidence exists. |
| Lessons learned | A serving pipeline should reuse training code, not imitate it. An exact stored-vector parity test catches skew better than superficial schema checks. Context scope and future-time rules belong at the input boundary. Verify/calculate static identities once, then reuse immutable runtime state. Controlled refusal is safer than a normal-class fallback. Functional demos and performance evaluation must remain separate. |
| Next phase | STOP. Do not begin Phase 14 MedForensics Integration Adapter without explicit authorization. The main deterministic rules and MFAI-Core remain separate; no Phase 14 work was started. |

### Phase 13 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Local MFAI inference implemented: YES
Verified model bundle required: YES
Training-time preprocessing reused: YES
Prediction explanation included: YES
Prediction provenance included: YES

Model retrained: NO
Model parameters updated: NO
Preprocessing refitted: NO

Main MedForensics integration performed: NO

Locked test predictions generated: NO
Locked test performance evaluated: NO
```

### Final Phase 13 test record

- Phase 13 — `184 passed`.
- Complete `self_ai/tests` — `1035 passed`.
- Main MedForensics `tests` — `271 passed in 421.36s (0:07:01)`.
- Dependency integrity — `No broken requirements found.`
- No main MedForensics application file changed.

```text
PHASE 13 STATUS: PASS
```

## Entry: Phase 14 — MedForensics Integration Adapter and Safe Dual-Engine Orchestration

| Field | Record |
|---|---|
| Date | 2026-08-19 (Asia/Calcutta) |
| Phase | Phase 14 of 16 |
| Objective | Add a controlled, local, feature-flagged bridge from existing MedForensics `NormalizedEvent` objects to the frozen Phase 13 engine while keeping deterministic findings and MFAI assistance independently identifiable, immutable, traceable, and failure-isolated. No UI, route, database persistence, training, refit, locked-test use, or Phase 15 work was authorized. |
| Phase 13 gate | PASS. The preceding entry ends `PHASE 13 STATUS: PASS`; a fresh Phase 13 run passed 184/184 before modification. The verified local engine, strict normalized dictionary/context contract, training-compatible extraction, frozen preprocessing, read-only local prediction, explanation, provenance, result hashing, bundle integrity, numerical checks, and controlled refusal behavior were confirmed. Bundle `1.0.0-phase12-explainable-bundle`; model weight SHA-256 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. |
| Existing app integration points inspected | Repository root and complete `self_ai/` lifecycle; Phase 1–13 specifications/research log; Phase 13 engine/result/input/provenance/safety/integrity APIs; strict Phase 12 bundle loader; `Case`, `Evidence`, `NormalizedEvent`, timeline, `DetectionRun`, `ForensicFinding`, `Claim`, and relationships; parser timestamp behavior; timeline context behavior; all seven deterministic rules and detection persistence; claim verification boundary; evidence byte/hash workflows; Flask factory/config conventions; security audit service; existing optional remote grounded-AI architecture; test fixtures and full test layout. Existing detection thresholds, services, findings, claims, routes, database models, and UI were not modified. |
| Adapter architecture | `DualEngineOrchestrator` receives one event plus caller-owned deterministic findings/claims/timeline entries. `MFAIMedForensicsAdapter` maps only approved normalized fields, obtains safe context, and calls Phase 13 `MFAIInferenceEngine.predict_event(...)`. No Phase 14 feature extractor, preprocessing implementation, neural model, predictor, or explanation engine exists. The output has separate `deterministic`, `mfai`, `comparison`, `safety`, `audit`, and `integrity` sections. |
| Context-building rule | Same `case_id` AND `evidence_id`, event timestamp less than or equal to current, current row excluded, maximum trailing 15 minutes, deterministic UTC/event-reference ordering. Phase 13 retains exact 5/10/15-minute feature windows. Cross-case, cross-evidence, future, and older context are excluded. No session uses documented zero-history. Missing/explicitly unresolved time makes MFAI unavailable. SQLite-naive timestamps are treated as UTC only when parser status is not `No Timezone` or `Estimated`, matching the documented parser/SQLite bridge policy. |
| Feature-flag design | Main app `MFAI_ENABLED`, independent from existing `AI_ENABLED`, defaults OFF in `BaseConfig` and `.env.example`. Disabled analysis never loads/verifies the model and returns deterministic output with `FEATURE_DISABLED`. Enabled analysis lazily verifies the configured local bundle. Missing/corrupt artifacts do not block the deterministic workflow. |
| Rule-to-MFAI mapping | Frozen mapping `1.0.0`: `AUTH-001` and `AUTH-002` → `AUTHENTICATION_ANOMALY`; `RANSOM-001` → `FILE_RANSOMWARE_ACTIVITY`; `EHR-001` → `SUSPICIOUS_EHR_ACCESS`; `DEVICE-001` → `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`; `NETWORK-001` → `NETWORK_ANOMALY`; `SYSTEM-001` → `SYSTEM_AVAILABILITY_INCIDENT`. Rule version `1.0` is part of every key. Unknown rules are never guessed and remain `NOT_COMPARABLE`. No rule or label changed. |
| Comparison states | `AGREE`, `PARTIAL_AGREEMENT`, `DISAGREE`, `NOT_COMPARABLE`, `DETERMINISTIC_ONLY`, `MFAI_ONLY`, and `MFAI_UNAVAILABLE`. Disagreement/partial agreement uses neutral review recommendation. Agreement means compatible computational outputs only; rule/AI agreement rate is not ground-truth accuracy. |
| Result separation | Deterministic finding/claim/timeline snapshots remain under `deterministic`; Phase 13 schema/prediction/explanation/provenance/integrity/safety remains under `mfai`; semantic comparison remains under `comparison`; non-configurable limitations remain under `safety`. No ambiguous merged classification exists. No caller-owned object is mutated and no database commit occurs. |
| Failure-isolation strategy | The enabled boundary catches missing/corrupt/incompatible bundle, unsafe config/input/context, Phase 13 preprocessing/numerical failure, and unexpected exceptions. It exposes stable reason codes only, returns `mfai.available=false`, produces no fallback/fake prediction, records `MFAI_UNAVAILABLE`, and retains the deterministic snapshot. Phase 13 still refuses invalid inference internally. |
| Lazy/cache/concurrency design | `MFAIEngineCache` locks only lazy construction, verifies once, stores no request/event context, reuses the immutable engine, and supports an explicit test reset. Eight concurrent calls on the shared engine completed with distinct event identities, no context leakage, load count one, and identical model parameter state before/after. |
| Audit design | Storage-neutral optional callback emits compact requested/completed/failed/disabled metadata. Success includes case/event reference, model version/hash, and prediction ID. Failure includes only a stable reason code. Event text, raw references, paths, softmax arrays, and attribution arrays are excluded. Callback failure is isolated. No database audit row is persisted before an authorized Phase 15 user-facing boundary exists. |
| Provenance/explanation preservation | The integration retains Phase 13 model weight, bundle, dataset, training, feature-schema, feature-order, preprocessing, label-map, explanation, and inference-config versions/hashes; prediction/source/context IDs; input/context/computation hashes; and prediction-record hash. Top supporting/opposing features, occlusion information, explanation version, and Phase 13 safety language remain present. The integrated record adds a non-circular record hash and the MedForensics event reference. |
| Evidence immutability verification | Diagnostic synthetic evidence SHA-256 before/after identical: `b1ccf4bbd62ef214745207161ec7ab9f9393acb453853f3e1ec06931a8c2d06d`. The adapter never receives evidence bytes/path and exposes no evidence write API. Existing evidence chain-of-custody hashes were not touched. Normalized event identity before/after identical. |
| Deterministic-result immutability | Deterministic finding inputs, established `RepeatedFailedLogins` rule result, finding object, claim status, and timeline source dictionary remained identical before/after enabled or disabled MFAI calls. MFAI can neither overwrite rules/findings nor verify/invalidate claims. |
| Model/preprocessing immutability | Model weight SHA-256 before/after identical at `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`; runtime model parameter-state SHA-256 before/after identical at `94cacd700652887aa687519d500b47b9769146fa9f55e7bb0a6c56945d02ffc4`; preprocessing-state SHA-256 before/after identical at `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`. Training, backward learning, optimizer updates, parameter updates, and preprocessing fit were absent. |
| Backward compatibility | A real existing `RepeatedFailedLogins` fixture result was snapshotted before and after disabled orchestration and matched exactly. A forbidden engine factory proved the disabled path made zero model-loader calls. The complete 271-test MedForensics suite passed with the flag default OFF. |
| Synthetic integration diagnostic | Fixed explicitly synthetic VALIDATION sample `MFAI-EVT-00000041`; eight controlled integration scenarios, not model evaluation. Deterministic available 8; MFAI available 4; agreement 1; partial agreement 1; disagreement 1; not comparable 1; MFAI failures 4. Valid MFAI class was `AUTHENTICATION_ANOMALY`. Missing bundle, corrupted weights, rehashed semantic preprocessing mismatch, and injected numerical failure each left deterministic output available and returned no fake prediction. Bundle-manifest SHA-256 `f40038eb8ed6a0d0c602bdf9844ee5a938c3d67c8753192ce4171de36d8b96bf`. |
| Locked-test boundary | `X_test` not loaded; `y_test` not loaded; no locked-test prediction, explanation, performance metric, or Phase 14 test artifact generated. The diagnostic uses the VALIDATION partition and records `locked_test_loaded=false`, `test_evaluated=false`. |
| Main application files modified | `app/config.py`: added only independent default-off `MFAI_ENABLED` plus local bundle/inference/integration/mapping path settings; existing production validation, remote AI flag, routes, and services unchanged. `.env.example`: added only `MFAI_ENABLED=false`. Root `README.md` documents the backend-only boundary. No app service, detection rule, evidence, timeline, finding, claim, report, database, migration, route, template, UI, authorization, or audit implementation changed. |
| Files created | `config/integration_config_v1.json`; `config/deterministic_mfai_mapping_v1.json`; `docs/MEDFORENSICS_INTEGRATION_ADAPTER.md`; `metrics/integration_v1_diagnostic.json`; `tests/test_phase14_integration_adapter.py`; integration modules `__init__.py`, `adapter.py`, `audit.py`, `comparison.py`, `context_builder.py`, `diagnostic.py`, `engine_cache.py`, `feature_flag.py`, `orchestrator.py`, `result_contract.py`, and `validators.py`. No model, weight, checkpoint, training history, migration, database, route, or UI artifact was created. |
| Files modified | `self_ai/integration/README.md`, `self_ai/README.md`, `self_ai/config/README.md`, this research log, `app/config.py`, `.env.example`, and root `README.md`. |
| Errors encountered | (1) The first large patch was rejected before writing because it tried to delete and add the same integration README in one patch. (2) The first Phase 14 test run passed 115 cases and failed one new assertion with `KeyError: explanation_version`. |
| Root causes | (1) The patch format contained multiple operations for one path. (2) The test looked for explanation version inside the explanation object, but the unchanged Phase 13 contract correctly stores it in provenance while the explanation object stores methods/features/safety. Neither issue was a model or application failure. |
| Fixes | (1) Reissued the patch as one normal README update plus separate file additions. (2) Corrected the Phase 14 test to validate `mfai.provenance.explanation_version`; no inference output or Phase 13 contract changed. |
| Why fixes mattered | The first fix ensured atomic, reviewable edits without a partial workspace mutation. The second preserved the canonical Phase 13 contract instead of changing production-shaped output to satisfy an incorrect new test expectation. |
| Tests | Fresh individual results: Phase 1 `8 passed in 0.61s`; Phase 2 `12 passed in 0.61s`; Phase 3 `15 passed in 2.88s`; Phase 4 `15 passed in 0.57s`; Phase 5 `51 passed in 0.38s`; Phase 6 `86 passed in 0.70s`; Phase 7 `75 passed in 0.60s`; Phase 8 `108 passed in 0.66s`; Phase 9 `90 passed in 1.34s`; Phase 10 `104 passed in 3.42s`; Phase 11 `129 passed in 0.85s`; Phase 12 `158 passed in 5.07s`; Phase 13 `184 passed in 3.71s`; final Phase 14 `118 passed in 19.38s`. Initial complete self-AI before the last two explicit coverage assertions `1151 passed in 35.49s`; complete MedForensics `271 passed in 422.61s (0:07:02)`. Final log-aware self-AI result is recorded below. |
| Limitations | Backend/service boundary only: no user authorization/UI/persistence/report workflow has been connected or validated. Same-evidence context is conservative and may omit relevant cross-evidence history. SQLite-naive timestamp recovery depends on parser status. Audit metadata is storage-neutral rather than persisted/user-attributed. Synthetic VALIDATION functionality does not prove real-hospital, patient, clinical, legal, forensic, security, calibration, robustness, or distribution-shift validity. Agreement is not accuracy. The locked final test remains untouched. |
| Lessons learned | Preserve independent analytical outputs rather than manufacturing consensus. A maximum safe context query plus canonical narrower feature windows avoids future leakage and duplicated feature logic. The model cache should retain immutable model state but never request state. Failure isolation must return no prediction while allowing non-AI investigation to continue. Audit payloads should carry identities and stable outcomes, not evidence or explanation arrays. Integration tests should validate the upstream contract's actual field locations. |
| Next phase | STOP. Do not begin Phase 15 full end-to-end integration validation without explicit authorization. No Phase 15 route, UI, persistence, report, or workflow work was started. |

### Phase 14 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

MFAI integrated as parallel assistance: YES
Deterministic engine retained: YES
MFAI allowed to override rules: NO
MFAI allowed to verify claims: NO
MFAI allowed to modify evidence: NO

MFAI feature flag implemented: YES
MFAI failure isolation implemented: YES

Model retrained: NO
Model parameters updated: NO
Preprocessing refitted: NO
New trained weights generated: NO

Locked test predictions generated: NO
Locked test explanations generated: NO
Locked test performance evaluated: NO
```

### Final Phase 14 diagnostic record

- Synthetic VALIDATION-derived integration scenarios — `8`.
- Deterministic results available — `8`.
- MFAI results available — `4`.
- Agreement / partial / disagreement / not comparable — `1 / 1 / 1 / 1`.
- MFAI unavailable/failure cases — `4`.
- Missing bundle, corrupt weights, preprocessing mismatch, numerical failure — deterministic completed `YES`; fake AI prediction `NO` for each.
- Evidence/model/preprocessing/deterministic snapshots unchanged — `YES`.
- Rule/AI agreement rate is not ground-truth model accuracy.

### Final Phase 14 test record

- Phase 14 — `118 passed in 19.38s`.
- Complete `self_ai/tests` initial pre-log — `1151 passed in 35.49s`.
- Complete `self_ai/tests` final log-aware — `1153 passed in 35.56s`.
- Main MedForensics `tests` — `271 passed in 422.61s (0:07:02)`.
- No main application behavior is enabled by default; `MFAI_ENABLED=false`.

```text
PHASE 14 STATUS: PASS
```

## Entry: Phase 15 — Full End-to-End MedForensics Integration Validation

| Field | Record |
|---|---|
| Date | 2026-08-19 (Asia/Calcutta) |
| Phase | Phase 15 of 16 |
| Objective | Wire the frozen Phase 14 adapter into the real authenticated normalized-event and optional report workflows, validate the complete synthetic evidence-to-investigator path, preserve independent deterministic/MFAI identities, isolate every MFAI failure, and document/audit the result without training, persistence, refit, or locked-test evaluation. |
| Phase 14 gate | PASS. The preceding entry ends `PHASE 14 STATUS: PASS`; a fresh Phase 14 gate passed `118 passed in 21.15s`. Bundle `1.0.0-phase12-explainable-bundle`; weight SHA-256 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. |
| Application architecture | Added non-blueprint `app/mfai/` service, form, and presentation modules. The service holds one app-scoped lazy orchestrator keyed by safe configuration, stores no event/request context, queries current deterministic finding/timeline links, delegates exclusively to Phase 14, and returns a sanitized view. No MFAI prediction database model exists. |
| Event workflow | Existing `GET /events/<id>` remains unchanged while disabled. When enabled it exposes `POST /events/<id>/mfai/analyze`. The existing security hooks resolve the event's case, require authentication/write authorization, enforce assignments/RBAC, and apply CSRF. No parallel/bypass authorization path was introduced. |
| UI separation | Investigator output uses separate deterministic, MFAI-Core, and independent comparison cards. It says softmax score is confidence-like and not necessarily calibrated, shows only supporting/opposing descriptions, compact model version/hash/prediction ID, and the assistance-only disclaimer. Raw scores, attribution values/indices, gradient entities, and occlusion arrays are not forwarded. `VERIFIED` requires both bundle verification and a valid integration-record hash. |
| Report integration | Added opt-in `mfai_assistance` configuration and migration. The section title explicitly says `Not a Verified Finding`, remains separate from Rule-Based Findings, Claim Verification, and the existing external grounded-AI section, and is hidden in the form while MFAI is disabled. Default bound is 10 events. Report-time results are transient and sanitized. |
| Audit design | Phase 14 requested/completed/failed records map to existing append-only security audit rows with authenticated user, case/event reference, stable status/reason, model version/hash, and prediction ID. Event descriptions, score arrays, and explanation arrays are excluded. |
| Failure behavior | Disabled means no model initialization or UI. Missing/corrupt/incompatible bundle, invalid event/context, base numerical error, and unexpected inference failure return unavailable without an application exception or fake prediction. Explanation-only numerical failure retries the same Phase 13 API with explanation disabled; a valid hash-checked prediction is retained and explanation marked unavailable. Integrity failure produces no prediction. |
| End-to-end validation | The real synthetic Meridian workflow exercises evidence storage/SHA-256, parsing, normalized events, current timeline, deterministic detection, Phase 14 MFAI prediction/explanation, safe presentation/comparison, UI, and optional report. Ten Phase 3 families cover normal, authorized hard negative, authentication, network, EHR, ransomware/file/mixed, device configuration, availability, incomplete, and conflicting evidence. |
| Runtime diagnostic | Ten synthetic functional events; bundle initialized once; mean `13.428 ms/event`; maximum `51.269 ms/event`. All produced finite available results with expected functional class themes. Timing is a local workstation diagnostic, not an accuracy result or production SLA. |
| Immutability | Application tests snapshot normalized events, deterministic finding fields, and claim status/text before/after MFAI report generation. Phase 14/13 regressions continue to verify evidence hashes, prediction/integration hashes, weights, in-memory parameters, and preprocessing state. Predictions are not persisted. |
| Files created | `app/mfai/{__init__,forms,presentation,services}.py`; migration `c15m20260819`; `config/end_to_end_integration_config_v1.json`; `metrics/end_to_end_integration_v1.json`; two Phase 15 documentation files; `self_ai/tests/test_phase15_end_to_end_integration.py`; `tests/test_phase15_mfai_integration.py`. |
| Files modified | Event route/template, report model/form/route/constants/builder/service/template, app config/CSS, Phase 14 adapter/orchestrator for explanation-only fallback, `.env.example`, `self_ai/README.md`, and this log. No evidence/parser/timeline/detection/rule/claim algorithm, model weight, preprocessing state, or locked test file changed. |
| Early verification | Phase 14 regression `118 passed in 21.15s`; parsing/report/security focused regression `93 passed in 164.65s`; compile/import route-map verification PASS. Final cumulative records are listed below. |
| Limitations | Synthetic-only validation; no real hospital/patient/PHI evidence. Softmax is not calibrated. Explanations are local/non-causal. Same-evidence context remains conservative. Report inference is intentionally bounded. Agreement is not accuracy. No public-deployment, clinical, legal, forensic-proof, robustness, or distribution-shift validity is claimed. |
| Next phase | STOP. Do not begin Phase 16 without explicit authorization. |

### Phase 15 compliance declarations

```text
Pretrained model used: NO
Pretrained weights used: NO
External AI API used: NO
External dataset used: NO
Real patient data used: NO

Full application path integrated: YES
Existing authentication/RBAC/CSRF reused: YES
Deterministic and MFAI outputs separate: YES
MFAI report section optional and separate: YES
MFAI predictions persisted: NO
MFAI allowed to modify evidence/findings/claims: NO

Model retrained: NO
Model parameters updated: NO
Preprocessing refitted: NO
New trained weights generated: NO

Locked test predictions generated: NO
Locked test explanations generated: NO
Locked test performance evaluated: NO
```

### Final Phase 15 test record

- Phase 14 compatibility — `118 passed in 21.15s`.
- Focused parsing/report/security regression — `93 passed in 164.65s`.
- Phase 15 self-AI requirement categories — `107 passed in 1.59s`; combined with 6 application integration cases, `113` Phase 15 checks.
- Complete `self_ai/tests` final — `1260 passed in 40.53s`.
- Complete MedForensics `tests` — `278 passed in 528.02s (0:08:48)`.
- Source compilation — PASS.
- Dependency integrity — `No broken requirements found.`

```text
PHASE 15 STATUS: PASS
```

## Entry: Phase 16 — Final Research Evaluation and MFAI-Core v1 Release

| Field | Record |
|---|---|
| Date | 2026-08-24 (Asia/Calcutta) |
| Phase | Phase 16 of 16 — FINAL |
| Phase 15 gate | PASS. The prior entry ended with `PHASE 15 STATUS: PASS`; all Phase 12–15 pre-test regressions passed `567 passed`. |
| Pre-test contamination audit | CLEAN. Before first test access, locked-test labels had not been read; no test predictions, explanations, metrics, monitoring, early stopping, architecture selection, hyperparameter selection, candidate selection, explanation configuration, integration decision, or threshold tuning had occurred. Earlier structural checks were limited to shape/hash/existence. Scenario/replay group overlap remained zero. |
| Final candidate | A4, `MFAI-Core Optimized Candidate v1`, model `1.0.0-phase11-optimized-candidate`, architecture `40 → 24 → 12 → 7`, 1,375 parameters. Selection/training/tuning closed before access. |
| Dataset | Synthetic Dataset v1: 14,000 total; 9,850 train; 2,090 validation; 2,060 locked test; seven classes. Raw dataset SHA-256 `e1f0e21f704bae7bd0e200ddb244ca157fd026e814fbfdb36a9c13f5b49c4ada`; test partition `2d7754fbd2b21a1d9eb07657a986886aa8a83e764ab9181a54d90ed97fa65757`; test matrix `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524`. |
| Freeze | Evaluation config SHA-256 `5af8e90f8e7a30cc0f67c84c2447feecfd6b52cdb7cd1f7053c37467c563ecf0`; freeze manifest SHA-256 `d052f1eb18415094cfce390a07500cf7dea35e901e6b4d00e83f04edeed65984`; pre-test 97-file core aggregate `6ecc40c8f2b2687c971a45b7eb673732b1cd2b47f636b7086b11075bd77d6d05`. Weight SHA-256 `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`; preprocessing `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e`; feature schema `eca9336c5c80f95f57ab0eaf51564d6ffb865c658aed5481813cc2c1c0ad88c4`. |
| Test access | Exactly one authorized attempt. First access `2026-08-24T13:42:23.830576Z`; completed `2026-08-24T13:42:28.164536Z`; 2,060 samples. The access log is unlocked only in the historical sense that the one execution occurred; repeat execution is refused and prohibited. |
| Final metrics | Cross-entropy `0.00007463282617357275`; accuracy, macro-precision, macro-recall, macro-F1, weighted-F1, and balanced accuracy `1.0`. Confusion-matrix convention is rows=true, columns=predicted. Supports/diagonal: `330, 320, 275, 265, 300, 275, 295`; all off-diagonal cells zero. |
| Errors and hard negatives | Zero errors, no confusion pairs, and zero normal→suspicious, suspicious→normal, or suspicious→wrong-suspicious cases. All 170 hard-negative normal records were correct across eight subtypes. |
| Confidence diagnostic | Mean correct top softmax score `0.9999253823424284`; median `0.999968929005475`; minimum `0.9976310255999764`; diagnostic ECE `0.00007461765757155181`; no calibration fitting. Softmax remains a model score, not automatically a calibrated probability. |
| Baselines | Majority: accuracy `0.16019417475728157`, macro-F1 `0.03945008965929469`. Frozen Phase 5 linear softmax: cross-entropy `0.23436300370935803`, accuracy `0.9864077669902913`, macro-F1 `0.9873389148302758`. MFAI-Core outperformed both on this synthetic partition. |
| Generalization | Validation and test accuracy/macro-F1 were both `1.0`; validation loss `0.0000667682270771508`, test loss `0.00007463282617357275`. This is synthetic in-distribution consistency only. |
| Explainability | Frozen post-hoc rule selected three highest-score and three lowest-score correct samples. There were no error samples to explain. Six explanation records retained model/dataset/schema/preprocessing provenance and non-causal safety language. |
| Immutability | Architecture, weights, feature schema/order, preprocessing, and labels had identical pre/post hashes. No training, parameter update, preprocessing refit, candidate change, threshold tuning, calibration fitting, or model development occurred after access. Raw prediction artifact SHA-256 `01bd92bef8cd8c56e34f7b7b1ddc4f706d3e6ad4effa844b78ea9506d5af9e06`. |
| Release | Created `release/mfai_core_v1` release `1.0.0`, including the exact verified inference bundle, required manifests/configuration/results, model card, reproducibility guide, usage notice, dependency inventory, code manifest, and 40-entry SHA-256 manifest. All hashes verified. |
| MedForensics demo | Release-backed synthetic Meridian Care Hospital case completed evidence→parse→timeline→rules→MFAI→report. Integrity `VERIFIED`; report included 10 separate MFAI assistance records. Evidence hashes, deterministic findings, and claims were identical before/after. |
| Failure isolation | An intentionally corrupted copied bundle returned `BUNDLE_INTEGRITY_FAILURE`, no fabricated prediction, and deterministic output remained available. The canonical release was not modified. |
| Claim boundary | Investigator assistance only. Not forensic proof, clinical diagnosis, legal conclusion, calibrated malicious probability, causal explanation, autonomous action, or evidence of real-hospital validity. |
| From-scratch compliance | Local random initialization and project implementations for dense/ReLU/softmax, loss, backpropagation, updates, metrics, explanations, and inference. No TensorFlow, Keras, PyTorch, scikit-learn, Transformers, pretrained weights/models, hosted AI API, external AI service, external dataset, or real patient data in MFAI-Core. |
| Files created | Final evaluator/config/freeze/access/pretest records; final metrics, predictions, analyses, and five visualizations; release builder and integration verifier; final release; research evidence index; two final reports; Phase 16 tests. |
| Files modified | Explainability provenance/explanation split support was completed before access. Post-test changes were restricted to packaging/report/verification code, Phase-aware legacy tests, `self_ai/README.md`, root `README.md`, and this research log. No model, training, inference math, weight, preprocessing, dataset, or final result was modified. |
| Errors and fixes | Before access, a manually transcribed label-map hash in the freeze manifest was corrected before preflight. After access: (1) release builder expected nested validation metrics; corrected to the actual flat Phase 11 schema; (2) integration verifier expected raw provenance in a sanitized presentation and did not tolerate Windows cleanup after exception; corrected to the public `model_version` field and cleanup-safe temp handling; (3) legacy phase tests rejected newly authorized Phase 16 prediction/release artifacts; made them conditional on the completed one-access log. These were documentation/packaging/test defects and did not affect predictions or model state. |
| Tests | Fresh phases: P1 `8`; P2 `12`; P3 `15`; P4 `15`; P5 `51`; P6 `86`; P7 `75`; P8 `108`; P9 `90`; P10 `104`; P11 `129`; P12 `158`; P13 `184`; P14 `118`; P15 `107`; P16 `126 passed, 1 skipped`. Complete MFAI-Core: `1386 passed, 1 skipped in 38.07s`. Complete MedForensics: `278 passed in 514.11s (0:08:34)`. The skip is the intentionally unavailable pre-access preflight after the one authorized evaluation. Total passing tests: `1664`. |
| Git status | Not available: the supplied `MedForensics-AI` directory is not a Git repository (`fatal: not a git repository`). |
| Limitations | Synthetic generator separability/shortcuts; no external, prospective, multi-site, adversarial, drift, patient/staff fairness, operational, clinical, legal, or regulatory validation; no calibration set; explanations are local/non-causal; physical hardware remains pending. Perfect synthetic performance must not be generalized. |
| Future work | A separately governed future project may use independent data/reviewers, missing/noisy-field stress tests, privacy/security review, drift monitoring, and a dedicated calibration set. It must not reopen this locked test or modify MFAI-Core v1. |

### Phase 16 final compliance declarations

```text
Pretrained model/weights used: NO
External AI API/service used by MFAI-Core: NO
External dataset or real patient data used: NO

Locked test evaluation attempts: 1
Locked test used for selection/tuning/training: NO
Calibration fitted on test: NO

Model modified after test access: NO
Preprocessing modified after test access: NO
Post-test model development: NO

Release hashes verified: YES
Evidence/deterministic results preserved: YES
Failure isolation verified: YES
Investigator assistance only: YES
```

MFAI-Core v1 model development is permanently closed. There is no Phase 17.

```text
PHASE 16 STATUS: PASS

MFAI-CORE V1 DEVELOPMENT STATUS: COMPLETE
```
