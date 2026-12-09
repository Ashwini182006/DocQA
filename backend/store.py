"""Vector store wrapper around ChromaDB (persistent, local, no server needed).

Chroma's default embedding function (all-MiniLM-L6-v2 via ONNX) is used, so there is
no API key and no PyTorch install. The model downloads once on first use.
"""
from typing import Optional

import chromadb

from config import CHROMA_DIR, TOP_K
from ingest import Chunk

_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
# cosine distance -> similarity = 1 - distance
_collection = _client.get_or_create_collection("documents", metadata={"hnsw:space": "cosine"})


def add_document(doc_id: str, filename: str, chunks: list[Chunk]) -> int:
    if not chunks:
        return 0
    batch = 128
    for start in range(0, len(chunks), batch):
        part = chunks[start:start + batch]
        _collection.add(
            ids=[f"{doc_id}:{c.index}" for c in part],
            documents=[c.text for c in part],
            metadatas=[
                {"doc_id": doc_id, "filename": filename, "page": c.page, "chunk": c.index}
                for c in part
            ],
        )
    return len(chunks)


def delete_document(doc_id: str) -> None:
    _collection.delete(where={"doc_id": doc_id})


def query(question: str, doc_ids: Optional[list[str]] = None, k: int = TOP_K) -> list[dict]:
    """Return the top-k most similar chunks, optionally restricted to given documents."""
    if _collection.count() == 0:
        return []

    where = None
    if doc_ids:
        where = {"doc_id": doc_ids[0]} if len(doc_ids) == 1 else {"doc_id": {"$in": doc_ids}}

    res = _collection.query(query_texts=[question], n_results=k, where=where)
    hits = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append(
            {
                "text": text,
                "doc_id": meta["doc_id"],
                "filename": meta["filename"],
                "page": meta["page"],
                "score": round(1 - dist, 4),
            }
        )
    return hits
