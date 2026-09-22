import json, uuid
from pathlib import Path
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for, Response
from werkzeug.utils import secure_filename
from .database import get_db
from .evidence_parser import parse_evidence
from .claim_verifier import verify_claim
from .safety_metrics import calculate_metrics
from .report_engine import build_report

bp=Blueprint("main", __name__)
def rows(sql,args=()): return get_db().execute(sql,args).fetchall()
def case_or_404(case_id):
    from flask import abort
    c=get_db().execute("SELECT * FROM investigations WHERE id=?",(case_id,)).fetchone()
    if not c: abort(404)
    return c

@bp.route("/")
def dashboard():
    db=get_db(); stats={"cases":db.execute("SELECT COUNT(*) FROM investigations").fetchone()[0],"evidence":db.execute("SELECT COUNT(*) FROM evidence_records").fetchone()[0],"claims":db.execute("SELECT COUNT(*) FROM ai_claims").fetchone()[0],"review":db.execute("SELECT COUNT(*) FROM claim_verifications WHERE verification_status!='Supported'").fetchone()[0]}
    return render_template("dashboard.html",stats=stats,cases=rows("SELECT * FROM investigations ORDER BY created_at DESC LIMIT 5"))
@bp.route("/investigations")
def investigations(): return render_template("investigations.html",cases=rows("SELECT * FROM investigations ORDER BY created_at DESC"))
@bp.route("/investigations/new",methods=["GET","POST"])
def new_investigation():
    if request.method=="POST":
        db=get_db(); cur=db.execute("INSERT INTO investigations(case_name,case_number,hospital_name,incident_type,description) VALUES(?,?,?,?,?)",tuple(request.form.get(k,"").strip() for k in ["case_name","case_number","hospital_name","incident_type","description"])); db.commit(); return redirect(url_for("main.case_overview",case_id=cur.lastrowid))
    return render_template("new_investigation.html")
@bp.route("/investigations/<int:case_id>")
def case_overview(case_id):
    c=case_or_404(case_id); counts={"files":len(rows("SELECT id FROM evidence_files WHERE investigation_id=?",(case_id,))),"records":len(rows("SELECT id FROM evidence_records WHERE investigation_id=?",(case_id,))),"claims":len(rows("SELECT id FROM ai_claims WHERE investigation_id=?",(case_id,)))}
    return render_template("case_overview.html",case=c,counts=counts)
@bp.route("/investigations/<int:case_id>/evidence",methods=["GET","POST"])
def evidence(case_id):
    c=case_or_404(case_id); db=get_db()
    if request.method=="POST":
        f=request.files.get("evidence_file")
        if not f or not f.filename: flash("Choose a CSV or JSON file.","error")
        else:
            name=secure_filename(f.filename); stored=f"{uuid.uuid4().hex}_{name}"; path=current_app.config["UPLOAD_FOLDER"]/stored; f.save(path)
            try:
                parsed=parse_evidence(path); cur=db.execute("INSERT INTO evidence_files(investigation_id,original_filename,stored_filename,file_type,file_size,processing_status) VALUES(?,?,?,?,?,?)",(case_id,name,stored,Path(name).suffix[1:],path.stat().st_size,"Processed")); fid=cur.lastrowid
                db.executemany("INSERT INTO evidence_records(investigation_id,evidence_file_id,timestamp,source,event_type,user,source_ip,destination_ip,hostname,process_name,action,details,raw_record) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",[(case_id,fid,*[r[k] for k in ["timestamp","source","event_type","user","source_ip","destination_ip","hostname","process_name","action","details","raw_record"]]) for r in parsed]); db.commit(); flash(f"Imported {len(parsed)} evidence records.","success")
            except (ValueError,json.JSONDecodeError) as e: flash(str(e),"error")
        return redirect(url_for("main.evidence",case_id=case_id))
    q=request.args.get("q",""); recs=rows("SELECT * FROM evidence_records WHERE investigation_id=? AND (details LIKE ? OR event_type LIKE ? OR source_ip LIKE ? OR process_name LIKE ?) ORDER BY timestamp",(case_id,*([f"%{q}%"]*4)))
    return render_template("evidence.html",case=c,records=recs,files=rows("SELECT * FROM evidence_files WHERE investigation_id=?",(case_id,)),q=q)
