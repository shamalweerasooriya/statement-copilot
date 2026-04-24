from __future__ import annotations

import httpx

from backend.config import settings
from backend.ollama_client import OllamaClient


async def embed_texts(client: httpx.AsyncClient, texts: list[str]) -> list[list[float]]:
    o = OllamaClient()
    out: list[list[float]] = []
    for t in texts:
        out.append(await o.embeddings(client, settings.embed_model, t))
    return out
