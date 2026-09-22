# MedForensics AI v1.0 Architecture Summary

## Deployment Shape

MedForensics AI is a Flask application factory served locally by the development server or Waitress. SQLAlchemy/Alembic manage a file-backed SQLite database. Uploaded evidence, generated report packages, and backups live in separate controlled filesystem roots. Optional AI is an outbound, explicitly enabled boundary.

## Data Flow

```text
Authenticated browser
  -> role + case authorization
  -> Case
  -> Evidence metadata + immutable stored bytes + SHA-256 + evidence audit
  -> ParsingRun + NormalizedEvent (source evidence/raw reference)
  -> TimelineRun + TimelineEntry (normalized event reference)
  -> DetectionRun + ForensicFinding + FindingEventLink
  -> AIAnalysisRun/AIInsight (optional, structured context, validated references)
  -> Claim + VerificationRun + VerificationRecordLink + investigator review
  -> ReportConfiguration + versioned report files + ReportReferenceLink
  -> SecurityAuditLog and verified SQLite backup manifest
```

## Major Components

- **Evidence Sources:** Synthetic CSV/JSON/TXT/LOG records uploaded through constrained forms.
- **Evidence Parser:** Deterministic format parsers normalize recognized fields and retain warnings/provenance.
- **Evidence Database:** SQLite stores cases, metadata, events, derived runs, references, reviews, audit records, and sequences; original file bytes remain in controlled storage.
- **AI Analysis Engine:** Optional provider abstraction with bounded/redacted context, schema validation, reference grounding, and immutable assistance records.
- **Timeline Engine:** Stable oldest-first reconstruction with unresolved-time separation and non-evidentiary annotations.
- **Claim Verification:** Atomic element extraction, same-case matching, transparent scores, five outcomes, immutable runs, and separate human review.
- **Report Generator:** Reproducible HTML/PDF/JSON/manifest packages with versioning, snapshot/hash integrity, source links, and stale-state detection.
- **Dashboard:** Authorization-scoped aggregate metrics, recent cases/findings/activity, and safe system states.
- **Security Boundary:** Login/session/CSRF/rate-limit controls, role/case policy, indirect object resolution, response headers, secure downloads, security audit, and fail-closed production configuration.

## Invariants

1. Uploaded evidence bytes are never rewritten by analysis.
2. The original SHA-256 hash is never silently replaced.
3. Derived records belong to exactly one case and references are same-case validated.
4. Missing timestamps, evidence, and support are explicit; the system does not invent values.
5. AI assistance and investigator annotations are not original evidence.
6. Historical verification/report runs are retained and marked stale when context changes.
7. Browser responses do not reveal physical storage paths, secrets, password hashes, or session values.

## Scale Boundary

Pagination and filter indexes bound common list views, while AI context/export volumes are explicitly capped. SQLite and local filesystem storage remain a deliberate single-instance limitation. High availability, multi-node concurrency, object storage, remote immutable logging, SSO/MFA, and organization-wide monitoring are outside v1.0.
