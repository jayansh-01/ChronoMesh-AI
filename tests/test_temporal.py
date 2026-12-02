
import pytest

from backend import database

from core.temporal import (
    get_valid_memories,
    get_current_memories,
    get_memory_history,
    get_conflicting_memories
)


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "temporal_test.db"
    )

    database.initialize_database()

    common = {
        "subject": "Server A",
        "predicate": "Python version",
        "source": "Test dataset",
        "context": "production"
    }

    database.add_memory(
        **common,
        object_value="3.10",
        content="Server A uses Python 3.10.",
        confidence=0.97,
        valid_from="2026-11-01",
        valid_to="2026-12-01",
        status="historical"
    )

    database.add_memory(
        **common,
        object_value="3.12",
        content="Server A uses Python 3.12.",
        confidence=0.98,
        valid_from="2026-12-01",
        status="active"
    )

    database.add_memory(
        **common,
        object_value="3.13",
        content="Server A uses Python 3.13.",
        confidence=0.30,
        valid_from="2026-12-01",
        status="conflicting"
    )


def test_current_memory(test_db):

    results = get_current_memories(
        context="production"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.12"


def test_historical_query(test_db):

    results = get_valid_memories(
        as_of="2026-11-15"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.10"


def test_transition_date(test_db):

    results = get_valid_memories(
        as_of="2026-12-01"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.12"


def test_before_first_memory(test_db):

    results = get_valid_memories(
        as_of="2026-10-01"
    )

    assert results == []


def test_context_filter(test_db):

    results = get_valid_memories(
        as_of="2026-12-01",
        context="testing"
    )

    assert results == []


def test_memory_history(test_db):

    results = get_memory_history(
        subject="Server A"
    )

    assert len(results) == 3


def test_conflicting_memories(test_db):

    results = get_conflicting_memories()

    assert len(results) == 1
    assert results[0]["object"] == "3.13"


def test_invalid_date(test_db):

    with pytest.raises(ValueError):
        get_valid_memories(
            as_of="invalid-date"
        )
