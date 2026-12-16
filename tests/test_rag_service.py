import os
from unittest.mock import Mock, patch

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.llm.groq_client import GroqClient
from app.rag.rag_service import RAGService, split_reasoning
from app.retrieval.hybrid import fuse_results
from app.retrieval.retriever import HRPolicyRetriever
from app.retrieval.schemas import SearchResult


class FakeLLM:
    def __init__(self):
        self.called = False

    def generate(self, prompt: str) -> str:
        self.called = True
        return "This is a test answer."


def test_split_reasoning_keeps_reasoning_out_of_answer():
    answer, reasoning = split_reasoning(
        "<think>Use the policy context.</think>\nThe policy answer."
    )

    assert answer == "The policy answer."
    assert reasoning == "Use the policy context."


def test_split_reasoning_strips_thinking_prefix_without_tags():
    answer, reasoning = split_reasoning(
        "Here's a thinking process:\n"
        "1. Check the reward policy.\n"
        "2. Summarize the award rules.\n\n"
        "The policy answer."
    )

    assert answer == "The policy answer."
    assert reasoning == "1. Check the reward policy.\n2. Summarize the award rules."


class FakeRetriever:
    def __init__(self, documents):
        self.documents = documents

    def invoke(self, query):
        return self.documents


def make_document(content, document_name, page_number, chunk_index=0):
    return Document(
        page_content=content,
        metadata={
            "document_name": document_name,
            "page_number": page_number,
            "chunk_index": chunk_index,
        },
    )


def test_rag_returns_answer_and_sources():

    retriever = FakeRetriever(
        [
            make_document(
                "The Admin department must approve the request and budget.",
                "asset_approval_policy.pdf",
                3,
            )
        ]
    )

    rag = RAGService(
        llm=FakeLLM(),
        retriever=retriever,
    )

    fake_db = Mock()

    response = rag.answer(
        db=fake_db,
        question="Who approves IT assets?",
    )

    assert response.answer == "This is a test answer."

    assert len(response.sources) == 1

    assert response.sources[0].document_name == ("asset_approval_policy.pdf")

    assert response.sources[0].page_number == 3


def test_rag_does_not_call_llm_when_no_chunks_found():

    llm = FakeLLM()

    rag = RAGService(
        llm=llm,
        retriever=FakeRetriever([]),
    )

    fake_db = Mock()

    response = rag.answer(
        db=fake_db,
        question="What is the maternity leave policy?",
    )

    assert response.sources == []

    assert response.answer == (
        "I could not find this information in the available HR policies."
    )

    assert llm.called is False


def test_groq_client_logs_prompt_and_response_sizes(caplog):
    fake_message = Mock(content="Model answer")

    fake_chat = Mock()
    fake_chat.invoke.return_value = fake_message

    with (
        patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}),
        patch("app.llm.groq_client.ChatGroq", return_value=fake_chat) as chat_cls,
        caplog.at_level("INFO"),
    ):
        client = GroqClient()
        answer = client.generate("What is the leave policy?")

    assert answer == "Model answer"
    assert chat_cls.call_args.kwargs["model"] == "openai/gpt-oss-20b"
    sent_messages = fake_chat.invoke.call_args.args[0]
    assert sent_messages[0].content.startswith("Answer only with")
    assert sent_messages[1].content == "What is the leave policy?"
    assert any("LLM input size" in record.message for record in caplog.records)
    assert any("LLM output size" in record.message for record in caplog.records)


class RunnableLLM(FakeLLM):
    def __init__(self, response="Chained answer."):
        super().__init__()
        self.response = response
        self.runnable = RunnableLambda(lambda _: self.response)


def test_rag_uses_lcel_chain_when_llm_exposes_runnable():
    retriever = FakeRetriever(
        [
            make_document(
                "Employees get 20 paid leaves.",
                "leave_policy.pdf",
                1,
            )
        ]
    )

    llm = RunnableLLM()
    rag = RAGService(llm=llm, retriever=retriever)
    fake_db = Mock()

    response = rag.answer(
        db=fake_db,
        question="How many paid leaves?",
    )

    assert response.answer == "Chained answer."
    assert llm.called is False
    assert len(response.sources) == 1
    assert response.sources[0].document_name == "leave_policy.pdf"


def make_result(document_name, page_number, chunk_index, content):
    chunk = Mock()
    chunk.document_name = document_name
    chunk.page_number = page_number
    chunk.chunk_index = chunk_index
    chunk.content = content
    return SearchResult(chunk=chunk, distance=0.1)


def test_fuse_results_prefers_chunks_found_by_both_rankings():
    shared = make_result("a.pdf", 1, 0, "shared content")
    vector_only = make_result("b.pdf", 2, 1, "vector content")
    keyword_only = make_result("c.pdf", 3, 2, "keyword content")

    fused = fuse_results(
        vector_results=[vector_only, shared],
        keyword_results=[keyword_only, shared],
        top_k=3,
    )

    assert fused[0].chunk.document_name == "a.pdf"
    assert len(fused) == 3
    assert len({id(item) for item in fused}) == 3


def test_hr_policy_retriever_returns_documents_with_metadata():
    retriever = HRPolicyRetriever(db=Mock())

    with patch(
        "app.retrieval.retriever.hybrid_search",
        return_value=[make_result("a.pdf", 4, 7, "policy text")],
    ):
        documents = retriever.invoke("leave rules")

    assert len(documents) == 1
    assert documents[0].page_content == "policy text"
    assert documents[0].metadata["document_name"] == "a.pdf"
    assert documents[0].metadata["page_number"] == 4
    assert documents[0].metadata["chunk_index"] == 7
