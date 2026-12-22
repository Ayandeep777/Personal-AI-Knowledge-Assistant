"""Pydantic request and response schemas for the API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SourceType = Literal["note", "document", "email"]


class Citation(BaseModel):
    index: int
    chunk_id: str
    source_id: str
    source_type: SourceType
    title: str
    filename: str
    date: str | None = None
    author: str | None = None
    snippet: str
    score: float
    vector_score: float
    lexical_score: float
    chunk_index: int


class CrossSourceInsight(BaseModel):
    kind: Literal["connection", "conflict", "action_item", "timeline"]
    title: str
    detail: str
    source_indices: list[int] = Field(default_factory=list)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=6, ge=1, le=12)
    source_types: list[SourceType] | None = None
    mode: Literal["local", "gemini", "openai"] | None = None


class QueryResponse(BaseModel):
    question: str
    answer: str
    citations: list[Citation]
    insights: list[CrossSourceInsight]
    source_breakdown: dict[str, int]
    mode_used: str
    vector_backend: str
    latency_ms: float
    follow_up_questions: list[str]


class SourceRecord(BaseModel):
    source_id: str
    source_type: SourceType
    title: str
    filename: str
    date: str | None = None
    author: str | None = None
    chunk_count: int
    char_count: int
    preview: str
    content_hash: str


class IngestTextRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    source_type: SourceType = "note"
    content: str = Field(..., min_length=10, max_length=100000)
    author: str | None = None
    date: str | None = None


class IngestResponse(BaseModel):
    source: SourceRecord
    chunks_added: int
    deduplicated: bool = False


class HealthResponse(BaseModel):
    status: str
    vector_backend: str
    configured_mode: str
    available_modes: list[str]
    source_count: int
    chunk_count: int
    source_breakdown: dict[str, int]


class InsightsDashboardResponse(BaseModel):
    total_sources: int
    total_chunks: int
    source_breakdown: dict[str, int]
    insights: list[CrossSourceInsight]
    suggested_questions: list[str]
    topics: list[dict[str, object]]
