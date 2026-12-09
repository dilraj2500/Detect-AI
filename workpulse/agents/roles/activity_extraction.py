"""Agent 1 — converts authorized raw text into a structured work activity."""
from __future__ import annotations
import re
from ...schemas import Extraction

STATUS_WORDS={"completed":"COMPLETED","finished":"COMPLETED","merged":"COMPLETED","fixed":"COMPLETED","started":"STARTED","begin":"STARTED","working":"IN_PROGRESS","reviewing":"IN_PROGRESS","blocked":"BLOCKED","waiting":"BLOCKED","pending":"PENDING"}

def extract_activity(text: str, employee_hint: str | None = None, project_hint: str | None = None) -> Extraction | None:
    clean=" ".join(text.split())
    if len(clean)<8 or re.search(r"unsubscribe|sale ends|promotional",clean,re.I): return None
    action=next((status for word,status in STATUS_WORDS.items() if word in clean.lower()),"UNKNOWN")
    return Extraction(employee_hint=employee_hint,project_hint=project_hint,title=re.split(r"[.!?]",clean)[0][:220],description=clean[:1800],action=action,confidence=.82 if action!="UNKNOWN" else .5)
