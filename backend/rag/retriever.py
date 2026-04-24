from __future__ import annotations

import httpx

from backend.rag.embedder import embed_texts
from backend.rag.store import TransactionIndex


async def retrieve(
    client: httpx.AsyncClient,
    index: TransactionIndex,
    query: str,
    k: int = 12,
) -> list[dict]:
    [qemb] = await embed_texts(client, [query])
    raw = index.query(qemb, n_results=k)
    ids = raw.get("ids", [[]])[0]
    docs = raw.get("documents", [[]])[0]
    metas = raw.get("metadatas", [[]])[0]
    dists = raw.get("distances", [[]])[0]
    hits: list[dict] = []
    for i, doc_id in enumerate(ids):
        hits.append(
            {
                "id": doc_id,
                "document": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "distance": dists[i] if i < len(dists) else None,
            }
        )
    return hits
