
import pytest

import core.retrieval as retrieval

from core.retrieval import (
    normalize_text,
    contains_entity,
    identify_query_entities,
    calculate_ranking_score,
    semantic_search
)


# ==========================================
# ENTITY NORMALIZATION AND MATCHING
# ==========================================


# Test 1
def test_normalize_text():

    assert normalize_text(
        "  SERVER   A  "
    ) == "server a"


# Test 2
def test_exact_entity_match():

    assert contains_entity(
        "What Python version does Server A use?",
        "Server A"
    ) is True


# Test 3
def test_case_insensitive_matching():

    assert contains_entity(
        "What does SERVER A use?",
        "server a"
    ) is True


# Test 4
def test_extra_whitespace():

    assert contains_entity(
        "What does Server    A use?",
        "Server A"
    ) is True


# Test 5
def test_partial_entity_rejected():

    assert contains_entity(
        "What does Server AB use?",
        "Server A"
    ) is False


# Test 6
def test_entity_prefix_rejected():

    assert contains_entity(
        "What does MyServer A use?",
        "Server A"
    ) is False


# Test 7
def test_entity_with_punctuation():

    assert contains_entity(
        "Tell me about Server A.",
        "Server A"
    ) is True


# Test 8
def test_empty_entity():

    assert contains_entity(
        "What Python version is installed?",
        ""
    ) is False


# Test 9
def test_unknown_entity():

    assert contains_entity(
        "What does Server Z use?",
        "Server A"
    ) is False


# ==========================================
# ENTITY IDENTIFICATION
# ==========================================


# Test 10
def test_identify_single_entity():

    memories = [
        {"subject": "Server A"},
        {"subject": "Server B"},
        {"subject": "Server X"}
    ]

    result = identify_query_entities(
        "What does Server A use?",
        memories
    )

    assert result == {"server a"}


# Test 11
def test_identify_multiple_entities():

    memories = [
        {"subject": "Server A"},
        {"subject": "Server B"},
        {"subject": "Server X"}
    ]

    result = identify_query_entities(
        "Compare Server A and Server B.",
        memories
    )

    assert result == {
        "server a",
        "server b"
    }


# Test 12
def test_identify_no_entities():

    memories = [
        {"subject": "Server A"},
        {"subject": "Server B"}
    ]

    result = identify_query_entities(
        "Which servers use Python?",
        memories
    )

    assert result == set()


# Test 13
def test_duplicate_entities():

    memories = [
        {"subject": "Server A"},
        {"subject": "SERVER A"},
        {"subject": "Server A"}
    ]

    result = identify_query_entities(
        "Tell me about Server A.",
        memories
    )

    assert result == {"server a"}


# Test 14
def test_empty_memory_collection():

    result = identify_query_entities(
        "Tell me about Server A.",
        []
    )

    assert result == set()


# ==========================================
# RANKING FORMULAS
# ==========================================


# Test 15
def test_entity_aware_ranking_formula():

    score = calculate_ranking_score(
        similarity=0.70,
        confidence=0.90,
        entity_match=1,
        entity_aware=True
    )

    assert score == pytest.approx(0.80)


# Test 16
def test_nonmatching_entity_formula():

    score = calculate_ranking_score(
        similarity=0.70,
        confidence=0.90,
        entity_match=0,
        entity_aware=True
    )

    assert score == pytest.approx(0.60)


# Test 17
def test_general_ranking_formula():

    score = calculate_ranking_score(
        similarity=0.70,
        confidence=0.90,
        entity_aware=False
    )

    assert score == pytest.approx(0.74)


# Test 18
def test_matching_entity_receives_bonus():

    matching = calculate_ranking_score(
        similarity=0.70,
        confidence=0.90,
        entity_match=1,
        entity_aware=True
    )

    nonmatching = calculate_ranking_score(
        similarity=0.70,
        confidence=0.90,
        entity_match=0,
        entity_aware=True
    )

    assert matching > nonmatching

    assert matching - nonmatching == pytest.approx(
        0.20
    )


# ==========================================
# MOCKED RETRIEVAL FIXTURE
# ==========================================


