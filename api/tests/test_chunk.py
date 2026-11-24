"""Chunking: page numbers survive, long pages split, empties drop, overlap holds."""

from radar.chunk import chunk_pages


def test_short_page_is_one_chunk_keeping_its_page_number() -> None:
    chunks = chunk_pages([(7, "a short page")])
    assert len(chunks) == 1
    assert chunks[0].page_number == 7
    assert chunks[0].text == "a short page"


def test_empty_and_whitespace_pages_contribute_nothing() -> None:
    chunks = chunk_pages([(1, "   "), (2, ""), (3, "real text")])
    assert [c.page_number for c in chunks] == [3]


def test_long_page_splits_into_multiple_chunks_all_tagged_same_page() -> None:
    long_text = " ".join(f"word{i}" for i in range(2000))
    chunks = chunk_pages([(4, long_text)], max_chars=200, overlap=40)
    assert len(chunks) > 1
    assert all(c.page_number == 4 for c in chunks)
    assert all(len(c.text) <= 200 for c in chunks)


def test_chunks_overlap_so_content_is_not_lost_at_the_seam() -> None:
    long_text = " ".join(f"word{i}" for i in range(500))
    chunks = chunk_pages([(1, long_text)], max_chars=200, overlap=60)
    # The tail of one chunk should reappear at the head of the next.
    first_tail = chunks[0].text[-30:]
    assert first_tail.split()[-1] in chunks[1].text


def test_pages_are_chunked_in_reading_order() -> None:
    chunks = chunk_pages([(1, "alpha"), (2, "beta"), (3, "gamma")])
    assert [c.page_number for c in chunks] == [1, 2, 3]
    assert [c.text for c in chunks] == ["alpha", "beta", "gamma"]
