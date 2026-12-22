# Atlas Launch Weekly Notes

- Date: 2026-10-02
- Tags: atlas, launch, performance, engineering

## Key Updates
- Current internal target for Atlas v2 beta launch is **October 18, 2026**.
- Vector search p95 latency during load testing hit **420ms**, which is well above our target of **under 150ms**.
- Root cause appears to be unoptimized HNSW parameters and re-embedding duplicate chunks during ingestion.
- Action item: benchmark `ef_search` tuning and add SHA-256 content hashing before re-indexing documents.
- Need to align with Maya (PM) on whether citation accuracy QA will slip the launch window.
