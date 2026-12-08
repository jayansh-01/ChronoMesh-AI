
import sqlite3

from datetime import date, timedelta
from copy import deepcopy

import pytest
import networkx as nx

from backend import database

from core import decision_engine
from core import memory_engine

from core.memory_engine import (
    process_memory,
    get_memory_events
)

from core.provenance import (
    get_memory_evidence,
    initialize_provenance
)

from core.dependency_engine import (
    initialize_dependencies,
    add_dependency,
    get_dependencies,
    build_dependency_graph
)


# =========================================================
# SECTION 1: DATABASE FIXTURES
# =========================================================

@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "system_reliability.db")
    )

    monkeypatch.setattr(
        decision_engine,
        "detect_relationship",
        lambda *args, **kwargs: {
            "relationship": "neutral",
            "confidence": 0.95
        }
    )

    database.initialize_database()

    initialize_dependencies()

    conn = database.get_connection()

    try:

        initialize_provenance(conn)

        conn.commit()

    finally:

        conn.close()


OLD_DATE = (
    date.today() - timedelta(days=30)
).isoformat()

NEW_DATE = (
    date.today() - timedelta(days=10)
).isoformat()


def insert_memory(
    version="3.11",
    **kwargs
):

    values = {
        "subject": "Server A",
        "predicate": "python version",
        "object_value": version,
        "content": f"Server A uses Python {version}.",
        "source": "Deployment log",
        "confidence": 0.90,
        "context": "production",
        "valid_from": OLD_DATE
    }

    values.update(kwargs)

    return process_memory(**values)


def database_snapshot():
    """Capture all persistent application records."""

    conn = database.get_connection()

    try:

        result = {}

        for table in [
            "memories",
            "memory_events",
            "memory_evidence",
            "memory_dependencies"
        ]:

            rows = conn.execute(
                f"SELECT * FROM {table} ORDER BY id"
            ).fetchall()

            result[table] = [
                dict(row)
                for row in rows
            ]

        return result

    finally:

        conn.close()


# =========================================================
# SECTION 2: CONNECTION CONFIGURATION
# =========================================================

def test_foreign_keys_enabled():

    conn = database.get_connection()

    try:

        result = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        assert result[0] == 1

    finally:

        conn.close()


def test_database_busy_timeout():

    conn = database.get_connection()

    try:

        result = conn.execute(
            "PRAGMA busy_timeout"
        ).fetchone()

        assert result[0] == 30000

    finally:

        conn.close()


def test_connection_row_factory():

    conn = database.get_connection()

    try:

        assert conn.row_factory == sqlite3.Row

    finally:

        conn.close()


def test_database_integrity():

    conn = database.get_connection()

    try:

        result = conn.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        assert [
            row[0] for row in result
        ] == ["ok"]

    finally:

        conn.close()


def test_foreign_key_integrity():

    conn = database.get_connection()

    try:

        result = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        assert result == []

    finally:

        conn.close()


# =========================================================
# SECTION 3: SAFE INITIALIZATION
# =========================================================

def test_repeated_initialization():

    for _ in range(5):

        database.initialize_database()

    conn = database.get_connection()

    try:

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        names = {
            row["name"]
            for row in tables
        }

        assert "memories" in names
        assert "memory_events" in names

    finally:

        conn.close()


def test_initialization_preserves_data():

    insert_memory()

    before = database_snapshot()

    database.initialize_database()

    initialize_dependencies()

    assert database_snapshot() == before


def test_initialization_preserves_dependencies():

    first = insert_memory()

    second = insert_memory(
        subject="Server B"
    )

    add_dependency(
        second["memory_id"],
        first["memory_id"],
        "Server B requires Server A"
    )

    before = database_snapshot()

    database.initialize_database()

    initialize_dependencies()

    assert database_snapshot() == before


# =========================================================
# SECTION 4: DATABASE CONSTRAINTS
# =========================================================

@pytest.mark.parametrize(
    "confidence",
    [-0.01, 1.01, -5, 100]
)
def test_invalid_confidence_constraint(confidence):

    with pytest.raises(sqlite3.IntegrityError):

        database.add_memory(
            subject="Server A",
            predicate="python version",
            object_value="3.11",
            content="Server A uses Python 3.11.",
            source="Test source",
            confidence=confidence
        )

    assert database.get_all_memories() == []


