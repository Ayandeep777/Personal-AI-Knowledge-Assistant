"""Embedding providers: local offline hybrid embedder + optional Gemini/OpenAI."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Iterable

import httpx

from .config import Settings

LOCAL_DIM = 384
TOKEN_RE = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)?")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "has", "have", "he", "in", "is", "it", "its", "of", "on", "or", "that",
    "the", "to", "was", "were", "will", "with", "this", "these", "those",
    "what", "when", "where", "which", "who", "how", "why", "can", "could",
    "should", "would", "do", "does", "did", "my", "our", "your", "their",
    "me", "we", "you", "they", "about", "into", "over", "after", "before",
    "also", "just", "very", "more", "some", "any", "all", "been", "being",
}

SYNONYM_GROUPS: list[tuple[str, ...]] = [
    ("budget", "cost", "spend", "price", "quote", "cap", "expense", "dollar", "money"),
    ("launch", "release", "rollout", "ship", "deadline", "target", "date", "schedule"),
    ("latency", "speed", "performance", "slow", "fast", "ms", "p95", "sla"),
    ("citation", "cite", "source", "reference", "snippet", "recall", "precision", "grounding"),
    ("rag", "retrieval", "search", "vector", "embedding", "hybrid", "bm25", "rrf", "chromadb"),
    ("security", "privacy", "pii", "redaction", "local", "confidential"),
    ("solar", "panel", "inverter", "roof", "rooftop", "warranty", "energy", "utility", "metering"),
    ("email", "message", "thread", "inbox", "sent", "mail"),
    ("blocker", "risk", "issue", "conflict", "problem", "overrun", "delay", "slip"),
    ("eval", "evaluation", "benchmark", "test", "qa", "quality", "golden"),
]

SYNONYM_MAP: dict[str, str] = {}
for idx, group in enumerate(SYNONYM_GROUPS):
    canonical = f"__sem_{idx}__"
    for word in group:
        SYNONYM_MAP[word] = canonical


def tokenize(text: str, keep_stopwords: bool = False) -> list[str]:
    tokens = TOKEN_RE.findall(text.lower())
    if keep_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def _hash_feature(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    raw = int.from_bytes(digest[:4], "little")
    sign = 1.0 if (digest[4] & 1) == 0 else -1.0
    return raw % LOCAL_DIM, sign


def embed_local(text: str) -> list[float]:
    """Deterministic 384-d signed feature-hashed embedding with semantic groups & n-grams."""
    vec = [0.0] * LOCAL_DIM
    tokens = tokenize(text)
    if not tokens:
        return vec

    # Unigram + simple stemming + semantic group projection
    for tok in tokens:
        idx, sign = _hash_feature(f"w:{tok}")
        vec[idx] += sign * 1.6

        if len(tok) > 4 and tok.endswith("s"):
            s_idx, s_sign = _hash_feature(f"w:{tok[:-1]}")
            vec[s_idx] += s_sign * 0.6

        sem = SYNONYM_MAP.get(tok)
        if sem:
            g_idx, g_sign = _hash_feature(f"g:{sem}")
            vec[g_idx] += g_sign * 1.8

        # Character trigrams for partial/acronym/code matching
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                c_idx, c_sign = _hash_feature(f"c:{tok[i:i+3]}")
                vec[c_idx] += c_sign * 0.35

    # Bigrams capture phrases like "beta launch", "tax credit", "p95 latency"
    for i in range(len(tokens) - 1):
        b_idx, b_sign = _hash_feature(f"b:{tokens[i]}_{tokens[i+1]}")
        vec[b_idx] += b_sign * 1.1

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def embed_texts(texts: Iterable[str], settings: Settings, mode: str = "local") -> list[list[float]]:
    items = list(texts)
    if not items:
        return []

    if mode == "gemini" and settings.gemini_api_key:
        try:
            return _embed_gemini(items, settings)
        except Exception:
            pass
    elif mode == "openai" and settings.openai_api_key:
        try:
            return _embed_openai(items, settings)
        except Exception:
            pass

    return [embed_local(t) for t in items]


def _embed_gemini(texts: list[str], settings: Settings) -> list[list[float]]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_embed_model}:batchEmbedContents?key={settings.gemini_api_key}"
    )
    payload = {
        "requests": [
            {
                "model": f"models/{settings.gemini_embed_model}",
                "content": {"parts": [{"text": t[:4000]}]},
            }
            for t in texts
        ]
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return [item["values"] for item in data["embeddings"]]


def _embed_openai(texts: list[str], settings: Settings) -> list[list[float]]:
    url = "https://api.openai.com/v1/embeddings"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    payload = {
        "model": settings.openai_embed_model,
        "input": [t[:4000] for t in texts],
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return [item["embedding"] for item in data["data"]]
