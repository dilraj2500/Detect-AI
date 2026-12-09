from collections import Counter
from datetime import datetime
from html import escape
from io import BytesIO

import pandas as pd
from sqlalchemy import select

from .models import Task


def task_dataframe(session, employee_id=None, project_id=None):
    query=select(Task)
    if employee_id: query=query.where(Task.employee_id==employee_id)
    if project_id: query=query.where(Task.project_id==project_id)
    return pd.DataFrame([{
        "Task": task.title,
        "Employee": task.employee.name if task.employee else "Unassigned",
        "Project": task.project.name if task.project else "Unmapped",
        "Status": task.status,
        "Updated": task.updated_at,
    } for task in session.scalars(query).all()])


def report_text(session, report_type:str, employee_id=None, project_id=None):
    df=task_dataframe(session,employee_id,project_id)
    if df.empty: return "No matching tasks are available."
    counts=df.Status.value_counts().to_dict()
    scope=df.Employee.iloc[0] if employee_id else df.Project.iloc[0] if project_id else "all work"
    return f"{report_type} for {scope}: {len(df)} tracked tasks. Status counts: {counts}. Evidence references are available from each task detail."


def _short(value, limit):
    value=str(value or "-").strip()
    return value if len(value)<=limit else f"{value[:limit-3].rstrip()}..."


