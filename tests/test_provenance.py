
import pytest

from backend import database
from core.memory_engine import process_memory

from core.provenance import (
    get_memory_evidence,
    get_provenance_summary
)


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "provenance_test.db"
    )

    database.initialize_database()


def create_memory():

    return process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.10",
        content="Server A uses Python 3.10.",
        source="Deployment log",
        confidence=0.95,
        valid_from="2026-11-01"
    )


def support_memory():

    return process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.10",
        content="Server A runs Python 3.10.",
        source="System administrator",
        confidence=0.98,
        valid_from="2026-11-02"
    )


def test_original_evidence(test_db):

    result = create_memory()

    evidence = get_memory_evidence(
        result["memory_id"]
    )

    assert len(evidence) == 1
    assert evidence[0]["source"] == "Deployment log"
    assert evidence[0]["evidence_type"] == "original"
    assert evidence[0]["confidence"] == 0.95


def test_evidence_id(test_db):

    result = create_memory()

    assert result["evidence_id"] > 0


def test_supporting_evidence(test_db):

    original = create_memory()
    result = support_memory()

    assert result["action"] == "MODIFY"

    evidence = get_memory_evidence(
        original["memory_id"]
    )

    assert len(evidence) == 2

    assert evidence[1]["evidence_type"] == "supporting"

    assert evidence[1]["source"] == (
        "System administrator"
    )


def test_multiple_sources(test_db):

    original = create_memory()

    support_memory()

    summary = get_provenance_summary(
        original["memory_id"]
    )

    assert summary["total_evidence"] == 2
    assert summary["unique_sources"] == 2


def test_replacement_evidence(test_db):

    original = create_memory()

    result = process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.12",
        content="Server A migrated to Python 3.12.",
        source="Verified deployment log",
        confidence=0.99,
        valid_from="2026-12-01",
        is_update=True
    )

    assert result["action"] == "REPLACE"

    evidence = get_memory_evidence(
        result["memory_id"]
    )

    assert evidence[0]["evidence_type"] == (
        "replacement"
    )

    old_evidence = get_memory_evidence(
        original["memory_id"]
    )

    assert len(old_evidence) == 1


def test_conflicting_evidence(test_db):

    create_memory()

    result = process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.13",
        content="Server A uses Python 3.13.",
        source="Unverified report",
        confidence=0.20,
        valid_from="2026-12-01"
    )

    assert result["action"] == "REJECT"

    evidence = get_memory_evidence(
        result["memory_id"]
    )

    assert evidence[0]["evidence_type"] == (
        "conflicting"
    )


def test_nonexistent_memory_evidence(test_db):

    evidence = get_memory_evidence(99999)

    assert evidence == []


def test_provenance_summary(test_db):

    original = create_memory()

    support_memory()

    summary = get_provenance_summary(
        original["memory_id"]
    )

    assert summary["evidence_types"] == {
        "original": 1,
        "supporting": 1
    }


def test_evidence_transaction_rollback(
    test_db,
    monkeypatch
):

    def fail(*args, **kwargs):
        raise RuntimeError("Evidence storage failed")

    monkeypatch.setattr(
        "core.memory_engine.record_evidence",
        fail
    )

    with pytest.raises(RuntimeError):
        create_memory()

    assert database.get_all_memories() == []
