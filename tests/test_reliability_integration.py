
import pytest

from backend import database
from core.ingestion import ingest_with_reliability


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "reliability_test.db"
    )

    database.initialize_database()


def test_automatic_confidence(test_db):

    result = ingest_with_reliability(
        text="Server Z uses Python 3.12.",
        source="Deployment log",
        source_type="system_log",
        verified=True
    )

    assert result["action"] == "CREATE"

    assert (
        result["source_reliability"]["confidence"]
        == 0.90
    )

    memories = database.get_all_memories()

    assert len(memories) == 1
    assert memories[0]["confidence"] == 0.90


def test_unverified_source(test_db):

    result = ingest_with_reliability(
        text="Server Z uses Python 3.12.",
        source="Unknown report",
        source_type="official_record",
        verified=False
    )

    assert (
        result["source_reliability"]["confidence"]
        == 0.60
    )

    memories = database.get_all_memories()

    assert memories[0]["confidence"] == 0.60


def test_negative_source_history(test_db):

    result = ingest_with_reliability(
        text="Server Z uses Python 3.12.",
        source="Deployment log",
        source_type="system_log",
        verified=True,
        incorrect_claims=10
    )

    assert (
        result["source_reliability"]["confidence"]
        == 0.30
    )


def test_update_requires_confirmation(test_db):

    result = ingest_with_reliability(
        text="Server Z migrated to Python 3.12.",
        source="Deployment log",
        source_type="system_log",
        verified=True
    )

    assert result["action"] == "CONFIRMATION_REQUIRED"

    assert database.get_all_memories() == []


def test_default_source_reliability(test_db):

    result = ingest_with_reliability(
        text="Server Z uses Python 3.12.",
        source="Unknown source"
    )

    assert (
        result["source_reliability"]["confidence"]
        == 0.25
    )


def test_invalid_source_history(test_db):

    with pytest.raises(ValueError):

        ingest_with_reliability(
            text="Server Z uses Python 3.12.",
            source="Deployment log",
            correct_claims=-1
        )

    assert database.get_all_memories() == []
