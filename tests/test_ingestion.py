
import pytest

from datetime import date

from backend import database
from core import decision_engine

from core.ingestion import (
    preview_memory,
    ingest_memory
)

from core.temporal import get_valid_memories


REFERENCE_DATE = date(2026, 12, 2)


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "ingestion_test.db"
    )

    monkeypatch.setattr(
        decision_engine,
        "detect_relationship",
        lambda *args: {
            "relationship": "neutral",
            "confidence": 0.90
        }
    )

    database.initialize_database()


def test_preview_without_storage(test_db):

    fact = preview_memory(
        "Server Z uses Python 3.12.",
        REFERENCE_DATE
    )

    assert fact["object_value"] == "3.12"
    assert database.get_all_memories() == []


def test_natural_language_creation(test_db):

    result = ingest_memory(
        "Server Z uses Python 3.12.",
        source="Deployment log",
        confidence=0.95,
        reference_date=REFERENCE_DATE
    )

    assert result["action"] == "CREATE"
    assert result["fact"]["subject"] == "Server Z"

    assert len(database.get_all_memories()) == 1


def test_update_confirmation(test_db):

    result = ingest_memory(
        "Server Z migrated to Python 3.12.",
        source="Deployment log",
        confidence=0.95,
        reference_date=REFERENCE_DATE
    )

    assert result["action"] == "CONFIRMATION_REQUIRED"

    assert database.get_all_memories() == []


def test_confirmed_update(test_db):

    ingest_memory(
        "Project Orion is pending on 2026-12-01.",
        source="Project tracker",
        confidence=0.90,
        reference_date=REFERENCE_DATE
    )

    result = ingest_memory(
        "Project Orion is now completed on 2026-12-02.",
        source="Project report",
        confidence=0.98,
        reference_date=REFERENCE_DATE,
        confirm_update=True
    )

    assert result["action"] == "REPLACE"

    current = get_valid_memories(
        as_of="2026-12-02",
        subject="Project Orion"
    )

    historical = get_valid_memories(
        as_of="2026-12-01",
        subject="Project Orion"
    )

    assert len(current) == 1
    assert current[0]["object"] == "completed"

    assert len(historical) == 1
    assert historical[0]["object"] == "pending"


def test_unsupported_statement(test_db):

    with pytest.raises(ValueError):

        ingest_memory(
            "Hello, how are you?",
            source="User",
            confidence=0.90,
            reference_date=REFERENCE_DATE
        )

    assert database.get_all_memories() == []


def test_invalid_confidence(test_db):

    with pytest.raises(ValueError):

        ingest_memory(
            "Server Z uses Python 3.12.",
            source="Deployment log",
            confidence=1.5,
            reference_date=REFERENCE_DATE
        )


def test_missing_source(test_db):

    with pytest.raises(ValueError):

        ingest_memory(
            "Server Z uses Python 3.12.",
            source="",
            confidence=0.95,
            reference_date=REFERENCE_DATE
        )


def test_future_memory(test_db):

    with pytest.raises(ValueError):

        preview_memory(
            "Server Z uses Python 3.12 tomorrow.",
            reference_date=date.today()
        )
