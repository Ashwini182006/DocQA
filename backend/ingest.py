"""PDF parsing and chunking. Every chunk remembers its page number so answers can cite sources."""
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from config import CHUNK_OVERLAP, CHUNK_SIZE


@dataclass
class Chunk:
    text: str
    page: int
    index: int  # position of the chunk within the document


def _clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"-\n(?=\w)", "", text)  # re-join words hyphenated across lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(pdf_path: Path) -> list[tuple[int, str]]:
    """Return [(page_number, text)] with 1-based page numbers. Empty pages are skipped."""
    reader = PdfReader(str(pdf_path))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = _clean(page.extract_text() or "")
        except Exception:
            text = ""
        if text:
            pages.append((i, text))
    return pages


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Greedy paragraph/sentence-aware splitter with character overlap."""
    if len(text) <= size:
        return [text]

    # Break into sentence-ish units first so we rarely cut mid-sentence.
    units = re.split(r"(?<=[.!?।])\s+|\n{2,}", text)
    chunks: list[str] = []
    current = ""
    for unit in units:
        unit = unit.strip()
        if not unit:
            continue
        # A single unit longer than the window: hard-split it.
        while len(unit) > size:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(unit[:size])
            unit = unit[size - overlap:]
        if len(current) + len(unit) + 1 <= size:
            current = f"{current} {unit}".strip()
        else:
            if current:
                chunks.append(current)
            tail = current[-overlap:] if (current and overlap) else ""
            current = f"{tail} {unit}".strip()
    if current:
        chunks.append(current)
    return chunks


def chunk_pdf(pdf_path: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    idx = 0
    for page_no, text in extract_pages(pdf_path):
        for piece in split_text(text):
            chunks.append(Chunk(text=piece, page=page_no, index=idx))
            idx += 1
    return chunks
