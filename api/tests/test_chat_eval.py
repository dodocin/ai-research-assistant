"""The chat eval runner: citation-accuracy and decline accounting (fake model)."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from radar.embed.fake import FakeEmbedder
from radar.eval.chat_eval import ChatQuestion, run_chat_eval
from radar.ingest.service import ingest_pdf
from radar.llm.fake import FakeChatModel


def test_chat_eval_scores_citations_declines_and_cost(
    pg_session: Session, make_pdf: Callable[[list[str]], bytes]
) -> None:
    # One document whose title we can match on.
    ingest_pdf(
        pg_session,
        make_pdf(["photosynthesis converts light into chemical energy", "a page about turbines"]),
        source="biology-notes.pdf",
    )

    questions = [
        ChatQuestion(
            id="a1",
            doc="biology-notes",
            question="how does photosynthesis work",
            answerable=True,
            expected_pages=[1],
        ),
        ChatQuestion(
            id="u1",
            doc="biology-notes",
            question="[UNANSWERABLE] what is the GDP of France",
            answerable=False,
        ),
    ]

    report = run_chat_eval(pg_session, FakeEmbedder(), FakeChatModel(), questions)

    # The answerable question is grounded: it cited, and the cited span is on its
    # page — so citation accuracy is perfect and the expected page was hit.
    assert report.citation_accuracy == 1.0
    assert report.total_citations >= 1
    answerable = report.answerable[0]
    assert answerable.passed is True
    assert answerable.cited_expected_page is True

    # The unanswerable question was declined.
    assert report.declines_correct == 1
    assert report.unanswerable[0].passed is True
