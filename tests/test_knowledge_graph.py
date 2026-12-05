
import json
import pytest
import networkx as nx

from backend import database

from core.knowledge_graph import (
    build_memory_graph,
    get_graph_statistics,
    export_graph
)


@pytest.fixture
def memories():

    return [
        {
            "id": 1,
            "subject": "Server A",
            "predicate": "Python version",
            "object": "3.10",
            "content": "Server A uses Python 3.10.",
            "source": "Deployment log",
            "confidence": 0.95,
            "context": "production",
            "status": "historical",
            "valid_from": "2026-11-01",
            "valid_to": "2026-12-01"
        },
        {
            "id": 2,
            "subject": "Server A",
            "predicate": "Python version",
            "object": "3.12",
            "content": "Server A uses Python 3.12.",
            "source": "Administrator",
            "confidence": 0.98,
            "context": "production",
            "status": "active",
            "valid_from": "2026-12-01",
            "valid_to": None
        },
        {
            "id": 3,
            "subject": "Server A",
            "predicate": "Python version",
            "object": "3.13",
            "content": "Server A uses Python 3.13.",
            "source": "Unverified report",
            "confidence": 0.30,
            "context": "production",
            "status": "conflicting",
            "valid_from": "2026-12-01",
            "valid_to": None
        }
    ]


@pytest.fixture
def events():

    return [
        {
            "old_memory_id": 1,
            "new_memory_id": 2,
            "action": "REPLACE",
            "reason": "Trusted update"
        },
        {
            "old_memory_id": 2,
            "new_memory_id": 3,
            "action": "REJECT",
            "reason": "Unverified conflicting claim"
        }
    ]


@pytest.fixture
def graph(memories, events):

    return build_memory_graph(
        memories,
        events
    )


def test_graph_type(graph):

    assert isinstance(
        graph,
        nx.MultiDiGraph
    )


def test_subject_node(graph):

    assert "subject:Server A" in graph

    assert (
        graph.nodes["subject:Server A"]["node_type"]
        == "subject"
    )


def test_memory_nodes(graph):

    for memory_id in [1, 2, 3]:

        assert f"memory:{memory_id}" in graph


def test_source_provenance(graph):

    assert graph.has_edge(
        "memory:2",
        "source:Administrator"
    )


def test_temporal_relationship(graph):

    edges = graph.get_edge_data(
        "memory:1",
        "memory:2"
    )

    assert any(
        edge["relationship"] == "SUPERSEDED_BY"
        for edge in edges.values()
    )


def test_conflict_relationship(graph):

    edges = graph.get_edge_data(
        "memory:3",
        "memory:2"
    )

    assert any(
        edge["relationship"] == "REJECTED_IN_FAVOR_OF"
        for edge in edges.values()
    )


def test_memory_statuses(graph):

    assert graph.nodes["memory:1"]["status"] == "historical"

    assert graph.nodes["memory:2"]["status"] == "active"

    assert graph.nodes["memory:3"]["status"] == "conflicting"


def test_graph_statistics(graph):

    result = get_graph_statistics(graph)

    assert result["total_nodes"] == 7
    assert result["total_edges"] == 8

    assert result["node_types"]["subject"] == 1
    assert result["node_types"]["memory"] == 3
    assert result["node_types"]["source"] == 3


def test_graph_export(graph, tmp_path):

    path = tmp_path / "graph.json"

    export_graph(graph, path)

    assert path.exists()

    with open(path, encoding="utf-8") as file:

        result = json.load(file)

    assert len(result["nodes"]) == 7
    assert len(result["edges"]) == 8


def test_empty_graph():

    graph = build_memory_graph([], [])

    assert graph.number_of_nodes() == 0
    assert graph.number_of_edges() == 0


def test_database_integration(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "graph_test.db"
    )

    database.initialize_database()

    database.add_memory(
        subject="Application Z",
        predicate="database",
        object_value="MongoDB",
        content="Application Z uses MongoDB.",
        source="Configuration file",
        confidence=0.90
    )

    graph = build_memory_graph()

    assert "subject:Application Z" in graph
    assert "source:Configuration file" in graph

    result = get_graph_statistics(graph)

    assert result["node_types"]["memory"] == 1
    assert result["total_nodes"] == 3
    assert result["total_edges"] == 2
