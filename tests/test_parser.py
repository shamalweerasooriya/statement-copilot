from __future__ import annotations

from decimal import Decimal
from io import BytesIO

import pytest

pytest.importorskip("reportlab")
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from backend.parsers.generic import infer_period, parse_statement_pdf


def _pdf_with_lines(lines: list[str]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    text = c.beginText(40, 750)
    for line in lines:
        text.textLine(line)
    c.drawText(text)
    c.showPage()
    c.save()
    return buf.getvalue()


def test_parse_simple_statement():
    pdf = _pdf_with_lines(
        [
            "2025-01-10 COFFEE SHOP DOWNTOWN -4.50",
            "2025-01-12 AMAZON MARKETPLACE -32.10",
            "2025-01-15 GROCERY STORE -45.23",
        ]
    )
    rows = parse_statement_pdf(pdf)
    assert len(rows) == 3
    assert rows[0].posted_date.isoformat() == "2025-01-10"
    assert rows[0].amount == Decimal("-4.50")
    assert rows[1].category == "shopping"
    start, end = infer_period(rows)
    assert start and end
    assert start.isoformat() == "2025-01-10"
    assert end.isoformat() == "2025-01-15"


def test_us_date_format():
    pdf = _pdf_with_lines(["1/5/2025 UBER TRIP -12.00"])
    rows = parse_statement_pdf(pdf)
    assert len(rows) == 1
    assert rows[0].posted_date.month == 1 and rows[0].posted_date.day == 5
