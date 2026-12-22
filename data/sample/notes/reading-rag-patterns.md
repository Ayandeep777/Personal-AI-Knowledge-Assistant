# Reading Notes: Practical RAG Patterns

- Date: 2026-09-28
- Tags: rag, embeddings, search, ai

## Takeaways
- **Hybrid retrieval** (combining BM25/lexical matching with dense vector similarity) consistently outperforms dense-only search on personal notes that contain acronyms, dates, dollar amounts, and proper nouns.
- Use **Reciprocal Rank Fusion (RRF)** to blend rankings from lexical and vector retrievers without brittle score scaling.
- Keep chunk overlap around **15–20%** so key sentences spanning chunk boundaries retain context and produce accurate citations.
- Always store source metadata (`source_type`, `title`, `date`, `author`, `chunk_index`) alongside embeddings so the assistant can cite exact snippets and surface cross-source contradictions.
