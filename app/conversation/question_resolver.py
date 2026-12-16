import re

from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable

from app.llm.client import LLMClient

REWRITE_SYSTEM = """You rewrite the user's latest question into a self-contained search query for an HR policy system.

Use the conversation history only to resolve references such as: it, they, them, this, that, the process, the policy, the department.

Do not answer the question. Do not add facts that are not present in the conversation. Return ONLY the rewritten question."""

REWRITE_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", REWRITE_SYSTEM),
        MessagesPlaceholder("chat_history"),
        ("human", "{question}"),
    ]
)


def strip_thinking_blocks(response: str) -> str:
    """Remove <think>/<thinking> blocks the model may have emitted."""
    return re.sub(
        r"<(?:think|thinking)>.*?</(?:think|thinking)>\s*",
        "",
        response,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()


class QuestionResolver:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    def resolve(
        self,
        question: str,
        history: str,
        history_messages: list[BaseMessage] | None = None,
    ) -> str:

        if history_messages is not None:
            return self._resolve_with_messages(question, history_messages)

        if history == "No previous conversation.":
            return question

        prompt = f"""
You are a question rewriting component for an HR policy RAG system.

Your job is to rewrite the user's latest question into a
self-contained search query.

Use the conversation history only to resolve references such as:
- it
- they
- them
- this
- that
- the process
- the policy
- the department

Do not answer the question.

Do not add facts that are not present in the conversation.

Return ONLY the rewritten question.

Conversation history:
{history}

Latest user question:
{question}

Rewritten question:
""".strip()

        response = self.llm.generate(prompt).strip()

        resolved = strip_thinking_blocks(response)

        if not resolved:
            return question

        return resolved

    def _resolve_with_messages(
        self,
        question: str,
        history_messages: list[BaseMessage],
    ) -> str:

        if not history_messages:
            return question

        runnable = getattr(self.llm, "runnable", None)

        if isinstance(runnable, Runnable):
            chain = REWRITE_PROMPT | runnable | StrOutputParser()
            raw = chain.invoke(
                {
                    "chat_history": history_messages,
                    "question": question,
                }
            )
            resolved = strip_thinking_blocks(raw or "")
        else:
            lines = []
            for message in history_messages:
                role = message.type.upper()
                lines.append(f"{role}: {message.content}")
            resolved = self.resolve(question, "\n".join(lines))

        if not resolved:
            return question

        return resolved
