# Q4 Budget Allocation Memo — Project Atlas

- Date: 2026-09-29
- Prepared By: Finance & Operations
- Classification: Internal

## Approved Quarterly Caps
- **Cloud & AI Infrastructure Cap:** **$18,000** for Q4 2026 (covers vector DB hosting, embedding generation, and LLM inference).
- **Evaluation & QA Tooling:** **$4,500** reserved for benchmark datasets and automated regression testing.
- **Total Approved Q4 Envelope:** **$22,500**.

## Cost Governance Notes
- Any projected variance exceeding 10% above the **$18,000** infrastructure cap requires explicit VP approval.
- Engineering is encouraged to implement **embedding caching** (content-hash deduplication) and a **local fallback mode** to prevent uncontrolled API spend during load testing and beta traffic spikes.
