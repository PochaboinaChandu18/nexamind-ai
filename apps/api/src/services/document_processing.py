"""
Document text extraction and chunking for NexaMind AI.

Handles PDF, DOCX, TXT. Uses only stdlib + already-installed deps.
PDF/DOCX extraction requires optional libraries; reports blocker if missing.
"""

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Optional dependency detection (no installs)
try:
    import pypdf  # type: ignore

    _PYPDF_AVAILABLE = True
except Exception:
    _PYPDF_AVAILABLE = False

try:
    import docx  # type: ignore

    _DOCX_AVAILABLE = True
except Exception:
    _DOCX_AVAILABLE = False


@dataclass
class ExtractionResult:
    text: str = ""
    error: str | None = None
    supported: bool = True


def extract_text(filename: str, content: bytes) -> ExtractionResult:
    """Extract plain text from document bytes based on extension."""
    lower = filename.lower()
    if lower.endswith(".txt"):
        for enc in ("utf-8", "latin-1"):
            try:
                return ExtractionResult(text=content.decode(enc))
            except Exception:
                continue
        return ExtractionResult(text="", error="Unable to decode text file", supported=True)
    if lower.endswith(".pdf"):
        if not _PYPDF_AVAILABLE:
            return ExtractionResult(
                text="", error="PDF extraction unavailable: pypdf not installed", supported=False
            )
        try:
            from io import BytesIO

            reader = pypdf.PdfReader(BytesIO(content))
            parts = []
            for page in reader.pages:
                t = page.extract_text() or ""
                parts.append(t)
            return ExtractionResult(text="\n".join(parts))
        except Exception as e:
            logger.warning("PDF extraction failed: %s", e)
            return ExtractionResult(text="", error=f"PDF extraction failed: {e}", supported=True)
    if lower.endswith(".docx"):
        if not _DOCX_AVAILABLE:
            return ExtractionResult(
                text="",
                error="DOCX extraction unavailable: python-docx not installed",
                supported=False,
            )
        try:
            from io import BytesIO

            d = docx.Document(BytesIO(content))
            parts = [p.text for p in d.paragraphs]
            return ExtractionResult(text="\n".join(parts))
        except Exception as e:
            logger.warning("DOCX extraction failed: %s", e)
            return ExtractionResult(text="", error=f"DOCX extraction failed: {e}", supported=True)
    return ExtractionResult(text="", error="Unsupported file type", supported=False)


@dataclass
class Chunk:
    index: int
    content: str
    metadata: dict = field(default_factory=dict)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[Chunk]:
    """Split text into overlapping word-based chunks."""
    if not text or not text.strip():
        return []
    words = text.split()
    if not words:
        return []
    chunks: list[Chunk] = []
    step = max(1, chunk_size - overlap)
    i = 0
    idx = 0
    n = len(words)
    while i < n:
        window = words[i : i + chunk_size]
        content = " ".join(window).strip()
        if content:
            chunks.append(
                Chunk(
                    index=idx,
                    content=content,
                    metadata={"start_word": i, "word_count": len(window)},
                )
            )
            idx += 1
        i += step
        if i >= n:
            break
    return chunks


def retrieve_chunks(query: str, chunks: list[Chunk], top_k: int = 5) -> list[Chunk]:
    """Simple keyword-overlap retrieval (fallback when embeddings unavailable)."""
    if not chunks:
        return []
    q_tokens = set(re.findall(r"\w+", query.lower()))
    if not q_tokens:
        return chunks[:top_k]
    scored = []
    for c in chunks:
        c_tokens = set(re.findall(r"\w+", c.content.lower()))
        overlap = len(q_tokens & c_tokens)
        scored.append((overlap, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for score, c in scored if score > 0][:top_k] or chunks[:top_k]
