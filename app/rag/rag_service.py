import re
import time

from langchain_core.runnables import Runnable
from sqlalchemy.orm import Session

from app.conversation.question_resolver import QuestionResolver
from app.conversation.smalltalk import build_reply, detect_intent
from app.llm.client import LLMClient
from app.observability import record_llm_call, record_rag_error, record_rag_query
from app.rag.context_builder import build_context_from_documents
from app.rag.prompt_builder import build_answer_chain, build_prompt
from app.rag.schemas import RAGResponse, Source
from app.retrieval.retriever import HRPolicyRetriever
from app.retrieval.topics import list_available_topics


def split_reasoning(response: str) -> tuple[str, str]:
    """Separate optional model reasoning from the user-facing answer."""
    if not response:
        return "", ""

    raw_response = response.strip()

    reasoning_blocks = re.findall(
        r"<(?:think|thinking)\b[^>]*>(.*?)</(?:think|thinking)\s*>",
        raw_response,
        flags=re.IGNORECASE | re.DOTALL,
    )

    answer = re.sub(
        r"\s*<(?:think|thinking)\b[^>]*>.*?</(?:think|thinking)\s*>\s*",
        "\n",
        raw_response,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()

    if reasoning_blocks:
        return answer, "\n\n".join(block.strip() for block in reasoning_blocks)

    reasoning_prefix = re.compile(
        r"(?is)^(?:here's\s+)?(?:a\s+)?(?:thinking process|analysis|reasoning)\s*[:\-]?\s*"
    )
    parts = re.split(r"\n\s*\n+", raw_response, maxsplit=1)

    if len(parts) == 2:
        first_part = parts[0].strip()
        second_part = parts[1].strip()

        if reasoning_prefix.match(first_part):
            reasoning_text = reasoning_prefix.sub("", first_part).strip()
            if reasoning_text:
                return second_part, reasoning_text

    return answer or raw_response, "\n\n".join(
        block.strip() for block in reasoning_blocks
    )


class RAGService:
    def __init__(
        self,
        llm: LLMClient,
        question_resolver: QuestionResolver | None = None,
        retriever=None,
    ):
        self.llm = llm
        self.question_resolver = question_resolver
        self.retriever = retriever

    def answer(
        self,
        db: Session,
        question: str,
        history: str = "No previous conversation.",
        history_messages=None,
    ) -> RAGResponse:
        start = time.perf_counter()

        try:
            intent = detect_intent(question)

            if intent is not None:
                suggestions = (
                    list_available_topics(db)
                    if intent in ("greeting", "identity")
                    else []
                )
                record_rag_query(
                    question=question,
                    results_count=0,
                    duration_seconds=time.perf_counter() - start,
                )
                return RAGResponse(
                    answer=build_reply(intent, question),
                    sources=[],
                    suggestions=suggestions,
                )

            search_question = question

            if self.question_resolver is not None:
                search_question = self.question_resolver.resolve(
                    question=question,
                    history=history,
                    history_messages=history_messages,
                )

            retriever = self.retriever or HRPolicyRetriever(db=db)
            documents = retriever.invoke(search_question)

            if not documents:
                record_rag_query(
                    question=search_question,
                    results_count=0,
                    duration_seconds=time.perf_counter() - start,
                )
                return RAGResponse(
                    answer=(
                        "I could not find this information "
                        "in the available HR policies."
                    ),
                    sources=[],
                    suggestions=list_available_topics(db),
                )

            context = build_context_from_documents(documents)

            runnable = getattr(self.llm, "runnable", None)

            if isinstance(runnable, Runnable):
                chain = build_answer_chain(runnable)
                llm_start = time.perf_counter()
                raw_answer = chain.invoke(
                    {
                        "context": context,
                        "question": search_question,
                    }
                )
                record_llm_call(
                    model=getattr(self.llm, "model", "unknown"),
                    prompt=build_prompt(
                        context=context,
                        question=search_question,
                    ),
                    output=raw_answer,
                    duration_seconds=time.perf_counter() - llm_start,
                )
                answer, reasoning = split_reasoning(raw_answer)
            else:
                prompt = build_prompt(
                    context=context,
                    question=search_question,
                )

                answer, reasoning = split_reasoning(self.llm.generate(prompt))

            sources = []
            seen = set()

            for document in documents:
                metadata = document.metadata or {}
                source_key = (
                    metadata.get("document_name", "unknown"),
                    metadata.get("page_number", 0),
                )

                if source_key in seen:
                    continue

                seen.add(source_key)

                sources.append(
                    Source(
                        document_name=source_key[0],
                        page_number=source_key[1],
                    )
                )

            record_rag_query(
                question=search_question,
                results_count=len(documents),
                duration_seconds=time.perf_counter() - start,
            )

            return RAGResponse(
                answer=answer,
                sources=sources,
                reasoning=reasoning,
            )
        except Exception as exc:
            record_rag_error(
                question=question,
                error=exc,
                duration_seconds=time.perf_counter() - start,
            )
            raise
