import json
from pathlib import Path

import pytest
import networkx as nx

from streamlit.testing.v1 import AppTest

from backend import database

from core.knowledge_graph import (
    build_memory_graph,
    get_graph_statistics
)

import frontend.knowledge_graph as graph_ui

from frontend.knowledge_graph import (
    get_filter_options,
    filter_memory_graph,
    build_node_tooltip,
    generate_graph_html,
    serialize_graph
)


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)


# ==================================================
# TEST DATA
# ==================================================


@pytest.fixture
def memories():

    return [
        {
            "id": 1,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.12",
            "content": "Server A uses Python 3.12.",
            "source": "Old deployment log",
            "confidence": 0.90,
            "context": "general",
            "status": "historical",
            "valid_from": "2026-12-01",
            "valid_to": "2026-12-05"
        },
        {
            "id": 2,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.13",
            "content": "Server A migrated to Python 3.13.",
            "source": "Deployment log",
            "confidence": 1.0,
            "context": "general",
            "status": "active",
            "valid_from": "2026-12-05",
            "valid_to": None
        },
        {
            "id": 3,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.14",
            "content": "Server A uses Python 3.14.",
            "source": "Unverified report",
            "confidence": 0.30,
            "context": "general",
            "status": "conflicting",
            "valid_from": "2026-12-05",
            "valid_to": None
        },
        {
            "id": 4,
            "subject": "Server X",
            "predicate": "python version",
            "object": "3.12",
            "content": "Server X uses Python 3.12 in production.",
            "source": "Production deployment log",
            "confidence": 0.95,
            "context": "production",
            "status": "active",
            "valid_from": "2026-12-05",
            "valid_to": None
        },
        {
            "id": 5,
            "subject": "Server X",
            "predicate": "python version",
            "object": "3.13",
            "content": "Server X uses Python 3.13 in testing.",
            "source": "Testing deployment log",
            "confidence": 0.90,
            "context": "testing",
            "status": "active",
            "valid_from": "2026-12-05",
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
            "reason": "Verified migration"
        },
        {
            "old_memory_id": 2,
            "new_memory_id": 3,
            "action": "REJECT",
            "reason": "Unverified conflicting claim"
        }
    ]


@pytest.fixture
def dependencies():

    return [
        {
            "dependent_memory_id": 5,
            "required_memory_id": 4,
            "reason": "Testing depends on production"
        }
    ]


@pytest.fixture
def graph(memories, events, dependencies):

    return build_memory_graph(
        memories=memories,
        events=events,
        dependencies=dependencies
    )


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "graph_ui_test.db")
    )

    database.initialize_database()


# ==================================================
# HELPER FUNCTIONS
# ==================================================


def memory_nodes(graph):

    return {
        node_id
        for node_id, data in graph.nodes(data=True)
        if data["node_type"] == "memory"
    }


def source_nodes(graph):

    return {
        node_id
        for node_id, data in graph.nodes(data=True)
        if data["node_type"] == "source"
    }


def subject_nodes(graph):

    return {
        node_id
        for node_id, data in graph.nodes(data=True)
        if data["node_type"] == "subject"
    }


def get_relationships(graph):

    return [
        data["relationship"]
        for _, _, data in graph.edges(data=True)
    ]


def get_metric(app, label):

    return next(
        metric.value
        for metric in app.metric
        if metric.label == label
    )


def open_graph_page():

    app = AppTest.from_file(
        str(APP_PATH),
        default_timeout=60
    ).run()

    assert not app.exception

    navigation = next(
        radio
        for radio in app.sidebar.radio
        if "Knowledge Graph" in radio.options
    )

    navigation.set_value(
        "Knowledge Graph"
    ).run()

    assert not app.exception

    return app


@pytest.fixture
def mocked_graph(graph, monkeypatch):

    monkeypatch.setattr(
        graph_ui,
        "build_memory_graph",
        lambda: graph.copy()
    )

    monkeypatch.setattr(
        graph_ui,
        "generate_graph_html",
        lambda *args, **kwargs: (
            "<html><body>Test graph</body></html>"
        )
    )

    return graph


