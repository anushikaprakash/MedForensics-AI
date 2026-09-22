# Research Paper Notes

## Proposed Title

**MedForensics AI: An Evidence-Grounded AI-Assisted Framework for Healthcare Digital Forensic Investigation**

This file is preparation material, not a finished paper and not a statement of proven performance.

## Research Problem and Gap

Healthcare investigations combine heterogeneous security and device records, incomplete time data, provenance requirements, and high-consequence interpretation. Many demonstrations emphasize generated narrative rather than independently specified ground truth, transparent error analysis, repeatability, or source traceability. Phase 13 provides an offline synthetic evaluation harness around an evidence-grounded pipeline.

## Proposed Framework

Deterministic scenario generation and independent ground truth feed the unchanged MedForensics AI v1 pipeline. Stored predictions are compared using parser, timeline, rule-detection, claim-classification, AI-grounding, traceability, and performance metrics. Every run retains configuration, raw metrics, errors, and integrity hashes.

## Research Questions

- RQ1: How accurately can heterogeneous synthetic healthcare forensic evidence be normalized into structured events?
- RQ2: How accurately can the system reconstruct chronological cyber-incident timelines?
- RQ3: How effectively do explainable rules detect expected patterns while limiting false positives?
- RQ4: How accurately can evidence-grounded claim verification classify investigative claims?
- RQ5: Can grounded AI assist interpretation while preserving source traceability and insufficient-evidence behavior?

## Hypotheses (Not Proven)

- H1: Structured synthetic CSV/JSON/LOG/TXT inputs will yield high field extraction accuracy.
- H2: Explicit timestamps will support high pair-order accuracy, while unresolved events remain visibly unresolved.
- H3: Explainable rules will detect their canonical scenarios but may produce measurable false positives in authorized maintenance.
- H4: Claim accuracy will vary with evidence specificity and conflicts rather than uniformly matching ground truth.
- H5: A grounded deterministic provider can preserve reference validity and refuse unsupported questions.

## Experimental Methodology

Use the seven scenarios, multiple predeclared seeds, Base/100/1,000/10,000 event sizes, Fake Provider for automated runs, and optional separately labeled configured-provider runs. Pre-register ground truth and metrics; retain failed runs. Report scenario- and rule-level values, raw run data, confidence groups, false positives/negatives, and local timing. Compare manual review only after observers record actual times.

## Ethical Considerations

Only fictional data, private addresses, inert attack descriptions, and local processing are permitted. The framework does not diagnose, attribute guilt, infer patient harm, connect to devices, attack a target, or validate a real hospital.

## Limitations, Expected Contribution, and Future Research

Synthetic ground truth has limited external validity and may reflect the implemented parsers/rules. A single machine does not characterize deployment performance. Future work should use independently curated, governed, de-identified benchmark corpora; multiple reviewers; pre-registered sample sizes; hardware/environment replication; statistical uncertainty; adversarial review; and legal, clinical, privacy, security, and regulatory assessment before real-world claims.

