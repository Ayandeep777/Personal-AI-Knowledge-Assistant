# Atlas v2 Architecture Specification

- Version: 2.1
- Date: 2026-09-30
- Owner: Platform Engineering
- Status: In Review

## Retrieval & Indexing Design
- Documents, personal notes, and emails are normalized into clean text with preserved headers and metadata.
- Chunking strategy: **512-token target size** with **64-token overlap** (~12.5–15%) using sentence-aware boundaries.
- Vector database: **ChromaDB** persistent local store using HNSW indexing (`M=16`, `ef_construction=200`, `ef_search=100`).
- Target performance SLA: **p95 query latency under 150ms** across 50,000 indexed chunks.

## Privacy & Citation Requirements
- All personal notes and email bodies must remain **local-first** unless the user explicitly enables a cloud LLM provider.
- PII redaction (emails, phone numbers, account tokens) must be validated by QA prior to external beta release.
- Every factual claim in an assistant response must carry an inline bracketed citation `[n]` linked to its exact retrieved chunk.
