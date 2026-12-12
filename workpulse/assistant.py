import re
from sqlalchemy import select
from .models import Task, NormalizedActivity, Evidence
from .local_ai import generate
from .retrieval import retrieve_tasks
from .guardrails import validate_model_answer, validate_question
from .language import no_records_message, response_language

def _requested_status(question: str) -> str | None:
    """Recognize the common Hindi/Hinglish manager intent before local retrieval."""
    q = question.casefold()
    if any(word in q for word in ("blocked", "blocker", "atka", "atki", "ruka", "ruki", "रुका", "रुकी", "अटका", "अटकी")):
        return "BLOCKED"
    if any(word in q for word in ("pending", "baaki", "baqi", "बाकी", "लंबित")):
        return "PENDING"
    if any(word in q for word in ("complete", "completed", "completion", "poora", "pura", "done", "finish", "finished", "पूरा", "पूरी", "किया", "की")):
        return "COMPLETED"
    return ""

def _mentioned_employee_ids(tasks, question: str) -> set[int]:
    """Match a demo employee in English, Hinglish, or a common Hindi spelling."""
    q = question.casefold()
    hindi_names = {"rahul": "राहुल", "priya": "प्रिया", "arjun": "अर्जुन", "sara": "सारा", "neha": "नेहा"}
    matches = set()
    for task in tasks:
        if not task.employee:
            continue
        name = task.employee.name.casefold()
        first = name.split()[0]
        if first in q or name in q or hindi_names.get(first, "") in q:
            matches.add(task.employee_id)
    return matches

def _verified_summary(session, tasks, status: str, language: str) -> str:
    copy = {
        "english": {
            "COMPLETED": "According to the available records, these tasks are completed:",
            "BLOCKED": "According to the available records, these tasks are currently blocked:",
            "PENDING": "According to the available records, these tasks are pending:",
            "person": "Person", "project": "Project", "evidence": "Evidence", "missing": "No source URL available",
        },
        "hindi": {
            "COMPLETED": "उपलब्ध रिकॉर्ड के अनुसार, ये काम पूरे हुए हैं:",
            "BLOCKED": "उपलब्ध रिकॉर्ड के अनुसार, ये काम अभी रुके हुए हैं:",
            "PENDING": "उपलब्ध रिकॉर्ड के अनुसार, ये काम अभी लंबित हैं:",
            "person": "व्यक्ति", "project": "प्रोजेक्ट", "evidence": "प्रमाण", "missing": "कोई source URL उपलब्ध नहीं",
        },
        "hinglish": {
            "COMPLETED": "Available records ke hisaab se, ye kaam complete hue hain:",
            "BLOCKED": "Available records ke hisaab se, ye kaam abhi blocked hain:",
            "PENDING": "Available records ke hisaab se, ye kaam pending hain:",
            "person": "Person", "project": "Project", "evidence": "Proof", "missing": "Koi source URL available nahi hai",
        },
    }[language]
    lines = []
    for task in tasks[:8]:
        evidence = session.scalars(select(Evidence).where(Evidence.task_id == task.id)).first()
        reference = evidence.source_url if evidence and evidence.source_url else copy["missing"]
        employee = task.employee.name if task.employee else "Unassigned"
        project = task.project.name if task.project else "Unmapped"
        lines.append(f"• {task.title}\n  {copy['person']}: {employee} | {copy['project']}: {project} | {copy['evidence']}: {reference}")
    return copy[status] + "\n\n" + "\n\n".join(lines)


def _evidence_fallback(session, tasks, language: str) -> str:
    """Keep the no-model answer in the same language as the user's question."""
    copy = {
        "english": {"lead": "Evidence-based results:", "person": "Person", "project": "Project", "status": "Status", "evidence": "Evidence", "missing": "No evidence reference"},
        "hinglish": {"lead": "Available records ke hisaab se:", "person": "Person", "project": "Project", "status": "Status", "evidence": "Proof", "missing": "Koi evidence reference available nahi hai"},
        "hindi": {"lead": "\u0909\u092a\u0932\u092c\u094d\u0927 \u0930\u093f\u0915\u0949\u0930\u094d\u0921 \u0915\u0947 \u0906\u0927\u093e\u0930 \u092a\u0930:", "person": "\u0935\u094d\u092f\u0915\u094d\u0924\u093f", "project": "\u092a\u094d\u0930\u094b\u091c\u0947\u0915\u094d\u091f", "status": "\u0938\u094d\u0925\u093f\u0924\u093f", "evidence": "\u092a\u094d\u0930\u092e\u093e\u0923", "missing": "\u0915\u094b\u0908 \u092a\u094d\u0930\u092e\u093e\u0923 \u0930\u0947\u092b\u0930\u0947\u0902\u0938 \u0909\u092a\u0932\u092c\u094d\u0927 \u0928\u0939\u0940\u0902 \u0939\u0948"},
    }[language]
    lines = []
    for task in tasks[:8]:
        evidence = session.scalars(select(Evidence).where(Evidence.task_id == task.id)).first()
        reference = evidence.source_url if evidence and evidence.source_url else copy["missing"]
        employee = task.employee.name if task.employee else "Unassigned"
        project = task.project.name if task.project else "Unmapped"
        lines.append(f"- {task.title}\n  {copy['person']}: {employee} | {copy['project']}: {project} | {copy['status']}: {task.status} | {copy['evidence']}: {reference}")
    return copy["lead"] + "\n\n" + "\n\n".join(lines)