@pytest.mark.parametrize(
    "confidence",
    [0.0, 0.5, 1.0]
)
def test_valid_confidence_boundaries(confidence):

    database.add_memory(
        subject="Server A",
        predicate="python version",
        object_value="3.11",
        content="Server A uses Python 3.11.",
        source="Test source",
        confidence=confidence
    )

    memory = database.get_all_memories()[0]

    assert memory["confidence"] == confidence


@pytest.mark.parametrize(
    "status",
    ["invalid", "deleted", "unknown"]
)
def test_invalid_status_constraint(status):

    with pytest.raises(sqlite3.IntegrityError):

        database.add_memory(
            subject="Server A",
            predicate="python version",
            object_value="3.11",
            content="Server A uses Python 3.11.",
            source="Test source",
            status=status
        )

    assert database.get_all_memories() == []


def test_invalid_event_reference():

    conn = database.get_connection()

    try:

        with pytest.raises(sqlite3.IntegrityError):

            conn.execute("""
                INSERT INTO memory_events (
                    old_memory_id,
                    new_memory_id,
                    action,
                    reason
                )
                VALUES (?, ?, ?, ?)
            """, (
                None,
                999999,
                "CREATE",
                "Invalid memory reference"
            ))

        conn.rollback()

    finally:

        conn.close()

    assert get_memory_events() == []


