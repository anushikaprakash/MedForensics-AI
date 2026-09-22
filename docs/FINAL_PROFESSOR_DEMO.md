# Final Professor Demonstration Guide

Use only synthetic evidence. Keep Meridian on port 5088 and MedForensics on port 5077.

1. **Start Meridian.** Run `.\.venv\Scripts\python.exe run_meridian.py`. Say: “Meridian is an independent synthetic hospital; it produces test evidence and protected research truth, not patient data.”
2. **Start MedForensics.** In another PowerShell window run `.\.venv\Scripts\python.exe run.py`. Say: “This is the investigative application; it does not receive ground truth during inference.”
3. **Log in.** Open `http://127.0.0.1:5077/login`. Say: “Every operation is authenticated, role checked and case scoped.”
4. **Generate a scenario.** In Meridian create a normal or anomaly scenario. Say: “The simulator’s seed makes the synthetic experiment reproducible.”
5. **Export evidence.** Export the Meridian package. Say: “The manifest inventories every artifact and SHA-256.”
6. **Import to MedForensics.** Create/select a research case and import the package. Say: “Import verifies package identity and does not rewrite original bytes.”
7. **Verify hashes.** Open Evidence and use integrity verification. Say: “The stored original is rehashed; derived outputs are identified separately.”
8. **Parse.** Parse compatible evidence. Say: “Deterministic parsers create normalized events with source references; they do not make an accusation.”
9. **Build the timeline.** Say: “The timeline orders events while preserving uncertainty and evidence links.”
10. **Run detection.** Say: “Transparent rules create findings; these remain separate from AI predictions.”
11. **Run a compatible forensic tool.** Use TShark for PCAP, YARA for files, ExifTool for media, Volatility for a valid memory image, or prepare an Autopsy handoff. Say: “Compatibility gates prevent fake or inappropriate tool execution.”
12. **Run MFAI v3.** Open AI Insights and analyze an event. Say: “The local from-scratch network uses causal same-case context, a verified frozen bundle and no cloud provider.”
13. **Compare outputs.** Show seven calibrated scores, deterministic findings and external-tool results. Say: “These are independent evidence layers; agreement is useful, disagreement requires investigation.”
14. **Review.** Choose Supported, Not supported or Inconclusive and add a note. Say: “The investigator—not the model—owns the conclusion.”
15. **Show provenance.** Display run reference, model hash, evidence/event link, operator, context count and reanalysis revision. Say: “An identical request reuses the stored result; explicit reanalysis creates lineage.”
16. **Generate a report.** Include the MFAI section. Say: “The report uses persisted results and does not silently rerun the model.”
17. **Verify the report.** Use report verification and show its manifest. Say: “Report integrity and evidence integrity are independently checkable.”

## Show the research result honestly

Open `self_ai/release/mfai_core_v3/FINAL_MODEL_CARD.md`. Explain that LOCKED_TEST was evaluated once only: macro F1 0.8803 and balanced accuracy 0.9399, but NORMAL false-positive rate 0.3479. State plainly: “This is an advanced synthetic research prototype, not a real-hospital or autonomous security system.”

## Recovery prompts

- Site unavailable: ensure the MedForensics PowerShell window remains open and use port 5077.
- Model unavailable: confirm `.env` has `MFAI_ENABLED=true` and `MFAI_MODEL_VERSION=v3`; run the release verification command in the operation guide.
- Wrong evidence/tool: return to the tool hub and choose a compatible artifact; never force a tool merely to make the demo look active.