def answer(session, question:str)->str:
    question_check=validate_question(question)
    if not question_check.allowed:
        return f"Guardrail validation blocked this request: {question_check.reason}"
    question=question_check.value
    language=response_language(question)
    tasks=session.scalars(select(Task).order_by(Task.updated_at.desc())).all()
    status=_requested_status(question)
    employee_ids=_mentioned_employee_ids(tasks, question)
    candidates=[task for task in tasks if not employee_ids or task.employee_id in employee_ids]
    if status:
        selected=[task for task in candidates if task.status==status]
    else:
        # FAISS ranks local SQLite records; this never transmits source content.
        ranked=retrieve_tasks(session,question)
        selected=[task for task in ranked if not employee_ids or task.employee_id in employee_ids]
    selected=selected or candidates[:8]
    if not selected:return no_records_message(language)
    if status:
        return _verified_summary(session, selected, status, language)
    facts=[]
    for t in selected[:8]:
        ev=session.scalars(select(Evidence).where(Evidence.task_id==t.id)).first();ref=ev.source_url if ev else "no evidence reference"
        facts.append(f"- {t.title} — {t.status}; employee: {t.employee.name if t.employee else 'unassigned'}; project: {t.project.name if t.project else 'unmapped'}; evidence: {ref}")
    context="\n".join(facts)
    fallback=_evidence_fallback(session, selected, language)
    generated=generate(
        "Answer only from these records. Cite evidence references and do not invent facts. "
        "If multiple matching records are supplied, summarize all of them; never claim there are none. "
        "Language rule: answer in the same language and script as the question: English question in English, Devanagari Hindi question in Hindi, and Roman Hinglish question in Roman Hinglish. "
        "Leave only people names, project/task titles, statuses, and evidence URLs exactly as recorded. "
        f"Question: {question}\nRecords:\n{context}"
    )
    evidence_urls=[ev.source_url for task in selected[:8] if (ev:=session.scalars(select(Evidence).where(Evidence.task_id==task.id)).first()) and ev.source_url]
    return validate_model_answer(generated,evidence_urls,fallback)

def verify_work_claim(session, employee_id:int, claim:str)->dict:
    """Deterministic manager-facing yes/no claim check; never promotes an email claim to proof."""
    candidates=session.scalars(select(Task).where(Task.employee_id==employee_id)).all()
    terms={term for term in re.findall(r"[a-z0-9]+",claim.lower()) if len(term)>2 and term not in {"did","the","and","has","have","this","that","work","task"}}
    def score(task):
        hay=(task.title+" "+task.description+" "+(task.project.name if task.project else "")).lower()
        return sum(term in hay for term in terms)
    task=max(candidates,key=score,default=None)
    if not task or score(task)==0:
        return {"decision":"UNAVAILABLE","message":"No matching work record is available for this employee and claim.","evidence":[]}
    evidence=session.scalars(select(Evidence).where(Evidence.task_id==task.id)).all()
    statuses={item.verification_status for item in evidence}
    refs=[{"reference":item.source_url or "No source URL","verification":item.verification_status,"explanation":item.explanation} for item in evidence]
    if task.status=="COMPLETED" and "VERIFIED" in statuses:
        decision="CONFIRMED"; message="Yes. The task is marked completed and has independently verified evidence."
    elif task.status=="COMPLETED":
        decision="PARTIALLY_CONFIRMED"; message="The task is marked completed, but available evidence is not independent proof of completion."
    elif task.status=="BLOCKED":
        decision="NOT_CONFIRMED"; message="No. The latest known record shows this task is blocked."
    else:
        decision="NOT_CONFIRMED"; message=f"No. The latest known state is {task.status.replace('_',' ').lower()}."
    return {"decision":decision,"message":message,"task":task.title,"status":task.status,"project":task.project.name if task.project else "Unmapped","evidence":refs}