def test_invalid_evidence_reference():

    conn = database.get_connection()

    try:

        with pytest.raises(sqlite3.IntegrityError):

            conn.execute("""
                INSERT INTO memory_evidence (
                    memory_id,
                    source,
                    evidence,
                    confidence,
                    evidence_type,
                    valid_from
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                999999,
                "Test source",
                "Invalid evidence",
                0.90,
                "original",
                OLD_DATE
            ))

        conn.rollback()

    finally:

        conn.close()


# =========================================================
# SECTION 5: SQL INJECTION RESISTANCE
# =========================================================

def test_sql_injection_search():

    insert_memory()

    malicious_input = "' OR 1=1 --"

    result = database.search_memories(
        malicious_input
    )

    assert result == []

    assert len(
        database.get_all_memories()
    ) == 1


def test_sql_injection_predicate():

    insert_memory()

    result = database.search_memories(
        "Server A",
        "' OR 1=1 --"
    )

    assert result == []


def test_sql_like_text_stored_safely():

    text = "Test'; DROP TABLE memories; --"

    memory_id = database.add_memory(
        subject=text,
        predicate="description",
        object_value="Example",
        content=text,
        source="Test source"
    )

    memories = database.get_all_memories()

    assert len(memories) == 1

    assert memories[0]["id"] == memory_id

    assert memories[0]["subject"] == text

    assert memories[0]["content"] == text


def test_quotes_in_source():

    source = "Administrator's deployment log"

    result = insert_memory(source=source)

    evidence = get_memory_evidence(
        result["memory_id"]
    )

    assert evidence[0]["source"] == source


# =========================================================
# SECTION 6: APPLICATION INPUT VALIDATION
# =========================================================

@pytest.mark.parametrize(
    "field",
    [
        "subject",
        "predicate",
        "object_value",
        "content",
        "source",
        "context"
    ]
)
def test_empty_memory_fields(field):

    before = database_snapshot()

    with pytest.raises(ValueError):

        insert_memory(**{
            field: "   "
        })

    assert database_snapshot() == before


@pytest.mark.parametrize(
    "invalid_date",
    [
        "invalid-date",
        "2026-02-30",
        "2026-13-01",
        ""
    ]
)
def test_invalid_memory_dates(invalid_date):

    before = database_snapshot()

    with pytest.raises(ValueError):

        insert_memory(
            valid_from=invalid_date
        )

    assert database_snapshot() == before


def test_future_date_rejected():

    future_date = (
        date.today() + timedelta(days=1)
    ).isoformat()

    before = database_snapshot()

    with pytest.raises(
        ValueError,
        match="Future-dated"
    ):

        insert_memory(
            valid_from=future_date
        )

    assert database_snapshot() == before


@pytest.mark.parametrize(
    "confidence",
    [-0.1, 1.1]
)
def test_application_invalid_confidence(confidence):

    before = database_snapshot()

    with pytest.raises(ValueError):

        insert_memory(
            confidence=confidence
        )

    assert database_snapshot() == before


# =========================================================
# SECTION 7: TRANSACTION ROLLBACK
# =========================================================

@pytest.mark.parametrize(
    "operation",
    [
        "CREATE",
        "MODIFY",
        "REPLACE",
        "REJECT",
        "COEXIST"
    ]
)
def test_evidence_failure_rolls_back_operation(
    operation,
    monkeypatch
):

    if operation != "CREATE":

        insert_memory()

    before = deepcopy(
        database_snapshot()
    )

    def fail_evidence(*args, **kwargs):

        raise RuntimeError(
            "Simulated evidence recording failure"
        )

    monkeypatch.setattr(
        memory_engine,
        "record_evidence",
        fail_evidence
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated evidence recording failure"
    ):

        if operation == "CREATE":

            insert_memory()

        elif operation == "MODIFY":

            insert_memory(
                confidence=0.95,
                valid_from=NEW_DATE
            )

        elif operation == "REPLACE":

            insert_memory(
                version="3.13",
                confidence=0.98,
                valid_from=NEW_DATE,
                is_update=True
            )

        elif operation == "REJECT":

            insert_memory(
                version="3.13",
                confidence=0.30,
                valid_from=NEW_DATE
            )

        elif operation == "COEXIST":

            insert_memory(
                version="3.9",
                valid_from=(
                    date.today()
                    - timedelta(days=60)
                ).isoformat()
            )

    assert database_snapshot() == before


def test_rollback_after_evidence_insert(
    monkeypatch
):

    insert_memory()

    before = database_snapshot()

    original = memory_engine.record_evidence

    def insert_then_fail(*args, **kwargs):

        original(*args, **kwargs)

        raise RuntimeError(
            "Failure after evidence insertion"
        )

    monkeypatch.setattr(
        memory_engine,
        "record_evidence",
        insert_then_fail
    )

    with pytest.raises(
        RuntimeError,
        match="Failure after evidence insertion"
    ):

        insert_memory(
            version="3.13",
            confidence=0.98,
            valid_from=NEW_DATE,
            is_update=True
        )

    assert database_snapshot() == before


def test_recovery_after_transaction_failure(
    monkeypatch
):

    original = memory_engine.record_evidence

    def fail_evidence(*args, **kwargs):

        raise RuntimeError(
            "Temporary evidence failure"
        )

    monkeypatch.setattr(
        memory_engine,
        "record_evidence",
        fail_evidence
    )

    with pytest.raises(RuntimeError):

        insert_memory()

    assert database.get_all_memories() == []

    monkeypatch.setattr(
        memory_engine,
        "record_evidence",
        original
    )

    result = insert_memory()

    assert result["action"] == "CREATE"

    assert len(
        database.get_all_memories()
    ) == 1

    assert len(
        get_memory_events()
    ) == 1


def test_failed_raw_insert_allows_retry():

    with pytest.raises(sqlite3.IntegrityError):

        database.add_memory(
            subject="Server A",
            predicate="python version",
            object_value="3.11",
            content="Invalid confidence",
            source="Test source",
            confidence=2.0
        )

    memory_id = database.add_memory(
        subject="Server A",
        predicate="python version",
        object_value="3.11",
        content="Valid memory",
        source="Test source",
        confidence=0.90
    )

    assert isinstance(memory_id, int)

    assert len(
        database.get_all_memories()
    ) == 1


# =========================================================
# SECTION 8: TEMPORAL CONSISTENCY
# =========================================================

def test_replacement_temporal_boundary():

    initial = insert_memory()

    replacement = insert_memory(
        version="3.13",
        confidence=0.98,
        valid_from=NEW_DATE,
        is_update=True
    )

    lookup = {
        memory["id"]: memory
        for memory in database.get_all_memories()
    }

    old = lookup[initial["memory_id"]]

    new = lookup[replacement["memory_id"]]

    assert replacement["action"] == "REPLACE"

    assert old["status"] == "historical"

    assert old["valid_to"] == new["valid_from"]

    assert new["status"] == "active"

    assert new["valid_to"] is None


def test_same_day_replacement():

    insert_memory()

    result = insert_memory(
        version="3.13",
        confidence=0.99,
        valid_from=OLD_DATE,
        is_update=True
    )

    assert result["action"] == "REPLACE"

    memories = database.get_all_memories()

    historical = next(
        memory
        for memory in memories
        if memory["status"] == "historical"
    )

    assert (
        historical["valid_from"]
        == historical["valid_to"]
    )


def test_older_memory_cannot_replace_current():

    original = insert_memory()

    result = insert_memory(
        version="3.9",
        confidence=0.99,
        is_update=True,
        valid_from=(
            date.today()
            - timedelta(days=60)
        ).isoformat()
    )

    assert result["action"] == "COEXIST"

    memories = database.get_all_memories()

    active = [
        memory
        for memory in memories
        if memory["status"] == "active"
    ]

    assert len(active) == 1

    assert active[0]["id"] == original["memory_id"]


def test_historical_intervals_not_reversed():

    insert_memory()

    insert_memory(
        version="3.13",
        confidence=0.98,
        valid_from=NEW_DATE,
        is_update=True
    )

    for memory in database.get_all_memories():

        if memory["valid_to"] is not None:

            assert (
                date.fromisoformat(
                    memory["valid_from"]
                )
                <= date.fromisoformat(
                    memory["valid_to"]
                )
            )


# =========================================================
# SECTION 9: CONTEXT ISOLATION
# =========================================================

def test_contexts_remain_independent():

    production = insert_memory()

    testing = insert_memory(
        version="3.13",
        context="testing"
    )

    assert production["action"] == "CREATE"

    assert testing["action"] == "CREATE"

    active = [
        memory
        for memory in database.get_all_memories()
        if memory["status"] == "active"
    ]

    assert len(active) == 2

    assert {
        memory["context"]
        for memory in active
    } == {
        "production",
        "testing"
    }


def test_update_does_not_modify_other_context():

    insert_memory()

    testing = insert_memory(
        version="3.10",
        context="testing"
    )

    insert_memory(
        version="3.13",
        confidence=0.99,
        is_update=True,
        valid_from=NEW_DATE
    )

    lookup = {
        memory["id"]: memory
        for memory in database.get_all_memories()
    }

    unchanged = lookup[testing["memory_id"]]

    assert unchanged["status"] == "active"

    assert unchanged["object"] == "3.10"


# =========================================================
# SECTION 10: EVIDENCE AND AUDIT INTEGRITY
# =========================================================

@pytest.fixture
def memory_lifecycle():

    created = insert_memory()

    supported = insert_memory(
        confidence=0.95,
        source="Independent audit",
        valid_from=NEW_DATE
    )

    rejected = insert_memory(
        version="3.14",
        confidence=0.30,
        source="Unverified report",
        valid_from=NEW_DATE
    )

    replaced = insert_memory(
        version="3.13",
        confidence=0.99,
        source="Verified deployment",
        valid_from=NEW_DATE,
        is_update=True
    )

    return {
        "created": created,
        "supported": supported,
        "rejected": rejected,
        "replaced": replaced
    }


def test_complete_memory_lifecycle(memory_lifecycle):

    assert (
        memory_lifecycle["created"]["action"]
        == "CREATE"
    )

    assert (
        memory_lifecycle["supported"]["action"]
        == "MODIFY"
    )

    assert (
        memory_lifecycle["rejected"]["action"]
        == "REJECT"
    )

    assert (
        memory_lifecycle["replaced"]["action"]
        == "REPLACE"
    )


def test_all_evidence_references_exist(
    memory_lifecycle
):

    snapshot = database_snapshot()

    ids = {
        memory["id"]
        for memory in snapshot["memories"]
    }

    for evidence in snapshot["memory_evidence"]:

        assert evidence["memory_id"] in ids


def test_all_event_references_exist(
    memory_lifecycle
):

    snapshot = database_snapshot()

    ids = {
        memory["id"]
        for memory in snapshot["memories"]
    }

    for event in snapshot["memory_events"]:

        assert event["new_memory_id"] in ids

        assert (
            event["old_memory_id"] is None
            or event["old_memory_id"] in ids
        )


def test_supporting_evidence_does_not_duplicate_fact(
    memory_lifecycle
):

    created = memory_lifecycle["created"]

    supported = memory_lifecycle["supported"]

    assert (
        created["memory_id"]
        == supported["memory_id"]
    )

    evidence = get_memory_evidence(
        created["memory_id"]
    )

    assert len(evidence) == 2

    assert {
        item["evidence_type"]
        for item in evidence
    } == {
        "original",
        "supporting"
    }


def test_conflicting_evidence_preserved(
    memory_lifecycle
):

    rejected = memory_lifecycle["rejected"]

    evidence = get_memory_evidence(
        rejected["memory_id"]
    )

    assert len(evidence) == 1

    assert (
        evidence[0]["evidence_type"]
        == "conflicting"
    )


def test_replacement_evidence_preserved(
    memory_lifecycle
):

    replaced = memory_lifecycle["replaced"]

    evidence = get_memory_evidence(
        replaced["memory_id"]
    )

    assert len(evidence) == 1

    assert (
        evidence[0]["evidence_type"]
        == "replacement"
    )


def test_audit_event_sequence(memory_lifecycle):

    events = get_memory_events()

    assert [
        event["action"]
        for event in reversed(events)
    ] == [
        "CREATE",
        "MODIFY",
        "REJECT",
        "REPLACE"
    ]


def test_only_replacement_remains_active(
    memory_lifecycle
):

    active = [
        memory
        for memory in database.get_all_memories()
        if memory["status"] == "active"
    ]

    assert len(active) == 1

    assert active[0]["object"] == "3.13"

    assert active[0]["id"] == (
        memory_lifecycle["replaced"]["memory_id"]
    )


def test_lifecycle_database_integrity(
    memory_lifecycle
):

    conn = database.get_connection()

    try:

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        assert integrity[0] == "ok"

        assert violations == []

    finally:

        conn.close()


# =========================================================
# SECTION 11: DEPENDENCY CONSISTENCY
# =========================================================

def test_dependencies_preserved_after_replacement():

    original = insert_memory()

    dependent = insert_memory(
        subject="Server B"
    )

    add_dependency(
        dependent["memory_id"],
        original["memory_id"],
        "Server B depends on Server A"
    )

    before = get_dependencies()

    result = insert_memory(
        version="3.13",
        confidence=0.99,
        valid_from=NEW_DATE,
        is_update=True
    )

    assert result["action"] == "REPLACE"

    assert result["dependency_impact"][
        "review_required"
    ] is True

    assert result["dependency_impact"][
        "direct_dependents"
    ] == [
        dependent["memory_id"]
    ]

    assert get_dependencies() == before


def test_dependency_graph_remains_acyclic():

    first = insert_memory()

    second = insert_memory(
        subject="Server B"
    )

    third = insert_memory(
        subject="Server C"
    )

    add_dependency(
        second["memory_id"],
        first["memory_id"],
        "Direct dependency"
    )

    add_dependency(
        third["memory_id"],
        second["memory_id"],
        "Indirect dependency"
    )

    assert nx.is_directed_acyclic_graph(
        build_dependency_graph()
    )


def test_failed_replacement_preserves_dependencies(
    monkeypatch
):

    original = insert_memory()

    dependent = insert_memory(
        subject="Server B"
    )

    add_dependency(
        dependent["memory_id"],
        original["memory_id"],
        "Required environment"
    )

    before = database_snapshot()

    def fail_evidence(*args, **kwargs):

        raise RuntimeError(
            "Replacement failure"
        )

    monkeypatch.setattr(
        memory_engine,
        "record_evidence",
        fail_evidence
    )

    with pytest.raises(RuntimeError):

        insert_memory(
            version="3.13",
            confidence=0.99,
            valid_from=NEW_DATE,
            is_update=True
        )

    assert database_snapshot() == before


def test_dependency_persistence_after_reconnection():

    first = insert_memory()

    second = insert_memory(
        subject="Server B"
    )

    dependency_id = add_dependency(
        second["memory_id"],
        first["memory_id"],
        "Persistent dependency"
    )

    conn = database.get_connection()

    try:

        row = conn.execute("""
            SELECT *
            FROM memory_dependencies
            WHERE id = ?
        """, (
            dependency_id,
        )).fetchone()

        assert row is not None

        assert row["reason"] == (
            "Persistent dependency"
        )

    finally:

        conn.close()


# =========================================================
# SECTION 12: DATABASE BACKUP AND RECOVERY
# =========================================================

def test_database_backup(tmp_path):

    insert_memory()

    before = database_snapshot()

    backup_path = (
        tmp_path / "chronomesh_backup.db"
    )

    source = database.get_connection()

    destination = sqlite3.connect(
        backup_path
    )

    try:

        source.backup(destination)

        destination.commit()

    finally:

        destination.close()

        source.close()

    assert backup_path.exists()

    backup = sqlite3.connect(
        backup_path
    )

    backup.row_factory = sqlite3.Row

    try:

        for table, expected in before.items():

            rows = backup.execute(
                f"SELECT * FROM {table} ORDER BY id"
            ).fetchall()

            assert [
                dict(row) for row in rows
            ] == expected

        integrity = backup.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        assert integrity[0] == "ok"

    finally:

        backup.close()


def test_backup_can_be_reopened(
    tmp_path,
    monkeypatch
):

    insert_memory()

    before = database_snapshot()

    backup_path = (
        tmp_path / "restored.db"
    )

    source = database.get_connection()

    destination = sqlite3.connect(
        backup_path
    )

    try:

        source.backup(destination)

    finally:

        destination.close()

        source.close()

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(backup_path)
    )

    assert database_snapshot() == before

    database.initialize_database()

    assert database_snapshot() == before
