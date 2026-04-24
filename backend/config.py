from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./data/app.db"
    ollama_base_url: str = "http://127.0.0.1:11434"
    chat_model: str = "llama3.2"
    embed_model: str = "nomic-embed-text"
    chroma_path: str = "./data/chroma"
    upload_dir: str = "./data/uploads"
    collection_name: str = "transactions"


def sqlite_dir(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    p = Path(url.replace("sqlite:///", "", 1))
    if p.suffix == ".db":
        return p.parent
    return p.parent if p.name else Path(".")


settings = Settings()
