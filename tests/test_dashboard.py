
import pytest

from frontend.dashboard import (
    calculate_statistics,
    filter_memories
)


@pytest.fixture
def sample_memories():

    return [
        {
            "id": 1,
            "subject": "Server A",
            "source": "Deployment log",
            "status": "historical",
            "confidence": 0.80
        },
        {
            "id": 2,
            "subject": "Server A",
            "source": "Deployment log",
            "status": "active",
            "confidence": 0.90
        },
        {
            "id": 3,
            "subject": "Server B",
            "source": "System report",
            "status": "conflicting",
            "confidence": 0.40
        }
    ]


def test_empty_database_statistics():

    result = calculate_statistics([])

    assert result["total"] == 0
    assert result["active"] == 0
    assert result["historical"] == 0
    assert result["conflicting"] == 0
    assert result["rejected"] == 0
    assert result["average_confidence"] == 0
    assert result["unique_subjects"] == 0
    assert result["unique_sources"] == 0


def test_status_statistics(sample_memories):

    result = calculate_statistics(
        sample_memories
    )

    assert result["total"] == 3
    assert result["active"] == 1
    assert result["historical"] == 1
    assert result["conflicting"] == 1
    assert result["rejected"] == 0


def test_average_confidence(sample_memories):

    result = calculate_statistics(
        sample_memories
    )

    expected = (0.80 + 0.90 + 0.40) / 3

    assert result["average_confidence"] == (
        pytest.approx(expected)
    )


def test_unique_entities_and_sources(
    sample_memories
):

    result = calculate_statistics(
        sample_memories
    )

    assert result["unique_subjects"] == 2
    assert result["unique_sources"] == 2


@pytest.mark.parametrize(
    "status, expected_count",
    [
        ("All", 3),
        ("Active", 1),
        ("Historical", 1),
        ("Conflicting", 1),
        ("Rejected", 0)
    ]
)
def test_status_filter(
    sample_memories,
    status,
    expected_count
):

    result = filter_memories(
        sample_memories,
        status
    )

    assert len(result) == expected_count

    if status != "All":

        assert all(
            memory["status"] == status.lower()
            for memory in result
        )
