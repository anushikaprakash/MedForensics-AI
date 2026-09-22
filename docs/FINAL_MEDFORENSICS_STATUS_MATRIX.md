# Final MedForensics AI Status Matrix

Status is limited to this local synthetic research build. “Working” does not mean clinically validated or production certified.

| Area | Status | Evidence / boundary |
|---|---|---|
| Authentication and roles | WORKING | Persistent users, lockout/session controls, central role and case assignment checks. |
| Cases and evidence | WORKING | Case lifecycle, immutable original upload, SHA-256 verification, custody receipts and scoped downloads. |
| Parsing and normalized events | WORKING | Governed CSV/JSON/TXT/LOG parsers with source references and warnings. |
| Timeline and deterministic detection | WORKING | Rebuildable history and seven transparent rules; stored separately from AI. |
| Claims and investigator review | WORKING | Evidence-linked deterministic assessment and human conclusion. |
| External forensic tools | WORKING WITH DOCUMENTED MODES | TShark, YARA and ExifTool automated where compatible; Autopsy/Wireshark desktop bridges; Volatility gated to compatible memory images. |
| Meridian synthetic hospital | WORKING | Deterministic synthetic generation, package export/import, hashes and research truth separation. |
| MFAI-Core v3 model | WORKING — RESEARCH | Verified 41-input local bundle; seven scores, calibration, confidence flag and sensitivity explanation. |
| MFAI persistence/review | WORKING | Case/event/evidence/model provenance, duplicate reuse, explicit reanalysis lineage and review states. |
| Reports | WORKING | Stored report artifacts can include persisted MFAI results without rerunning inference. |
| Research governance | WORKING | TRAIN/VALIDATION/ROBUSTNESS separation; LOCKED_TEST exactly once; immutable result hash. |
| Phase 2 web checklist | WORKING / 40 | Fixed 40-capability matrix retained; targeted and full regression provide executable evidence. |
| Backups and migrations | WORKING | SQLite development backup/verification; Alembic head `j23a20260922`; schema drift clean. Production uses managed PostgreSQL recovery. |
| Historical Phase 3 original-file availability | DEMO DATA GAP | Six historical tool-run rows reference original uploads no longer present in current storage. Metadata/hashes are retained; no bytes were reconstructed. New authorized synthetic evidence can be imported for a fresh live demo. |
| Real hospital connectivity | NOT IMPLEMENTED | No production EHR, PACS, LIS, pharmacy, SIEM, AD or device connector. |
| Real-world AI validity | NOT ESTABLISHED | All model development/evaluation data are synthetic. |
| Production deployment | PREPARED, NOT LIVE | Render Blueprint, PostgreSQL, Redis-backed limits, private persistent storage, health checks, and secure worker protocol are implemented and tested locally. A public URL does not yet exist; Render/Git hosting authentication and paid-resource approval remain external steps. |

## Frozen v3 result

- Candidate: C32_WEIGHTED, architecture 41–32–16–8–7.
- Model identity: `e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`.
- Locked-test access/evaluation: 1/1; post-test tuning: NONE.
- Locked accuracy 0.8535; macro F1 0.8803; balanced accuracy 0.9399; weighted F1 0.8505.
- Locked NORMAL false-positive rate 0.3479 is a material known limitation.
- Final suite: 2,054 passed, 1 expected skip, 0 failures/errors, 1 warning.
- Final verified online backup: `BK-2026-0007`.
