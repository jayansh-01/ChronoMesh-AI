import pytest
from backend import database


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test.db"
    )

    database.initialize_database()


def test_add_memory(test_db):

    memory_id = database.add_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.10",
        content="Server A uses Python 3.10",
        source="Deployment log",
        confidence=0.95
    )

    assert memory_id == 1

    memories = database.get_all_memories()

    assert len(memories) == 1
    assert memories[0]["object"] == "3.10"
    assert memories[0]["status"] == "active"


def test_search_memories(test_db):

    database.add_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.10",
        content="Server A uses Python 3.10",
        source="Deployment log"
    )

    results = database.search_memories(
        "Server A",
        "Python version"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.10"


def test_invalid_confidence(test_db):

    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):

        database.add_memory(
            subject="Server A",
            predicate="Python version",
            object_value="3.10",
            content="Server A uses Python 3.10",
            source="Deployment log",
            confidence=1.5
        )