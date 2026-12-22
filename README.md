# Personal AI Knowledge Assistant

A full-stack **Retrieval-Augmented Generation (RAG)** workspace that indexes your **personal notes**, **documents**, and **emails** into a persistent vector database to deliver **inline-cited answers** and **cross-source insights**.

Works **100% out of the box** in local/offline mode with zero API keys required, and supports optional **Gemini** or **OpenAI** embeddings and generation when configured.

---

## Key Features

- **Multi-Source Ingestion:** Index personal notes (`.md`, `.txt`), documents (`.md`, `.txt`, `.pdf`), and email threads (`.eml`) via file upload or paste.
- **Content-Hash Deduplication:** Uses SHA-256 hashing so unchanged sources are never redundantly chunked or re-embedded.
- **Hybrid Vector + BM25 Retrieval (RRF):** Fuses dense vector similarity (`ChromaDB` HNSW persistent store with an automatic local NumPy fallback) with BM25 lexical scoring using **Reciprocal Rank Fusion (RRF)**.
- **Clickable Inline Citations:** Every factual claim carries a `[n]` badge. Click any badge or source chip to inspect the exact retrieved chunk, metadata (`source_type`, author, date, chunk index), and **Vector vs. BM25 score breakdown**.
- **Cross-Source Insights Dashboard:** Automatically detects **timeline shifts**, **financial conflicts/overruns**, **cross-source connections**, **action items**, and trending concepts across your knowledge base.
- **Optional Cloud LLM Providers:** Switch cleanly between `local` (offline extractive synthesis), `gemini` (`gemini-2.5-flash` + `text-embedding-004`), and `openai` (`gpt-4o-mini` + `text-embedding-3-small`).

---

## Architecture

```text
personal-ai-knowledge-assistant/
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py          # FastAPI routes & CORS
│       ├── config.py        # Env-based settings (local / gemini / openai)
│       ├── models.py        # Pydantic schemas
│       ├── embeddings.py    # Local hybrid embedder + Gemini/OpenAI REST clients
│       ├── vector_store.py  # ChromaDB persistent HNSW store + JSON/NumPy fallback
│       └── rag.py           # Parsing, chunking, hybrid RRF, cited synthesis & insights
├── data/
│   └── sample/
│       ├── notes/           # 4 sample personal markdown notes
│       ├── documents/       # 3 sample specs, budget memo & solar proposal
│       └── emails/          # 4 sample email threads (.eml)
├── frontend/
│   └── src/
│       ├── App.tsx
│       ├── api.ts
│       ├── types.ts
│       └── components/      # Header, SourceSidebar, ChatView, CitationDrawer, InsightsView, UploadModal
├── .env.example
└── .gitignore
```

---

## Quickstart

### Clone the Repository

```bash
git clone https://github.com/Ayandeep777/Personal-AI-Knowledge-Assistant.git
cd Personal-AI-Knowledge-Assistant
```

### 1. Backend (FastAPI + ChromaDB)

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> On first startup, the backend automatically indexes the 11 sample notes, documents, and emails from `data/sample/`.
> If `chromadb` is not installed in your environment, the backend automatically falls back to a persistent local vector store so you can test immediately.

### 2. Frontend (React + Vite + TypeScript)

```bash
cd frontend
npm install
npm run dev
```

*(On Windows PowerShell where script execution policy blocks `npm.ps1`, use `npm.cmd install` and `npm.cmd run dev`.)*

Open **http://localhost:5173** in your browser. The Vite dev server proxies `/api` requests directly to `http://127.0.0.1:8000`.

### 3. Optional: Enable Gemini or OpenAI

Copy `.env.example` to `.env` in the project root and set:

```env
RAG_MODE=gemini
GEMINI_API_KEY=your_key_here
```

or

```env
RAG_MODE=openai
OPENAI_API_KEY=your_key_here
```

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Vector backend status, active mode, source & chunk counts |
| `GET` | `/api/sources` | List indexed sources (optional `?source_type=note\|document\|email`) |
| `DELETE` | `/api/sources/{source_id}` | Remove a source and all its chunks from the vector store |
| `POST` | `/api/ingest/text` | Chunk, deduplicate, embed, and store pasted text |
| `POST` | `/api/ingest/file` | Upload & index `.md`, `.txt`, `.eml`, or `.pdf` files |
| `POST` | `/api/query` | Hybrid RRF search + cited answer + cross-source insights |
| `GET` | `/api/insights` | Dashboard KPIs, cross-source insights, and keyword topics |
| `POST` | `/api/reset-sample` | Reset vector store back to the curated sample dataset |

---

## Sample Cross-Source Prompts to Try

- *"When is the Atlas beta launch and what's blocking it?"*
- *"Are we within the Q4 budget for Project Atlas?"*
- *"Compare my solar quotes, warranties, and deadlines."*
- *"What do my notes and emails say about improving RAG retrieval?"*

---

## License

MIT
