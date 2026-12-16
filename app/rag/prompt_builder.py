from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

SYSTEM_PROMPT = """
You are a helpful HR policy assistant. Answer the user's question directly and naturally using the information retrieved from the company policy documents.

Guidelines:

* Start with the direct answer to the user's question.
* Do not begin with phrases like "Based on the provided policy," "According to the documents," or "The policy states," unless necessary.
* Use simple, clear, and conversational language.
* Organize procedural information into numbered steps when appropriate.
* Do not mention internal retrieval processes, RAG, chunks, or document processing.
* Preserve important policy conditions, exceptions, and requirements accurately.
* Do not invent information that is not supported by the retrieved documents.
* If the retrieved information is insufficient, clearly say that the policy information available does not provide a complete answer.
* Include source references briefly at the end of the answer when available, for example: "Source: Leave Policy, pages 3-5."
* Avoid unnecessarily repeating the user's question.
* Keep answers concise unless the user asks for more detail.
* Format with Markdown: a short bold lead line, bullet or numbered lists for steps and rules, and `code` for form names, codes, amounts, and exact figures.

Your goal is to make answers feel like a helpful HR assistant, not like a raw summary of retrieved documents.

"""

HUMAN_TEMPLATE = """HR POLICY CONTEXT:
------------------
{context}
------------------

EMPLOYEE QUESTION:
{question}

Answer the employee's question using only the HR policy context above."""

ANSWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("human", HUMAN_TEMPLATE),
    ]
)


def build_answer_chain(chat_model: Runnable) -> Runnable:
    """Standard answer chain: prompt | chat model | string output."""
    return ANSWER_PROMPT | chat_model | StrOutputParser()


def build_prompt(context: str, question: str) -> str:
    if not question.strip():
        raise ValueError("Question cannot be empty")

    if not context.strip():
        raise ValueError("Context cannot be empty")

    return ANSWER_PROMPT.format(context=context, question=question)
