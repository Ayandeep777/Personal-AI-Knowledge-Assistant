"""Vector store abstraction: ChromaDB persistent store with NumPy JSON fallback."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import Settings

try:
    import chromadb  # type: ignore

    HAS_CHROMADB = True
except ImportError:
    chromadb = None
    HAS_CHROMADB = False


@dataclass
class StoredChunk:
    chunk_id: str
    text: str
    metadata: dict[str, Any]
    embedding: list[float] | None = None
    distance: float = 0.0


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class VectorStore:
    """Unified vector database interface backed by ChromaDB or local JSON vectors."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.backend_name = "chromadb" if HAS_CHROMADB else "local-numpy-store"
        self._collection = None
        self._records: list[dict[str, Any]] = []

        if HAS_CHROMADB:
            persist_dir = Path(settings.chroma_persist_dir)
            persist_dir.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=str(persist_dir))
            self._collection = client.get_or_create_collection(
                name=settings.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        else:
            self._load_fallback()

    def _load_fallback(self) -> None:
        path = Path(self.settings.fallback_store_path)
        if path.exists():
            try:
                self._records = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                self._records = []
        else:
            self._records = []

    def _save_fallback(self) -> None:
        path = Path(self.settings.fallback_store_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self._records), encoding="utf-8")

    def upsert(
        self,
        ids: list[str],
        texts: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not ids:
            return

        if self._collection is not None:
            self._collection.upsert(
                ids=ids,
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
            )
            return

        by_id = {rec["id"]: rec for rec in self._records}
        for cid, text, emb, meta in zip(ids, texts, embeddings, metadatas):
            by_id[cid] = {
                "id": cid,
                "text": text,
                "embedding": emb,
                "metadata": meta,
            }
        self._records = list(by_id.values())
        self._save_fallback()

    def delete_by_source(self, source_id: str) -> None:
        if self._collection is not None:
            self._collection.delete(where={"source_id": source_id})
            return
        self._records = [r for r in self._records if r.get("metadata", {}).get("source_id") != source_id]
        self._save_fallback()

    def reset(self) -> None:
        if self._collection is not None:
            existing = self._collection.get()
            if existing.get("ids"):
                self._collection.delete(ids=existing["ids"])
            return
        self._records = []
        self._save_fallback()

    def list_all(self, source_types: list[str] | None = None) -> list[StoredChunk]:
        allowed = set(source_types) if source_types else None
        chunks: list[StoredChunk] = []

        if self._collection is not None:
            data = self._collection.get(include=["documents", "metadatas"])
            for cid, doc, meta in zip(
                data.get("ids", []),
                data.get("documents", []),
                data.get("metadatas", []),
            ):
                if allowed and meta.get("source_type") not in allowed:
                    continue
                chunks.append(StoredChunk(chunk_id=cid, text=doc or "", metadata=meta or {}))
            return chunks

        for rec in self._records:
            meta = rec.get("metadata", {})
            if allowed and meta.get("source_type") not in allowed:
                continue
            chunks.append(StoredChunk(chunk_id=rec["id"], text=rec["text"], metadata=meta))
        return chunks

    def query(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        source_types: list[str] | None = None,
    ) -> list[tuple[StoredChunk, float]]:
        allowed = set(source_types) if source_types else None

        if self._collection is not None:
            count = self._collection.count()
            if count == 0:
                return []
            where = None
            if allowed and len(allowed) == 1:
                where = {"source_type": next(iter(allowed))}
            elif allowed and len(allowed) > 1:
                where = {"source_type": {"$in": list(allowed)}}

            res = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, count),
                where=where,
                include=["documents", "metadatas", "distances"],
            )
            results: list[tuple[StoredChunk, float]] = []
            ids = (res.get("ids") or [[]])[0]
            docs = (res.get("documents") or [[]])[0]
            metas = (res.get("metadatas") or [[]])[0]
            dists = (res.get("distances") or [[]])[0]
            for cid, doc, meta, dist in zip(ids, docs, metas, dists):
                sim = max(0.0, 1.0 - float(dist))
                results.append(
                    (StoredChunk(chunk_id=cid, text=doc or "", metadata=meta or {}, distance=float(dist)), sim)
                )
            return results

        scored: list[tuple[StoredChunk, float]] = []
        for rec in self._records:
            meta = rec.get("metadata", {})
            if allowed and meta.get("source_type") not in allowed:
                continue
            sim = max(0.0, _cosine_similarity(query_embedding, rec.get("embedding", [])))
            scored.append(
                (StoredChunk(chunk_id=rec["id"], text=rec["text"], metadata=meta, distance=1.0 - sim), sim)
            )
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def has_content_hash(self, content_hash: str) -> bool:
        for chunk in self.list_all():
            if chunk.metadata.get("content_hash") == content_hash:
                return True
        return False
