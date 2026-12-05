
import pytest

from core.conflict_resolver import resolve_conflicts


def make_memory(memory_id, action):

    return {
        "id": memory_id,
        "content": f"Memory {memory_id}",
        "source": "Test source",
        "confidence": 0.90,
        "expected_action": action
    }


def mock_decision(existing, new):

    return {
        "action": existing["expected_action"],
        "reason": "Test decision"
    }


def resolve(memories):

    return resolve_conflicts(
        memories,
        {"content": "New information"},
        decision_function=mock_decision
    )


def test_no_existing_memories():

    result = resolve([])

    assert result["action"] == "CREATE"
    assert result["evaluated_count"] == 0


def test_single_memory():

    result = resolve([
        make_memory(1, "REPLACE")
    ])

    assert result["action"] == "REPLACE"
    assert result["replacement_ids"] == [1]


def test_multiple_replacements():

    result = resolve([
        make_memory(1, "REPLACE"),
        make_memory(2, "REPLACE"),
        make_memory(3, "REPLACE")
    ])

    assert result["action"] == "REPLACE"
    assert result["replacement_ids"] == [1, 2, 3]
    assert result["evaluated_count"] == 3


def test_multiple_supporting_memories():

    result = resolve([
        make_memory(1, "MODIFY"),
        make_memory(2, "MODIFY")
    ])

    assert result["action"] == "MODIFY"
    assert result["supporting_ids"] == [1, 2]


def test_coexisting_memories():

    result = resolve([
        make_memory(1, "COEXIST"),
        make_memory(2, "COEXIST")
    ])

    assert result["action"] == "COEXIST"
    assert result["coexisting_ids"] == [1, 2]


def test_conflicting_memory():

    result = resolve([
        make_memory(1, "REPLACE"),
        make_memory(2, "REJECT")
    ])

    assert result["action"] == "REJECT"
    assert result["requires_review"] is True
    assert result["conflicting_ids"] == [2]


def test_mixed_decisions():

    result = resolve([
        make_memory(1, "MODIFY"),
        make_memory(2, "REPLACE")
    ])

    assert result["action"] == "REJECT"
    assert result["requires_review"] is True


def test_rejected_replacements_not_applied():

    result = resolve([
        make_memory(1, "REPLACE"),
        make_memory(2, "REJECT")
    ])

    assert result["replacement_ids"] == []


def test_evaluation_provenance():

    result = resolve([
        make_memory(1, "MODIFY")
    ])

    evaluation = result["evaluations"][0]

    assert evaluation["memory_id"] == 1
    assert evaluation["source"] == "Test source"
    assert evaluation["confidence"] == 0.90


def test_invalid_decision_action():

    with pytest.raises(ValueError):

        resolve([
            make_memory(1, "INVALID")
        ])
