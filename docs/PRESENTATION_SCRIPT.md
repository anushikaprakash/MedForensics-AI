# MedForensics AI v1.0 Technical Presentation Script

## Opening (1 minute)

“MedForensics AI is an investigator-assistance platform for healthcare digital forensics. It brings case access, evidence integrity, parsing, timeline reconstruction, explainable rules, grounded AI, deterministic claim checking, reporting, audit, and backup into one traceable workflow. Today’s Meridian case is entirely synthetic.”

## Problem and Architecture (2 minutes)

Explain that healthcare incidents produce heterogeneous logs whose context is fragmented. Show the flow: controlled evidence intake -> immutable hash/provenance -> normalized events -> deterministic timeline/rules -> separately labeled AI/claims -> versioned reports -> audit/backup. Emphasize that each derived layer stores references to the preceding layer.

## Live Investigation (7 minutes)

1. Sign in and show role/case scoping on the dashboard.
2. Open the Meridian case and explain record-derived progress.
3. Show evidence hashes and source types.
4. Search authentication events and build the timeline.
5. Show all seven detection rules and one supporting-event chain.
6. Compare a supported claim with an insufficient or intent claim.
7. Generate/verify the report and show its application version, report reference, source hashes, and audit event.

## Safety and Research Value (2 minutes)

Explain that AI is optional, receives only structured bounded context, and is rejected when its references are invalid. Explain how claim outcomes and deterministic rule thresholds support repeatable experiments without treating AI prose as fact.

## Close (1 minute)

“v1.0 is complete for controlled synthetic academic demonstration. It is not a clinical or legal decision system and does not claim formal compliance. Production use would require independent privacy/security review, host/TLS hardening, monitoring, retention and legal-hold policy, capacity validation, and accountable approval.”

## Suggested Questions

- **Why not store the submitted filename directly?** Generated names reduce path/collision risk while preserving a sanitized display name.
- **Does Verified mean authentic?** No. It means current bytes match the originally recorded SHA-256 hash.
- **Can AI invent evidence?** Invalid/invented references are rejected; AI records remain separate assistance and cannot mutate source records.
- **Why SQLite?** It fits the local single-instance academic scope; multi-user production scale is a documented future architecture decision.
- **Can this use real patient data?** Not under the v1.0 demonstration authorization.
