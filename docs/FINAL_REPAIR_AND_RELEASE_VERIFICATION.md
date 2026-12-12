# Final Repair and Release Verification

Date: 28 September 2026.

## Safe restoration point

- Before-repair commit: `2fcfa1d40d76bb7d1ac57c0045647a3de8a86ed3`
- Commit label: `FINAL-BEFORE-REPAIR-AND-RELEASE`
- Migration head before/after repair: `m28a20260928`
- MedForensics online backup: `BK-2026-0011`, manifest/hash/integrity verified
- Meridian online backup SHA-256: `a7eb02161f2b0df5969e38f4a2ed6e7b972a96866599897ea2f1aa4f6320a186`, `quick_check=ok`
- Prepared investigation synthetic artifacts copied non-destructively to `backups/final-before-repair-assets-20260928/`

All requested prepared records were verified before repair. None was deleted or recreated.

## Tool-run compatibility repair

At the restoration checkpoint, direct authenticated factory requests to `/tool-runs/14` through `/tool-runs/17` already returned HTTP 200, and no retained server traceback existed. Therefore no unsupported traceback cause is claimed. The prior browser failure was consistent with the previously running stale code/schema process; a normal restart on migration head removed that runtime mismatch. The route is additionally hardened for historical `NULL`, invalid, scalar and dictionary result payloads, and the template now uses explicit safe fallbacks for optional historical context.

The final authenticated audit proves:

- `/tool-runs/14`: HTTP 200, `DESKTOP REVIEW REQUIRED`, source hash/provenance and real handoff instructions; no invented Autopsy result.
- `/tool-runs/15`: HTTP 200, persisted one-packet `eth:ethertype:ip:udp:data` TShark result.
- `/tool-runs/16`: HTTP 200, real `MEDFORENSICS_SYNTHETIC_DEMO_MARKER` match.
- `/tool-runs/17`: HTTP 200, 22 persisted metadata fields plus distinct Raw Metadata, Important Metadata and AI-Assisted Interpretation areas.

## Persistent Meridian connector repair

Root cause: both clients depended on `MERIDIAN_MONITORING_TOKEN` process environment state. The prior launcher supplied a literal only to its child environment, while normal starts or restarted processes could load an empty token. The application correctly rejected that state as not configured.

Repair: development/local starts now atomically create a random credential in ignored `instance/local_connector.json` and both application factories read that same file. Explicit environment configuration still wins. Production never uses this bootstrap. Bearer authentication remains required. The committed launcher contains no token.

The Start Investigation page now performs an authenticated live health check and shows service, authentication, base URL, timestamp and actionable status/retry. Server-side creation rechecks health before it creates a connected case, preventing an orphaned connected investigation when Meridian is unavailable.

## Fresh real acceptance investigation

- Investigation: `INV-2026-0004` (database ID 4)
- Case: `MF-2026-0029`
- Meridian simulation: `SIM-2026-0014`
- Evidence: 10 verified items
- Normalized events: 57
- Timeline: `TL-2026-0031`
- Detection: `DR-2026-0042`
- MFAI-Core v3: 56 persisted runs (`MFAI-2026-000530` through `MFAI-2026-000585`)
- Tool runs: Autopsy `FTR-2026-000022`; TShark `FTR-2026-000023`; YARA `FTR-2026-000024`; ExifTool `FTR-2026-000025`
- Volatility: `NEEDS EVIDENCE`; Wireshark: `READY`
- Human review: `SUPPORTED`
- Report: `RP-2026-0031`
- Report SHA-256: `2120fe5ff1c02f677e363de4603a9984c44d9704fcc2f3fd0d95ea7b86d348ff`, integrity `Verified`

Two normal launcher restarts were performed without manual connector configuration. MedForensics and Meridian each returned HTTP 200; authenticated connector health returned `ok`; the local credential file creation/write timestamp remained unchanged.

## Acceptance and regression

- Focused repair regression: **44 passed**
- Authenticated prepared-investigation audit: **27 requests**, 0 HTTP 500, 0 HTTP 404, 0 blank pages, 0 missing required content
- Database: MedForensics `quick_check=ok`; Meridian `quick_check=ok`
- Alembic: current `m28a20260928`; `db check` reported no new upgrade operations
- Full required command: `2122 passed, 1 skipped, 1 warning` in `2832.64s`; 0 failures, 0 errors

The isolated copy booted and passed its 27-request acceptance audit. An intentionally broad copied-source test selection also demonstrated the external prerequisite boundary: 11 tests that directly execute YARA/ExifTool failed when those non-bundled executables were absent. This is not represented as a passing execution check; the release-safe repair tests are run separately, and the exact external installation paths are documented in `FINAL_RELEASE_PREREQUISITES.md`.

The one warning is the known SQLAlchemy identity-map warning in the evidence-number non-reuse test. The skip is the intentional locked-evaluation guard.