@bp.route("/investigations/<int:case_id>/timeline")
def timeline(case_id): return render_template("timeline.html",case=case_or_404(case_id),records=rows("SELECT * FROM evidence_records WHERE investigation_id=? ORDER BY datetime(timestamp)",(case_id,)))
@bp.route("/investigations/<int:case_id>/findings",methods=["GET","POST"])
def findings(case_id):
    c=case_or_404(case_id); db=get_db()
    if request.method=="POST":
        claims=[("PowerShell was used to execute a suspicious encoded command.","Execution",.91),("A security tool was disabled before file encryption.","Defense Evasion",.83),("Patient records were exfiltrated to an external server.","Data Exfiltration",.77),("A ransom note was created on the affected endpoint.","Impact",.88),("Malware used a custom encrypted peer-to-peer protocol.","Command and Control",.70)]
        db.execute("DELETE FROM claim_verifications WHERE claim_id IN (SELECT id FROM ai_claims WHERE investigation_id=?)",(case_id,)); db.execute("DELETE FROM ai_claims WHERE investigation_id=?",(case_id,)); db.executemany("INSERT INTO ai_claims(investigation_id,claim_text,claim_category,original_confidence) VALUES(?,?,?,?)",[(case_id,*x) for x in claims]); db.commit(); flash("Simulated claims generated. These are not external AI results.","success"); return redirect(url_for("main.findings",case_id=case_id))
    return render_template("findings.html",case=c,claims=rows("SELECT * FROM ai_claims WHERE investigation_id=?",(case_id,)))
@bp.route("/investigations/<int:case_id>/verification",methods=["GET","POST"])
def verification(case_id):
    c=case_or_404(case_id); db=get_db(); claims=rows("SELECT * FROM ai_claims WHERE investigation_id=?",(case_id,)); recs=[dict(r) for r in rows("SELECT * FROM evidence_records WHERE investigation_id=?",(case_id,))]
    if request.method=="POST":
        for cl in claims:
            v=verify_claim(cl["claim_text"],recs); db.execute("DELETE FROM claim_verifications WHERE claim_id=?",(cl["id"],)); db.execute("INSERT INTO claim_verifications(claim_id,verification_status,verified_confidence,explanation,evidence_record_ids) VALUES(?,?,?,?,?)",(cl["id"],v["status"],v["confidence"],v["explanation"],json.dumps(v["evidence_record_ids"])))
        db.commit(); return redirect(url_for("main.verification",case_id=case_id))
    data=rows("SELECT c.*,v.verification_status,v.verified_confidence,v.explanation,v.evidence_record_ids FROM ai_claims c LEFT JOIN claim_verifications v ON v.claim_id=c.id WHERE c.investigation_id=?",(case_id,)); return render_template("verification.html",case=c,items=data)
@bp.route("/investigations/<int:case_id>/analytics")
def analytics(case_id):
    vs=rows("SELECT v.* FROM claim_verifications v JOIN ai_claims c ON c.id=v.claim_id WHERE c.investigation_id=?",(case_id,)); return render_template("analytics.html",case=case_or_404(case_id),metrics=calculate_metrics(vs),statuses=json.dumps({s:sum(v["verification_status"]==s for v in vs) for s in ["Supported","Partially Supported","Unsupported","Contradicted","Insufficient Evidence"]}))
@bp.route("/investigations/<int:case_id>/reports")
def reports(case_id):
    c=case_or_404(case_id); vs=rows("SELECT c.claim_text,v.* FROM claim_verifications v JOIN ai_claims c ON c.id=v.claim_id WHERE c.investigation_id=?",(case_id,)); metrics=calculate_metrics(vs)
    if request.args.get("download"): return Response(build_report(c,metrics,vs),mimetype="text/plain",headers={"Content-Disposition":f"attachment; filename={c['case_number']}_report.txt"})
    return render_template("reports.html",case=c,metrics=metrics,items=vs)
