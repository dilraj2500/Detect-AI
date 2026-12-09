"""Single registry for the seven implemented WorkPulse agent roles."""

AGENT_CATALOG = [
    {"agent": "1. Activity Extraction", "responsibility": "Raw source → structured work activity", "graph": "Ingestion"},
    {"agent": "2. Context Linking", "responsibility": "Activity → project context with review flag", "graph": "Ingestion"},
    {"agent": "3. Task Status", "responsibility": "Chronological, cautious task state", "graph": "Ingestion"},
    {"agent": "4. Evidence Verification", "responsibility": "Claim vs independent proof", "graph": "Ingestion"},
    {"agent": "5. Blocker Detection", "responsibility": "Explicit dependency/blocker detection", "graph": "Ingestion"},
    {"agent": "6. Reporting", "responsibility": "Grounded processing and review summary", "graph": "Ingestion"},
    {"agent": "7. Manager Agent", "responsibility": "Plan, retrieve, decide, draft, audit", "graph": "Manager"},
]
