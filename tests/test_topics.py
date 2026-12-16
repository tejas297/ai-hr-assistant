from unittest.mock import Mock

from sqlalchemy.exc import SQLAlchemyError

from app.retrieval.topics import list_available_topics


class StubResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class StubDB:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, statement):
        return StubResult(self.rows)


def test_topics_turn_filenames_into_friendly_hints():
    db = StubDB(
        [
            ("Leave_Policy.pdf",),
            ("Work-From-Home.pdf",),
        ]
    )

    assert list_available_topics(db) == [
        "Ask about Leave Policy",
        "Ask about Work From Home",
    ]


def test_topics_respect_limit_and_skip_blanks():
    db = StubDB(
        [
            ("a.pdf",),
            ("",),
            ("b.pdf",),
        ]
    )

    topics = list_available_topics(db, limit=2)

    assert topics == ["Ask about a", "Ask about b"]


def test_topics_return_empty_on_db_failure():
    db = Mock()
    db.execute.side_effect = SQLAlchemyError("db down", None, None)

    assert list_available_topics(db) == []
