"""One-time: add a GIN full-text index for keyword search.

Usage:
    DATABASE_URL='<url>' PYTHONPATH=. python scripts/add_fulltext_index.py

Safe to re-run (IF NOT EXISTS). Keyword search works without the index,
just slower on large collections.
"""

from sqlalchemy import text

from app.database.connection import engine

STATEMENT = """
CREATE INDEX IF NOT EXISTS ix_document_chunks_content_fts
ON document_chunks
USING gin (to_tsvector('english', content))
"""

with engine.begin() as connection:
    connection.execute(text(STATEMENT))

print("Full-text index ready.")
