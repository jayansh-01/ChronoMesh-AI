
from core.decision_engine import make_decision


EXISTING = {
    "subject": "Server A",
    "predicate": "Python version",
    "object": "3.10",
    "content": "Server A uses Python 3.10.",
    "context": "production",
    "confidence": 0.95,
    "valid_from": "2026-11-01"
}


def nli(relationship, confidence):

    return {
        "relationship": relationship,
        "confidence": confidence
    }


def test_replace_memory():

    new = {
        **EXISTING,
        "object": "3.12",
        "content": "Server A migrated to Python 3.12.",
        "valid_from": "2026-12-01",
        "confidence": 0.98,
        "is_update": True
    }

    result = make_decision(
        EXISTING,
        new,
        nli("neutral", 0.5988)
    )

    assert result["action"] == "REPLACE"
    assert result["structured_conflict"] is True


def test_modify_memory():

    new = {
        **EXISTING,
        "content": "Server A runs Python 3.10.",
        "confidence": 0.97
    }

    result = make_decision(
        EXISTING,
        new,
        nli("entailment", 0.9966)
    )

    assert result["action"] == "MODIFY"


def test_coexist_memory():

    new = {
        **EXISTING,
        "predicate": "RAM capacity",
        "object": "16 GB",
        "content": "Server A has 16 GB of RAM."
    }

    result = make_decision(
        EXISTING,
        new,
        nli("neutral", 0.9984)
    )

    assert result["action"] == "COEXIST"


def test_reject_memory():

    new = {
        **EXISTING,
        "object": "3.13",
        "content": "Server A uses Python 3.13.",
        "valid_from": "2026-12-01",
        "confidence": 0.30
    }

    result = make_decision(
        EXISTING,
        new,
        nli("contradiction", 0.90)
    )

    assert result["action"] == "REJECT"


def test_different_context():

    new = {
        **EXISTING,
        "object": "3.12",
        "content": "Server A uses Python 3.12 in testing.",
        "context": "testing"
    }

    result = make_decision(
        EXISTING,
        new,
        nli("contradiction", 0.90)
    )

    assert result["action"] == "COEXIST"


def test_older_memory():

    new = {
        **EXISTING,
        "object": "3.9",
        "content": "Server A used Python 3.9.",
        "valid_from": "2026-10-01"
    }

    result = make_decision(
        EXISTING,
        new,
        nli("neutral", 0.80)
    )

    assert result["action"] == "COEXIST"
