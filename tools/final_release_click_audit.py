"""Authenticated, non-destructive acceptance audit for the prepared investigation."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    ConnectedInvestigation, Evidence, ForensicAcquisition, ForensicFinding,
    ForensicToolRun, MFAIAnalysisRun, ReportGenerationRun, TimelineRun, User,
)


def main() -> None:
    app = create_app({"WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False})
    results: list[dict] = []
    with app.app_context():
        actor = db.session.scalar(db.select(User).where(
            User.role == "Administrator", User.is_active.is_(True)
        ).order_by(User.id))
        investigation = db.session.scalar(db.select(ConnectedInvestigation).where(
            ConnectedInvestigation.investigation_reference == "INV-2026-0001"
        ))
        if actor is None or investigation is None:
            raise SystemExit("Prepared Administrator or INV-2026-0001 is missing.")
        case_id = investigation.case_id
        evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case_id).order_by(Evidence.id)).all()
        timeline = db.session.scalar(db.select(TimelineRun).where(
            TimelineRun.run_reference == "TL-2026-0029"))
        finding = db.session.scalar(db.select(ForensicFinding).where(
            ForensicFinding.finding_number == "FD-2026-000097"))
        mfai = db.session.scalar(db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.run_reference == "MFAI-2026-000451"))
        report = db.session.scalar(db.select(ReportGenerationRun).where(
            ReportGenerationRun.run_reference == "RP-2026-0029"))
        fresh_investigation = db.session.scalar(db.select(ConnectedInvestigation).where(
            ConnectedInvestigation.investigation_reference == "INV-2026-0005"))
        fresh_report = db.session.scalar(db.select(ReportGenerationRun).where(
            ReportGenerationRun.run_reference == "RP-2026-0033"))
        acquisition = db.session.scalar(db.select(ForensicAcquisition).where(
            ForensicAcquisition.case_id == case_id).order_by(ForensicAcquisition.id.desc()))
        tool_runs = db.session.scalars(db.select(ForensicToolRun).where(
            ForensicToolRun.id.in_((14, 15, 16, 17))).order_by(ForensicToolRun.id)).all()
        client = app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(actor.id)
            session["_fresh"] = True
            session["session_version"] = actor.session_version
            session["last_activity"] = datetime.now(timezone.utc).timestamp()

        paths = [
            "/", "/investigations/start", "/cases-and-incidents", "/forensic-tools",
            "/investigations/1?tab=overview", "/investigations/1?tab=evidence",
            "/investigations/1?tab=ai", "/investigations/1?tab=forensics",
            "/investigations/1?tab=report", f"/cases/{case_id}/timeline",
            f"/timeline/runs/{timeline.id}", f"/findings/{finding.id}",
            f"/mfai/runs/{mfai.id}", f"/cases/{case_id}/mfai",
            f"/cases/{case_id}/mfai/status", f"/cases/{case_id}/tools",
            f"/forensic-tools/acquisition?case_id={case_id}", f"/reports/{report.id}",
            f"/reports/{report.id}/preview",
        ]
        if fresh_investigation and fresh_report:
            paths.extend((f"/investigations/{fresh_investigation.id}?tab=overview",
                          f"/investigations/{fresh_investigation.id}?tab=ai",
                          f"/investigations/{fresh_investigation.id}?tab=forensics",
                          f"/investigations/{fresh_investigation.id}?tab=report",
                          f"/cases/{fresh_investigation.case_id}/reports",
                          f"/reports/{fresh_report.id}", f"/reports/{fresh_report.id}/download/pdf"))
        if timeline.entries:
            paths.append(f"/timeline/entries/{timeline.entries[0].id}")
        if acquisition:
            paths.append(f"/forensic-acquisitions/{acquisition.id}")
        if evidence:
            paths.extend((f"/evidence/{evidence[0].id}", f"/evidence/{evidence[0].id}/events",
                          f"/evidence/{evidence[0].id}/parsing-runs",
                          f"/cases/{case_id}/tools?evidence_id={evidence[0].id}&tool=wireshark"))
        paths.extend(f"/tool-runs/{row.id}" for row in tool_runs)

        required_content = {
            "/tool-runs/14": (b"DESKTOP REVIEW REQUIRED", b"Required human-in-the-loop bridge", b"Source evidence SHA-256", b"Provenance"),
            "/tool-runs/15": (b"Decoded 1 packet(s) across 1 protocol stacks", b"eth:ethertype:ip:udp:data"),
            "/tool-runs/16": (b"MEDFORENSICS_SYNTHETIC_DEMO_MARKER", b"match"),
            "/tool-runs/17": (b"Extracted 22 metadata field(s)", b"Raw Metadata", b"Important Metadata", b"AI-Assisted Interpretation"),
            f"/mfai/runs/{mfai.id}": (b"41", b"Human review"),
            f"/cases/{case_id}/tools": (b"Correlation", b"Wireshark", b"Volatility"),
            f"/reports/{report.id}": (report.run_reference.encode(), b"Verified"),
        }

        for path in paths:
            response = client.get(path, follow_redirects=True)
            missing = [value.decode("utf-8", "replace") for value in required_content.get(path, ())
                       if value not in response.data]
            results.append({"method": "GET", "path": path, "status": response.status_code,
                            "bytes": len(response.data), "title_present": b"<title>" in response.data,
                            "content_type": response.content_type,
                            "pdf_signature": response.data.startswith(b"%PDF-") if path.endswith("/download/pdf") else None,
                            "missing_required_content": missing})
        if evidence:
            response = client.post(f"/investigations/1/evidence/{evidence[0].id}/verify", follow_redirects=True)
            results.append({"method": "POST", "path": "prepared evidence integrity verification",
                            "status": response.status_code, "bytes": len(response.data),
                            "title_present": b"<title>" in response.data})
        response = client.post("/investigations/1/report/verify", follow_redirects=True)
        results.append({"method": "POST", "path": "prepared report integrity verification",
                        "status": response.status_code, "bytes": len(response.data),
                        "title_present": b"<title>" in response.data})

    failures = [item for item in results if item["status"] >= 400 or item["bytes"] < 100
                or (item.get("path", "").endswith("/download/pdf") and (not item.get("pdf_signature") or item.get("content_type") != "application/pdf"))
                or item.get("missing_required_content")]
    payload = {
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "investigation": "INV-2026-0001", "case": "MF-2026-0026",
        "requests": len(results), "http_500_count": sum(item["status"] >= 500 for item in results),
        "http_404_count": sum(item["status"] == 404 for item in results),
        "blank_page_count": sum(item["bytes"] < 100 for item in results),
        "failures": failures, "results": results,
    }
    output = ROOT / "reports" / "FINAL_RELEASE_CLICK_AUDIT.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
