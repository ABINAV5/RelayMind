"""Knowledge checklist for an Accounts Payable handover.

The Interviewer uses this to find GAPS: topics with no facts in memory yet.
Coverage is computed from the ``topic:<slug>`` tags on the facts stored in
Hindsight, so it always reflects what the memory actually contains.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.memory.client import Memory


@dataclass(frozen=True)
class Topic:
    slug: str
    label: str
    hint: str  # what "covered" means, given to the LLM


TOPICS: list[Topic] = [
    Topic("vendor-quirks", "Vendor quirks", "habits/problems of specific vendors and how to handle them"),
    Topic("approvals", "Approval matrix", "who approves which invoice values"),
    Topic("payments", "Payment runs", "payment schedule, bank upload, advances"),
    Topic("month-end", "Month-end calendar", "fixed monthly deadlines and reports"),
    Topic("three-way-match", "Three-way match", "PO / GRN / invoice checks and tolerances"),
    Topic("gst-hsn", "GST & HSN codes", "HSN code issues and GST rates on invoices"),
    Topic("gst-einvoice", "E-invoicing", "IRN / QR code checks"),
    Topic("gst-reconciliation", "GSTR-2B reconciliation", "matching books with GSTR-2B, ITC holds"),
    Topic("tds", "TDS", "TDS sections, rates, deposit dates"),
    Topic("msme", "MSME vendors", "45-day payment rule, 43B(h)"),
    Topic("contacts", "Key contacts", "who to call internally and at vendors"),
    Topic("vendor-master", "Vendor master changes", "bank detail changes, fraud checks, new vendors"),
    Topic("corrections", "Corrections & credit notes", "reversing wrong postings, credit/debit notes"),
    Topic("escalation", "Escalations & outages", "what to do when systems or portals fail"),
    Topic("year-end", "Year-end closing", "March closing, accruals, audit confirmations"),
    Topic("imports-customs", "Imports & customs duty", "import invoices, customs duty, forex payments"),
    Topic("employee-expenses", "Employee expense claims", "travel/expense reimbursements and petty cash"),
    Topic("audit", "Audits", "statutory/internal audit requests and evidence"),
]
TOPIC_BY_SLUG = {t.slug: t for t in TOPICS}


def topic_coverage(facts: list[Memory]) -> dict[str, int]:
    """Number of stored facts per checklist topic (0 = gap)."""
    counts: Counter[str] = Counter()
    for m in facts:
        for tag in m.tags:
            if tag.startswith("topic:"):
                counts[tag.removeprefix("topic:")] += 1
    return {t.slug: counts.get(t.slug, 0) for t in TOPICS}


def covered_labels(coverage: dict[str, int]) -> list[str]:
    return [TOPIC_BY_SLUG[s].label for s, n in coverage.items() if n > 0]


def gap_labels(coverage: dict[str, int]) -> list[str]:
    return [TOPIC_BY_SLUG[s].label for s, n in coverage.items() if n == 0]


def checklist_for_prompt(coverage: dict[str, int]) -> str:
    """'- gst-hsn (GST & HSN codes): 3 facts' lines for the LLM."""
    lines = []
    for t in TOPICS:
        n = coverage.get(t.slug, 0)
        status = "NOT COVERED" if n == 0 else f"{n} facts"
        lines.append(f"- {t.slug} ({t.label}: {t.hint}): {status}")
    return "\n".join(lines)


def normalize_topic(slug: str | None) -> str:
    """Map the LLM's topic to a checklist slug ('other' if unknown)."""
    slug = (slug or "").strip().lower()
    return slug if slug in TOPIC_BY_SLUG else "other"
