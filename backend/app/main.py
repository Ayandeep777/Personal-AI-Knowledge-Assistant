"""FastAPI application for the Personal AI Knowledge Assistant."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .models import (
    HealthResponse,
    IngestResponse,
    IngestTextRequest,
    InsightsDashboardResponse,
    QueryRequest,
    QueryResponse,
    SourceRecord,
    SourceType,
)
from .rag import RAGService, extract_pdf_text, parse_email_text, parse_markdown_meta

settings = get_settings()
rag_service = RAGService(settings)

app = FastAPI(
    title="Personal AI Knowledge Assistant API",
    description="Hybrid Vector + BM25 RAG over personal notes, documents, and emails with inline citations and cross-source insights.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    available = ["local"]
    if settings.gemini_api_key:
        available.append("gemini")
    if settings.openai_api_key:
        available.append("openai")
    sources = rag_service.list_sources()
    chunks = rag_service.store.list_all()
    return HealthResponse(
        status="ok",
        vector_backend=rag_service.store.backend_name,
        configured_mode=settings.rag_mode,
        available_modes=available,
        source_count=len(sources),
        chunk_count=len(chunks),
        source_breakdown=rag_service.source_breakdown(),
    )


@app.get("/api/sources", response_model=list[SourceRecord])
def list_sources(source_type: SourceType | None = None) -> list[SourceRecord]:
    return rag_service.list_sources(source_type=source_type)


@app.delete("/api/sources/{source_id}")
def delete_source(source_id: str) -> dict[str, str]:
    rag_service.delete_source(source_id)
    return {"status": "deleted", "source_id": source_id}


@app.post("/api/ingest/text", response_model=IngestResponse)
def ingest_text(payload: IngestTextRequest) -> IngestResponse:
    res = rag_service.ingest_text(
        title=payload.title,
        source_type=payload.source_type,
        content=payload.content,
        author=payload.author,
        date=payload.date,
        skip_if_duplicate=True,
    )
    return IngestResponse(**res)


@app.post("/api/ingest/file", response_model=IngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    source_type: SourceType = Form("document"),
) -> IngestResponse:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    filename = file.filename or "upload.txt"
    ext = Path(filename).suffix.lower()
    fallback_title = Path(filename).stem.replace("-", " ").replace("_", " ").title()
    author = None
    date = None
    title = fallback_title

    if ext == ".pdf":
        try:
            content = extract_pdf_text(raw_bytes)
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        raw_text = raw_bytes.decode("utf-8", errors="replace")
        if ext == ".eml" or source_type == "email":
            content, title, date, author = parse_email_text(raw_text, fallback_title)
        else:
            content = raw_text
            title, date, author = parse_markdown_meta(raw_text, fallback_title)

    if len(content.strip()) < 10:
        raise HTTPException(status_code=400, detail="Could not extract enough readable text from file.")

    res = rag_service.ingest_text(
        title=title,
        source_type=source_type,
        content=content,
        filename=filename,
        author=author,
        date=date,
        skip_if_duplicate=True,
    )
    return IngestResponse(**res)


@app.post("/api/query", response_model=QueryResponse)
def query_knowledge(payload: QueryRequest) -> QueryResponse:
    return rag_service.query(
        question=payload.question,
        top_k=payload.top_k,
        source_types=payload.source_types,
        requested_mode=payload.mode,
    )


@app.get("/api/insights", response_model=InsightsDashboardResponse)
def get_insights() -> InsightsDashboardResponse:
    return rag_service.dashboard_insights()


@app.post("/api/reset-sample")
def reset_sample() -> dict[str, int | str]:
    chunks = rag_service.reset_to_sample()
    return {"status": "reset", "chunks_added": chunks}
