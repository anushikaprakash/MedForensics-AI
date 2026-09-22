from html import escape
import json
def render(report):
    meta=report["report"];case=report["case"];parts=["<!doctype html><html><head><meta charset='utf-8'><title>"+escape(meta["title"])+"</title><style>body{font:14px Arial;color:#172b4d;max-width:1000px;margin:40px auto;line-height:1.5}h1,h2{color:#123a63}header{border-bottom:4px solid #16b8c8}table{border-collapse:collapse;width:100%;font-size:12px}td,th{border:1px solid #ccd6e0;padding:6px;text-align:left;vertical-align:top}.warning{background:#fff5d6;padding:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body><header><h1>MedForensics AI - Forensic Investigation Report</h1><h2>"+escape(meta["title"])+"</h2><p>"+escape(case["number"])+" | "+escape(meta["type"])+" | Report version "+str(meta["version"])+" | "+escape(meta["reference"])+" | Application v"+escape(meta["application_version"])+"</p></header><div class='warning'>"+escape(meta["disclaimer"])+"</div>"]
    for section in report["sections"]:
        parts.append("<section id='"+escape(section["key"])+"'><h2>"+escape(section["title"])+"</h2><pre>"+escape(json.dumps(section["data"],indent=2,ensure_ascii=False,default=str))+"</pre></section>")
    parts.append("</body></html>");return "".join(parts)
