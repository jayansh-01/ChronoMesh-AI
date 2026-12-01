
import pytest

from backend import database
from core import decision_engine

from core.memory_engine import (
    process_memory,
    get_memory_events
)


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test_memory.db"
    )

    # Isolate decision and database tests
    # from neural model predictions.
    monkeypatch.setattr(
        decision_engine,
        "detect_relationship",
        lambda *args: {
            "relationship": "neutral",
            "confidence": 0.90
        }
    )

    database.initialize_database()


def insert_memory(version="3.10", **kwargs):

    memory = {
        "subject": "Server A",
        "predicate": "Python version",
        "object_value": version,
        "content": f"Server A uses Python {version}.",
        "source": "Deployment log",
        "confidence": 0.95,
        "context": "production",
        "valid_from": "2026-11-01"
    }

    memory.update(kwargs)

    return process_memory(**memory)


def test_create_memory(test_db):

    result = insert_memory()

    assert result["action"] == "CREATE"
    assert result["status"] == "active"

    memories = database.get_all_memories()

    assert len(memories) == 1


def test_replace_memory(test_db):

    insert_memory()

    result = insert_memory(
        version="3.12",
        confidence=0.98,
        valid_from="2026-12-01",
        is_update=True
    )

    assert result["action"] == "REPLACE"

    memories = database.get_all_memories()

    assert len(memories) == 2

    old = next(
        m for m in memories
        if m["object"] == "3.10"
    )

    new = next(
        m for m in memories
        if m["object"] == "3.12"
    )

    assert old["status"] == "historical"
    assert old["valid_to"] == "2026-12-01"

    assert new["status"] == "active"
    assert new["valid_to"] is None


def test_modify_memory(test_db):

    insert_memory()

    result = insert_memory(
        confidence=0.97,
        source="System administrator",
        valid_from="2026-11-10"
    )

    assert result["action"] == "MODIFY"

    memories = database.get_all_memories()

    assert len(memories) == 1
    assert memories[0]["confidence"] == 0.97

    events = get_memory_events()

    assert events[0]["action"] == "MODIFY"
    assert "System administrator" in events[0]["reason"]


def test_reject_memory(test_db):

    insert_memory()

    result = insert_memory(
        version="3.13",
        confidence=0.30,
        source="Unverified message",
        valid_from="2026-12-01"
    )

    assert result["action"] == "REJECT"
    assert result["status"] == "conflicting"

    memories = database.get_all_memories()

    active = [
        m for m in memories
        if m["status"] == "active"
    ]

    assert len(active) == 1
    assert active[0]["object"] == "3.10"


def test_different_context(test_db):

    insert_memory()

    result = insert_memory(
        version="3.12",
        context="testing"
    )

    assert result["action"] == "CREATE"

    memories = database.get_all_memories()

    assert len(memories) == 2

    assert all(
        m["status"] == "active"
        for m in memories
    )


def test_historical_memory(test_db):

    insert_memory()

    result = insert_memory(
        version="3.9",
        valid_from="2026-10-01"
    )

    assert result["action"] == "COEXIST"
    assert result["status"] == "historical"

    memories = database.get_all_memories()

    historical = next(
        m for m in memories
        if m["object"] == "3.9"
    )

    assert historical["valid_to"] == "2026-11-01"


def test_audit_history(test_db):

    insert_memory()

    insert_memory(
        version="3.12",
        confidence=0.98,
        valid_from="2026-12-01",
        is_update=True
    )

    events = get_memory_events()

    assert len(events) == 2

    assert events[0]["action"] == "REPLACE"
    assert events[1]["action"] == "CREATE"

    assert events[0]["old_memory_id"] is not None
    assert events[0]["new_memory_id"] is not None

