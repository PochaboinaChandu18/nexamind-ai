"""
Document text extraction and chunking for NexaMind AI.

Handles PDF, DOCX, TXT. Uses semantic embeddings when available (sentence-transformers).
Falls back to keyword-overlap retrieval when embeddings unavailable.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

logger = logging.getLogger(__name__)

# Optional dependency detection (no installs required)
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

# Semantic embedding support - optional, requires sentence_transformers
if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

_EMBEDDING_AVAILABLE = True  # noqa: F823
_embedding_model: "SentenceTransformer | None" = None

try:
    from sentence_transformers import SentenceTransformer  # type: ignore
except Exception:
    _EMBEDDING_AVAILABLE = False  # noqa: F823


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


def _get_embedding_model(
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> Optional["SentenceTransformer"]:
    """Lazily load and cache the embedding model."""
    global _embedding_model
    if _embedding_model is not None:
        return _embedding_model
    if not _EMBEDDING_AVAILABLE:
        return None
    try:
        _embedding_model = SentenceTransformer(model_name)  # type: ignore
        logger.info("Loaded embedding model: %s", model_name)
    except Exception as e:
        logger.warning("Failed to load embedding model %s: %s", model_name, e)
    return _embedding_model


def _compute_embeddings(
    texts: list[str], model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
) -> list[list[float]] | None:
    """Compute embeddings for a list of texts."""
    model = _get_embedding_model(model_name)
    if model is None:
        return None
    try:
        embeddings = model.encode(texts, show_progress_bar=False, convert_to_numpy=False)
        return [emb.tolist() if hasattr(emb, "tolist") else list(emb) for emb in embeddings]
    except Exception as e:
        logger.warning("Embedding computation failed: %s", e)
        return None


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot: float = sum(x * y for x, y in zip(a, b, strict=False))
    mag_a: float = sum(x * x for x in a) ** 0.5
    mag_b: float = sum(y * y for y in b) ** 0.5
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def retrieve_chunks(query: str, chunks: list[Chunk], top_k: int = 5) -> list[Chunk]:
    """
    Retrieve relevant chunks using semantic embeddings (preferred) or keyword overlap (fallback).

    Uses sentence-transformers for semantic similarity when available.
    Falls back to keyword-overlap comparison when embeddings unavailable.
    """
    if not chunks:
        return []

    # Try semantic retrieval first
    chunk_texts = [c.content for c in chunks]

    if _EMBEDDING_AVAILABLE:
        query_emb = _compute_embeddings([query])
        chunk_embs = _compute_embeddings(chunk_texts)

        if query_emb and chunk_embs:
            try:
                scored = []
                for i, emb in enumerate(chunk_embs):
                    sim = _cosine_similarity(query_emb[0], emb)
                    scored.append((sim, chunks[i]))
                scored.sort(key=lambda x: x[0], reverse=True)
                return [c for score, c in scored[:top_k]]
            except Exception as e:
                logger.warning("Semantic retrieval failed, falling back to keyword: %s", e)

    # Fallback: keyword-overlap retrieval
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