# ==================================================
# FILTER OPTION TESTS
# ==================================================


# 1. Available entities are extracted correctly.

def test_filter_subject_options(graph):

    subjects, _ = get_filter_options(graph)

    assert subjects == [
        "Server A",
        "Server X"
    ]


# 2. Available contexts are extracted correctly.

def test_filter_context_options(graph):

    _, contexts = get_filter_options(graph)

    assert contexts == [
        "general",
        "production",
        "testing"
    ]


# 3. Empty graphs produce empty filter options.

def test_empty_filter_options():

    graph = nx.MultiDiGraph()

    subjects, contexts = get_filter_options(graph)

    assert subjects == []

    assert contexts == []


# ==================================================
# GRAPH FILTERING TESTS
# ==================================================


# 4. No filters preserve the complete graph.

def test_unfiltered_graph(graph):

    result = filter_memory_graph(graph)

    assert set(result.nodes) == set(graph.nodes)

    assert (
        result.number_of_edges()
        == graph.number_of_edges()
    )


# 5. Entity filtering.

def test_subject_filter(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server A"]
    )

    assert subject_nodes(result) == {
        "subject:Server A"
    }

    assert memory_nodes(result) == {
        "memory:1",
        "memory:2",
        "memory:3"
    }


# 6. Multiple entity selection.

def test_multiple_subject_filters(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server A", "Server X"]
    )

    assert len(subject_nodes(result)) == 2

    assert len(memory_nodes(result)) == 5


# 7. Production context filtering.

def test_production_context_filter(graph):

    result = filter_memory_graph(
        graph,
        contexts=["production"]
    )

    assert memory_nodes(result) == {
        "memory:4"
    }

    assert subject_nodes(result) == {
        "subject:Server X"
    }


# 8. Testing context filtering.

def test_testing_context_filter(graph):

    result = filter_memory_graph(
        graph,
        contexts=["testing"]
    )

    assert memory_nodes(result) == {
        "memory:5"
    }


# 9. Multiple context selection.

def test_multiple_context_filters(graph):

    result = filter_memory_graph(
        graph,
        contexts=["production", "testing"]
    )

    assert memory_nodes(result) == {
        "memory:4",
        "memory:5"
    }


# 10. Active memory filtering.

def test_active_status_filter(graph):

    result = filter_memory_graph(
        graph,
        statuses=["active"]
    )

    assert memory_nodes(result) == {
        "memory:2",
        "memory:4",
        "memory:5"
    }


# 11. Historical memory filtering.

def test_historical_status_filter(graph):

    result = filter_memory_graph(
        graph,
        statuses=["historical"]
    )

    assert memory_nodes(result) == {
        "memory:1"
    }


# 12. Conflicting memory filtering.

def test_conflicting_status_filter(graph):

    result = filter_memory_graph(
        graph,
        statuses=["conflicting"]
    )

    assert memory_nodes(result) == {
        "memory:3"
    }


# 13. Rejected status with no matching records.

def test_rejected_status_filter(graph):

    result = filter_memory_graph(
        graph,
        statuses=["rejected"]
    )

    assert result.number_of_nodes() == 0

    assert result.number_of_edges() == 0


# 14. Multiple memory statuses.

def test_multiple_status_filters(graph):

    result = filter_memory_graph(
        graph,
        statuses=["active", "historical"]
    )

    assert memory_nodes(result) == {
        "memory:1",
        "memory:2",
        "memory:4",
        "memory:5"
    }


# 15. Combined entity, context and status filters.

def test_combined_filters(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server X"],
        contexts=["production"],
        statuses=["active"]
    )

    assert memory_nodes(result) == {
        "memory:4"
    }

    assert result.number_of_nodes() == 3

    assert result.number_of_edges() == 2


# 16. Incompatible filters produce an empty graph.

def test_incompatible_filters(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server A"],
        contexts=["production"]
    )

    assert result.number_of_nodes() == 0

    assert result.number_of_edges() == 0


# 17. Empty status selection returns no memories.

