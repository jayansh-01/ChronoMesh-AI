
import pytest

from datetime import date

from core.fact_extractor import extract_fact


REFERENCE_DATE = date(2026, 12, 2)


def test_python_extraction():

    result = extract_fact(
        "Server Z uses Python 3.14.",
        REFERENCE_DATE
    )

    assert result["subject"] == "Server Z"
    assert result["predicate"] == "python version"
    assert result["object_value"] == "3.14"


def test_update_detection():

    result = extract_fact(
        "Server A migrated to Python 3.12.",
        REFERENCE_DATE
    )

    assert result["is_update"] is True


def test_context_extraction():

    result = extract_fact(
        "Server B uses Python 3.11 in testing.",
        REFERENCE_DATE
    )

    assert result["context"] == "testing"


def test_yesterday():

    result = extract_fact(
        "Server A migrated to Python 3.12 yesterday.",
        REFERENCE_DATE
    )

    assert result["valid_from"] == "2026-12-01"


def test_explicit_date():

    result = extract_fact(
        "Server A uses Python 3.10 on 2026-11-15.",
        REFERENCE_DATE
    )

    assert result["valid_from"] == "2026-11-15"


def test_residence():

    result = extract_fact(
        "Amit moved to Mumbai.",
        REFERENCE_DATE
    )

    assert result["predicate"] == "residence"
    assert result["object_value"] == "Mumbai"
    assert result["is_update"] is True


def test_ram_extraction():

    result = extract_fact(
        "Laptop A has 32 GB RAM.",
        REFERENCE_DATE
    )

    assert result["predicate"] == "ram capacity"
    assert result["object_value"] == "32 GB"


def test_preference():

    result = extract_fact(
        "Priya now prefers C++.",
        REFERENCE_DATE
    )

    assert result["object_value"] == "C++"
    assert result["is_update"] is True


def test_database():

    result = extract_fact(
        "Application B uses MongoDB.",
        REFERENCE_DATE
    )

    assert result["predicate"] == "database"
    assert result["object_value"] == "MongoDB"


def test_project_status():

    result = extract_fact(
        "Project Beta is now completed.",
        REFERENCE_DATE
    )

    assert result["object_value"] == "completed"
    assert result["is_update"] is True


@pytest.mark.parametrize("text", [
    "",
    "Hello, how are you?",
    "Server A might use Python 3.12.",
    "Server A does not use Python 3.12."
])
def test_unsupported_input(text):

    with pytest.raises(ValueError):

        extract_fact(text, REFERENCE_DATE)
