import json
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle

def _safe(value):return str(value or "Not recorded").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
def _summary(value):
    rendered=json.dumps(value,ensure_ascii=True,default=str) if isinstance(value,(dict,list)) else str(value or "Not recorded")
    return rendered if len(rendered)<=600 else rendered[:600]+" ... [complete data in JSON export]"
def render(report,path):
    meta=report["report"];case=report["case"];styles=getSampleStyleSheet();styles.add(ParagraphStyle(name="Cover",parent=styles["Title"],fontSize=24,leading=30,textColor=colors.HexColor("#123A63"),alignment=TA_CENTER));styles.add(ParagraphStyle(name="Small",parent=styles["BodyText"],fontSize=8,leading=10));story=[Spacer(1,35*mm),Paragraph("MedForensics AI",styles["Cover"]),Spacer(1,8*mm),Paragraph("Forensic Investigation Report",styles["Title"]),Spacer(1,12*mm),Paragraph(_safe(meta["title"]),styles["Heading1"]),Spacer(1,8*mm)]
    for label,value in (("Case",case["number"]),("Report type",meta["type"]),("Prepared by",meta.get("prepared_by")),("Prepared for",meta.get("prepared_for")),("Report version",meta["version"]),("Application version",meta["application_version"]),("Report reference",meta["reference"])):story.append(Paragraph(f"<b>{label}:</b> {_safe(value)}",styles["BodyText"]))
    story.extend([Spacer(1,14*mm),Paragraph("CONFIDENTIAL - AUTHORIZED INVESTIGATION USE",styles["Heading3"]),Paragraph(_safe(meta["disclaimer"]),styles["BodyText"]),PageBreak()])
    for section in report["sections"]:
        story.append(Paragraph(_safe(section["title"]),styles["Heading1"]));data=section["data"]
        if isinstance(data,list):
            if not data:story.append(Paragraph("No records available for this selected section.",styles["BodyText"]))
            else:
                for item in data[:60]:story.append(Paragraph(_safe(json.dumps(item,ensure_ascii=True,default=str)),styles["Small"]));story.append(Spacer(1,2*mm))
                if len(data)>60:story.append(Paragraph(f"{len(data)-60} additional records are available in the JSON export.",styles["BodyText"]))
        elif isinstance(data,dict):
            rows=[[Paragraph("Field",styles["Small"]),Paragraph("Value",styles["Small"])]]+[[Paragraph(_safe(k),styles["Small"]),Paragraph(_safe(_summary(v)),styles["Small"])] for k,v in data.items()]
            table=Table(rows,colWidths=[45*mm,120*mm],repeatRows=1);table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#123A63")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.25,colors.grey),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4)]));story.append(table)
        else:story.append(Paragraph(_safe(data),styles["BodyText"]))
        story.append(PageBreak())
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont("Helvetica",8);canvas.setFillColor(colors.HexColor("#43566b"));canvas.drawString(18*mm,12*mm,f"Case {case['number']} | {meta['reference']} | Confidential");canvas.drawRightString(192*mm,12*mm,f"Page {doc.page}");canvas.restoreState()
    SimpleDocTemplate(str(path),pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=18*mm,bottomMargin=20*mm,title=meta["title"],author="MedForensics AI").build(story,onFirstPage=footer,onLaterPages=footer)
