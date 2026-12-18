from __future__ import annotations

import hashlib

DEMO_EMAILS = {"aarav@cmrcet.demo", "rep@cmrcet.demo", "admin@cmrcet.demo"}
HOLDOUT_PERCENT = 15


def cohort_for_email(email: str) -> str:
    """Deterministic 15% holdout assignment so the pilot can measure lift vs. treated students."""
    normalized = email.strip().lower()
    if normalized in DEMO_EMAILS:
        return "treated"
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) % 100
    return "holdout" if bucket < HOLDOUT_PERCENT else "treated"
