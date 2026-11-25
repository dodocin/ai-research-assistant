"""Source parsing, filtering, and polling — including dedup (no duplicates)."""

from sqlalchemy.orm import Session

from radar.db.models import InboxItem, Source
from radar.sources import arxiv, rss
from radar.sources.poll import matches_filters, poll_all, poll_source

RSS_FEED = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Lab Blog</title>
<item><title>New model released</title>
  <link>https://lab.example/posts/new-model</link>
  <pubDate>Mon, 24 Nov 2026 10:00:00 GMT</pubDate>
  <description>We announce a new model.</description></item>
<item><title>Safety update</title>
  <link>https://lab.example/posts/safety</link>
  <description>Notes on safety.</description></item>
</channel></rss>"""

ARXIV_ATOM = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry>
  <title>Attention Mechanisms Revisited</title>
  <id>http://arxiv.org/abs/2611.00001v1</id>
  <published>2026-11-20T00:00:00Z</published>
  <summary>We revisit attention.</summary>
  <link href="http://arxiv.org/abs/2611.00001v1" rel="alternate" type="text/html"/>
  <link title="pdf" href="http://arxiv.org/pdf/2611.00001v1" rel="related" type="application/pdf"/>
</entry>
</feed>"""


def test_rss_parsing_yields_url_candidates_with_dates() -> None:
    cands = rss.parse_feed(RSS_FEED)
    assert len(cands) == 2
    assert cands[0].kind == "url"
    assert cands[0].external_url == "https://lab.example/posts/new-model"
    assert cands[0].published_date is not None and cands[0].published_date.year == 2026


def test_arxiv_parsing_yields_pdf_candidates() -> None:
    cands = arxiv.parse_response(ARXIV_ATOM)
    assert len(cands) == 1
    assert cands[0].kind == "pdf"
    assert cands[0].external_url == "http://arxiv.org/pdf/2611.00001v1"


def test_arxiv_query_url_encodes_the_search() -> None:
    url = arxiv.query_url("cat:cs.CL", max_results=5)
    assert "search_query=cat%3Acs.CL" in url
    assert "max_results=5" in url


def test_filters_require_include_and_reject_exclude() -> None:
    assert matches_filters("a safety update", include="safety", exclude=None)
    assert not matches_filters("a model release", include="safety", exclude=None)
    assert not matches_filters("a safety update", include=None, exclude="safety")
    assert matches_filters("anything", include=None, exclude=None)


def test_poll_queues_items_and_is_duplicate_free(session: Session) -> None:
    source = Source(name="Lab", kind="rss", config="https://lab.example/feed", enabled=True)
    session.add(source)
    session.commit()

    fetch = lambda _url: RSS_FEED  # noqa: E731 — tiny offline stub

    first = poll_source(session, source, fetch)
    assert len(first) == 2
    assert all(i.status == "pending" for i in first)

    # Polling again finds the same items — none are queued twice.
    second = poll_source(session, source, fetch)
    assert second == []
    assert session.query(InboxItem).count() == 2


def test_poll_applies_source_filters(session: Session) -> None:
    source = Source(
        name="Lab",
        kind="rss",
        config="https://lab.example/feed",
        enabled=True,
        include_keywords="safety",
    )
    session.add(source)
    session.commit()

    created = poll_source(session, source, lambda _u: RSS_FEED)
    assert len(created) == 1
    assert created[0].title == "Safety update"


def test_discover_feed_url_from_a_page() -> None:
    html = (
        '<html><head><link rel="alternate" type="application/rss+xml" '
        'href="/news/rss.xml" title="News"/></head><body>…</body></html>'
    )
    assert rss.discover_feed_url(html, "https://site.example/news/") == (
        "https://site.example/news/rss.xml"
    )


def test_poll_all_is_resilient_to_a_failing_source(session: Session) -> None:
    good = Source(name="Good", kind="rss", config="https://good.example/feed", enabled=True)
    bad = Source(name="Bad", kind="rss", config="https://bad.example/feed", enabled=True)
    session.add_all([good, bad])
    session.commit()

    def fetch(url: str) -> str:
        if "bad" in url:
            raise RuntimeError("boom")
        return RSS_FEED

    results = poll_all(session, fetch)
    by_name = {r.name: r for r in results}
    # The good source still produced items despite the bad one failing.
    assert by_name["Good"].new_items == 2
    assert by_name["Good"].error is None
    assert by_name["Bad"].new_items == 0
    assert "boom" in (by_name["Bad"].error or "")
    assert session.query(InboxItem).count() == 2
