"""Configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    sample_data_dir: Path = PROJECT_ROOT / "data" / "sample"
    uploads_dir: Path = PROJECT_ROOT / "data" / "uploads"
    chroma_persist_dir: Path = PROJECT_ROOT / os.getenv("CHROMA_PERSIST_DIR", "data/chroma_db")
    fallback_store_path: Path = PROJECT_ROOT / "data" / "fallback_store.json"
    collection_name: str = os.getenv("COLLECTION_NAME", "personal_knowledge")
    rag_mode: str = os.getenv("RAG_MODE", "local").lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_chat_model: str = os.getenv("GEMINI_CHAT_MODEL", "gemini-2.5-flash")
    gemini_embed_model: str = os.getenv("GEMINI_EMBED_MODEL", "text-embedding-004")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_chat_model: str = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
    openai_embed_model: str = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "650"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "120"))
    top_k: int = int(os.getenv("TOP_K", "6"))


def get_settings() -> Settings:
    return Settings()


def effective_mode(settings: Settings, requested_mode: str | None = None) -> str:
    mode = (requested_mode or settings.rag_mode or "local").lower()
    if mode == "gemini" and settings.gemini_api_key:
        return "gemini"
    if mode == "openai" and settings.openai_api_key:
        return "openai"
    return "local"