@pytest.fixture
def mocked_retrieval(monkeypatch):

    memories = [
        {
            "id": 6,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.13",
            "content": "Server A migrated to Python 3.13.",
            "confidence": 1.0,
            "context": "general",
            "status": "active"
        },
        {
            "id": 4,
            "subject": "Server B",
            "predicate": "python version",
            "object": "3.11",
            "content": "Python 3.11 is installed on Server B.",
            "confidence": 0.95,
            "context": "general",
            "status": "active"
        },
        {
            "id": 10,
            "subject": "Server X",
            "predicate": "python version",
            "object": "3.12",
            "content": "Server X uses Python 3.12 in production.",
            "confidence": 0.95,
            "context": "production",
            "status": "active"
        }
    ]

    similarities = {
        memories[0]["content"]: 0.686,
        memories[1]["content"]: 0.760,
        memories[2]["content"]: 0.763
    }

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        lambda **kwargs: memories
    )

    monkeypatch.setattr(
        retrieval,
        "generate_embedding",
        lambda text: text
    )

    monkeypatch.setattr(
        retrieval,
        "cosine_similarity",
        lambda query, content: similarities[content]
    )

    return memories, similarities


# ==========================================
# RETRIEVAL INTEGRATION TESTS
# ==========================================


# Test 19
def test_correct_entity_ranked_first(
    mocked_retrieval
):

    results = semantic_search(
        "What Python version does Server A use?"
    )

    assert len(results) == 3

    assert results[0]["subject"] == "Server A"

    assert results[0]["id"] == 6

    assert results[0]["entity_match"] == 1

    assert results[0]["ranking_mode"] == "ENTITY_AWARE"


# Test 20
def test_general_query_preserves_ranking(
    mocked_retrieval
):

    results = semantic_search(
        "Which servers use Python?"
    )

    assert results[0]["subject"] == "Server X"

    assert all(
        item["ranking_mode"] == "SEMANTIC"
        for item in results
    )


# Test 21
def test_multiple_entity_retrieval(
    mocked_retrieval
):

    results = semantic_search(
        "Compare Server A and Server B."
    )

    matched_subjects = {
        item["subject"]
        for item in results
        if item["entity_match"] == 1
    }

    assert matched_subjects == {
        "Server A",
        "Server B"
    }

    assert {
        item["subject"]
        for item in results[:2]
    } == {
        "Server A",
        "Server B"
    }


# Test 22
def test_top_k_entity_retrieval(
    mocked_retrieval
):

    results = semantic_search(
        "What Python version does Server A use?",
        top_k=1
    )

    assert len(results) == 1

    assert results[0]["subject"] == "Server A"


# Test 23
def test_similarity_threshold_preserved(
    mocked_retrieval
):

    results = semantic_search(
        "What Python version does Server A use?",
        min_similarity=0.90
    )

    assert results == []


# Test 24
def test_entity_match_cannot_bypass_threshold(
    mocked_retrieval
):

    results = semantic_search(
        "What Python version does Server A use?",
        min_similarity=0.70
    )

    assert len(results) == 2

    assert all(
        item["subject"] != "Server A"
        for item in results
    )


# Test 25
def test_ranking_metadata(
    mocked_retrieval
):

    results = semantic_search(
        "What Python version does Server A use?"
    )

    for item in results:

        assert "entity_match" in item

        assert "matched_entities" in item

        assert "ranking_mode" in item

        assert "ranking_score" in item

        assert item["matched_entities"] == [
            "server a"
        ]

        expected_match = int(
            item["subject"] == "Server A"
        )

        assert item["entity_match"] == expected_match


# Test 26
def test_empty_retrieval(monkeypatch):

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        lambda **kwargs: []
    )

    results = semantic_search(
        "What does Server A use?"
    )

    assert results == []


# Test 27
def test_filters_forwarded_to_temporal_engine(
    monkeypatch
):

    captured = {}

    def fake_get_valid_memories(**kwargs):

        captured.update(kwargs)

        return []

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        fake_get_valid_memories
    )

    semantic_search(
        "What Python version does Server A use?",
        as_of="2026-12-05",
        context="production",
        subject="Server A",
        predicate="python version"
    )

    assert captured == {
        "as_of": "2026-12-05",
        "context": "production",
        "subject": "Server A",
        "predicate": "python version"
    }


# ==========================================
# BASELINE RANKING REGRESSION TESTS
# ==========================================


# Tests 28, 29 and 30
@pytest.mark.parametrize(
    "query, scores",
    [
        (
            "What Python version does Server A use?",
            [0.686, 0.760, 0.763]
        ),
        (
            "Which version of Python is running on Server A?",
            [0.638, 0.798, 0.691]
        ),
        (
            "Tell me about the Python installation on Server A.",
            [0.711, 0.831, 0.681]
        )
    ]
)
def test_baseline_ranking_improvement(
    mocked_retrieval,
    query,
    scores
):

    memories, similarities = mocked_retrieval

    for memory, score in zip(memories, scores):

        similarities[memory["content"]] = score

    results = semantic_search(query)

    assert len(results) == 3

    assert results[0]["subject"] == "Server A"

    assert results[0]["object"] == "3.13"

    assert results[0]["id"] == 6

    assert results[0]["entity_match"] == 1
