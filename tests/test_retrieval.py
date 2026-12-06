
import pytest

from backend import database
from core.retrieval import semantic_search


QUERY = "Which Python version is running on Server A?"


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "retrieval_test.db"
    )

    database.initialize_database()

    records = [
        ("3.10", "production", "historical",
         "2026-11-01", "2026-12-01", 0.97),

        ("3.12", "production", "active",
         "2026-12-01", None, 0.98),

        ("3.13", "production", "conflicting",
         "2026-12-01", None, 0.30),

        ("3.11", "testing", "active",
         "2026-11-01", None, 0.95)
    ]

    for version, context, status, start, end, confidence in records:

        database.add_memory(
            subject="Server A",
            predicate="Python version",
            object_value=version,
            content=f"Server A uses Python {version}.",
            source="Synthetic test dataset",
            confidence=confidence,
            context=context,
            valid_from=start,
            valid_to=end,
            status=status
        )


def test_current_semantic_search(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-12-02",
        context="production"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.12"


def test_historical_semantic_search(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-11-15",
        context="production"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.10"


def test_context_aware_search(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-12-02",
        context="testing"
    )

    assert len(results) == 1
    assert results[0]["object"] == "3.11"


def test_conflict_exclusion(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-12-02",
        min_similarity=-1
    )

    versions = {m["object"] for m in results}

    assert versions == {"3.12", "3.11"}
    assert "3.13" not in versions


def test_unrelated_query(test_db):

    results = semantic_search(
        "How do I bake a chocolate cake?",
        as_of="2026-12-02",
        min_similarity=0.30
    )

    assert results == []


def test_no_valid_memory(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-10-01"
    )

    assert results == []


def test_top_k(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-12-02",
        top_k=1
    )

    assert len(results) == 1


def test_empty_query(test_db):

    with pytest.raises(ValueError):
        semantic_search("")


def test_ranking_score(test_db):

    results = semantic_search(
        QUERY,
        as_of="2026-12-02"
    )

    assert len(results) == 2

    for memory in results:

        assert memory["ranking_mode"] == "ENTITY_AWARE"

        assert memory["entity_match"] in (0, 1)

        expected = (
            0.60 * memory["similarity"]
            + 0.20 * memory["confidence"]
            + 0.20 * memory["entity_match"]
        )

        assert memory["ranking_score"] == pytest.approx(
            expected
        )

def test_general_query_ranking_score(test_db):

    results = semantic_search(
        "Python version",
        as_of="2026-12-02",
        min_similarity=-1.0
    )

    assert len(results) > 0

    for memory in results:

        assert memory["ranking_mode"] == "SEMANTIC"

        assert memory["entity_match"] == 0

        assert memory["matched_entities"] == []

        expected = (
            0.80 * memory["similarity"]
            + 0.20 * memory["confidence"]
        )

        assert memory["ranking_score"] == pytest.approx(
            expected
        )