"""
corrections/utils.py
Splits a reviewer's multi-line correction text into individual
trackable CorrectionItem rows.

Example input:
    "1. Improve methodology
     2. Add references
     3. Update literature review"

Produces 3 separate CorrectionItem rows, each independently trackable.
"""

import re
from .models import CorrectionItem

NUMBERED_PREFIX_RE = re.compile(r"^\s*\d+[\.\)\-]?\s*")


def create_items_from_text(proposal, text, raised_by, raised_by_role,
                            proposal_review=None, advisor_review=None):
    """
    Split multi-line correction text into individual CorrectionItem rows.
    Lines beginning with a number ("1.", "2)", "3 -") are stripped of that
    prefix. Blank lines are ignored.

    Returns the list of created CorrectionItem objects.
    """
    if not text or not text.strip():
        return []

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    items = []

    for i, line in enumerate(lines, start=1):
        clean = NUMBERED_PREFIX_RE.sub("", line)
        item = CorrectionItem.objects.create(
            proposal=proposal,
            proposal_review=proposal_review,
            advisor_review=advisor_review,
            raised_by=raised_by,
            raised_by_role=raised_by_role,
            order=i,
            description=clean,
        )
        items.append(item)

    return items