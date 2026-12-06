
import pytest

from core.decision_engine import make_decision


@pytest.fixture
def existing_memory():

    return {
        "subject": "Server A",
        "predicate": "python version",
        "object": "3.12",
        "content": "Server A uses Python 3.12.",
        "source": "Deployment log",
        "confidence": 0.95,
        "context": "general",
        "valid_from": "2026-12-05"
    }


def make_update(
    confidence=1.0,
    is_update=True,
    valid_from="2026-12-05"
):

    return {
        "subject": "Server A",
        "predicate": "python version",
        "object": "3.13",
        "content": "Server A migrated to Python 3.13.",
        "source": "Deployment log",
        "confidence": confidence,
        "context": "general",
        "valid_from": valid_from,
        "is_update": is_update
    }


NLI_RESULT = {
    "relationship": "contradiction",
    "confidence": 0.99
}


def test_same_day_trusted_update(existing_memory):

    result = make_decision(
        existing_memory,
        make_update(),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REPLACE"


def test_same_day_equal_confidence(existing_memory):

    result = make_decision(
        existing_memory,
        make_update(confidence=0.95),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REJECT"


def test_same_day_lower_confidence(existing_memory):

    result = make_decision(
        existing_memory,
        make_update(confidence=0.90),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REJECT"


def test_same_day_untrusted_update(existing_memory):

    existing_memory["confidence"] = 0.50

    result = make_decision(
        existing_memory,
        make_update(confidence=0.70),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REJECT"


def test_same_day_without_explicit_update(existing_memory):

    result = make_decision(
        existing_memory,
        make_update(is_update=False),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REJECT"


def test_older_update_cannot_replace(existing_memory):

    result = make_decision(
        existing_memory,
        make_update(valid_from="2026-12-04"),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "COEXIST"


def test_newer_trusted_update(existing_memory):

    result = make_decision(
        existing_memory,
        make_update(
            confidence=0.95,
            valid_from="2026-12-06"
        ),
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REPLACE"


def test_same_day_supporting_fact(existing_memory):

    new_memory = make_update()

    new_memory["object"] = "3.12"

    new_memory["content"] = (
        "Server A uses Python 3.12."
    )

    result = make_decision(
        existing_memory,
        new_memory,
        nli_result={
            "relationship": "entailment",
            "confidence": 0.99
        }
    )

    assert result["action"] == "MODIFY"


def test_same_day_unstructured_conflict(existing_memory):

    existing_memory["predicate"] = "description"

    new_memory = make_update()

    new_memory["predicate"] = "description"

    result = make_decision(
        existing_memory,
        new_memory,
        nli_result=NLI_RESULT
    )

    assert result["action"] == "REJECT"
