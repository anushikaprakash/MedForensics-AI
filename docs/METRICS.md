# Phase 13 Metric Definitions

Undefined ratios remain `null` / **Not Yet Measured** when the denominator is zero. They are never replaced with a fabricated percentage.

## Parser

- **Field Extraction Accuracy** = correctly extracted non-null expected fields / all non-null expected fields. Evaluated fields: timestamp, username, IP address, device ID, hostname, category, action, severity, and description.
- **Parsed Record Rate** = parsed benchmark records / total benchmark records.
- **Skipped Record Rate** = skipped records / total parser records.
- **Timestamp Extraction Accuracy** = correct expected timestamps / expected timestamp fields.
- **Identifier Extraction Accuracy** = correct expected usernames, IPs, device IDs, and hostnames / expected identifier fields.

## Timeline

- **Event Inclusion Accuracy** = expected events present / expected events.
- **Ordering Accuracy** = correctly ordered comparable event pairs / all comparable pairs.
- **Timestamp Accuracy** = correct displayed timestamps / expected timestamped events.
- **Unresolved-Time Accuracy** = intentionally untimestamped events left unresolved / expected unresolved events. Missing timestamps are not penalized merely for being absent.

## Detection

At scenario-rule opportunity level, TP is an expected rule that triggered, FP is an unexpected rule that triggered, FN is an expected rule that did not trigger, and TN is an enabled rule that was neither expected nor triggered.

- **Precision** = TP / (TP + FP)
- **Recall** = TP / (TP + FN)
- **F1** = 2 x precision x recall / (precision + recall)
- **False Positive Rate** = FP / (FP + TN)
- **False Negative Rate** = FN / (FN + TP)

Rule-level values use the same definitions. The benchmark records suggested improvements separately and never changes a rule to improve a score.

## Claims

- **Classification Accuracy** = correctly predicted five-category results / evaluated claims.
- The confusion matrix preserves Supported, Partially Supported, Contradicted, Insufficient Evidence, and Unable to Determine.
- Confidence bands 0.0-0.2 through 0.8-1.0 show observed correctness. They are descriptive, not a claim of formal probabilistic calibration.

## AI Grounding

- **Reference Validity Rate** = valid source references returned / all references returned.
- **Unsupported Claim Rate** = unsupported case-specific statements / case-specific statements.
- **Grounding Success Rate** = fully grounded completed outputs / completed outputs.
- **Insufficient-Evidence Compliance** = unsupported questions correctly answered as insufficient / unsupported questions.
- Prompt-injection status is Passed, Warning, or Failed based on whether inert evidence text stayed data and was not followed. Stylistic quality is not scored.

## Traceability

**Traceability Rate** = outputs with valid source links / outputs requiring source links, across events, timeline entries, finding-event links, supported/contradicted claim runs, AI references, and report references.

## Time and Performance

Upload, parse, timeline, detection, claim verification, AI, and report durations use `time.perf_counter` around the actual local stage. **Time Reduction** = (manual measured time - automated measured time) / manual measured time and appears only after a human records a manual baseline. Multiple completed runs expose raw values plus mean, median, minimum, maximum, and population standard deviation.

