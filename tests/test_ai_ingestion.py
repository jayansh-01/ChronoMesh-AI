
from datetime import date
from unittest.mock import Mock

import pytest

from backend import database

import core.ai_ingestion as ingestion
import core.hybrid_extractor as hybrid

from core.memory_engine import get_memory_events


AI_INPUT = "Python 3.11 is installed on Server B."

AI_CANDIDATE = "Server B uses Python 3.11."

REFERENCE_DATE = date(2026, 12, 5)


# Temporary database for every test.

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "test_ai.db")
    )

    database.initialize_database()

    with ingestion._pending_lock:
        ingestion._pending_confirmations.clear()

    yield

    with ingestion._pending_lock:
        ingestion._pending_confirmations.clear()


def make_validation(level="STRICT"):

    return {
        "valid": True,
        "validation_level": level,
        "reason": "Semantic validation successful.",
        "fact": {
            "subject": "Server B",
            "predicate": "python version",
            "object_value": "3.11",
            "content": AI_INPUT,
            "context": "general",
            "valid_from": REFERENCE_DATE.isoformat(),
            "is_update": False
        },
        "semantic_confidence": (
            0.98 if level == "STRICT" else 0.04
        ),
        "support_confidence": 0.98,
        "warnings": (
            [] if level == "STRICT"
            else ["Additional information may be lost."]
        ),
        "requires_confirmation": True
    }


@pytest.fixture
def ai_mocks(monkeypatch):

    normalizer = Mock(
        return_value=AI_CANDIDATE
    )

    validator = Mock(
        return_value=make_validation()
    )

    monkeypatch.setattr(
        hybrid,
        "normalize_with_ollama",
        normalizer
    )

    monkeypatch.setattr(
        hybrid,
        "validate_semantic_consistency",
        validator
    )

    return normalizer, validator


def create_preview():

    return ingestion.ingest_hybrid_memory(
        text=AI_INPUT,
        source="Verified server report",
        confidence=0.95,
        reference_date=REFERENCE_DATE
    )


# 1. Direct deterministic ingestion.

def test_direct_ingestion(ai_mocks):

    result = ingestion.ingest_hybrid_memory(
        text="Server A uses Python 3.12.",
        source="Deployment log",
        confidence=0.95,
        reference_date=REFERENCE_DATE
    )

    assert result["action"] == "CREATE"

    assert result["extraction_method"] == "deterministic"

    assert result["requires_confirmation"] is False

    memories = database.get_all_memories()

    assert len(memories) == 1

    assert memories[0]["object"] == "3.12"

    ai_mocks[0].assert_not_called()


# 2. AI confirmation and storage.

def test_ai_preview(ai_mocks):

    result = create_preview()

    assert result["action"] == "CONFIRMATION_REQUIRED"

    assert result["requires_confirmation"] is True

    assert result["memory_id"] is None

    assert result["confirmation_token"]

    assert database.get_all_memories() == []

    assert get_memory_events() == []


def test_confirm_ai_memory(ai_mocks):

    preview = create_preview()

    result = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    assert result["action"] == "CREATE"

    assert result["user_confirmed"] is True

    assert result["requires_confirmation"] is False

    memories = database.get_all_memories()

    assert len(memories) == 1

    assert memories[0]["subject"] == "Server B"

    assert memories[0]["object"] == "3.11"

    assert memories[0]["content"] == AI_INPUT

    assert memories[0]["confidence"] == pytest.approx(0.95)


def test_supported_confirmation(ai_mocks):

    ai_mocks[1].return_value = make_validation(
        "SUPPORTED"
    )

    preview = create_preview()

    assert preview["validation_level"] == "SUPPORTED"

    assert preview["requires_confirmation"] is True

    assert preview["warnings"]

    assert database.get_all_memories() == []

    confirmed = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    assert confirmed["user_confirmed"] is True

    assert confirmed["validation_level"] == "SUPPORTED"

    assert len(database.get_all_memories()) == 1


# 3. Rejected extraction.

def test_uncertain_input_rejected(ai_mocks):

    result = ingestion.ingest_hybrid_memory(
        text="Server A might use Python 3.13.",
        source="Unverified report",
        confidence=0.30
    )

    assert result["action"] == "EXTRACTION_REJECTED"

    assert result["memory_id"] is None

    assert "confirmation_token" not in result

    assert database.get_all_memories() == []

    ai_mocks[0].assert_not_called()


def test_ai_service_failure(ai_mocks):

    ai_mocks[0].side_effect = RuntimeError(
        "Ollama unavailable."
    )

    result = create_preview()

    assert result["action"] == "EXTRACTION_REJECTED"

    assert result["extraction_success"] is False

    assert database.get_all_memories() == []

    assert "confirmation_token" not in result


# 4. Confirmation token validation.

@pytest.mark.parametrize("token", [
    None,
    "",
    "unknown-token"
])
def test_invalid_confirmation_token(token):

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(token)

    assert database.get_all_memories() == []


def test_duplicate_confirmation(ai_mocks):

    preview = create_preview()

    token = preview["confirmation_token"]

    ingestion.confirm_hybrid_memory(token)

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(token)

    assert len(database.get_all_memories()) == 1


# 5. Cancellation.

