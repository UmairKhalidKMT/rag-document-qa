from src.rag.pipeline import RAGPipeline


def test_empty_and_whitespace_only_text_returns_empty_list():
    assert RAGPipeline._chunk_text("") == []
    assert RAGPipeline._chunk_text("   \n\t  ") == []


def test_normalizes_whitespace_across_chunks():
    text = "First\n\nline   with\ttabs\r\nand   extra   spaces."
    chunks = RAGPipeline._chunk_text(text, chunk_size=100, overlap=20)
    assert chunks == ["First line with tabs and extra spaces."]


def test_overlap_preserves_sliding_window():
    text = "0123456789ABCDEF"  # 16 chars
    # chunk_size=6, overlap=2 -> step=4:
    # start=0 -> "012345"
    # start=4 -> "456789"
    # start=8 -> "89ABCD"
    # start=12 -> "CDEF"
    chunks = RAGPipeline._chunk_text(text, chunk_size=6, overlap=2)
    assert chunks == ["012345", "456789", "89ABCD", "CDEF"]
    assert chunks[0][-2:] == chunks[1][:2]
    assert chunks[1][-2:] == chunks[2][:2]


def test_last_tail_chunk_is_not_dropped():
    text = "A" * 25
    # chunk_size=10, overlap=3 -> step=7:
    # start=0 (0..10), start=7 (7..17), start=14 (14..24), start=21 (21..25 -> 4 chars)
    chunks = RAGPipeline._chunk_text(text, chunk_size=10, overlap=3)
    assert len(chunks) == 4
    assert chunks[-1] == "AAAA"
    assert len(chunks[-1]) == 4