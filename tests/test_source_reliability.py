
import pytest

from core.source_reliability import (
    calculate_source_confidence
)


def test_verified_system_log():

    result = calculate_source_confidence(
        source_type="system_log",
        verified=True
    )

    assert result["confidence"] == 0.90


def test_positive_history():

    result = calculate_source_confidence(
        source_type="system_log",
        verified=True,
        correct_claims=10
    )

    assert result["confidence"] > 0.90


def test_negative_history():

    result = calculate_source_confidence(
        source_type="system_log",
        verified=True,
        incorrect_claims=10
    )

    assert result["confidence"] == 0.30


def test_unverified_source_cap():

    result = calculate_source_confidence(
        source_type="official_record",
        verified=False
    )

    assert result["confidence"] == 0.60


def test_unknown_source():

    result = calculate_source_confidence(
        source_type="random_source"
    )

    assert result["confidence"] == 0.25


def test_negative_claim_count():

    with pytest.raises(ValueError):

        calculate_source_confidence(
            correct_claims=-1
        )


def test_upper_confidence_limit():

    result = calculate_source_confidence(
        source_type="official_record",
        verified=True,
        correct_claims=10000
    )

    assert result["confidence"] <= 0.99


def test_lower_confidence_limit():

    result = calculate_source_confidence(
        source_type="unknown",
        incorrect_claims=10000
    )

    assert result["confidence"] >= 0.05


def test_unverified_history_cap():

    result = calculate_source_confidence(
        source_type="system_log",
        verified=False,
        correct_claims=100
    )

    assert result["confidence"] <= 0.60


def test_invalid_claim_type():

    with pytest.raises(ValueError):

        calculate_source_confidence(
            correct_claims=2.5
        )
