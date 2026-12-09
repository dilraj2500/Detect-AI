"""Agent 5 — identifies explicit blockers without inferring productivity or delays."""
from __future__ import annotations
import re

def find_blocker(text: str) -> str | None:
    match=re.search(r"(?:blocked|waiting(?: for)?|dependency(?: on)?)\s*(.{0,120})",text,re.I)
    return match.group(0).strip() if match else None
