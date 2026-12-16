from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict

from app.retrieval.hybrid import hybrid_search


class HRPolicyRetriever(BaseRetriever):
    """LangChain retriever over HR policy chunks (hybrid vector + keyword)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # A SQLAlchemy Session in production; kept loose for test doubles.
    db: Any
    top_k: int = 5
    vector_top_k: int = 10
    keyword_top_k: int = 10

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        results = hybrid_search(
            db=self.db,
            query=query,
            top_k=self.top_k,
            vector_top_k=self.vector_top_k,
            keyword_top_k=self.keyword_top_k,
        )
        return [
            Document(
                page_content=result.chunk.content,
                metadata={
                    "document_name": result.chunk.document_name,
                    "page_number": result.chunk.page_number,
                    "chunk_index": result.chunk.chunk_index,
                },
            )
            for result in results
        ]
