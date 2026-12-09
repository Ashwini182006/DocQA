"""FastAPI app: upload PDFs, list/delete them, and ask questions with cited sources."""
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import config
import llm
import store
from ingest import chunk_pdf

app = FastAPI(title="DocQA - RAG over your PDFs")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

REGISTRY = config.DATA_DIR / "documents.json"


def _load_registry() -> dict:
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text())
    return {}


def _save_registry(reg: dict) -> None:
    REGISTRY.write_text(json.dumps(reg, indent=2))


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str
    doc_ids: Optional[list[str]] = None  # restrict search to these documents
    history: list[ChatMessage] = []


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_provider": config.LLM_PROVIDER}


@app.get("/api/documents")
def list_documents():
    reg = _load_registry()
    return sorted(reg.values(), key=lambda d: d["uploaded_at"], reverse=True)


@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported.")

    data = await file.read()
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {config.MAX_UPLOAD_MB} MB.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "This does not look like a valid PDF.")

    doc_id = uuid.uuid4().hex[:12]
    path = config.UPLOAD_DIR / f"{doc_id}.pdf"
    path.write_bytes(data)

    try:
        chunks = chunk_pdf(path)
    except Exception as e:
        path.unlink(missing_ok=True)
        raise HTTPException(400, f"Could not read this PDF: {e}")

    if not chunks:
        path.unlink(missing_ok=True)
        raise HTTPException(
            422, "No extractable text found. Scanned PDFs need OCR, which is not enabled."
        )

    store.add_document(doc_id, file.filename, chunks)

    record = {
        "id": doc_id,
        "filename": file.filename,
        "pages": max(c.page for c in chunks),
        "chunks": len(chunks),
        "size_kb": round(len(data) / 1024, 1),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    reg = _load_registry()
    reg[doc_id] = record
    _save_registry(reg)
    return record


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str):
    reg = _load_registry()
    if doc_id not in reg:
        raise HTTPException(404, "Document not found.")
    store.delete_document(doc_id)
    (config.UPLOAD_DIR / f"{doc_id}.pdf").unlink(missing_ok=True)
    del reg[doc_id]
    _save_registry(reg)
    return {"deleted": doc_id}


@app.post("/api/chat")
def chat(req: ChatRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "Question is empty.")
    if not _load_registry():
        raise HTTPException(400, "Upload at least one PDF first.")

    hits = store.query(question, doc_ids=req.doc_ids)
    try:
        answer = llm.generate_answer(question, hits, [m.model_dump() for m in req.history])
    except Exception as e:
        raise HTTPException(502, f"LLM error: {e}")

    sources = [
        {
            "n": i,
            "filename": h["filename"],
            "doc_id": h["doc_id"],
            "page": h["page"],
            "score": h["score"],
            "snippet": h["text"][:300],
        }
        for i, h in enumerate(hits, start=1)
    ]
    return {"answer": answer, "sources": sources}
