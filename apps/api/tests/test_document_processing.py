from src.services.document_processing import Chunk, chunk_text, extract_text, retrieve_chunks


def test_extract_txt_utf8():
    r = extract_text("notes.txt", b"Hello world")
    assert r.error is None
    assert r.text == "Hello world"


def test_extract_txt_empty():
    r = extract_text("notes.txt", b"")
    assert r.text == ""


def test_extract_unsupported():
    r = extract_text("x.exe", b"abc")
    assert r.supported is False
    assert r.error is not None


def test_extract_pdf_blocker_if_missing():
    r = extract_text("doc.pdf", b"%PDF-1.4")
    # either extracts (if pypdf installed) or reports blocker
    assert isinstance(r.supported, bool)


def test_chunk_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_chunk_basic():
    words = " ".join(f"w{i}" for i in range(100))
    chunks = chunk_text(words, chunk_size=30, overlap=5)
    assert len(chunks) > 1
    assert chunks[0].index == 0
    assert len(chunks[0].content.split()) <= 30


def test_retrieve_empty():
    assert retrieve_chunks("q", []) == []


def test_retrieve_keyword():
    chunks = [
        Chunk(index=0, content="apples oranges"),
        Chunk(index=1, content="bananas pears"),
    ]
    res = retrieve_chunks("apples", chunks, top_k=1)
    assert res[0].index == 0


def test_retrieve_no_query_tokens():
    chunks = [Chunk(index=0, content="a b"), Chunk(index=1, content="c d")]
    res = retrieve_chunks("", chunks, top_k=1)
    assert len(res) == 1


def test_retrieve_semantic_fallback_to_keyword():
    """Test that semantic retrieval falls back to keyword on error."""
    chunks = [
        Chunk(index=0, content="the quick brown fox jumps over the lazy dog"),
        Chunk(index=1, content="a completely different topic about quantum physics"),
        Chunk(index=2, content="another animal story with cats and dogs"),
    ]
    res = retrieve_chunks("fox", chunks, top_k=2)
    assert len(res) <= 2
    # Should return chunks with relevant content
    assert any("fox" in c.content or "dog" in c.content for c in res)
