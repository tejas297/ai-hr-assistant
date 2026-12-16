from langchain_core.documents import Document

from app.retrieval.schemas import SearchResult


def build_context(results: list[SearchResult]) -> str:
    if not results:
        return ""

    context_parts = []

    for result in results:
        chunk = result.chunk

        context_parts.append(
            f"[Source: {chunk.document_name}, Page {chunk.page_number}]\n"
            f"{chunk.content}"
        )

    return "\n\n".join(context_parts)


def build_context_from_documents(documents: list[Document]) -> str:
    if not documents:
        return ""

    context_parts = []

    for document in documents:
        metadata = document.metadata or {}

        context_parts.append(
            f"[Source: {metadata.get('document_name', 'unknown')}, "
            f"Page {metadata.get('page_number', '?')}]\n"
            f"{document.page_content}"
        )

    return "\n\n".join(context_parts)