def test_cancel_confirmation(ai_mocks):

    preview = create_preview()

    result = ingestion.cancel_hybrid_memory(
        preview["confirmation_token"]
    )

    assert result["action"] == "CANCELLED"

    assert result["memory_id"] is None

    assert database.get_all_memories() == []

    assert get_memory_events() == []


def test_cancelled_token_cannot_confirm(ai_mocks):

    preview = create_preview()

    token = preview["confirmation_token"]

    ingestion.cancel_hybrid_memory(token)

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(token)

    assert database.get_all_memories() == []


# 6. Expired confirmation.

def test_expired_confirmation(
    ai_mocks,
    monkeypatch
):

    clock = Mock(return_value=1000.0)

    monkeypatch.setattr(
        ingestion,
        "monotonic",
        clock
    )

    preview = create_preview()

    token = preview["confirmation_token"]

    clock.return_value = (
        1000.0 + ingestion.CONFIRMATION_TIMEOUT + 1
    )

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(token)

    assert database.get_all_memories() == []

    assert token not in ingestion._pending_confirmations


# 7. Prevent candidate tampering.

def test_candidate_tampering(ai_mocks):

    preview = create_preview()

    token = preview["confirmation_token"]

    # Modify only the displayed copy.

    preview["fact"]["subject"] = "Server Z"

    preview["fact"]["object_value"] = "9.99"

    preview["fact"]["content"] = "Modified evidence."

    ingestion.confirm_hybrid_memory(token)

    memory = database.get_all_memories()[0]

    # Original reviewed snapshot must be preserved.

    assert memory["subject"] == "Server B"

    assert memory["object"] == "3.11"

    assert memory["content"] == AI_INPUT


# 8. Do not repeat AI inference.

def test_no_repeated_ai_inference(ai_mocks):

    normalizer, validator = ai_mocks

    preview = create_preview()

    normalizer.assert_called_once()

    validator.assert_called_once()

    ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    normalizer.assert_called_once()

    validator.assert_called_once()


# 9. Invalid source and confidence.

@pytest.mark.parametrize("source, confidence", [
    ("", 0.95),
    (None, 0.95),
    ("Deployment log", -0.1),
    ("Deployment log", 1.1),
    ("Deployment log", float("nan")),
    ("Deployment log", float("inf")),
    ("Deployment log", True)
])
def test_invalid_source_confidence(
    ai_mocks,
    source,
    confidence
):

    with pytest.raises(ValueError):

        ingestion.ingest_hybrid_memory(
            text=AI_INPUT,
            source=source,
            confidence=confidence
        )

    assert database.get_all_memories() == []

    ai_mocks[0].assert_not_called()


# 10. Source reliability integration.

def test_source_reliability_integration(ai_mocks):

    preview = ingestion.ingest_hybrid_with_reliability(
        text=AI_INPUT,
        source="Unknown report",
        reference_date=REFERENCE_DATE
    )

    assert preview["action"] == "CONFIRMATION_REQUIRED"

    expected_confidence = preview[
        "source_reliability"
    ]["confidence"]

    assert preview["source_confidence"] == pytest.approx(
        expected_confidence
    )

    confirmed = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    memory = database.get_all_memories()[0]

    assert memory["confidence"] == pytest.approx(
        expected_confidence
    )

    assert confirmed["source_confidence"] == pytest.approx(
        expected_confidence
    )


# 11. Explicit update confirmation.

def test_explicit_update_requires_confirmation(ai_mocks):

    preview = ingestion.ingest_hybrid_memory(
        text="Server A migrated to Python 3.12 yesterday.",
        source="Deployment log",
        confidence=0.98,
        reference_date=REFERENCE_DATE
    )

    assert preview["action"] == "CONFIRMATION_REQUIRED"

    assert preview["extraction_method"] == "deterministic"

    assert preview["fact"]["is_update"] is True

    assert database.get_all_memories() == []

    ai_mocks[0].assert_not_called()

    result = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    assert result["user_confirmed"] is True

    assert len(database.get_all_memories()) == 1


# 12. Database persistence and audit tracking.

def test_persistence_and_audit(ai_mocks):

    preview = create_preview()

    result = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    # Read through a separate database connection.

    conn = database.get_connection()

    try:

        memory = conn.execute(
            "SELECT * FROM memories WHERE id = ?",
            (result["memory_id"],)
        ).fetchone()

        assert memory is not None

        assert memory["object"] == "3.11"

        assert memory["content"] == AI_INPUT

        assert memory["source"] == "Verified server report"

    finally:

        conn.close()

    events = get_memory_events()

    assert len(events) == 1

    assert events[0]["action"] == "CREATE"

    assert events[0]["new_memory_id"] == result["memory_id"]


# 13. Confirmation failure handling.

def test_confirmation_failure(
    ai_mocks,
    monkeypatch
):

    preview = create_preview()

    token = preview["confirmation_token"]

    failing_engine = Mock(
        side_effect=RuntimeError(
            "Database storage failed."
        )
    )

    monkeypatch.setattr(
        ingestion,
        "process_memory",
        failing_engine
    )

    with pytest.raises(RuntimeError):

        ingestion.confirm_hybrid_memory(token)

    assert database.get_all_memories() == []

    # Failed confirmation cannot reuse the consumed token.

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(token)

    failing_engine.assert_called_once()
