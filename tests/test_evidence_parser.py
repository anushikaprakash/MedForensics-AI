import json
from medforensics.evidence_parser import parse_evidence

def test_csv_and_json_parsing(tmp_path):
    csv=tmp_path/"a.csv"; csv.write_text("timestamp,event_type,details\n2026-01-01T00:00:00Z,login,ok\n",encoding="utf-8")
    js=tmp_path/"a.json"; js.write_text(json.dumps([{"timestamp":"2026-01-02T00:00:00Z","event_type":"process"}]),encoding="utf-8")
    assert parse_evidence(csv)[0]["event_type"] == "login"
    assert parse_evidence(js)[0]["event_type"] == "process"

def test_rejects_unknown_type(tmp_path):
    f=tmp_path/"e.txt"; f.write_text("x")
    try: parse_evidence(f)
    except ValueError: pass
    else: assert False
