# MFAI-Core Phase 15 Demonstration Guide

1. Configure and migrate the local application normally. Leave `MFAI_ENABLED=false` to confirm the existing event page and report form contain no MFAI controls.
2. For the controlled local demonstration, set `MFAI_ENABLED=true`, restart the app, and load the synthetic Meridian demonstration with its complete derived workflow.
3. Sign in as an authorized investigator and open a normalized event. The page shows the original event only until **Run MFAI-Core analysis** is selected.
4. Run the analysis. Verify three distinct areas: current deterministic rule findings, MFAI-Core assistance, and the neutral independent-output comparison.
5. Confirm the score is described as a non-calibrated softmax score; supporting/opposing items are plain descriptions; provenance is compact; and the safety disclaimer is visible.
6. On a missing-bundle configuration, repeat the request. The page must show **Analysis unavailable** while the event and deterministic card remain usable, with no stack trace.
7. Configure a forensic report and explicitly select **MFAI-Core Event Analysis — Not a Verified Finding**. Generate and preview it. Confirm it is separate from Rule-Based Findings, Claim Verification Results, and the separate external grounded-AI section.
8. Review the security audit for requested/completed or requested/failed entries. The audit must not contain evidence text, full scores, or attribution arrays.
9. Restore `MFAI_ENABLED=false` after the demonstration unless local MFAI assistance is intentionally required.

All demonstration data is synthetic. A displayed class or agreement state is not proof, diagnosis, legal conclusion, attribution of intent, or model accuracy.
