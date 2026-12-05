
from datetime import date

import pytest

from core.fact_extractor import extract_fact


REFERENCE_DATE = date(2026, 12, 5)


# 1. Equivalent sentence structures

@pytest.mark.parametrize("text", [
    "Server A uses Python 3.12.",
    "Server A is now running Python 3.12.",
    "The Python version of Server A is 3.12.",
    "Server A's Python version is 3.12.",
    "Server A has been upgraded to Python 3.12.",
    "Server A is running Python 3.12.",
    "Server A now uses Python 3.12.",
])
def test_equivalent_python_statements(text):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["subject"] == "Server A"
    assert result["predicate"] == "python version"
    assert result["object_value"] == "3.12"


# 2. Advanced update detection

@pytest.mark.parametrize("text", [
    "Server A has been upgraded to Python 3.12.",
    "Server A has migrated to Python 3.12.",
    "Server A is now running Python 3.12.",
    "Server A now uses Python 3.12.",
    "Rahul has relocated to Delhi.",
    "Project Alpha has been completed.",
])
def test_advanced_update_detection(text):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["is_update"] is True


# 3. Ordinary facts should not be updates

@pytest.mark.parametrize("text", [
    "Server A uses Python 3.12.",
    "Server B has 16 GB of RAM.",
    "Ananya's preferred language is Java.",
])
def test_non_update_statements(text):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["is_update"] is False


# 4. Advanced date extraction

@pytest.mark.parametrize("text, expected_date", [
    (
        "Yesterday, Server A uses Python 3.12.",
        "2026-12-04"
    ),
    (
        "Server A uses Python 3.12 yesterday.",
        "2026-12-04"
    ),
    (
        "On 2026-11-15, Server A uses Python 3.12.",
        "2026-11-15"
    ),
    (
        "Server A uses Python 3.12 on 2026-11-15.",
        "2026-11-15"
    ),
    (
        "Server A uses Python 3.12 3 days ago.",
        "2026-12-02"
    ),
    (
        "Today, Server A uses Python 3.12.",
        "2026-12-05"
    ),
])
def test_advanced_date_extraction(text, expected_date):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["valid_from"] == expected_date

    assert result["subject"] == "Server A"


# 5. Advanced context extraction

@pytest.mark.parametrize("text, expected_context", [
    (
        "In production, Server A runs Python 3.12.",
        "production"
    ),
    (
        "Server A runs Python 3.12 in testing.",
        "testing"
    ),
    (
        "In staging, Server A runs Python 3.12.",
        "staging"
    ),
    (
        "Server A runs Python 3.12 in development.",
        "development"
    ),
])
def test_advanced_context_extraction(
    text,
    expected_context
):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["context"] == expected_context

    assert result["subject"] == "Server A"


# 6. Combined temporal and contextual information

def test_combined_date_and_context():

    result = extract_fact(
        "Server A migrated to Python 3.12 "
        "in production yesterday.",
        REFERENCE_DATE
    )

    assert result["subject"] == "Server A"
    assert result["object_value"] == "3.12"
    assert result["context"] == "production"
    assert result["valid_from"] == "2026-12-04"
    assert result["is_update"] is True


def test_context_after_date():

    result = extract_fact(
        "Server A uses Python 3.12 "
        "yesterday in testing.",
        REFERENCE_DATE
    )

    assert result["context"] == "testing"
    assert result["valid_from"] == "2026-12-04"


# 7. RAM value normalization

@pytest.mark.parametrize("text, expected_value", [
    ("Server B has 32GB of RAM.", "32 GB"),
    ("Server B has 16 gb of RAM.", "16 GB"),
    ("Server B has 512mb RAM.", "512 MB"),
    ("Server B has 1.5TB of RAM.", "1.5 TB"),
])
def test_ram_normalization(text, expected_value):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["predicate"] == "ram capacity"
    assert result["object_value"] == expected_value


# 8. Database normalization

@pytest.mark.parametrize("text, expected_value", [
    ("Application A uses redis.", "Redis"),
    ("Application A uses mariadb.", "MariaDB"),
    ("Application A uses mysql.", "MySQL"),
    ("Application A uses postgresql.", "PostgreSQL"),
    ("Application A uses mongodb.", "MongoDB"),
    ("Application A uses sqlite.", "SQLite"),
])
def test_database_normalization(text, expected_value):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["predicate"] == "database"
    assert result["object_value"] == expected_value


# 9. Expanded operating systems

@pytest.mark.parametrize("text, expected_value", [
    ("Server A runs Fedora.", "Fedora"),
    ("Server A runs CentOS.", "CentOS"),
    ("Server A runs Ubuntu 24.04.", "Ubuntu 24.04"),
])
def test_expanded_operating_systems(
    text,
    expected_value
):

    result = extract_fact(text, REFERENCE_DATE)

    assert result["predicate"] == "operating system"
    assert result["object_value"] == expected_value


# 10. Expanded project statuses

@pytest.mark.parametrize("status", [
    "completed",
    "pending",
    "in progress",
    "cancelled",
    "paused",
    "failed",
    "active",
    "on hold"
])
def test_expanded_project_status(status):

    result = extract_fact(
        f"The status of Project Alpha is {status}.",
        REFERENCE_DATE
    )

    assert result["subject"] == "Project Alpha"
    assert result["predicate"] == "project status"
    assert result["object_value"] == status


# 11. Uncertain information

@pytest.mark.parametrize("text", [
    "Server A might use Python 3.12.",
    "Server A may use Python 3.12.",
    "Server A probably uses Python 3.12.",
    "Server A reportedly uses Python 3.12.",
    "Server A could use Python 3.12.",
    "Server A will use Python 3.12.",
])
def test_uncertain_information(text):

    with pytest.raises(ValueError):

        extract_fact(text, REFERENCE_DATE)


# 12. Negated information

@pytest.mark.parametrize("text", [
    "Server A does not use Python 3.12.",
    "Server A doesn't use Python 3.12.",
    "Server A never uses Python 3.12.",
    "Server A no longer uses Python 3.12.",
    "Server A isn't running Python 3.12.",
])
def test_negated_information(text):

    with pytest.raises(ValueError):

        extract_fact(text, REFERENCE_DATE)


# 13. Compound and ambiguous statements

@pytest.mark.parametrize("text", [
    "Server A uses Python 3.12 and Server B uses Python 3.10.",
    "Server A uses Python 3.12 or Python 3.11.",
    "Does Server A use Python 3.12?",
    "Server A uses Python 3.12; Server B uses Python 3.10.",
])
def test_ambiguous_information(text):

    with pytest.raises(ValueError):

        extract_fact(text, REFERENCE_DATE)


# 14. Conflicting contexts

def test_conflicting_contexts():

    with pytest.raises(ValueError):

        extract_fact(
            "In production, Server A uses Python 3.12 in testing.",
            REFERENCE_DATE
        )


# 15. Original evidence preservation

def test_original_content_preserved():

    text = "Server A's Python version is 3.12."

    result = extract_fact(text, REFERENCE_DATE)

    assert result["content"] == text


# 16. Invalid temporal information

def test_invalid_calendar_date():

    with pytest.raises(ValueError):

        extract_fact(
            "Server A uses Python 3.12 on 2026-02-30.",
            REFERENCE_DATE
        )


# 17. Unicode apostrophe normalization

def test_unicode_apostrophe():

    result = extract_fact(
        "Server A’s Python version is 3.12.",
        REFERENCE_DATE
    )

    assert result["subject"] == "Server A"
    assert result["predicate"] == "python version"
    assert result["object_value"] == "3.12"
