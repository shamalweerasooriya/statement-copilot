from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.analytics.insights import build_advice_brief, compute_insights
from backend.db.models import Base, Statement, Transaction


def _memory_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_insights_empty():
    db = _memory_session()
    try:
        out = compute_insights(db)
        assert out["transaction_count"] == 0
    finally:
        db.close()


def test_insights_aggregates():
    db = _memory_session()
    try:
        s = Statement(filename="t.pdf", parser_profile="generic_v1")
        db.add(s)
        db.flush()
        db.add_all(
            [
                Transaction(
                    statement_id=s.id,
                    posted_date=dt.date(2025, 2, 1),
                    amount=Decimal("-10.00"),
                    raw_description="COFFEE",
                    normalized_merchant="COFFEE",
                    category="dining",
                ),
                Transaction(
                    statement_id=s.id,
                    posted_date=dt.date(2025, 2, 2),
                    amount=Decimal("-10.00"),
                    raw_description="COFFEE",
                    normalized_merchant="COFFEE",
                    category="dining",
                ),
                Transaction(
                    statement_id=s.id,
                    posted_date=dt.date(2025, 2, 3),
                    amount=Decimal("100.00"),
                    raw_description="PAYCHECK",
                    normalized_merchant="PAYCHECK",
                    category=None,
                ),
            ]
        )
        db.commit()
        out = compute_insights(db)
        assert out["transaction_count"] == 3
        assert out["total_outflow"] == 20.0
        assert out["total_inflow"] == 100.0
        assert "dining" in out["by_category"]
        brief = build_advice_brief(db)
        assert brief["top_merchants"]
    finally:
        db.close()
