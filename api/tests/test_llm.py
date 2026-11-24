"""Pure-logic tests for the chat layer: pricing, prompt shape, fake model."""

from radar.llm.base import DECLINE_TEXT, Passage, Usage
from radar.llm.fake import FakeChatModel
from radar.llm.pricing import cost_usd
from radar.llm.prompt import build_user_content


def test_cost_is_computed_from_token_usage() -> None:
    # opus-5-5: $4 / $20 per Mtok.
    cost = cost_usd("claude-opus-5-5", Usage(input_tokens=1_000_000, output_tokens=1_000_000))
    assert cost == 24.0


def test_cost_of_unknown_model_is_zero() -> None:
    assert cost_usd("mystery-model", Usage(input_tokens=1000, output_tokens=1000)) == 0.0


def test_user_content_is_documents_then_question() -> None:
    passages = [Passage(chunk_id=1, page_number=3, text="alpha"), Passage(2, 4, "beta")]
    content = build_user_content("why?", passages)
    assert [b["type"] for b in content] == ["document", "document", "text"]
    # Every passage is a citations-enabled document block, in order.
    assert all(b["citations"] == {"enabled": True} for b in content[:2])
    assert content[0]["source"]["data"] == "alpha"
    assert content[-1]["text"] == "Question: why?"


def test_fake_model_grounds_answer_in_a_matching_passage() -> None:
    passages = [Passage(chunk_id=9, page_number=5, text="Photosynthesis converts light to energy")]
    answer = FakeChatModel().answer("how does photosynthesis work", passages)
    assert answer.declined is False
    assert answer.citations[0].page_number == 5
    assert answer.citations[0].chunk_id == 9


def test_fake_model_declines_when_nothing_matches() -> None:
    passages = [Passage(chunk_id=1, page_number=1, text="unrelated content about turbines")]
    answer = FakeChatModel().answer("[UNANSWERABLE] what is the capital of France", passages)
    assert answer.declined is True
    assert answer.text == DECLINE_TEXT
    assert answer.citations == []
