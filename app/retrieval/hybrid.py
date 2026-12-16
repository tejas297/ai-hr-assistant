from sqlalchemy.orm import Session

from app.retrieval.keyword import search_keyword_chunks
from app.retrieval.schemas import SearchResult
from app.retrieval.search import search_similar_chunks


def _chunk_key(result: SearchResult) -> tuple:
    chunk = result.chunk
    return (
        chunk.document_name,
        chunk.page_number,
        chunk.chunk_index,
    )


def fuse_results(
    vector_results: list[SearchResult],
    keyword_results: list[SearchResult],
    top_k: int = 5,
    rrf_k: int = 60,
) -> list[SearchResult]:
    """
    Merge vector and keyword rankings with reciprocal rank fusion.

    score(chunk) = sum over rankings of 1 / (rrf_k + rank).
    The vector hit wins ties by being processed first.
    """

    scores: dict[tuple, float] = {}
    winners: dict[tuple, SearchResult] = {}

    for ranking in (vector_results, keyword_results):
        for rank, result in enumerate(ranking):
            key = _chunk_key(result)
            scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank + 1)
            if key not in winners:
                winners[key] = result

    ordered_keys = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [winners[key] for key in ordered_keys[:top_k]]


def hybrid_search(
    db: Session,
    query: str,
    top_k: int = 5,
    vector_top_k: int = 10,
    keyword_top_k: int = 10,
) -> list[SearchResult]:
    """Retrieve with both vector similarity and keyword match, fused by RRF."""

    vector_results = search_similar_chunks(
        db=db,
        query=query,
        top_k=vector_top_k,
    )

    keyword_results = search_keyword_chunks(
        db=db,
        query=query,
        top_k=keyword_top_k,
    )

    return fuse_results(
        vector_results=vector_results,
        keyword_results=keyword_results,
        top_k=top_k,
    )
