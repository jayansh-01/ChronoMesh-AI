
from datetime import date

import pytest

import core.semantic_validator as validator


REFERENCE_DATE = date(2026, 12, 5)


def nli_result(
    relationship="entailment",
    entailment=0.98,
    contradiction=0.01,
    neutral=0.01
):
    """Create a simulated NLI model response."""

    probabilities = {
        "entailment": entailment,
        "contradiction": contradiction,
        "neutral": neutral
    }

    return {
        "relationship": relationship,
        "confidence": probabilities[relationship],
        "probabilities": probabilities
    }


@pytest.fixture
def strict_nli(monkeypatch):
    """Simulate successful bidirectional entailment."""

    monkeypatch.setattr(
        validator,
        "detect_relationship",
        lambda *args: nli_result()
    )


def mock_nli_sequence(monkeypatch, responses):
    """Return different forward and reverse predictions."""

    sequence = iter(responses)

    monkeypatch.setattr(
        validator,
        "detect_relationship",
        lambda *args: next(sequence)
    )


def validate(original, candidate):
    """Use a fixed date for reproducible tests."""

    return validator.validate_semantic_consistency(
        original,
        candidate,
        reference_date=REFERENCE_DATE
    )


# 1. Strict semantic validation

@pytest.mark.parametrize("original, candidate", [
    (
        "Python 3.11 is installed on Server B.",
        "Server B uses Python 3.11."
    ),
    (
        "Delhi is the city where Rahul resides.",
        "Rahul lives in Delhi."
    ),
    (
        "The programming language preferred by Ananya is Java.",
        "Ananya prefers Java."
    )
])
def test_strict_validation(
    strict_nli,
    original,
    candidate
):
    result = validate(original, candidate)

    assert result["valid"] is True
    assert result["validation_level"] == "STRICT"
    assert result["warnings"] == []
    assert result["semantic_confidence"] == pytest.approx(
        0.98
    )


# 2. Supported semantic validation

def test_supported_validation(monkeypatch):

    mock_nli_sequence(monkeypatch, [
        nli_result(),
        nli_result(
            relationship="neutral",
            entailment=0.04,
            contradiction=0.01,
            neutral=0.95
        )
    ])

    result = validate(
        "Application Delta relies on PostgreSQL for data storage.",
        "Application Delta uses PostgreSQL."
    )

    assert result["valid"] is True
    assert result["validation_level"] == "SUPPORTED"
    assert result["requires_confirmation"] is True
    assert result["warnings"]


def test_supported_confidence(monkeypatch):

    mock_nli_sequence(monkeypatch, [
        nli_result(
            entailment=0.95,
            contradiction=0.01,
            neutral=0.04
        ),
        nli_result(
            relationship="neutral",
            entailment=0.03,
            contradiction=0.02,
            neutral=0.95
        )
    ])

    result = validate(
        "Application Delta relies on PostgreSQL for data storage.",
        "Application Delta uses PostgreSQL."
    )

    assert result["validation_level"] == "SUPPORTED"

    assert result["semantic_confidence"] == pytest.approx(
        0.03
    )

    assert result["support_confidence"] == pytest.approx(
        0.95
    )


# 3. NLI-based rejection

def test_forward_contradiction(monkeypatch):

    mock_nli_sequence(monkeypatch, [
        nli_result(
            relationship="contradiction",
            entailment=0.01,
            contradiction=0.98,
            neutral=0.01
        )
    ])

    result = validate(
        "Python 3.11 is installed on Server B.",
        "Server B uses Python 3.11."
    )

    assert result["valid"] is False
    assert result["validation_level"] == "REJECTED"


def test_forward_neutral(monkeypatch):

    mock_nli_sequence(monkeypatch, [
        nli_result(
            relationship="neutral",
            entailment=0.10,
            contradiction=0.05,
            neutral=0.85
        )
    ])

    result = validate(
        "Python 3.11 is installed on Server B.",
        "Server B uses Python 3.11."
    )

    assert result["valid"] is False


def test_reverse_contradiction(monkeypatch):

    mock_nli_sequence(monkeypatch, [
        nli_result(),
        nli_result(
            relationship="contradiction",
            entailment=0.01,
            contradiction=0.98,
            neutral=0.01
        )
    ])

    result = validate(
        "Python 3.11 is installed on Server B.",
        "Server B uses Python 3.11."
    )

    assert result["valid"] is False
    assert result["validation_level"] == "REJECTED"


def test_unsafe_reverse_neutral(monkeypatch):

    mock_nli_sequence(monkeypatch, [
        nli_result(),
        nli_result(
            relationship="neutral",
            entailment=0.10,
            contradiction=0.20,
            neutral=0.70
        )
    ])

    result = validate(
        "Python 3.11 is installed on Server B.",
        "Server B uses Python 3.11."
    )

    assert result["valid"] is False
    assert result["validation_level"] == "REJECTED"


