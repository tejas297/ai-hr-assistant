import logging

from sqlalchemy import distinct, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.models import DocumentChunk

logger = logging.getLogger(__name__)


def list_available_topics(db: Session, limit: int = 3) -> list[str]:
    """Return friendly topic hints based on ingested document names."""

    try:
        rows = db.execute(
            select(distinct(DocumentChunk.document_name)).limit(limit)
        ).all()
    except SQLAlchemyError as exc:
        logger.warning("Could not list document topics: %s", exc)
        return []

    if not isinstance(rows, (list, tuple)):
        return []

    topics = []

    for row in rows:
        name = row[0] if isinstance(row, (list, tuple)) else row
        if not name or not isinstance(name, str):
            continue
        label = name.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
        topics.append(f"Ask about {label.strip()}")

    return topics
