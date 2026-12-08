
"""Regression tests for historical memory backfill."""

import sqlite3

from contextlib import closing

import pytest

from backend import database
from core import memory_engine
from core.temporal import get_valid_memories


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):

    path = tmp_path / "temporal_backfill.db"

    monkeypatch.setattr(database, "DB_PATH", path)

    database.initialize_database()

    # Isolate deterministic temporal behavior from
    # neural inference variability.
    from core import decision_engine

    monkeypatch.setattr(
        decision_engine,
        "detect_relationship",
        lambda *args, **kwargs: {
            "relationship": "neutral",
            "confidence": 0.95
        }
    )

    return path


def insert_version(
    version,
    valid_from,
    context="production",
    confidence=0.95,
    is_update=False,
    subject="Server Atlas"
):

    return memory_engine.process_memory(
        subject=subject,
        predicate="python version",
        object_value=version,
        content=f"{subject} uses Python {version}.",
        source="Regression test source",
        confidence=confidence,
        context=context,
        valid_from=valid_from,
        is_update=is_update
    )


def seed_history():

    first = insert_version(
        "3.12",
        "2024-09-01",
        confidence=0.90
    )

    second = insert_version(
        "3.13",
        "2024-11-01",
        confidence=0.98,
        is_update=True
    )

    assert first["action"] == "CREATE"
    assert second["action"] == "REPLACE"

    return first, second


def get_record(path, memory_id):

    with closing(sqlite3.connect(path)) as conn:

        conn.row_factory = sqlite3.Row

        row = conn.execute(
            "SELECT * FROM memories WHERE id = ?",
            (memory_id,)
        ).fetchone()

    assert row is not None

    return dict(row)


def valid_versions(target_date, context="production"):

    return {
        memory["object"]

        for memory in get_valid_memories(
            as_of=target_date,
            subject="Server Atlas",
            predicate="python version",
            context=context
        )
    }


def test_backfill_ends_at_earliest_successor(
    isolated_database
):

    seed_history()

    result = insert_version(
        "3.11",
        "2024-08-01"
    )

    assert result["action"] == "COEXIST"

    record = get_record(
        isolated_database,
        result["memory_id"]
    )

    assert record["status"] == "historical"

    assert record["valid_from"] == "2024-08-01"

    assert record["valid_to"] == "2024-09-01"


@pytest.mark.parametrize(
    "target_date, expected",
    [
        ("2024-07-31", set()),
        ("2024-08-01", {"3.11"}),
        ("2024-08-15", {"3.11"}),
        ("2024-08-31", {"3.11"}),
        ("2024-09-01", {"3.12"}),
        ("2024-10-15", {"3.12"}),
        ("2024-10-31", {"3.12"}),
        ("2024-11-01", {"3.13"}),
        ("2024-12-06", {"3.13"})
    ]
)
def test_temporal_boundaries_after_backfill(
    isolated_database,
    target_date,
    expected
):

    seed_history()

    insert_version(
        "3.11",
        "2024-08-01"
    )

    assert valid_versions(target_date) == expected


def test_backfill_preserves_existing_records(
    isolated_database
):

    first, second = seed_history()

    before_first = get_record(
        isolated_database,
        first["memory_id"]
    )

    before_second = get_record(
        isolated_database,
        second["memory_id"]
    )

    insert_version(
        "3.11",
        "2024-08-01"
    )

    assert get_record(
        isolated_database,
        first["memory_id"]
    ) == before_first

    assert get_record(
        isolated_database,
        second["memory_id"]
    ) == before_second


def test_other_context_is_not_successor(
    isolated_database
):

    seed_history()

    insert_version(
        "3.14",
        "2024-08-15",
        context="testing"
    )

    result = insert_version(
        "3.11",
        "2024-08-01"
    )

    record = get_record(
        isolated_database,
        result["memory_id"]
    )

    assert record["valid_to"] == "2024-09-01"


def test_other_entity_is_not_successor(
    isolated_database
):

    seed_history()

    insert_version(
        "3.10",
        "2024-08-10",
        subject="Server Birch"
    )

    result = insert_version(
        "3.11",
        "2024-08-01"
    )

    record = get_record(
        isolated_database,
        result["memory_id"]
    )

    assert record["valid_to"] == "2024-09-01"


def test_conflicting_record_is_not_successor(
    isolated_database
):

    seed_history()

    database.add_memory(
        subject="Server Atlas",
        predicate="python version",
        object_value="3.10",
        content="Unverified Python 3.10 claim.",
        source="Unverified report",
        confidence=0.30,
        context="production",
        valid_from="2024-08-15",
        status="conflicting"
    )

    result = insert_version(
        "3.11",
        "2024-08-01"
    )

    record = get_record(
        isolated_database,
        result["memory_id"]
    )

    assert record["valid_to"] == "2024-09-01"


def test_backfill_without_archived_history(
    isolated_database
):

    insert_version(
        "3.13",
        "2024-11-01"
    )

    result = insert_version(
        "3.12",
        "2024-09-01"
    )

    record = get_record(
        isolated_database,
        result["memory_id"]
    )

    assert result["action"] == "COEXIST"

    assert record["valid_to"] == "2024-11-01"


def test_multiple_earlier_backfills(
    isolated_database
):

    seed_history()

    insert_version(
        "3.11",
        "2024-08-01"
    )

    result = insert_version(
        "3.10",
        "2024-07-01"
    )

    record = get_record(
        isolated_database,
        result["memory_id"]
    )

    assert record["valid_to"] == "2024-08-01"

    assert valid_versions(
        "2024-07-15"
    ) == {"3.10"}

    assert valid_versions(
        "2024-08-15"
    ) == {"3.11"}

    assert valid_versions(
        "2024-10-15"
    ) == {"3.12"}


def test_database_integrity_after_backfill(
    isolated_database
):

    seed_history()

    insert_version(
        "3.11",
        "2024-08-01"
    )

    with closing(sqlite3.connect(
        isolated_database
    )) as conn:

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    assert integrity == [("ok",)]

    assert violations == []