def test_empty_status_selection(graph):

    result = filter_memory_graph(
        graph,
        statuses=[]
    )

    assert result.number_of_nodes() == 0


# 18. Unknown entities return no memories.

def test_unknown_subject(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Unknown Server"]
    )

    assert result.number_of_nodes() == 0


# 19. Unknown contexts return no memories.

def test_unknown_context(graph):

    result = filter_memory_graph(
        graph,
        contexts=["unknown"]
    )

    assert result.number_of_nodes() == 0


# 20. Information sources can be hidden.

def test_hide_sources(graph):

    result = filter_memory_graph(
        graph,
        include_sources=False
    )

    assert source_nodes(result) == set()

    assert "REPORTED_BY" not in get_relationships(
        result
    )

    assert len(memory_nodes(result)) == 5


# 21. Information sources can be displayed.

def test_show_sources(graph):

    result = filter_memory_graph(
        graph,
        include_sources=True
    )

    assert len(source_nodes(result)) == 5

    assert "REPORTED_BY" in get_relationships(
        result
    )


# 22. Filtering does not modify the original graph.

def test_original_graph_preserved(graph):

    original_nodes = set(graph.nodes)

    original_edges = graph.number_of_edges()

    filter_memory_graph(
        graph,
        statuses=["active"],
        include_sources=False
    )

    assert set(graph.nodes) == original_nodes

    assert graph.number_of_edges() == original_edges


# 23. Filtered graph is an independent copy.

def test_independent_filtered_graph(graph):

    result = filter_memory_graph(graph)

    result.remove_node("memory:1")

    assert "memory:1" in graph

    assert "memory:1" not in result


# ==================================================
# RELATIONSHIP TESTS
# ==================================================


# 24. Temporal relationships are preserved.

def test_preserve_temporal_relationship(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server A"]
    )

    edges = result.get_edge_data(
        "memory:1",
        "memory:2"
    )

    assert any(
        edge["relationship"] == "SUPERSEDED_BY"
        for edge in edges.values()
    )


# 25. Conflict relationships are preserved.

def test_preserve_conflict_relationship(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server A"]
    )

    edges = result.get_edge_data(
        "memory:3",
        "memory:2"
    )

    assert any(
        edge["relationship"]
        == "REJECTED_IN_FAVOR_OF"
        for edge in edges.values()
    )


# 26. Dependency relationships are preserved.

def test_preserve_dependency_relationship(graph):

    result = filter_memory_graph(
        graph,
        subjects=["Server X"]
    )

    edges = result.get_edge_data(
        "memory:5",
        "memory:4"
    )

    assert any(
        edge["relationship"] == "DEPENDS_ON"
        for edge in edges.values()
    )


# 27. Hidden endpoints remove their relationships.

def test_filtered_relationship_endpoints(graph):

    result = filter_memory_graph(
        graph,
        statuses=["active"]
    )

    assert "SUPERSEDED_BY" not in get_relationships(
        result
    )

    assert (
        "REJECTED_IN_FAVOR_OF"
        not in get_relationships(result)
    )


# 28. No orphan subject or source nodes.

def test_no_orphan_nodes(graph):

    result = filter_memory_graph(
        graph,
        contexts=["production"]
    )

    for node_id in result.nodes:

        assert result.degree(node_id) > 0


# ==================================================
# TOOLTIP TESTS
# ==================================================


# 29. Subject tooltip.

def test_subject_tooltip(graph):

    tooltip = build_node_tooltip(
        "subject:Server A",
        graph.nodes["subject:Server A"]
    )

    assert "Server A" in tooltip

    assert "Type: Subject" in tooltip


# 30. Memory tooltip contains important metadata.

def test_memory_tooltip(graph):

    tooltip = build_node_tooltip(
        "memory:2",
        graph.nodes["memory:2"]
    )

    assert "Memory ID: 2" in tooltip

    assert "Property: python version" in tooltip

    assert "Value: 3.13" in tooltip

    assert "Status: Active" in tooltip

    assert "Confidence: 100.0%" in tooltip

    assert "Context: general" in tooltip

    assert "Valid From: 2026-12-05" in tooltip

    assert "Valid To: Open-ended" in tooltip


