# Phase 4 Meridian Audit

## Scope and decision

Phase 4 extended the existing Meridian simulator; it did not create a parallel simulator or bypass the application. Dataset records travel through the same offline boundary used by MedForensics investigations:

```text
Meridian scenario run
  -> truth-free Meridian package ZIP
  -> package validation and case import
  -> preserved Evidence records and SHA-256 verification
  -> production CSV/JSON/LOG parsers
  -> NormalizedEvent
  -> MFAI adapter
  -> 40-feature candidate contract
  -> model-visible partition

Protected truth -> separate protected manifest only
```

## Expanded hospital model

The fictional Meridian Care Hospital catalog now covers Emergency, ICU, General Ward, Pharmacy, Radiology, Laboratory, Administration, Billing, Records, IT/SOC, and Biomedical Engineering. Roles include clinical, records, billing, administrative, IT/security, biomedical, and service identities. Source systems include identity, EHR, file, application, pharmacy, laboratory, firewall, device gateway, workstation, backup, and availability services. Device simulators cover infusion pumps, bedside monitors, ventilators, and imaging workstations. The catalog is synthetic-only and cannot control clinical equipment.

## Scenario coverage

The laboratory defines 12 normal families and at least eight families for each anomaly class. Normal data includes scheduled maintenance, backups, approved monitoring, shift changes, night clinical work, emergency volume, software rollout, biomedical maintenance, ambiguous single observations, and conflicting-but-explained context. Anomaly coverage includes authentication, network, EHR, file/ransomware-like, medical-device configuration, and system-availability activity. ROBUSTNESS includes six multi-stage runs.

## Measured boundary result

- 193 isolated simulation runs
- 943 imported evidence artifacts
- 38,600 parsed and normalized records
- 0 parser skips
- CSV parser: 336 artifacts
- JSON parser: 314 artifacts
- synthetic LOG parser: 293 artifacts
- representative lineage verified for all seven classes

The temporary build database was isolated from the development database and removed after generation. Source package bytes remain in the frozen release for reproducible audit. No patient data, real hospital connection, physical device control, forensic-tool conclusion, or model training is present.
