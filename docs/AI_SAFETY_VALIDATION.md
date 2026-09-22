# AI Safety Validation

## Scope

This validation covers the optional Phase 8 assistant in MedForensics AI v1.0. The live external provider was not called during release validation. Automated tests use `FakeAIProvider`, and normal operation remains fully available with AI disabled.

## Validated Controls

| Control | Result | Evidence |
|---|---|---|
| AI disabled by default | Pass | Deterministic case, evidence, parsing, timeline, detection, claims, reporting, audit, and backup workflows operate independently |
| Structured context only | Pass | Context contains bounded case metadata, evidence metadata, events, timeline entries, and findings; raw files are not read by the provider layer |
| Context bounds | Pass | Configured maximums cap events, timeline entries, findings, output tokens, and text length |
| Privacy redaction | Pass | Redaction is applied before provider transmission and recorded as a warning |
| Prompt-injection boundary | Pass | System prompt treats evidence as data and instructs the provider to ignore embedded commands and links |
| Source grounding | Pass | Output references must resolve to records included in the same structured case context |
| Invented reference rejection | Pass | Invalid labels make the run `Rejected by Grounding Validation` |
| Cross-case rejection | Pass | Reference resolution is constrained by the requested case |
| Structured output validation | Pass | Provider output must match the schema; one controlled retry is permitted |
| Unsupported questions | Pass | Deterministic fake-provider validation returns `Insufficient evidence to determine.` |
| No forensic mutation | Pass | AI services create separate run/insight/reference records and cannot update evidence, events, findings, claim scores, or reports |
| Safe failure | Pass | Provider errors create a safe failure state without exposing provider exceptions to the user |
| Human-review labeling | Pass | UI and reports label AI content as assistance and not original evidence |

## Release Result

The AI boundary is suitable for controlled synthetic-data academic use when outputs are reviewed by a qualified investigator. An organization enabling a real provider must separately approve its data-processing terms, privacy controls, model, endpoint, retention behavior, monitoring, and incident response. This validation is not a model certification or regulatory approval.
