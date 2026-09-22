# Phase 3 Tool Support Matrix

Updated 2026-09-21. “Real execution tested” means actual analysis of a compatible safe fixture, not an executable/version probe.

| Tool | Detected | Version | Evidence types | Invocation type | Real execution tested | Result captured | Result parsed | Case linked | Provenance | Report integration | Final status |
|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| Autopsy | Yes | 4.23.1 | disk images; logical filesystem sources | Human desktop bridge | Yes: real case `MF-2026-0018` | Yes: genuine HTML export | Yes: validated report and summary | Yes | Yes | Yes | WORKING DESKTOP BRIDGE |
| Volatility 3 | Yes | 2.28.0 | `.raw`, `.mem`, `.vmem`, `.dmp` | Allowlisted CLI | Yes: official public Linux corpus | Yes | Yes: 133 `linux.pslist` rows | Yes | Yes | Yes | FULLY INTEGRATED |
| TShark | Yes | 4.6.4 | PCAP, PCAPNG | Fixed CLI/JSON | Yes | Yes | Yes | Yes | Yes | Yes | FULLY INTEGRATED |
| Wireshark | Yes | 4.6.4 | PCAP, PCAPNG | Desktop companion | Yes: verified fixed-argument launch | N/A: interactive desktop result is not captured | N/A | Yes: source evidence/run | Yes | Via captured TShark path | WORKING DESKTOP COMPANION |
| YARA | Yes | 4.5.5 | compatible preserved files | Fixed CLI/managed rules | Yes | Yes | Yes | Yes | Yes | Yes | FULLY INTEGRATED |
| ExifTool | Yes | 13.59 | supported images/documents/media | Fixed read-only CLI/JSON | Yes | Yes | Yes | Yes | Yes | Yes | FULLY INTEGRATED |

Sleuth Kit is bundled through the installed Autopsy distribution; it was not accepted as a separate MedForensics adapter.

Autopsy and Wireshark remain deliberately human-operated desktop integrations. “Working” does not mean headless automation: Autopsy requires an investigator to perform analysis and export the result, while Wireshark is an interactive companion and TShark is the persisted network-analysis path.
