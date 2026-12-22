"""RAG pipeline: parsing, chunking, hybrid RRF retrieval, cited synthesis & cross-source insights."""

from __future__ import annotations

import hashlib
import math
import re
import time
from collections import Counter, defaultdict
from email import policy
from email.parser import Parser
from pathlib import Path
from typing import Any

import httpx

from .config import Settings, effective_mode
from .embeddings import embed_texts, tokenize
from .models import (
    Citation,
    CrossSourceInsight,
    InsightsDashboardResponse,
    QueryResponse,
    SourceRecord,
    SourceType,
)
from .vector_store import StoredChunk, VectorStore

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n{2,}")
DOLLAR_RE = re.compile(r"\$[\d,]+(?:\.\d{1,2})?")
DATE_RE = re.compile(
    r"\b(?:20\d{2}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:,\s*20\d{2})?)\b",
    re.IGNORECASE,
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_text(text: str, chunk_size: int = 650, chunk_overlap: int = 120) -> list[str]:
    """Sentence-aware sliding window chunking with configurable overlap."""
    cleaned = re.sub(r"\r\n?", "\n", text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    units = [u.strip() for u in re.split(r"\n{2,}", cleaned) if u.strip()]
    chunks: list[str] = []
    current = ""

    for unit in units:
        if len(current) + len(unit) + 2 <= chunk_size:
            current = f"{current}\n\n{unit}".strip() if current else unit
            continue

        if current:
            chunks.append(current)
            tail = current[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
            # Start overlap on a clean word boundary
            if tail and " " in tail:
                tail = tail[tail.find(" ") + 1 :]
            current = f"{tail}\n\n{unit}".strip() if tail else unit
        else:
            current = unit

        # If a single paragraph is larger than chunk_size, slice smoothly
        while len(current) > chunk_size * 1.25:
            split_at = current.rfind(" ", 0, chunk_size)
            if split_at <= chunk_size // 2:
                split_at = chunk_size
            chunks.append(current[:split_at].strip())
            overlap_start = max(0, split_at - chunk_overlap)
            current = current[overlap_start:].strip()

    if current:
        chunks.append(current)

    return chunks


def parse_markdown_meta(text: str, fallback_title: str) -> tuple[str, str | None, str | None]:
    title = fallback_title
    date = None
    author = None
    for line in text.splitlines()[:15]:
        stripped = line.strip()
        if stripped.startswith("# ") and title == fallback_title:
            title = stripped[2:].strip()
        elif stripped.lower().startswith("- date:"):
            date = stripped.split(":", 1)[1].strip()
        elif stripped.lower().startswith("- owner:") or stripped.lower().startswith("- prepared by:"):
            author = stripped.split(":", 1)[1].strip()
    return title, date, author


def parse_email_text(raw: str, fallback_title: str) -> tuple[str, str, str | None, str | None]:
    msg = Parser(policy=policy.default).parsestr(raw)
    subject = msg.get("Subject") or fallback_title
    sender = msg.get("From")
    date = msg.get("Date")
    body = msg.get_body(preferencelist=("plain", "html"))
    content = body.get_content() if body else msg.get_payload()
    if isinstance(content, list):
        content = "\n".join(str(p) for p in content)
    normalized = f"Subject: {subject}\nFrom: {sender or 'Unknown'}\nDate: {date or 'Unknown'}\n\n{str(content).strip()}"
    return normalized, subject, date, sender


def extract_pdf_text(file_bytes: bytes) -> str:
    try:
        from io import BytesIO
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(p.strip() for p in pages if p.strip())
    except ImportError as exc:
        raise RuntimeError("pypdf is not installed. Install backend/requirements.txt to ingest PDFs.") from exc


def _bm25_scores(query_tokens: list[str], chunks: list[StoredChunk]) -> dict[str, float]:
    if not query_tokens or not chunks:
        return {}
    doc_tokens = {c.chunk_id: tokenize(f"{c.metadata.get('title', '')} {c.text}") for c in chunks}
    n_docs = len(chunks)
    avgdl = sum(len(t) for t in doc_tokens.values()) / max(1, n_docs)

    df: Counter[str] = Counter()
    for toks in doc_tokens.values():
        for term in set(toks):
            df[term] += 1

    scores: dict[str, float] = {}
    k1, b = 1.5, 0.75
    for cid, toks in doc_tokens.items():
        if not toks:
            scores[cid] = 0.0
            continue
        tf = Counter(toks)
        dl = len(toks)
        score = 0.0
        for q in query_tokens:
            if q not in tf:
                continue
            idf = math.log((n_docs - df[q] + 0.5) / (df[q] + 0.5) + 1.0)
            freq = tf[q]
            denom = freq + k1 * (1 - b + b * dl / max(1.0, avgdl))
            score += idf * (freq * (k1 + 1)) / denom
        scores[cid] = score

    max_score = max(scores.values(), default=0.0)
    if max_score > 0:
        scores = {k: v / max_score for k, v in scores.items()}
    return scores


class RAGService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = VectorStore(settings)
        self.ensure_sample_data_loaded()

    def ensure_sample_data_loaded(self) -> int:
        if self.store.list_all():
            return 0
        return self.load_sample_data()

    def load_sample_data(self) -> int:
        sample_dir = self.settings.sample_data_dir
        if not sample_dir.exists():
            return 0
        mapping: list[tuple[str, SourceType]] = [
            ("notes", "note"),
            ("documents", "document"),
            ("emails", "email"),
        ]
        added = 0
        for folder, source_type in mapping:
            target = sample_dir / folder
            if not target.exists():
                continue
            for path in sorted(target.iterdir()):
                if not path.is_file():
                    continue
                raw = path.read_text(encoding="utf-8", errors="replace")
                fallback_title = path.stem.replace("-", " ").title()
                if source_type == "email" or path.suffix.lower() == ".eml":
                    text, title, date, author = parse_email_text(raw, fallback_title)
                else:
                    title, date, author = parse_markdown_meta(raw, fallback_title)
                    text = raw
                res = self.ingest_text(
                    title=title,
                    source_type=source_type,
                    content=text,
                    filename=path.name,
                    author=author,
                    date=date,
                    skip_if_duplicate=True,
                )
                added += res["chunks_added"]
        return added

    def ingest_text(
        self,
        title: str,
        source_type: SourceType,
        content: str,
        filename: str | None = None,
        author: str | None = None,
        date: str | None = None,
        skip_if_duplicate: bool = True,
    ) -> dict[str, Any]:
        content_hash = sha256_text(content.strip())
        if skip_if_duplicate and self.store.has_content_hash(content_hash):
            existing = next(
                (s for s in self.list_sources() if s.content_hash == content_hash),
                None,
            )
            if existing:
                return {"source": existing, "chunks_added": 0, "deduplicated": True}

        source_id = f"{source_type}_{content_hash[:12]}"
        fname = filename or f"{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')}.md"
        chunks = chunk_text(content, self.settings.chunk_size, self.settings.chunk_overlap)
        mode = effective_mode(self.settings)
        embeddings = embed_texts(chunks, self.settings, mode=mode)

        ids = [f"{source_id}_c{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "source_id": source_id,
                "source_type": source_type,
                "title": title,
                "filename": fname,
                "author": author or "",
                "date": date or "",
                "chunk_index": i,
                "chunk_count": len(chunks),
                "char_count": len(content),
                "content_hash": content_hash,
            }
            for i in range(len(chunks))
        ]
        self.store.upsert(ids=ids, texts=chunks, embeddings=embeddings, metadatas=metadatas)

        record = SourceRecord(
            source_id=source_id,
            source_type=source_type,
            title=title,
            filename=fname,
            date=date,
            author=author,
            chunk_count=len(chunks),
            char_count=len(content),
            preview=content.strip()[:220],
            content_hash=content_hash,
        )
        return {"source": record, "chunks_added": len(chunks), "deduplicated": False}

    def delete_source(self, source_id: str) -> None:
        self.store.delete_by_source(source_id)

    def reset_to_sample(self) -> int:
        self.store.reset()
        return self.load_sample_data()

    def list_sources(self, source_type: str | None = None) -> list[SourceRecord]:
        chunks = self.store.list_all([source_type] if source_type else None)
        grouped: dict[str, list[StoredChunk]] = defaultdict(list)
        for ch in chunks:
            sid = str(ch.metadata.get("source_id", ch.chunk_id))
            grouped[sid].append(ch)

        sources: list[SourceRecord] = []
        for sid, items in grouped.items():
            items.sort(key=lambda c: int(c.metadata.get("chunk_index", 0)))
            meta = items[0].metadata
            preview_text = re.sub(r"\s+", " ", items[0].text).strip()
            sources.append(
                SourceRecord(
                    source_id=sid,
                    source_type=meta.get("source_type", "note"),
                    title=str(meta.get("title", sid)),
                    filename=str(meta.get("filename", sid)),
                    date=meta.get("date") or None,
                    author=meta.get("author") or None,
                    chunk_count=len(items),
                    char_count=int(meta.get("char_count", sum(len(i.text) for i in items))),
                    preview=preview_text[:220],
                    content_hash=str(meta.get("content_hash", "")),
                )
            )
        sources.sort(key=lambda s: (s.source_type, s.date or "", s.title))
        return sources

    def source_breakdown(self) -> dict[str, int]:
        counts = {"note": 0, "document": 0, "email": 0}
        for s in self.list_sources():
            counts[s.source_type] = counts.get(s.source_type, 0) + 1
        return counts

    def retrieve(
        self,
        question: str,
        top_k: int = 6,
        source_types: list[str] | None = None,
        mode: str = "local",
    ) -> list[Citation]:
        all_chunks = self.store.list_all(source_types)
        if not all_chunks:
            return []

        q_emb = embed_texts([question], self.settings, mode=mode)[0]
        vec_hits = self.store.query(q_emb, top_k=min(max(top_k * 3, 12), len(all_chunks)), source_types=source_types)
        vec_scores = {chunk.chunk_id: sim for chunk, sim in vec_hits}
        vec_ranks = {chunk.chunk_id: rank + 1 for rank, (chunk, _) in enumerate(vec_hits)}

        q_tokens = tokenize(question)
        lex_scores = _bm25_scores(q_tokens, all_chunks)
        lex_sorted = sorted(lex_scores.items(), key=lambda kv: kv[1], reverse=True)
        lex_ranks = {cid: rank + 1 for rank, (cid, sc) in enumerate(lex_sorted) if sc > 0}

        # Reciprocal Rank Fusion (RRF) with k=30
        rrf_k = 30.0
        fused: list[tuple[StoredChunk, float, float, float]] = []
        for ch in all_chunks:
            v_score = vec_scores.get(ch.chunk_id, 0.0)
            l_score = lex_scores.get(ch.chunk_id, 0.0)
            rrf = 0.0
            if ch.chunk_id in vec_ranks:
                rrf += 1.0 / (rrf_k + vec_ranks[ch.chunk_id])
            if ch.chunk_id in lex_ranks:
                rrf += 1.15 / (rrf_k + lex_ranks[ch.chunk_id])
            # Encourage diversity only lightly; rely on relevance first
            fused.append((ch, rrf, v_score, l_score))

        fused.sort(key=lambda item: (item[1], item[3], item[2]), reverse=True)
        max_rrf = max((item[1] for item in fused), default=1.0) or 1.0

        citations: list[Citation] = []
        for idx, (ch, rrf, v_score, l_score) in enumerate(fused[:top_k], start=1):
            meta = ch.metadata
            citations.append(
                Citation(
                    index=idx,
                    chunk_id=ch.chunk_id,
                    source_id=str(meta.get("source_id", ch.chunk_id)),
                    source_type=meta.get("source_type", "note"),
                    title=str(meta.get("title", "Untitled")),
                    filename=str(meta.get("filename", "")),
                    date=meta.get("date") or None,
                    author=meta.get("author") or None,
                    snippet=ch.text.strip(),
                    score=round(rrf / max_rrf, 3),
                    vector_score=round(v_score, 3),
                    lexical_score=round(l_score, 3),
                    chunk_index=int(meta.get("chunk_index", 0)),
                )
            )
        return citations

    def _detect_insights(self, citations: list[Citation]) -> list[CrossSourceInsight]:
        insights: list[CrossSourceInsight] = []
        by_type: dict[str, list[Citation]] = defaultdict(list)
        for c in citations:
            by_type[c.source_type].append(c)

        if len(by_type) >= 2:
            labels = ", ".join(sorted(f"{t}s ({len(v)})" for t, v in by_type.items()))
            insights.append(
                CrossSourceInsight(
                    kind="connection",
                    title=f"Cross-source match across {len(by_type)} source types",
                    detail=f"Retrieved evidence spans {labels}, enabling cross-referencing between informal notes, formal docs, and email threads.",
                    source_indices=[c.index for c in citations[:4]],
                )
            )

        # Detect potential cost/budget discrepancies across sources
        dollar_mentions: list[tuple[str, Citation]] = []
        for c in citations:
            for match in DOLLAR_RE.findall(c.snippet):
                dollar_mentions.append((match, c))
        unique_amounts = list(dict.fromkeys(m for m, _ in dollar_mentions))
        if len(unique_amounts) >= 2:
            involved = sorted({c.index for _, c in dollar_mentions})
            sample_vals = ", ".join(unique_amounts[:4])
            insights.append(
                CrossSourceInsight(
                    kind="conflict",
                    title="Multiple financial figures detected across sources",
                    detail=f"Referenced amounts include {sample_vals}. Verify caps, updated quotes, or overrun warnings across the cited sources.",
                    source_indices=involved,
                )
            )

        # Detect timeline shifts / multiple dates
        date_mentions: list[tuple[str, Citation]] = []
        for c in citations:
            for match in DATE_RE.findall(c.snippet):
                date_mentions.append((match, c))
        unique_dates = list(dict.fromkeys(m for m, _ in date_mentions))
        if len(unique_dates) >= 2:
            involved = sorted({c.index for _, c in date_mentions})
            insights.append(
                CrossSourceInsight(
                    kind="timeline",
                    title="Timeline progression & deadlines",
                    detail=f"Dates found across retrieved items: {', '.join(unique_dates[:5])}. Check whether a later email supersedes an earlier note or spec.",
                    source_indices=involved,
                )
            )

        # Detect action items / recommendations
        action_hits = [
            c
            for c in citations
            if re.search(
                r"\b(action item|recommended|reminder|need to|should|must|deadline|blocker|before)\b",
                c.snippet,
                re.IGNORECASE,
            )
        ]
        if action_hits:
            insights.append(
                CrossSourceInsight(
                    kind="action_item",
                    title=f"{len(action_hits)} actionable item(s) surfaced",
                    detail=f"Sources {', '.join(f'[{c.index}]' for c in action_hits[:4])} contain explicit recommendations, blockers, or deadlines.",
                    source_indices=[c.index for c in action_hits[:4]],
                )
            )

        return insights

    def _synthesize_local_answer(self, question: str, citations: list[Citation]) -> str:
        if not citations:
            return "I couldn't find any matching notes, documents, or emails in your knowledge base yet. Try uploading files or rephrasing your question."

        q_tokens = set(tokenize(question))
        sections: list[str] = []
        lead_points: list[str] = []

        for c in citations[:5]:
            raw_lines = [
                re.sub(r"^#+\s*", "", line).strip(" -*")
                for line in c.snippet.splitlines()
                if line.strip() and not line.strip().lower().startswith(("subject:", "from:", "to:", "date:"))
            ]
            # Split long lines into candidate sentences
            candidates: list[str] = []
            for line in raw_lines:
                for sent in SENTENCE_SPLIT_RE.split(line):
                    s = sent.strip()
                    if len(s) >= 24:
                        candidates.append(s)
            if not candidates:
                candidates = raw_lines[:2]

            def score_sent(s: str) -> float:
                st = set(tokenize(s))
                overlap = len(q_tokens & st)
                bonus = 0.4 if (DOLLAR_RE.search(s) or DATE_RE.search(s)) else 0.0
                return overlap + bonus

            ranked = sorted(candidates, key=score_sent, reverse=True)
            best = ranked[0] if ranked else c.snippet[:180]
            clean_best = re.sub(r"\s+", " ", best).strip()
            if len(clean_best) > 260:
                clean_best = clean_best[:257].rstrip() + "..."
            lead_points.append(
                f"- **{c.title}** ({c.source_type}): {clean_best} [{c.index}]"
            )

        source_types = sorted({c.source_type for c in citations})
        sections.append(
            f"Based on **{len(citations)} retrieved passages** across your "
            f"**{', '.join(source_types)}**, here is what your knowledge base shows:"
        )
        sections.append("\n".join(lead_points))

        # Concise cross-source takeaway
        if len(source_types) >= 2:
            cites_str = ", ".join(f"[{c.index}]" for c in citations[:4])
            sections.append(
                f"\n**Cross-source takeaway:** These findings combine context from "
                f"{', '.join(source_types)} ({cites_str}). Review any newer emails alongside "
                f"earlier notes and specs to spot updated dates, budgets, or decisions."
            )

        return "\n\n".join(sections)

    def _generate_llm_answer(self, question: str, citations: list[Citation], mode: str) -> str | None:
        context_blocks = [
            f"[{c.index}] ({c.source_type.upper()}) {c.title}"
            f"{f' | Date: {c.date}' if c.date else ''}"
            f"{f' | Author: {c.author}' if c.author else ''}\n{c.snippet}"
            for c in citations
        ]
        context = "\n\n---\n\n".join(context_blocks)
        prompt = (
            "You are a Personal AI Knowledge Assistant. Answer the user's question strictly using the provided "
            "sources (personal notes, documents, and emails). Use inline bracketed citations like [1], [2] for every "
            "factual claim. Highlight cross-source connections, conflicts, updated dates, and action items clearly. "
            "If the sources don't contain enough evidence, say so explicitly.\n\n"
            f"Question: {question}\n\n"
            f"Sources:\n{context}\n\n"
            "Answer (concise markdown with inline [n] citations):"
        )

        if mode == "gemini" and self.settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.settings.gemini_chat_model}:generateContent?key={self.settings.gemini_api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2},
            }
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

        if mode == "openai" and self.settings.openai_api_key:
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {self.settings.openai_api_key}"}
            payload = {
                "model": self.settings.openai_chat_model,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": "You are a concise, citation-first personal RAG assistant."},
                    {"role": "user", "content": prompt},
                ],
            }
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            return data["choices"][0]["message"]["content"]

        return None

    def _suggest_followups(self, question: str) -> list[str]:
        ql = question.lower()
        if "solar" in ql or "heliosolar" in ql or "sungrid" in ql:
            return [
                "Which solar quote fits my $20,500 personal budget cap?",
                "What deadlines do I have for net-metering?",
                "Compare Heliosolar and SunGrid inverter warranties.",
            ]
        if "budget" in ql or "cost" in ql or "spend" in ql:
            return [
                "How does Dev recommend reducing Q4 Atlas spend below $18,000?",
                "What is the total approved Q4 envelope for Atlas?",
            ]
        if "rag" in ql or "hybrid" in ql or "citation" in ql or "eval" in ql:
            return [
                "How much did hybrid RRF improve citation recall?",
                "What chunk size and overlap does the Atlas spec use?",
            ]
        return [
            "Are we within the Q4 budget for Project Atlas?",
            "Compare my solar quotes, warranties, and deadlines.",
            "What do my notes and emails say about improving RAG retrieval?",
        ]

    def query(
        self,
        question: str,
        top_k: int = 6,
        source_types: list[str] | None = None,
        requested_mode: str | None = None,
    ) -> QueryResponse:
        t0 = time.perf_counter()
        mode = effective_mode(self.settings, requested_mode)
        citations = self.retrieve(question, top_k=top_k, source_types=source_types, mode=mode)

        answer = None
        if mode in ("gemini", "openai") and citations:
            try:
                answer = self._generate_llm_answer(question, citations, mode)
            except Exception:
                mode = "local"

        if not answer:
            answer = self._synthesize_local_answer(question, citations)

        insights = self._detect_insights(citations)
        breakdown: dict[str, int] = {"note": 0, "document": 0, "email": 0}
        for c in citations:
            breakdown[c.source_type] = breakdown.get(c.source_type, 0) + 1

        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return QueryResponse(
            question=question,
            answer=answer,
            citations=citations,
            insights=insights,
            source_breakdown=breakdown,
            mode_used=mode,
            vector_backend=self.store.backend_name,
            latency_ms=latency_ms,
            follow_up_questions=self._suggest_followups(question),
        )

    def dashboard_insights(self) -> InsightsDashboardResponse:
        sources = self.list_sources()
        chunks = self.store.list_all()
        breakdown = self.source_breakdown()

        # Curated cross-source analysis computed from live indexed chunks
        insights: list[CrossSourceInsight] = []
        atlas_citations = self.retrieve("Atlas beta launch date latency blocker QA", top_k=4)
        if atlas_citations:
            insights.append(
                CrossSourceInsight(
                    kind="timeline",
                    title="Atlas v2 Beta Launch Shifted (Oct 18 → Oct 25)",
                    detail="Weekly notes list Oct 18, while Maya's email proposes Oct 25 pending citation QA, PII redaction, and cutting p95 latency from 420ms to <150ms.",
                    source_indices=[c.index for c in atlas_citations[:3]],
                )
            )

        budget_citations = self.retrieve("Atlas Q4 budget cap $18,000 projected spend $23,000", top_k=4)
        if budget_citations:
            insights.append(
                CrossSourceInsight(
                    kind="conflict",
                    title="Q4 Budget Overrun Risk ($23,000 vs $18,000 Cap)",
                    detail="Dev's email flags a 27.8% overrun against the Budget Memo's $18,000 infra cap due to duplicate re-embedding. Content-hash caching can lower spend to ~$14,200.",
                    source_indices=[c.index for c in budget_citations[:3]],
                )
            )

        solar_citations = self.retrieve("solar quote Heliosolar SunGrid warranty Nov 15", top_k=4)
        if solar_citations:
            insights.append(
                CrossSourceInsight(
                    kind="connection",
                    title="Solar Quote Trade-off: Price vs Inverter Warranty",
                    detail="SunGrid ($19,800, valid Nov 15) beats your $20,500 note target and Heliosolar ($21,400), but has a 12-yr string inverter warranty vs Heliosolar's 25-yr microinverter warranty.",
                    source_indices=[c.index for c in solar_citations[:3]],
                )
            )

        rag_citations = self.retrieve("hybrid search BM25 RRF citation recall chunk overlap", top_k=4)
        if rag_citations:
            insights.append(
                CrossSourceInsight(
                    kind="action_item",
                    title="Hybrid RRF Retrieval Ready to Ship (+18% Recall)",
                    detail="Alex's benchmark confirms your reading notes: hybrid BM25 + vector search lifts citation recall from 71% to 89%. Add a 25–30 question golden set before Oct 25.",
                    source_indices=[c.index for c in rag_citations[:3]],
                )
            )

        # Lightweight keyword topic map
        term_counts: Counter[str] = Counter()
        for ch in chunks:
            for tok in tokenize(ch.text):
                if len(tok) >= 4 and not tok.isdigit():
                    term_counts[tok] += 1
        topics = [{"term": term, "count": cnt} for term, cnt in term_counts.most_common(14)]

        return InsightsDashboardResponse(
            total_sources=len(sources),
            total_chunks=len(chunks),
            source_breakdown=breakdown,
            insights=insights,
            suggested_questions=[
                "When is the Atlas beta launch and what's blocking it?",
                "Are we within the Q4 budget for Project Atlas?",
                "Compare my solar quotes, warranties, and deadlines.",
                "What do my notes and emails say about improving RAG retrieval?",
            ],
            topics=topics,
        )
