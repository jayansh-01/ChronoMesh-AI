
import pytest

from core import retrieval


MEMORIES = [
    {
        "id": 1,
        "subject": "Server Atlas",
        "content": "Server Atlas uses Python 3.11.",
        "confidence": 0.90
    },
    {
        "id": 2,
        "subject": "Server Atlas Backup",
        "content": "Server Atlas Backup uses Python 3.12.",
        "confidence": 0.95
    },
    {
        "id": 3,
        "subject": "Project Orion",
        "content": "Project Orion is completed.",
        "confidence": 0.90
    },
    {
        "id": 4,
        "subject": "Database Mercury",
        "content": "Database Mercury runs PostgreSQL 16.",
        "confidence": 0.95
    }
]


# =========================================================
# SECTION 1: EXPLICIT ENTITY EXTRACTION
# =========================================================

@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Which Python version does Server Unknown use?",
            "server unknown"
        ),
        (
            "Which Python version does Server Atlas use?",
            "server atlas"
        ),
        (
            "Which Python version does Server Atlas Backup run?",
            "server atlas backup"
        ),
        (
            "What is the status of Project Orion?",
            "project orion"
        ),
        (
            "What is the status of Project Unknown?",
            "project unknown"
        ),
        (
            "Which database version does Database Mercury use?",
            "database mercury"
        ),
        (
            "Which Python version is running on Server Atlas?",
            "server atlas"
        ),
        (
            "What OS is installed on Server Unknown?",
            "server unknown"
        ),
        (
            "WHICH PYTHON VERSION DOES SERVER ATLAS USE?",
            "server atlas"
        ),
        (
            "Which Python version does Server   Atlas use?",
            "server atlas"
        ),
        (
            "Show information about Python.",
            None
        ),
        (
            "What is the weather forecast?",
            None
        ),
        (
            "Compare Server Atlas and Server Atlas Backup.",
            None
        ),
        (
            "Which Python version does Server Atlas and Server Birch use?",
            None
        ),
        (
            "Where does Arun Sharma live?",
            None
        ),
        (
            "What is the meaning of server configuration?",
            None
        )
    ]
)
def test_explicit_entity_extraction(
    query,
    expected
):

    assert (
        retrieval.extract_explicit_query_entity(query)
        == expected
    )


# =========================================================
# SECTION 2: UNKNOWN ENTITY CLASSIFICATION
# =========================================================

@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Which Python version does Server Unknown use?",
            True
        ),
        (
            "Which Python version does Server Atlas use?",
            False
        ),
        (
            "Which Python version does Server Atlas Backup use?",
            False
        ),
        (
            "Which Python version does Server Atlas Replica use?",
            True
        ),
        (
            "What is the status of Project Unknown?",
            True
        ),
        (
            "What is the status of Project Orion?",
            False
        ),
        (
            "Which database version does Database Unknown use?",
            True
        ),
        (
            "Which database version does Database Mercury use?",
            False
        ),
        (
            "Show information about Python.",
            False
        ),
        (
            "Compare Server Atlas and Server Atlas Backup.",
            False
        )
    ]
)
def test_unknown_entity_detection(
    query,
    expected
):

    assert (
        retrieval.has_unknown_explicit_entity(
            query,
            MEMORIES
        )
        is expected
    )


# =========================================================
# SECTION 3: RETRIEVAL INTEGRATION
# =========================================================

@pytest.fixture
def mock_retrieval(monkeypatch):

    calls = []

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        lambda **kwargs: MEMORIES
    )

    def mock_embedding(text):

        calls.append(text)

        return [1.0, 0.0]

    monkeypatch.setattr(
        retrieval,
        "generate_embedding",
        mock_embedding
    )

    monkeypatch.setattr(
        retrieval,
        "cosine_similarity",
        lambda first, second: 0.90
    )

    return calls


def test_unknown_entity_returns_empty(
    mock_retrieval
):

    results = retrieval.semantic_search(
        "Which Python version does Server Unknown use?"
    )

    assert results == []


def test_unknown_entity_skips_embeddings(
    mock_retrieval
):

    retrieval.semantic_search(
        "Which Python version does Server Unknown use?"
    )

    assert mock_retrieval == []


def test_known_entity_retrieval(
    mock_retrieval
):

    results = retrieval.semantic_search(
        "Which Python version does Server Atlas use?"
    )

    assert results

    assert results[0]["id"] == 1

    assert results[0]["entity_match"] == 1


def test_specific_entity_retrieval(
    mock_retrieval
):

    results = retrieval.semantic_search(
        "Which Python version does Server Atlas Backup use?"
    )

    assert results

    assert results[0]["id"] == 2

    assert results[0]["matched_entities"] == [
        "server atlas backup"
    ]


def test_general_semantic_search_preserved(
    mock_retrieval
):

    results = retrieval.semantic_search(
        "Show information about Python."
    )

    assert results

    assert mock_retrieval

    assert (
        results[0]["ranking_mode"]
        == "SEMANTIC"
    )


def test_multiple_entity_search_preserved(
    mock_retrieval
):

    results = retrieval.semantic_search(
        "Compare Server Atlas and Server Atlas Backup."
    )

    assert results

    assert set(
        results[0]["matched_entities"]
    ) == {
        "server atlas",
        "server atlas backup"
    }


def test_unknown_project_abstention(
    mock_retrieval
):

    assert retrieval.semantic_search(
        "What is the status of Project Unknown?"
    ) == []


def test_unknown_database_abstention(
    mock_retrieval
):

    assert retrieval.semantic_search(
        "Which database version does Database Unknown use?"
    ) == []


def test_unknown_extended_entity(
    mock_retrieval
):

    assert retrieval.semantic_search(
        "Which Python version does Server Atlas Replica use?"
    ) == []


def test_explicit_subject_filter_precedence(
    mock_retrieval,
    monkeypatch
):

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        lambda **kwargs: [MEMORIES[0]]
    )

    results = retrieval.semantic_search(
        "Which Python version does Server Unknown use?",
        subject="Server Atlas"
    )

    assert results

    assert results[0]["id"] == 1


def test_no_valid_memories(
    monkeypatch
):

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        lambda **kwargs: []
    )

    assert retrieval.semantic_search(
        "Which Python version does Server Atlas use?"
    ) == []


def test_entity_unavailable_in_context(
    mock_retrieval,
    monkeypatch
):

    monkeypatch.setattr(
        retrieval,
        "get_valid_memories",
        lambda **kwargs: [MEMORIES[1]]
    )

    results = retrieval.semantic_search(
        "Which Python version does Server Atlas use?",
        context="testing"
    )

    assert results == []