# 31. Historical validity is displayed.

def test_historical_tooltip(graph):

    tooltip = build_node_tooltip(
        "memory:1",
        graph.nodes["memory:1"]
    )

    assert "Status: Historical" in tooltip

    assert "Valid To: 2026-12-05" in tooltip


# 32. Source tooltip.

def test_source_tooltip(graph):

    tooltip = build_node_tooltip(
        "source:Deployment log",
        graph.nodes["source:Deployment log"]
    )

    assert "Deployment log" in tooltip

    assert "Type: Source" in tooltip


# 33. HTML inside tooltip data is escaped.

def test_tooltip_html_escaping():

    tooltip = build_node_tooltip(
        "subject:test",
        {
            "label": "<script>alert(1)</script>",
            "node_type": "subject"
        }
    )

    assert "<script>" not in tooltip

    assert "&lt;script&gt;" in tooltip


# ==================================================
# JSON SERIALIZATION TESTS
# ==================================================


# 34. Graph serialization produces valid JSON.

def test_graph_serialization(graph):

    result = json.loads(
        serialize_graph(graph)
    )

    assert "nodes" in result

    assert "edges" in result

    assert len(result["nodes"]) == 12

    assert len(result["edges"]) == 13


# 35. Serialized memory metadata is preserved.

def test_serialized_memory_metadata(graph):

    result = json.loads(
        serialize_graph(graph)
    )

    memory = next(
        node
        for node in result["nodes"]
        if node["id"] == "memory:2"
    )

    assert memory["value"] == "3.13"

    assert memory["status"] == "active"

    assert memory["confidence"] == 1.0

    assert memory["context"] == "general"


# 36. Serialized relationships are preserved.

def test_serialized_relationships(graph):

    result = json.loads(
        serialize_graph(graph)
    )

    relationships = {
        edge["relationship"]
        for edge in result["edges"]
    }

    assert "HAS_MEMORY" in relationships

    assert "REPORTED_BY" in relationships

    assert "SUPERSEDED_BY" in relationships

    assert "REJECTED_IN_FAVOR_OF" in relationships

    assert "DEPENDS_ON" in relationships


# 37. Only displayed nodes are exported.

def test_filtered_graph_serialization(graph):

    filtered = filter_memory_graph(
        graph,
        contexts=["production"],
        include_sources=False
    )

    result = json.loads(
        serialize_graph(filtered)
    )

    assert len(result["nodes"]) == 2

    assert len(result["edges"]) == 1

    assert {
        node["id"]
        for node in result["nodes"]
    } == {
        "subject:Server X",
        "memory:4"
    }


# 38. Empty graph serialization.

def test_empty_graph_serialization():

    result = json.loads(
        serialize_graph(nx.MultiDiGraph())
    )

    assert result == {
        "nodes": [],
        "edges": []
    }


# ==================================================
# HTML VISUALIZATION TESTS
# ==================================================


# 39. Actual interactive HTML generation.

def test_generate_graph_html(graph):

    html = generate_graph_html(graph)

    assert isinstance(html, str)

    assert "mynetwork" in html

    assert "Server A" in html

    assert "Server X" in html

    assert "python version: 3.13" in html


# 40. Automatic graph fitting is included.

def test_graph_auto_fit(graph):

    html = generate_graph_html(graph)

    assert "fitChronoMeshGraph" in html

    assert "network.fit" in html

    assert "stabilizationIterationsDone" in html


# 41. Dark theme configuration.

def test_graph_dark_theme(graph):

    html = generate_graph_html(graph)

    assert "#0e1322" in html

    assert "#334155" in html

    assert "border-radius: 12px" in html


# 42. Visualization options are passed correctly.

