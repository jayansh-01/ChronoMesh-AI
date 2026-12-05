
import pytest

from backend import database
from core.memory_engine import process_memory

from core.dependency_engine import (
    initialize_dependencies,
    add_dependency
)


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "impact_test.db"
    )

    database.initialize_database()
    initialize_dependencies()


def create_server_memory():

    return process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.10",
        content="Server A uses Python 3.10.",
        source="Deployment log",
        confidence=0.95,
        valid_from="2026-11-01"
    )


def create_application_memory():

    return process_memory(
        subject="Application X",
        predicate="status",
        object_value="active",
        content="Application X is active.",
        source="System log",
        confidence=0.95,
        valid_from="2026-11-01"
    )


def create_service_memory():

    return process_memory(
        subject="Service Y",
        predicate="status",
        object_value="active",
        content="Service Y is active.",
        source="System log",
        confidence=0.95,
        valid_from="2026-11-01"
    )


def update_server_memory():

    return process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.12",
        content="Server A migrated to Python 3.12.",
        source="Verified deployment log",
        confidence=0.99,
        valid_from="2026-12-01",
        is_update=True
    )


def test_create_has_no_impact(test_db):

    result = create_server_memory()

    assert result["action"] == "CREATE"
    assert result["dependency_impact"] is None


def test_replacement_without_dependencies(test_db):

    server = create_server_memory()

    result = update_server_memory()

    assert result["action"] == "REPLACE"

    impact = result["dependency_impact"]

    assert impact["changed_memory_id"] == (
        server["memory_id"]
    )

    assert impact["total_affected"] == 0
    assert impact["review_required"] is False


def test_automatic_direct_impact(test_db):

    server = create_server_memory()
    application = create_application_memory()

    add_dependency(
        application["memory_id"],
        server["memory_id"],
        "Requires server environment"
    )

    result = update_server_memory()

    assert result["action"] == "REPLACE"

    impact = result["dependency_impact"]

    assert impact["direct_dependents"] == [
        application["memory_id"]
    ]

    assert impact["total_affected"] == 1
    assert impact["review_required"] is True


def test_automatic_indirect_impact(test_db):

    server = create_server_memory()
    application = create_application_memory()
    service = create_service_memory()

    add_dependency(
        application["memory_id"],
        server["memory_id"],
        "Requires server environment"
    )

    add_dependency(
        service["memory_id"],
        application["memory_id"],
        "Requires application"
    )

    result = update_server_memory()

    assert result["action"] == "REPLACE"

    impact = result["dependency_impact"]

    assert impact["direct_dependents"] == [
        application["memory_id"]
    ]

    assert impact["indirect_dependents"] == [
        service["memory_id"]
    ]

    assert impact["total_affected"] == 2


def test_rejected_memory_has_no_impact(test_db):

    create_server_memory()

    result = process_memory(
        subject="Server A",
        predicate="Python version",
        object_value="3.13",
        content="Server A uses Python 3.13.",
        source="Unverified source",
        confidence=0.20,
        valid_from="2026-12-01"
    )

    assert result["action"] == "REJECT"
    assert result["dependency_impact"] is None


def test_dependent_memory_preserved(test_db):

    server = create_server_memory()
    application = create_application_memory()

    add_dependency(
        application["memory_id"],
        server["memory_id"],
        "Requires server environment"
    )

    update_server_memory()

    memories = database.get_all_memories()

    dependent = next(
        memory for memory in memories
        if memory["id"] == application["memory_id"]
    )

    assert dependent["status"] == "active"
