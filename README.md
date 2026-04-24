# Statement Advisor

Single-tenant MVP: upload **text-based** bank/card statement PDFs, parse line-oriented transactions, store them in SQLite, index each row in **Chroma** with **Ollama** embeddings, expose deterministic **`/insights`**, and RAG-grounded **`/advice`** and **`/ask`** via Ollama chat.

## Requirements

- Python 3.11+
- [Ollama](https://ollama.com/) running locally with at least:

  ```bash
  ollama pull llama3.2
  ollama pull nomic-embed-text
  ```

  Set `CHAT_MODEL` / `EMBED_MODEL` in `.env` if you use different tags.

## Setup

```bash
cd "/home/shamal/Desktop/RAG project"
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

## Run API

From the project root (so `./data/...` paths resolve):

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

- `GET /health` — liveness
- `GET /health/ollama` — lists local models and probes chat + embeddings
- `POST /upload` — multipart `file` (PDF). Expects extractable lines like `YYYY-MM-DD DESCRIPTION -12.34` (see parser).
- `GET /insights` — JSON aggregates (no LLM)
- `POST /advice` — JSON body `{"goal": "optional free text"}` — brief + retrieval + Ollama
- `POST /ask` — JSON `{"question": "..."}` — retrieval + optional aggregate stub + Ollama
- `DELETE /data` — wipe statements, transactions, and Chroma collection

## Parser format (generic v1)

The default parser scans PDF text for lines matching:

- `YYYY-MM-DD  SOME MERCHANT  -45.00`
- `MM/DD/YYYY  SOME MERCHANT  12.50`

Add bank-specific profiles under `backend/parsers/` when real layouts differ.

## Data layout

| Path | Purpose |
|------|---------|
| `./data/app.db` | SQLite (configurable via `DATABASE_URL`) |
| `./data/chroma/` | Chroma persistence |
| `./data/uploads/` | Raw PDF copies keyed by statement id |

## Postgres + pgvector (optional)

This MVP uses **Chroma + SQLite**. If you prefer one database for rows and vectors, add Postgres + pgvector and replace the Chroma module with pgvector queries; `docker-compose.yml` is not required for the default path.

## Tests

```bash
pytest -q
```

Tests avoid calling Ollama where possible (embeddings mocked for upload/RAG count).

## Migrations

Schema is created with SQLAlchemy `create_all` on startup. For production evolution, add Alembic and replace ad-hoc DDL.
