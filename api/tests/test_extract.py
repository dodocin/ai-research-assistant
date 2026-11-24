"""The extractor must keep per-page text in order."""

from collections.abc import Callable

from radar.extract.pdf import extract_pdf


def test_extract_keeps_pages_in_order(make_pdf: Callable[[list[str]], bytes]) -> None:
    pdf = make_pdf(["Alpha on page one", "Beta on page two", "Gamma on page three"])

    result = extract_pdf(pdf)

    assert result.page_count == 3
    assert len(result.pages) == 3
    assert "Alpha" in result.pages[0]
    assert "Beta" in result.pages[1]
    assert "Gamma" in result.pages[2]


def test_extract_empty_metadata_is_none(make_pdf: Callable[[list[str]], bytes]) -> None:
    # A freshly built PDF has no title/author metadata.
    result = extract_pdf(make_pdf(["only page"]))
    assert result.title is None
    assert result.authors is None
