from __future__ import annotations

import httpx
from sqlalchemy.orm import Session

from backend.advisor import prompts
from backend.analytics.insights import aggregate_answer_stub, build_advice_brief
from backend.config import settings
from backend.ollama_client import OllamaClient
from backend.rag.retriever import retrieve
from backend.rag.store import TransactionIndex


ADVICE_RETRIEVAL_QUERY = (
    "Debit card transactions, subscriptions, dining, groceries, shopping, "
    "discretionary spending, recurring charges, and fees."
)


async def financial_advice(
    db: Session,
    http: httpx.AsyncClient,
    index: TransactionIndex,
    goal: str | None = None,
) -> str:
    brief = build_advice_brief(db)
    hits = await retrieve(http, index, ADVICE_RETRIEVAL_QUERY, k=16)
    o = OllamaClient()
    user_content = prompts.user_payload_advice(brief, hits, goal)
    messages = [
        {"role": "system", "content": prompts.SYSTEM_ADVISOR},
        {"role": "user", "content": user_content},
    ]
    return await o.chat(http, settings.chat_model, messages)


async def ask_user(
    db: Session,
    http: httpx.AsyncClient,
    index: TransactionIndex,
    question: str,
) -> str:
    brief = build_advice_brief(db)
    agg = aggregate_answer_stub(db, question)
    hits = await retrieve(http, index, question, k=16)
    o = OllamaClient()
    user_content = prompts.user_payload_ask(question, brief, hits, agg)
    messages = [
        {"role": "system", "content": prompts.SYSTEM_ASK},
        {"role": "user", "content": user_content},
    ]
    return await o.chat(http, settings.chat_model, messages)
