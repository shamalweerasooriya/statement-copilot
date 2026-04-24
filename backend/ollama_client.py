from __future__ import annotations

from typing import Any

import httpx

from backend.config import settings


class OllamaClient:
    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")

    async def embeddings(self, client: httpx.AsyncClient, model: str, prompt: str) -> list[float]:
        r = await client.post(
            f"{self.base_url}/api/embeddings",
            json={"model": model, "prompt": prompt},
            timeout=120.0,
        )
        r.raise_for_status()
        data = r.json()
        return data["embedding"]

    async def chat(
        self,
        client: httpx.AsyncClient,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        r = await client.post(
            f"{self.base_url}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature},
            },
            timeout=300.0,
        )
        r.raise_for_status()
        data = r.json()
        return (data.get("message") or {}).get("content") or ""

    async def tags(self, client: httpx.AsyncClient) -> dict[str, Any]:
        r = await client.get(f"{self.base_url}/api/tags", timeout=10.0)
        r.raise_for_status()
        return r.json()


async def probe_ollama(client: httpx.AsyncClient, ollama: OllamaClient | None = None) -> dict[str, Any]:
    o = ollama or OllamaClient()
    out: dict[str, Any] = {"base_url": o.base_url, "reachable": False, "models": [], "chat_ok": False, "embed_ok": False}
    try:
        tags = await o.tags(client)
        out["reachable"] = True
        out["models"] = [m.get("name", "") for m in tags.get("models", [])]
    except Exception as e:
        out["error"] = str(e)
        return out

    if settings.chat_model in out["models"] or any(settings.chat_model in m for m in out["models"]):
        try:
            _ = await o.chat(client, settings.chat_model, [{"role": "user", "content": "ping"}])
            out["chat_ok"] = True
        except Exception as e:
            out["chat_error"] = str(e)
    else:
        out["chat_error"] = f"model {settings.chat_model!r} not in local model list"

    try:
        _ = await o.embeddings(client, settings.embed_model, "test")
        out["embed_ok"] = True
    except Exception as e:
        out["embed_error"] = str(e)

    return out
