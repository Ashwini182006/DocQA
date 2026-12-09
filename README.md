# DocQA: Chat with your PDFs (RAG)

Upload PDFs, ask questions in plain language, and get answers that cite the document and page they came from.

**Stack:** FastAPI · ChromaDB (local vector DB) · React + Vite · Claude API *or* Ollama (optional)

## How it works

```
PDF ──► pypdf (text per page) ──► chunker (~900 chars, 150 overlap, page kept)
                                        │
                                        ▼
                         ChromaDB (embeddings: all-MiniLM-L6-v2)
                                        │
Question ──► embed ──► top-5 similar chunks ──► LLM (answers using only those chunks)
                                        │
                                        ▼
                      Answer + numbered sources [1] [2] (file, page, snippet)
```

1. **Ingest**: text is extracted page by page, cleaned, and split into overlapping chunks. Each chunk stores `filename`, `page`, and `doc_id` as metadata.
2. **Retrieve**: the question is embedded and the closest chunks are fetched (optionally only from the documents you ticked).
3. **Generate**: the LLM gets the chunks as numbered context and must cite them like `[1]`. If the answer isn't in the context, it says so instead of guessing.

## Run it

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then edit .env (see below)
uvicorn main:app --reload --port 8000
```

The first upload downloads the small embedding model (~80 MB) once.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Choose how answers are written

Edit `backend/.env`:

| `LLM_PROVIDER` | What you need | Notes |
|---|---|---|
| `none` (default) | nothing | Returns the best matching passages. Good for checking retrieval works. |
| `anthropic` | `ANTHROPIC_API_KEY` | Best answer quality. Model set by `ANTHROPIC_MODEL`. |
| `ollama` | [Ollama](https://ollama.com) running locally, `ollama pull llama3.1` | Free and fully offline. |

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/documents` | List uploaded documents |
| `POST` | `/api/documents` | Upload a PDF (multipart `file`) |
| `DELETE` | `/api/documents/{id}` | Remove a document and its vectors |
| `POST` | `/api/chat` | `{question, doc_ids?, history?}` → `{answer, sources[]}` |
| `GET` | `/api/health` | Status and active LLM provider |

Interactive docs: http://localhost:8000/docs

## Project structure

```
backend/
  main.py        FastAPI routes
  ingest.py      PDF parsing + chunking
  store.py       ChromaDB wrapper (add / delete / query)
  llm.py         Claude / Ollama / retrieval-only answering
  config.py      Settings from .env
frontend/
  src/App.jsx    Upload panel, document picker, chat, source viewer
  src/api.js     API client
```

## Known limits (good "future work" for your resume)

- Scanned/image-only PDFs have no extractable text (add OCR with `pytesseract`).
- Answers are returned in one piece, not streamed token by token.
- No user accounts: all documents live in one shared collection.
- Retrieval is vector-only. Adding BM25 + reranking (hybrid search) would improve precision.

## Ideas to extend it

1. **Streaming responses** with Server-Sent Events.
2. **Hybrid search + reranker** and measure the improvement on a small eval set.
3. **Auth + per-user collections**, then deploy (Render/Railway for the API, Vercel for the UI).
4. **Docker Compose** for one-command setup.

## Resume bullet (edit with your real numbers)

> Built a full-stack RAG application (FastAPI, ChromaDB, React) that answers questions over uploaded PDFs with page-level source citations; implemented overlap chunking, metadata-filtered vector retrieval, and a pluggable LLM layer (Claude API / Ollama).
