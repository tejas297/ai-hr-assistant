from unittest.mock import Mock

from app.conversation.smalltalk import build_reply, detect_intent
from app.rag.rag_service import RAGService


def test_detects_greetings_case_and_punctuation_insensitive():
    assert detect_intent("hi") == "greeting"
    assert detect_intent("Hello!!!") == "greeting"
    assert detect_intent("  GOOD MORNING  ") == "greeting"
    assert detect_intent("hey there") == "greeting"


def test_detects_thanks_farewell_and_identity():
    assert detect_intent("thanks a lot") == "thanks"
    assert detect_intent("Thank you!") == "thanks"
    assert detect_intent("bye") == "farewell"
    assert detect_intent("Who are you?") == "identity"
    assert detect_intent("help") == "identity"


def test_mixed_or_policy_questions_fall_through():
    assert detect_intent("hi, what is the leave policy?") is None
    assert detect_intent("What is the leave policy?") is None
    assert detect_intent("history of leave rules") is None
    assert detect_intent("   ") is None


def test_replies_are_stable_and_human():
    first = build_reply("greeting", "hi")
    assert build_reply("greeting", "hi") == first
    assert "hr polic" in first.lower()

    thanks = build_reply("thanks", "thanks")
    assert "welcome" in thanks.lower() or "help" in thanks.lower()


def test_answer_short_circuits_smalltalk_without_llm_or_retrieval():
    llm = Mock()
    retriever = Mock()
    retriever.invoke.side_effect = AssertionError("must not retrieve")

    rag = RAGService(llm=llm, retriever=retriever)

    response = rag.answer(db=Mock(), question="hello")

    assert "hr polic" in response.answer.lower()
    assert response.sources == []
    llm.generate.assert_not_called()
    retriever.invoke.assert_not_called()
