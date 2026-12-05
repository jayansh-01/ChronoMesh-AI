
import pytest

from backend import database
from core import memory_engine


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test_multi_memory.db"
    )

    database.initialize_database()


def insert_memory(
    version="3.12",
    confidence=0.98,
    context="production",
    valid_from="2026-11-15"
):

    return memory_engine.process_memory(
        subject="Server A",
        predicate="Python version",
        object_value=version,
        content=f"Server A uses Python {version}.",
        source="Deployment log",
        confidence=confidence,
        context=context,
        valid_from=valid_from,
        is_update=True
    )


def seed_active_memory(
    version,
    confidence=0.80,
    context="production",
    valid_from="2026-11-01"
):

    conn = database.get_connection()

    try:

        cursor = conn.execute("""
            INSERT INTO memories (
                subject, predicate, object,
                content, source, confidence,
                context, valid_from, valid_to,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "Server A",
            "Python version",
            version,
            f"Server A uses Python {version}.",
            "Test source",
            confidence,
            context,
            valid_from,
            None,
            "active"
        ))

        memory_id = cursor.lastrowid

        conn.commit()

        return memory_id

    finally:

        conn.close()


def get_memory(memory_id):

    memories = database.get_all_memories()

    return next(
        memory for memory in memories
        if memory["id"] == memory_id
    )


def mock_decision(monkeypatch, action):

    def decide(existing, incoming):

        return {
            "action": action,
            "reason": f"Controlled {action} decision."
        }

    monkeypatch.setattr(
        memory_engine,
        "make_decision",
        decide
    )


def test_multiple_replacements(
    test_db,
    monkeypatch
):

    first = seed_active_memory("3.9")
    second = seed_active_memory("3.10")

    mock_decision(monkeypatch, "REPLACE")

    result = insert_memory()

    assert result["action"] == "REPLACE"

    assert set(result["affected_memory_ids"]) == {
        first,
        second
    }

    assert get_memory(first)["status"] == "historical"
    assert get_memory(second)["status"] == "historical"

    assert get_memory(
        result["memory_id"]
    )["status"] == "active"


def test_multiple_supporting_memories(
    test_db,
    monkeypatch
):

    first = seed_active_memory("3.12", 0.70)
    second = seed_active_memory("3.12", 0.80)

    mock_decision(monkeypatch, "MODIFY")

    result = insert_memory()

    assert result["action"] == "MODIFY"

    assert set(result["affected_memory_ids"]) == {
        first,
        second
    }

    assert get_memory(first)["confidence"] == 0.98
    assert get_memory(second)["confidence"] == 0.98

    # No additional duplicate memory should be created.
    assert len(database.get_all_memories()) == 2


def test_mixed_decisions(
    test_db,
    monkeypatch
):

    first = seed_active_memory("3.9")
    second = seed_active_memory("3.10")

    def decide(existing, incoming):

        action = (
            "REPLACE"
            if existing["id"] == first
            else "REJECT"
        )

        return {
            "action": action,
            "reason": f"Controlled {action} decision."
        }

    monkeypatch.setattr(
        memory_engine,
        "make_decision",
        decide
    )

    result = insert_memory()

    assert result["action"] == "REJECT"
    assert result["status"] == "conflicting"
    assert result["requires_review"] is True

    # Existing facts must not be overwritten.
    assert get_memory(first)["status"] == "active"
    assert get_memory(second)["status"] == "active"


def test_multiple_provenance_records(
    test_db,
    monkeypatch
):

    seed_active_memory("3.12", 0.70)
    seed_active_memory("3.12", 0.80)

    mock_decision(monkeypatch, "MODIFY")

    result = insert_memory()

    assert len(result["evidence_ids"]) == 2

    assert len(set(result["evidence_ids"])) == 2

    assert result["evidence_id"] in result["evidence_ids"]


def test_multiple_dependency_impacts(
    test_db,
    monkeypatch
):

    first = seed_active_memory("3.9")
    second = seed_active_memory("3.10")

    mock_decision(monkeypatch, "REPLACE")

    result = insert_memory()

    assert set(result["dependency_impacts"]) == {
        first,
        second
    }

    assert result["dependency_impacts"][first] is not None
    assert result["dependency_impacts"][second] is not None


def test_multi_memory_rollback(
    test_db,
    monkeypatch
):

    first = seed_active_memory("3.9")
    second = seed_active_memory("3.10")

    mock_decision(monkeypatch, "REPLACE")

    def fail(*args, **kwargs):

        raise RuntimeError("Evidence storage failed")

    monkeypatch.setattr(
        memory_engine,
        "record_evidence",
        fail
    )

    with pytest.raises(RuntimeError):

        insert_memory()

    # Both original memories must remain active.
    assert get_memory(first)["status"] == "active"
    assert get_memory(second)["status"] == "active"

    assert get_memory(first)["valid_to"] is None
    assert get_memory(second)["valid_to"] is None

    assert len(database.get_all_memories()) == 2

    assert memory_engine.get_memory_events() == []


def test_context_isolation(
    test_db,
    monkeypatch
):

    production = seed_active_memory(
        "3.10",
        context="production"
    )

    development = seed_active_memory(
        "3.11",
        context="development"
    )

    mock_decision(monkeypatch, "REPLACE")

    result = insert_memory(
        context="production"
    )

    assert result["action"] == "REPLACE"

    assert get_memory(production)["status"] == "historical"

    assert get_memory(development)["status"] == "active"

    assert development not in result["affected_memory_ids"]


def test_multiple_historical_intervals(
    test_db,
    monkeypatch
):

    first = seed_active_memory(
        "3.9",
        valid_from="2026-10-01"
    )

    second = seed_active_memory(
        "3.10",
        valid_from="2026-11-01"
    )

    mock_decision(monkeypatch, "REPLACE")

    result = insert_memory(
        valid_from="2026-11-15"
    )

    assert get_memory(first)["valid_to"] == "2026-11-15"
    assert get_memory(second)["valid_to"] == "2026-11-15"

    new_memory = get_memory(result["memory_id"])

    assert new_memory["valid_from"] == "2026-11-15"
    assert new_memory["valid_to"] is None


def test_multiple_replacement_audit(
    test_db,
    monkeypatch
):

    first = seed_active_memory("3.9")
    second = seed_active_memory("3.10")

    mock_decision(monkeypatch, "REPLACE")

    result = insert_memory()

    events = memory_engine.get_memory_events()

    replacement_events = [
        event for event in events
        if event["action"] == "REPLACE"
    ]

    assert len(replacement_events) == 2

    assert {
        event["old_memory_id"]
        for event in replacement_events
    } == {first, second}

    assert all(
        event["new_memory_id"] == result["memory_id"]
        for event in replacement_events
    )
