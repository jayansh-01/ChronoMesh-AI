
from datetime import date, timedelta
from unittest.mock import Mock

import pytest

import core.hybrid_extractor as hybrid


REFERENCE_DATE = date(2026, 12, 5)

AI_INPUT = "Python 3.11 is installed on Server B."

AI_CANDIDATE = "Server B uses Python 3.11."


def make_validation(level="STRICT"):
    """Create a simulated successful validation result."""

    return {
        "valid": True,
        "validation_level": level,
        "reason": "Semantic validation successful.",
        "fact": {
            "subject": "Server B",
            "predicate": "python version",
            "object_value": "3.11",
            "content": AI_CANDIDATE,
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
    """Simulate the Ollama and semantic validation engines."""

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


# 1. Deterministic extraction

@pytest.mark.parametrize("text, predicate, value", [
    (
        "Server A uses Python 3.12.",
        "python version",
        "3.12"
    ),
    (
        "Server B has 32 GB of RAM.",
        "ram capacity",
        "32 GB"
    )
])
def test_deterministic_extraction(
    ai_mocks,
    text,
    predicate,
    value
):

    normalizer, validator = ai_mocks

    result = hybrid.extract_hybrid(
        text,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is True
    assert result["method"] == "deterministic"

    assert result["validation_level"] == "RULE_BASED"

    assert result["fact"]["predicate"] == predicate
    assert result["fact"]["object_value"] == value

    assert result["requires_confirmation"] is False

    # Simple inputs must not invoke AI.
    normalizer.assert_not_called()
    validator.assert_not_called()


# 2. Explicit update confirmation

def test_update_confirmation(ai_mocks):

    result = hybrid.extract_hybrid(
        "Server A migrated to Python 3.12 yesterday.",
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is True
    assert result["method"] == "deterministic"

    assert result["fact"]["is_update"] is True

    assert result["requires_confirmation"] is True

    assert result["fact"]["valid_from"] == "2026-12-04"

    ai_mocks[0].assert_not_called()


# 3. Unsupported input rejection

@pytest.mark.parametrize("text", [
    "",
    "Server A might use Python 3.12.",
    "Server A does not use Python 3.12.",
    "Does Server A use Python 3.12?"
])
def test_invalid_input_rejected(ai_mocks, text):

    result = hybrid.extract_hybrid(
        text,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is False
    assert result["validation_level"] == "REJECTED"

    assert result["fact"] is None

    ai_mocks[0].assert_not_called()
    ai_mocks[1].assert_not_called()


# 4. Future-dated deterministic information

def test_future_deterministic_memory(ai_mocks):

    result = hybrid.extract_hybrid(
        "Server A uses Python 3.12 tomorrow.",
        reference_date=date.today()
    )

    assert result["success"] is False

    assert result["method"] == "deterministic"

    assert "Future-dated" in result["reason"]

    ai_mocks[0].assert_not_called()


# 5. Disabled AI fallback

def test_ai_disabled(ai_mocks):

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE,
        allow_ai=False
    )

    assert result["success"] is False

    assert result["method"] == "deterministic"

    ai_mocks[0].assert_not_called()
    ai_mocks[1].assert_not_called()


# 6. Successful AI-assisted extraction

@pytest.mark.parametrize("level", [
    "STRICT",
    "SUPPORTED"
])
def test_ai_extraction(ai_mocks, level):

    normalizer, validator = ai_mocks

    validator.return_value = make_validation(level)

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is True
    assert result["method"] == "ai"

    assert result["validation_level"] == level

    assert result["fact"]["subject"] == "Server B"
    assert result["fact"]["object_value"] == "3.11"

    # AI candidates always require confirmation.
    assert result["requires_confirmation"] is True

    if level == "SUPPORTED":

        assert result["warnings"]

    else:

        assert result["warnings"] == []

    normalizer.assert_called_once_with(AI_INPUT)

    validator.assert_called_once()


# 7. Semantic rejection

def test_semantic_rejection(ai_mocks):

    normalizer, validator = ai_mocks

    normalizer.return_value = (
        "Server B uses Python 3.12."
    )

    validator.return_value = {
        "valid": False,
        "validation_level": "REJECTED",
        "reason": "AI changed the object value.",
        "checks": {
            "object_value": False
        }
    }

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is False
    assert result["method"] == "ai"

    assert result["fact"] is None

    assert result["validation_level"] == "REJECTED"

    assert "object value" in result["reason"]


# 8. Ollama failure handling

@pytest.mark.parametrize("error", [
    RuntimeError("Ollama connection failed."),
    ValueError("Invalid structured response from Ollama.")
])
def test_ollama_failure(ai_mocks, error):

    normalizer, validator = ai_mocks

    normalizer.side_effect = error

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is False

    assert result["method"] == "ai"
    assert result["fact"] is None

    assert result["reason"] == str(error)

    validator.assert_not_called()


# 9. Semantic validator failure handling

@pytest.mark.parametrize("error", [
    RuntimeError("NLI model unavailable."),
    ValueError("Invalid semantic candidate.")
])
def test_validator_failure(ai_mocks, error):

    ai_mocks[1].side_effect = error

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is False
    assert result["method"] == "ai"

    assert result["fact"] is None

    assert result["reason"] == str(error)


# 10. Future-dated AI information

def test_future_ai_memory(ai_mocks):

    validation = make_validation()

    future_date = date.today() + timedelta(days=1)

    validation["fact"]["valid_from"] = (
        future_date.isoformat()
    )

    ai_mocks[1].return_value = validation

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is False
    assert result["method"] == "ai"

    assert "Future-dated" in result["reason"]

    assert result["fact"] is None


# 11. Original evidence preservation

def test_original_evidence(ai_mocks):

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is True

    assert result["original_text"] == AI_INPUT

    assert result["normalized_text"] == AI_CANDIDATE

    assert result["fact"]["content"] == AI_INPUT

    # Do not mutate the validator's original fact.
    assert (
        ai_mocks[1].return_value["fact"]["content"]
        == AI_CANDIDATE
    )


# 12. Invalid deterministic errors must not trigger AI

def test_invalid_extraction_error(
    ai_mocks,
    monkeypatch
):

    extractor = Mock(
        side_effect=ValueError("Invalid date.")
    )

    monkeypatch.setattr(
        hybrid,
        "extract_fact",
        extractor
    )

    result = hybrid.extract_hybrid(
        "Server A uses Python 3.12.",
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is False

    assert result["method"] == "deterministic"

    assert result["reason"] == "Invalid date."

    ai_mocks[0].assert_not_called()


# 13. Reference date preservation

def test_reference_date_preservation(ai_mocks):

    result = hybrid.extract_hybrid(
        AI_INPUT,
        reference_date=REFERENCE_DATE
    )

    assert result["success"] is True

    ai_mocks[1].assert_called_once_with(
        original_text=AI_INPUT,
        candidate_text=AI_CANDIDATE,
        reference_date=REFERENCE_DATE
    )

    assert (
        result["fact"]["valid_from"]
        == REFERENCE_DATE.isoformat()
    )
