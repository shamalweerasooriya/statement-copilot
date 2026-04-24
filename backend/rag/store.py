from __future__ import annotations

import datetime as dt
from decimal import Decimal

import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.config import settings


def _txn_doc_text(posted: dt.date, amount: Decimal, merchant: str | None, desc: str, category: str | None) -> str:
    parts = [posted.isoformat(), str(amount), merchant or "", desc]
    if category:
        parts.append(f"cat:{category}")
    return " | ".join(parts)


class TransactionIndex:
    """Chroma persistent collection: one document per transaction id `txn:{id}`."""

    def __init__(self) -> None:
        self._client = chromadb.PersistentClient(
            path=settings.chroma_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._col = self._client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_transactions(
        self,
        rows: list[tuple[int, int, dt.date, Decimal, str, str | None, str | None]],
        embeddings: list[list[float]],
        documents: list[str] | None = None,
    ) -> None:
        """rows: (transaction_id, statement_id, posted_date, amount, description, merchant, category).
        embeddings must align with rows (from Ollama). If documents is None, canonical doc text is built."""
        if not rows:
            return
        if len(embeddings) != len(rows):
            raise ValueError("embeddings length must match rows")
        ids = [f"txn:{tid}" for tid, *_ in rows]
        if documents is None:
            docs = [_txn_doc_text(d, a, m, raw, c) for _, _, d, a, raw, m, c in rows]
        else:
            docs = documents
        metadatas = [
            {
                "transaction_id": tid,
                "statement_id": sid,
                "posted_date": d.isoformat(),
                "amount": float(a),
                "category": c or "",
            }
            for tid, sid, d, a, _raw, _m, c in rows
        ]
        self._col.upsert(ids=ids, documents=docs, metadatas=metadatas, embeddings=embeddings)

    def delete_for_statement(self, statement_id: int) -> None:
        self._col.delete(where={"statement_id": statement_id})

    def delete_all(self) -> None:
        self._client.delete_collection(settings.collection_name)
        self._col = self._client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def query(self, embedding: list[float], n_results: int = 12, where: dict | None = None) -> dict:
        return self._col.query(
            query_embeddings=[embedding],
            n_results=n_results,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

    def count(self) -> int:
        return self._col.count()