# 4. Subject and value preservation

@pytest.mark.parametrize("original, candidate, check", [
    (
        "Server B uses Python 3.11.",
        "Server C uses Python 3.11.",
        "subject"
    ),
    (
        "Server B uses Python 3.11.",
        "Server B uses Python 3.12.",
        "object_value"
    ),
    (
        "Rahul lives in Delhi.",
        "Rahul lives in Mumbai.",
        "object_value"
    ),
    (
        "Server B has 32 GB of RAM.",
        "Server B has 64 GB of RAM.",
        "object_value"
    )
])
def test_entity_value_preservation(
    strict_nli,
    original,
    candidate,
    check
):
    result = validate(original, candidate)

    assert result["valid"] is False
    assert result["checks"][check] is False


# 5. Temporal consistency

def test_preserved_date(strict_nli):

    result = validate(
        "Server A uses Python 3.12 yesterday.",
        "Server A uses Python 3.12 on 2026-12-04."
    )

    assert result["valid"] is True
    assert result["fact"]["valid_from"] == "2026-12-04"


@pytest.mark.parametrize("original, candidate", [
    (
        "Server A uses Python 3.12 yesterday.",
        "Server A uses Python 3.12 today."
    ),
    (
        "Server A uses Python 3.12 yesterday.",
        "Server A uses Python 3.12."
    ),
    (
        "Server A uses Python 3.12.",
        "Server A uses Python 3.12 on 2026-12-05."
    )
])
def test_temporal_inconsistency(
    strict_nli,
    original,
    candidate
):
    result = validate(original, candidate)

    assert result["valid"] is False
    assert result["checks"]["temporal"] is False


# 6. Context consistency

def test_preserved_context(strict_nli):

    result = validate(
        "In production, Server A uses Python 3.12.",
        "Server A uses Python 3.12 in production."
    )

    assert result["valid"] is True
    assert result["fact"]["context"] == "production"


@pytest.mark.parametrize("original, candidate", [
    (
        "Server A uses Python 3.12 in production.",
        "Server A uses Python 3.12 in testing."
    ),
    (
        "Server A uses Python 3.12.",
        "Server A uses Python 3.12 in production."
    )
])
def test_context_inconsistency(
    strict_nli,
    original,
    candidate
):
    result = validate(original, candidate)

    assert result["valid"] is False
    assert result["checks"]["context"] is False


# 7. Update preservation

def test_preserved_update(strict_nli):

    result = validate(
        "Server A has migrated to Python 3.12.",
        "Server A migrated to Python 3.12."
    )

    assert result["valid"] is True
    assert result["fact"]["is_update"] is True


def test_removed_update(strict_nli):

    result = validate(
        "Server A migrated to Python 3.12.",
        "Server A uses Python 3.12."
    )

    assert result["valid"] is False
    assert result["checks"]["update"] is False


# 8. Unsupported statements

@pytest.mark.parametrize("original", [
    "Server A might use Python 3.12.",
    "Server A does not use Python 3.12.",
    "Does Server A use Python 3.12?",
    "Server A uses Python 3.12 and Server B uses Python 3.10."
])
def test_unsupported_statements(
    strict_nli,
    original
):
    result = validate(
        original,
        "Server A uses Python 3.12."
    )

    assert result["valid"] is False
    assert result["validation_level"] == "REJECTED"
    assert result["checks"]["structure"] is False


# 9. Evidence preservation and confirmation

def test_original_evidence(strict_nli):

    original = "Python 3.11 is installed on Server B."

    result = validate(
        original,
        "Server B uses Python 3.11."
    )

    assert result["fact"]["content"] == original
    assert result["original_text"] == original


def test_confirmation_required(strict_nli):

    result = validate(
        "Python 3.11 is installed on Server B.",
        "Server B uses Python 3.11."
    )

    assert result["requires_confirmation"] is True


def test_rejected_candidate_has_no_fact(strict_nli):

    result = validate(
        "Server B uses Python 3.11.",
        "Server B uses Python 3.12."
    )

    assert result["valid"] is False
    assert "fact" not in result


# 10. Threshold validation

@pytest.mark.parametrize("threshold", [
    -0.1,
    1.1
])
def test_invalid_threshold(threshold):

    with pytest.raises(ValueError):

        validator.validate_semantic_consistency(
            "Server B uses Python 3.11.",
            "Server B uses Python 3.11.",
            reference_date=REFERENCE_DATE,
            entailment_threshold=threshold
        )
