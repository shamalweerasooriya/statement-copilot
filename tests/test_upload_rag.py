from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("reportlab")
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from backend.main import app
from backend.rag.store import TransactionIndex


def _mini_pdf() -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    t = c.beginText(40, 750)
    t.textLine("2025-03-01 TEST MERCHANT ONE -10.00")
    t.textLine("2025-03-02 TEST MERCHANT TWO -20.00")
    c.drawText(t)
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def client(monkeypatch):
    async def fake_embed(client, texts: list[str]):
        return [[0.01] * 768 for _ in texts]

    monkeypatch.setattr("backend.main.embed_texts", fake_embed)
    with TestClient(app) as tc:
        yield tc


def test_upload_indexes_chroma(client):
    pdf = _mini_pdf()
    r = client.post("/upload", files={"file": ("stmt.pdf", pdf, "application/pdf")})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["transactions_inserted"] == 2
    idx = TransactionIndex()
    assert idx.count() == 2