def test_visualization_options(graph, monkeypatch):

    captured = {}

    class FakeNetwork:

        def __init__(self, **kwargs):

            captured["constructor"] = kwargs

            captured["nodes"] = []

            captured["edges"] = []

        def add_node(self, node_id, **kwargs):

            captured["nodes"].append(
                (node_id, kwargs)
            )

        def add_edge(self, source, target, **kwargs):

            captured["edges"].append(
                (source, target, kwargs)
            )

        def set_options(self, options):

            captured["options"] = json.loads(
                options
            )

        def generate_html(self, notebook=False):

            return (
                "<html><head></head>"
                "<body></body></html>"
            )

    monkeypatch.setattr(
        graph_ui,
        "Network",
        FakeNetwork
    )

    generate_graph_html(
        graph,
        show_edge_labels=False,
        enable_physics=False,
        height=800
    )

    assert (
        captured["constructor"]["height"]
        == "800px"
    )

    assert captured["constructor"]["directed"]

    assert (
        captured["constructor"]["cdn_resources"]
        == "in_line"
    )

    assert (
        captured["options"]["physics"]["enabled"]
        is False
    )

    assert len(captured["nodes"]) == 12

    assert len(captured["edges"]) == 13

    assert all(
        attributes["label"] == ""
        for _, _, attributes in captured["edges"]
    )


# ==================================================
# STREAMLIT FRONTEND TESTS
# ==================================================


# 43. Knowledge Graph navigation.

def test_graph_page_navigation(mocked_graph):

    app = open_graph_page()

    assert any(
        title.value == "Knowledge Graph"
        for title in app.title
    )


# 44. Graph statistics are displayed correctly.

def test_graph_page_statistics(mocked_graph):

    app = open_graph_page()

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 12

    assert int(
        get_metric(app, "Relationships")
    ) == 13

    assert int(
        get_metric(app, "Entities")
    ) == 2

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 5


# 45. Entity filtering through the frontend.

def test_ui_subject_filter(mocked_graph):

    app = open_graph_page()

    app.multiselect(
        key="graph_subject_filter"
    ).set_value(
        ["Server A"]
    ).run()

    assert not app.exception

    assert int(
        get_metric(app, "Entities")
    ) == 1

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 3


# 46. Context filtering through the frontend.

def test_ui_context_filter(mocked_graph):

    app = open_graph_page()

    app.multiselect(
        key="graph_context_filter"
    ).set_value(
        ["production"]
    ).run()

    assert not app.exception

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 3

    assert int(
        get_metric(app, "Relationships")
    ) == 2

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 1


# 47. Active status filtering through the frontend.

def test_ui_active_filter(mocked_graph):

    app = open_graph_page()

    app.multiselect(
        key="graph_status_filter"
    ).set_value(
        ["active"]
    ).run()

    assert not app.exception

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 3


# 48. Information source visibility toggle.

def test_ui_source_toggle(mocked_graph):

    app = open_graph_page()

    app.checkbox(
        key="graph_show_sources"
    ).set_value(False).run()

    assert not app.exception

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 7

    assert int(
        get_metric(app, "Relationships")
    ) == 8

    app.checkbox(
        key="graph_show_sources"
    ).set_value(True).run()

    assert not app.exception

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 12


# 49. Relationship label toggle.

def test_ui_label_toggle(mocked_graph, monkeypatch):

    captured = {}

    def fake_generate(graph, **kwargs):

        captured.update(kwargs)

        return "<html></html>"

    monkeypatch.setattr(
        graph_ui,
        "generate_graph_html",
        fake_generate
    )

    app = open_graph_page()

    app.checkbox(
        key="graph_show_labels"
    ).set_value(False).run()

    assert not app.exception

    assert captured["show_edge_labels"] is False


# 50. Graph physics toggle.

def test_ui_physics_toggle(mocked_graph, monkeypatch):

    captured = {}

    def fake_generate(graph, **kwargs):

        captured.update(kwargs)

        return "<html></html>"

    monkeypatch.setattr(
        graph_ui,
        "generate_graph_html",
        fake_generate
    )

    app = open_graph_page()

    app.checkbox(
        key="graph_physics"
    ).set_value(False).run()

    assert not app.exception

    assert captured["enable_physics"] is False


# 51. Graph height adjustment.

