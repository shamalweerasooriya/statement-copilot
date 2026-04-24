from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.advisor.service import ask_user, financial_advice
from backend.analytics.insights import build_advice_brief, compute_insights
from backend.config import settings, sqlite_dir
from backend.db.models import Base, Statement, Transaction
from backend.db.session import engine, get_db
from backend.ollama_client import probe_ollama
from backend.parsers.generic import infer_period, parse_statement_pdf
from backend.rag.embedder import embed_texts
from backend.rag.store import TransactionIndex


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)
    sd = sqlite_dir(settings.database_url)
    if sd:
        sd.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Statement Advisor", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/health/ollama")
async def health_ollama():
    async with httpx.AsyncClient() as client:
        return await probe_ollama(client)


class AdviceRequest(BaseModel):
    goal: str | None = Field(default=None, max_length=2000)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)


@app.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Expected a PDF file")
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Empty file")

    rows = parse_statement_pdf(raw, file.filename)
    if not rows:
        raise HTTPException(
            422,
            "No transactions parsed. Expected lines like 'YYYY-MM-DD DESCRIPTION -12.34' in the PDF text.",
        )

    period_start, period_end = infer_period(rows)
    stmt = Statement(
        filename=file.filename,
        parser_profile="generic_v1",
        period_start=period_start,
        period_end=period_end,
    )
    db.add(stmt)
    db.flush()

    db_objs: list[Transaction] = []
    for r in rows:
        t = Transaction(
            statement_id=stmt.id,
            posted_date=r.posted_date,
            amount=r.amount,
            raw_description=r.raw_description,
            normalized_merchant=r.normalized_merchant,
            category=r.category,
        )
        db.add(t)
        db_objs.append(t)
    db.commit()
    for t in db_objs:
        db.refresh(t)

    parse_rate = 1.0
    index = TransactionIndex()
    index_rows = [
        (t.id, t.statement_id, t.posted_date, t.amount, t.raw_description, t.normalized_merchant, t.category)
        for t in db_objs
    ]
    texts = [
        f"{t.posted_date.isoformat()} | {t.amount} | {t.normalized_merchant or ''} | {t.raw_description}"
        for t in db_objs
    ]
    async with httpx.AsyncClient() as client:
        embs = await embed_texts(client, texts)
    index.upsert_transactions(index_rows, embeddings=embs, documents=texts)

    upload_path = Path(settings.upload_dir) / f"{stmt.id}_{file.filename}"
    upload_path.write_bytes(raw)

    return {
        "statement_id": stmt.id,
        "filename": file.filename,
        "transactions_inserted": len(db_objs),
        "parser_profile": stmt.parser_profile,
        "period": {"start": period_start.isoformat() if period_start else None, "end": period_end.isoformat() if period_end else None},
        "parse_rate": parse_rate,
        "vector_indexed": len(db_objs),
    }


@app.get("/insights")
def insights(db: Session = Depends(get_db)):
    return compute_insights(db)


@app.post("/advice")
async def advice(body: AdviceRequest, db: Session = Depends(get_db)):
    async with httpx.AsyncClient() as client:
        try:
            text = await financial_advice(db, client, TransactionIndex(), body.goal)
        except httpx.HTTPError as e:
            raise HTTPException(502, f"Ollama request failed: {e}") from e
        except Exception as e:
            raise HTTPException(502, str(e)) from e
    return {"advice": text, "brief": build_advice_brief(db)}


@app.post("/ask")
async def ask(body: AskRequest, db: Session = Depends(get_db)):
    async with httpx.AsyncClient() as client:
        try:
            text = await ask_user(db, client, TransactionIndex(), body.question)
        except httpx.HTTPError as e:
            raise HTTPException(502, f"Ollama request failed: {e}") from e
        except Exception as e:
            raise HTTPException(502, str(e)) from e
    return {"answer": text}


@app.delete("/data")
def clear_data(db: Session = Depends(get_db)):
    db.execute(delete(Transaction))
    db.execute(delete(Statement))
    db.commit()
    TransactionIndex().delete_all()
    return {"cleared": True}


def run():
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    run()
