from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import DocumentChunk
from app.retrieval.schemas import SearchResult


def search_keyword_chunks(
    db: Session,
    query: str,
    top_k: int = 10,
) -> list[SearchResult]:
    """
    Find document chunks matching exact terms via Postgres full-text search.

    Complements vector search, which can miss exact codes and names
    such as "Form 16" or "LTA". Works without any index; add a GIN
    index on the content tsvector for speed (see scripts/).
    """

    if not query.strip():
        raise ValueError("Query cannot be empty")

    ts_query = func.plainto_tsquery("english", query)
    ts_vector = func.to_tsvector("english", DocumentChunk.content)
    rank = func.ts_rank(ts_vector, ts_query)

    statement = (
        select(DocumentChunk, rank.label("rank"))
        .where(ts_vector.op("@@")(ts_query))
        .order_by(rank.desc())
        .limit(top_k)
    )

    rows = db.execute(statement).all()
    return [
        SearchResult(
            chunk=chunk,
            distance=float(rank_value),
        )
        for chunk, rank_value in rows
    ]
