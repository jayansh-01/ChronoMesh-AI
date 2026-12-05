
import pytest

from backend import database

from core.dependency_engine import (
    initialize_dependencies,
    add_dependency,
    get_dependencies,
    build_dependency_graph,
    analyze_impact
)


@pytest.fixture
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "dependency_test.db"
    )

    database.initialize_database()
    initialize_dependencies()

    for subject in [
        "Server A",
        "Application X",
        "Service Y"
    ]:

        database.add_memory(
            subject=subject,
            predicate="status",
            object_value="active",
            content=f"{subject} is active.",
            source="System log",
            confidence=0.90
        )

    return {
        memory["subject"]: memory["id"]
        for memory in database.get_all_memories()
    }


def test_add_dependency(test_db):

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Application requires server"
    )

    dependencies = get_dependencies()

    assert len(dependencies) == 1


def test_dependency_graph(test_db):

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Server requirement"
    )

    graph = build_dependency_graph()

    assert graph.has_edge(
        test_db["Application X"],
        test_db["Server A"]
    )


def test_direct_impact(test_db):

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Server requirement"
    )

    result = analyze_impact(
        test_db["Server A"]
    )

    assert result["direct_dependents"] == [
        test_db["Application X"]
    ]

    assert result["total_affected"] == 1
    assert result["review_required"] is True


def test_indirect_impact(test_db):

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Server requirement"
    )

    add_dependency(
        test_db["Service Y"],
        test_db["Application X"],
        "Application requirement"
    )

    result = analyze_impact(
        test_db["Server A"]
    )

    assert result["direct_dependents"] == [
        test_db["Application X"]
    ]

    assert result["indirect_dependents"] == [
        test_db["Service Y"]
    ]

    assert result["total_affected"] == 2


def test_self_dependency(test_db):

    with pytest.raises(ValueError):

        add_dependency(
            test_db["Server A"],
            test_db["Server A"],
            "Invalid dependency"
        )


def test_circular_dependency(test_db):

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Server requirement"
    )

    add_dependency(
        test_db["Service Y"],
        test_db["Application X"],
        "Application requirement"
    )

    with pytest.raises(ValueError):

        add_dependency(
            test_db["Server A"],
            test_db["Service Y"],
            "Circular dependency"
        )

    assert len(get_dependencies()) == 2


def test_duplicate_dependency(test_db):

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Server requirement"
    )

    with pytest.raises(ValueError):

        add_dependency(
            test_db["Application X"],
            test_db["Server A"],
            "Duplicate relationship"
        )


def test_nonexistent_memory(test_db):

    with pytest.raises(ValueError):

        add_dependency(
            test_db["Application X"],
            99999,
            "Invalid memory"
        )


def test_no_affected_memories(test_db):

    result = analyze_impact(
        test_db["Server A"]
    )

    assert result["total_affected"] == 0
    assert result["review_required"] is False


def test_missing_reason(test_db):

    with pytest.raises(ValueError):

        add_dependency(
            test_db["Application X"],
            test_db["Server A"],
            ""
        )


def test_knowledge_graph_dependency(test_db):

    from core.knowledge_graph import build_memory_graph

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Application requires server"
    )

    graph = build_memory_graph()

    dependent = f"memory:{test_db['Application X']}"
    required = f"memory:{test_db['Server A']}"

    edges = graph.get_edge_data(
        dependent,
        required
    )

    assert edges is not None

    assert any(
        edge["relationship"] == "DEPENDS_ON"
        for edge in edges.values()
    )


def test_dependency_reason_in_graph(test_db):

    from core.knowledge_graph import build_memory_graph

    reason = "Requires server environment"

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        reason
    )

    graph = build_memory_graph()

    dependent = f"memory:{test_db['Application X']}"
    required = f"memory:{test_db['Server A']}"

    edges = graph.get_edge_data(
        dependent,
        required
    )

    assert edges is not None

    assert any(
        edge["relationship"] == "DEPENDS_ON"
        and edge["reason"] == reason
        for edge in edges.values()
    )


def test_dependency_graph_statistics(test_db):

    from core.knowledge_graph import (
        build_memory_graph,
        get_graph_statistics
    )

    add_dependency(
        test_db["Application X"],
        test_db["Server A"],
        "Server requirement"
    )

    add_dependency(
        test_db["Service Y"],
        test_db["Application X"],
        "Application requirement"
    )

    graph = build_memory_graph()

    statistics = get_graph_statistics(graph)

    assert (
        statistics["relationships"]["DEPENDS_ON"]
        == 2
    )