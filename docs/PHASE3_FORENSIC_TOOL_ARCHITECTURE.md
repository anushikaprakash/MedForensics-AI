# Phase 3 Forensic Tool Architecture

## Purpose and current acceptance state

MedForensics remains the case, authorization, preservation, provenance, and reporting coordinator. Specialist programs perform specialist analysis. Phase 3 has a common adapter implementation and real execution validation for TShark 4.6.4, YARA 4.5.5, ExifTool 13.59, Volatility 3 2.28.0, and the Wireshark 4.6.4 desktop companion. Volatility was accepted with the checksum-verified official Foundation public regression corpus: `linux.pslist` returned 133 records, source and post-run hashes matched, and the case-linked derived artifact and report were hashed.

Autopsy 4.23.1 completed a genuine human-in-the-loop round trip for case `MF-2026-0018`: MedForensics verified and handed off the preserved logical-file evidence; the investigator performed real desktop analysis and generated an Autopsy HTML report; MedForensics validated the case reference, imported and independently hashed `report.html`, completed run `FTR-2026-000002`, recorded custody/provenance, and referenced the result from the final MedForensics report. Phase 3 is therefore complete, with Autopsy accurately classified as a **working desktop bridge**, not a headless service.

## Data flow

```text
authorized case/evidence
  -> preserved source + recorded SHA-256
  -> pre-run SHA-256 verification
  -> registered adapter and compatibility check
  -> case-scoped run workspace
  -> fixed executable + adapter-owned argument list
  -> bounded tool output or human Autopsy export
  -> tool-specific parser in a shared result envelope
  -> derived artifact + SHA-256
  -> case/evidence/run provenance and custody events
  -> authorized detail/search/report projections
```

The preserved source is never moved into the analysis workspace and is hashed again after each CLI run. Derived output has a separate identity and hash.

## Adapter and registry boundary

`ForensicToolAdapter` defines detection, version probing, compatibility, validation, and execution. `ToolRegistry` contains the only supported adapters: Autopsy, Volatility 3, TShark, Wireshark, YARA, and ExifTool. A missing or failed version probe is presented honestly; existence of a UI card is not acceptance.

Each CLI adapter owns its complete argument list. Execution uses `shell=False`, an exact executable path, a timeout, captured output, and a controlled working directory. User-written command fragments are not accepted. Volatility plugins are allowlisted. YARA uses the managed benign rules file. TShark requests JSON. ExifTool operates in read-only JSON mode.

## Autopsy desktop bridge

Autopsy is investigator-driven. MedForensics verifies the source, creates a pending run and hashed handoff manifest, then opens the real installed desktop application. The investigator creates or opens the corresponding Autopsy case, adds the manifest’s evidence source, runs ingest, and exports a supported CSV, JSON, TXT, HTML, or XML result. MedForensics validates, hashes, parses, and case-links that export. A launch without this round trip remains pending; the accepted `MF-2026-0018` run completed the full bridge with a genuine Autopsy 4.23.1 HTML export.

## Persistence

Migration `h21a20260914` adds `ForensicToolRun`, `ForensicToolArtifact`, `ForensicToolCustodyEvent`, and atomic run references. Runs retain case/evidence, source and post-run hashes, tool/version, invocation type, operator, state, summary, safe configuration, timestamps, and errors. Artifacts retain their parent run/evidence/case, media type, size, parser, creation time, and SHA-256.

## Authorization and disclosure

All hub, case, run, import, launch, and artifact operations pass the existing role and case authorization. Indirect run/artifact identifiers are resolved to their case before authorization. Ordinary views receive tool identity and safe diagnostics, not raw command lines or unnecessary executable paths.

## Failure handling

Unsupported sources, missing tools, hash mismatches, unsafe paths, timeouts, non-zero exits, oversized output, malformed output, and invalid Autopsy imports produce safe failed/pending states rather than fabricated results. There is no fake task queue: short CLI work is synchronous; Autopsy remains a durable human-in-the-loop pending run.

## Reports and extension points

Report context and references include concise external-tool summaries, version, source evidence/hash, run, artifact references/hashes, and provenance. Large raw output is not placed in the report body. New tools can be added through another adapter plus explicit compatibility, parser, security, and acceptance tests.
