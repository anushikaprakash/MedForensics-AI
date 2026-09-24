# Final Phase B closeout

## Verdict

**PHASE B COMPLETE**

## Executed monitoring acceptance

- Normal control: Meridian run `SIM-2026-0007` sent 45 events; MedForensics received and processed all 45; zero incidents were created.
- Incident traffic: Meridian run `SIM-2026-0009` sent 56 events; MedForensics received and processed all 56; one correlated incident was created.
- Incident `INC-2026-00004` was opened through the authenticated UI and converted with **Create Case & Preserve Evidence**—not by a database edit.
- The resulting case is `MF-2026-0023`, with source incident 4, 25 linked events, preserved evidence `EV-2026-0081`, two linked deterministic findings, and 25 linked MFAI predictions.
- Preserved evidence SHA-256 is `bed25a408f1ee980bfb114284d43473775b810debd2df9c35100bc617ab15fb7`.
- Timeline `TL-2026-0022` contains 25 events. Detection run `DR-2026-0034` produced two findings.
- Compatible YARA run `FTR-2026-000011` completed and produced a derived artifact with SHA-256 `2f93b11247431fd74d0985943c861ce7f8df96c8c8171611a2efc1ee244b55cb`.
- Final report `RP-2026-0024` completed; its PDF SHA-256 `3c66cc016c1d03746b50afe486b4a7eabf5be5857c4ff56e4d3ddbcfceed8761` verified successfully.
- Earlier normal-control candidates 2 and 3 were marked Benign through the authenticated UI.

The collector uses authenticated HTTP, durable event identifiers, bounded batches, explicit queue/backpressure state, deterministic normalization, rule evaluation, frozen MFAI-Core v3 inference, and human-controlled incident disposition.
