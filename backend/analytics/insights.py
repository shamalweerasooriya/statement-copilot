from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db.models import Transaction


def _month_key(d: dt.date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def compute_insights(db: Session) -> dict:
    txns: Sequence[Transaction] = db.scalars(select(Transaction)).all()
    if not txns:
        return {
            "date_range": None,
            "total_outflow": 0.0,
            "total_inflow": 0.0,
            "by_category": {},
            "by_merchant": {},
            "by_month": {},
            "recurring_candidates": [],
            "transaction_count": 0,
        }

    dates = [t.posted_date for t in txns]
    dmin, dmax = min(dates), max(dates)

    outflow = Decimal("0")
    inflow = Decimal("0")
    by_cat: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_merch: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_month: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))

    for t in txns:
        a = t.amount
        if a < 0:
            outflow += -a
        else:
            inflow += a
        cat = t.category or "uncategorized"
        merch = t.normalized_merchant or t.raw_description[:120]
        by_cat[cat] += a
        by_merch[merch] += a
        by_month[_month_key(t.posted_date)] += a

    recurring = _recurring_heuristic(list(txns))

    return {
        "date_range": {"start": dmin.isoformat(), "end": dmax.isoformat()},
        "total_outflow": float(outflow),
        "total_inflow": float(inflow),
        "by_category": {k: float(v) for k, v in sorted(by_cat.items(), key=lambda x: abs(x[1]), reverse=True)},
        "by_merchant": {k: float(v) for k, v in sorted(by_merch.items(), key=lambda x: abs(x[1]), reverse=True)[:30]},
        "by_month": dict(sorted(by_month.items())),
        "recurring_candidates": recurring,
        "transaction_count": len(txns),
    }


def _recurring_heuristic(txns: list[Transaction]) -> list[dict]:
    """Same merchant + similar negative amount appears at least twice (subscriptions-like)."""
    groups: dict[tuple[str, str], list[Transaction]] = defaultdict(list)
    for t in txns:
        if t.amount >= 0:
            continue
        key = (t.normalized_merchant or t.raw_description[:80], f"{float(t.amount):.2f}")
        groups[key].append(t)

    out: list[dict] = []
    for (merch, amt_s), items in groups.items():
        if len(items) < 2:
            continue
        items.sort(key=lambda x: x.posted_date)
        out.append(
            {
                "merchant": merch,
                "amount": float(items[0].amount),
                "occurrences": len(items),
                "first_seen": items[0].posted_date.isoformat(),
                "last_seen": items[-1].posted_date.isoformat(),
            }
        )
    out.sort(key=lambda x: -x["occurrences"])
    return out[:20]


def build_advice_brief(db: Session) -> dict:
    """Structured brief for LLM + top lists for prompts."""
    base = compute_insights(db)
    by_m = base["by_merchant"]
    by_c = base["by_category"]
    top_merchants = sorted(by_m.items(), key=lambda kv: abs(kv[1]), reverse=True)[:10]
    top_categories = sorted(by_c.items(), key=lambda kv: abs(kv[1]), reverse=True)[:10]
    return {
        "date_range": base["date_range"],
        "total_outflow": base["total_outflow"],
        "total_inflow": base["total_inflow"],
        "transaction_count": base["transaction_count"],
        "top_merchants": [{"name": n, "net": v} for n, v in top_merchants],
        "top_categories": [{"name": n, "net": v} for n, v in top_categories],
        "recurring_candidates": base["recurring_candidates"],
    }


def aggregate_answer_stub(db: Session, question: str) -> str | None:
    """
    Very light 'numeric hygiene': if question looks like a total request, attach SQL facts.
    Full NL understanding deferred; still return None often and rely on RAG + model.
    """
    q = question.lower()
    if "how many transactions" in q or "transaction count" in q:
        n = db.scalar(select(func.count()).select_from(Transaction)) or 0
        return f"Total transactions in database: {n}."
    return None