def report_pdf(title:str, text:str, tasks=(), evidences=(), blockers=()):
    """Return a multi-page, line-by-line manager report as PDF bytes."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    tasks,evidences,blockers=list(tasks),list(evidences),list(blockers)
    evidence_by_task={}
    for item in evidences: evidence_by_task.setdefault(item.task_id,[]).append(item)

    buffer=BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,leftMargin=14*mm,rightMargin=14*mm,topMargin=19*mm,bottomMargin=17*mm,title=f"Detect AI - {title}",author="Detect AI")
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Kicker",parent=styles["Normal"],fontName="Helvetica-Bold",fontSize=7.5,leading=10,textColor=colors.HexColor("#4F46E5"),spaceAfter=4))
    styles.add(ParagraphStyle(name="ReportTitle",parent=styles["Title"],fontName="Helvetica-Bold",fontSize=21,leading=25,textColor=colors.HexColor("#0F172A"),spaceAfter=5))
    styles.add(ParagraphStyle(name="BodyCopy",parent=styles["BodyText"],fontName="Helvetica",fontSize=9.2,leading=14,textColor=colors.HexColor("#334155"),spaceAfter=7))
    styles.add(ParagraphStyle(name="Section",parent=styles["Heading2"],fontName="Helvetica-Bold",fontSize=11,leading=14,textColor=colors.HexColor("#0F172A"),spaceBefore=13,spaceAfter=6))
    styles.add(ParagraphStyle(name="Cell",parent=styles["BodyText"],fontName="Helvetica",fontSize=7.4,leading=9.2,textColor=colors.HexColor("#1E293B")))
    styles.add(ParagraphStyle(name="CellStrong",parent=styles["BodyText"],fontName="Helvetica-Bold",fontSize=7.4,leading=9.2,textColor=colors.HexColor("#0F172A")))
    styles.add(ParagraphStyle(name="CellHeader",parent=styles["BodyText"],fontName="Helvetica-Bold",fontSize=7.4,leading=9.2,textColor=colors.white))
    styles.add(ParagraphStyle(name="Small",parent=styles["BodyText"],fontName="Helvetica",fontSize=7.5,leading=10,textColor=colors.HexColor("#64748B")))
    styles.add(ParagraphStyle(name="Footer",parent=styles["Normal"],fontName="Helvetica",fontSize=7.2,leading=9,textColor=colors.HexColor("#64748B"),alignment=TA_RIGHT))

    def para(value,style="Cell"):
        return Paragraph(escape(str(value or "-")),styles[style])

    def page_chrome(canvas,document):
        canvas.saveState()
        width,height=A4
        canvas.setStrokeColor(colors.HexColor("#E2E8F0"));canvas.line(14*mm,height-12*mm,width-14*mm,height-12*mm)
        canvas.setFont("Helvetica-Bold",7);canvas.setFillColor(colors.HexColor("#4F46E5"));canvas.drawString(14*mm,height-9*mm,"DETECT AI  |  PRIVATE EVIDENCE REPORT")
        canvas.setFont("Helvetica",7);canvas.setFillColor(colors.HexColor("#64748B"));canvas.drawRightString(width-14*mm,10*mm,f"Page {document.page}")
        canvas.restoreState()

    now=datetime.now().strftime("%d %b %Y, %I:%M %p")
    story=[
        Paragraph("WORK INTELLIGENCE REPORT",styles["Kicker"]),Paragraph(escape(title),styles["ReportTitle"]),
        Paragraph(f"Generated locally on {now}. Based only on connected or approved Detect AI records.",styles["Small"]),Spacer(1,5),
        HRFlowable(width="100%",thickness=.7,color=colors.HexColor("#CBD5E1"),spaceAfter=5),Paragraph("Executive summary",styles["Section"]),Paragraph(escape(text),styles["BodyCopy"]),
    ]

    counts=Counter(task.status or "UNKNOWN" for task in tasks)
    verified=sum(item.verification_status=="VERIFIED" for item in evidences)
    snapshot=Table([["TRACKED TASKS",str(len(tasks)),"COMPLETED",str(counts.get("COMPLETED",0)),"BLOCKED",str(counts.get("BLOCKED",0)),"VERIFIED EVIDENCE",str(verified)]],colWidths=[24*mm,13*mm,24*mm,13*mm,20*mm,13*mm,30*mm,13*mm])
    snapshot.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#F8FAFC")),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#E2E8F0")),("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),7.3),
        ("TEXTCOLOR",(0,0),(-1,-1),colors.HexColor("#334155")),("ALIGN",(1,0),(1,0),"CENTER"),("ALIGN",(3,0),(3,0),"CENTER"),("ALIGN",(5,0),(5,0),"CENTER"),("ALIGN",(7,0),(7,0),"CENTER"),
        ("TEXTCOLOR",(1,0),(1,0),colors.HexColor("#4F46E5")),("TEXTCOLOR",(3,0),(3,0),colors.HexColor("#15803D")),("TEXTCOLOR",(5,0),(5,0),colors.HexColor("#DC2626")),("TEXTCOLOR",(7,0),(7,0),colors.HexColor("#4F46E5")),
        ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),
    ]))
    story.extend([snapshot,Paragraph("Task register",styles["Section"])])

    headers=["#","Task","Owner","Project","Status","Last updated","Evidence"]
    rows=[[para(heading,"CellHeader") for heading in headers]]
    for index,task in enumerate(tasks,1):
        evidence_label=", ".join(item.verification_status.replace("_"," ").title() for item in evidence_by_task.get(task.id,[])) or "Not linked"
        rows.append([para(index),para(_short(task.title,62),"CellStrong"),para(task.employee.name if task.employee else "Unassigned"),para(task.project.name if task.project else "Unmapped"),para((task.status or "UNKNOWN").replace("_"," ").title()),para(task.updated_at.strftime("%d %b %Y, %I:%M %p") if task.updated_at else "-"),para(evidence_label)])
    if len(rows)==1: rows.append([para("-"),para("No matching tasks are available."),"","","","",""])
    register=Table(rows,colWidths=[8*mm,45*mm,25*mm,27*mm,20*mm,26*mm,28*mm],repeatRows=1,hAlign="LEFT")
    style=[("BACKGROUND",(0,0),(-1,0),colors.HexColor("#0F172A")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#CBD5E1")),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4)]
    status_colors={"COMPLETED":"#DCFCE7","IN_PROGRESS":"#DBEAFE","BLOCKED":"#FEE2E2","PENDING":"#FEF3C7"}
    for row,task in enumerate(tasks,1): style.append(("BACKGROUND",(4,row),(4,row),colors.HexColor(status_colors.get(task.status,"#E2E8F0"))))
    register.setStyle(TableStyle(style));story.append(register)

    story.append(Paragraph("Confirmed blockers",styles["Section"]))
    if blockers:
        rows=[[para("#","CellStrong"),para("Task / Project","CellStrong"),para("Blocker detail","CellStrong"),para("Detected","CellStrong")]]
        for index,blocker in enumerate(blockers,1):
            task=blocker.task
            label=f"{task.title if task else 'Unmapped task'} - {task.project.name if task and task.project else 'Unmapped project'}"
            rows.append([para(index),para(_short(label,85),"CellStrong"),para(blocker.description),para(blocker.detected_at.strftime("%d %b %Y") if blocker.detected_at else "-")])
        table=Table(rows,colWidths=[8*mm,48*mm,93*mm,28*mm],repeatRows=1,hAlign="LEFT")
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#FEF2F2")),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor("#991B1B")),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#FECACA")),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4)]));story.append(table)
    else: story.append(Paragraph("No confirmed blockers are recorded for this report scope.",styles["BodyCopy"]))

    story.append(Paragraph("Evidence register",styles["Section"]))
    if evidences:
        rows=[[para("#","CellStrong"),para("Task","CellStrong"),para("Verification","CellStrong"),para("Evidence detail","CellStrong"),para("Source","CellStrong")]]
        for index,item in enumerate(evidences,1):
            rows.append([para(index),para(_short(item.task.title if item.task else "Unmapped task",58),"CellStrong"),para(item.verification_status.replace("_"," ").title()),para(_short(item.explanation,165)),para(_short(item.source_url,42))])
        table=Table(rows,colWidths=[8*mm,42*mm,27*mm,75*mm,25*mm],repeatRows=1,hAlign="LEFT")
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#EEF2FF")),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor("#3730A3")),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#C7D2FE")),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4)]));story.append(table)
    else: story.append(Paragraph("No linked evidence is available for the listed tasks.",styles["BodyCopy"]))

    story.extend([Spacer(1,8),HRFlowable(width="100%",thickness=.5,color=colors.HexColor("#CBD5E1"),spaceAfter=5),Paragraph("Detect AI preserves source-level evidence. This report supports manager review and should not be used as a productivity score.",styles["Small"])])
    doc.build(story,onFirstPage=page_chrome,onLaterPages=page_chrome)
    buffer.seek(0)
    return buffer.getvalue()