def test_ui_height_adjustment(
    mocked_graph,
    monkeypatch
):

    captured = {}

    def fake_generate(graph, **kwargs):

        captured.update(kwargs)

        return "<html></html>"

    monkeypatch.setattr(
        graph_ui,
        "generate_graph_html",
        fake_generate
    )

    app = open_graph_page()

    app.slider(
        key="graph_height"
    ).set_value(800).run()

    assert not app.exception

    assert captured["height"] == 800


# 52. No matching graph filters.

def test_ui_empty_filtered_graph(mocked_graph):

    app = open_graph_page()

    app.multiselect(
        key="graph_status_filter"
    ).set_value(
        ["rejected"]
    ).run()

    assert not app.exception

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 0

    assert int(
        get_metric(app, "Relationships")
    ) == 0

    assert int(
        get_metric(app, "Entities")
    ) == 0

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 0

    assert any(
        "No memories match" in warning.value
        for warning in app.warning
    )


# 53. Graph recovers after empty filtering.

def test_ui_graph_recovery(mocked_graph):

    app = open_graph_page()

    app.multiselect(
        key="graph_status_filter"
    ).set_value(
        ["rejected"]
    ).run()

    assert not app.exception

    app.multiselect(
        key="graph_status_filter"
    ).set_value(
        [
            "active",
            "historical",
            "conflicting",
            "rejected"
        ]
    ).run()

    assert not app.exception

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 12

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 5


# 54. Empty database handling.

def test_ui_empty_database():

    app = open_graph_page()

    assert any(
        "No memories are available yet" in info.value
        for info in app.info
    )


# 55. Graph construction failure is handled safely.

def test_ui_graph_build_error(monkeypatch):

    def fail():

        raise RuntimeError("Simulated graph error")

    monkeypatch.setattr(
        graph_ui,
        "build_memory_graph",
        fail
    )

    app = open_graph_page()

    assert any(
        "Unable to build knowledge graph"
        in error.value
        for error in app.error
    )


# 56. Visualization failure is handled safely.

def test_ui_visualization_error(
    mocked_graph,
    monkeypatch
):

    def fail(*args, **kwargs):

        raise RuntimeError(
            "Simulated visualization error"
        )

    monkeypatch.setattr(
        graph_ui,
        "generate_graph_html",
        fail
    )

    app = open_graph_page()

    assert any(
        "Graph visualization failed" in error.value
        for error in app.error
    )

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 5


# 57. Memory inspection controls.

def test_ui_memory_inspection(mocked_graph):

    app = open_graph_page()

    inspector = app.selectbox(
        key="graph_inspected_memory"
    )

    inspector.set_value(
        "memory:2"
    ).run()

    assert not app.exception

    assert (
        app.selectbox(
            key="graph_inspected_memory"
        ).value
        == "memory:2"
    )

    assert any(
        "Server A migrated to Python 3.13."
        in element.value
        for element in app.markdown
    )


# 58. Graph legend is displayed.

def test_ui_graph_legend(mocked_graph):

    app = open_graph_page()

    assert any(
        "Graph Legend" in element.value
        for element in app.markdown
    )


# 59. JSON download control is available.

def test_ui_download_control(mocked_graph):

    app = open_graph_page()

    assert app.get("download_button")


# 60. Actual database and frontend integration.

def test_real_database_graph_integration(monkeypatch):

    database.add_memory(
        subject="Application Z",
        predicate="database",
        object_value="MongoDB",
        content="Application Z uses MongoDB.",
        source="Configuration file",
        confidence=0.95
    )

    monkeypatch.setattr(
        graph_ui,
        "generate_graph_html",
        lambda *args, **kwargs: (
            "<html><body>Test graph</body></html>"
        )
    )

    app = open_graph_page()

    assert not app.exception

    assert int(
        get_metric(app, "Graph Nodes")
    ) == 3

    assert int(
        get_metric(app, "Relationships")
    ) == 2

    assert int(
        get_metric(app, "Entities")
    ) == 1

    assert int(
        get_metric(app, "Memory Nodes")
    ) == 1

    assert len(
        database.get_all_memories()
    ) == 1