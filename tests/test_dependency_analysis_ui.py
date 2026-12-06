
import json

from copy import deepcopy
from pathlib import Path

import pytest
import networkx as nx

from streamlit.testing.v1 import AppTest

from backend import database

from core.dependency_engine import (
    add_dependency,
    get_dependencies,
    analyze_impact
)

import frontend.dependency_analysis as dependency_ui

from frontend.dependency_analysis import (
    load_dependency_data,
    build_memory_lookup,
    format_memory_label,
    get_memory_label,
    create_dependency_graph,
    calculate_dependency_statistics,
    get_memory_relationships,
    get_dependency_paths,
    serialize_dependencies,
    generate_dependency_html
)


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)


# =========================================================
# SECTION 1: DATABASE FIXTURES
# =========================================================

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "dependency_ui_test.db")
    )

    database.initialize_database()


def make_memory(
    memory_id,
    subject="Server A",
    value="3.12",
    status="active",
    context="general"
):

    return {
        "id": memory_id,
        "subject": subject,
        "predicate": "python version",
        "object": value,
        "content": f"{subject} uses Python {value}.",
        "source": "Deployment log",
        "confidence": 0.95,
        "context": context,
        "status": status,
        "valid_from": "2026-12-01",
        "valid_to": None,
        "created_at": "2026-12-01 10:00:00"
    }


def make_dependency(
    dependency_id,
    dependent_id,
    required_id,
    reason="Required for processing"
):

    return {
        "id": dependency_id,
        "dependent_memory_id": dependent_id,
        "required_memory_id": required_id,
        "reason": reason,
        "created_at": "2026-12-01 10:00:00"
    }


@pytest.fixture
def memories():

    return [
        make_memory(1, "Server A", "3.13"),
        make_memory(2, "Server B", "3.11"),
        make_memory(3, "Server X", "3.12"),
        make_memory(4, "Server C", "3.10"),
        make_memory(
            5,
            "Server D",
            "3.12",
            status="historical"
        )
    ]


@pytest.fixture
def dependencies():

    return [
        make_dependency(1, 2, 1),
        make_dependency(2, 3, 2),
        make_dependency(3, 4, 1)
    ]


@pytest.fixture
def graph(dependencies):

    return create_dependency_graph(
        dependencies
    )


# Real database fixture.
#
# Dependency structure:
#
# Server X -> Server B -> Server A
# Server C ------------> Server A
#
# Server D remains independent.

@pytest.fixture
def seeded_db():

    subjects = [
        "Server A",
        "Server B",
        "Server X",
        "Server C",
        "Server D"
    ]

    for subject in subjects:

        database.add_memory(
            subject=subject,
            predicate="python version",
            object_value="3.12",
            content=f"{subject} uses Python 3.12.",
            source="Deployment log",
            confidence=0.95
        )

    return {
        memory["subject"]: memory["id"]
        for memory in database.get_all_memories()
    }


@pytest.fixture
def seeded_network(seeded_db):

    ids = seeded_db

    add_dependency(
        ids["Server B"],
        ids["Server A"],
        "Server B requires Server A."
    )

    add_dependency(
        ids["Server X"],
        ids["Server B"],
        "Server X requires Server B."
    )

    add_dependency(
        ids["Server C"],
        ids["Server A"],
        "Server C requires Server A."
    )

    return ids


# =========================================================
# SECTION 2: STREAMLIT TEST HELPERS
# =========================================================

def open_dependency_page():

    app = AppTest.from_file(
        str(APP_PATH),
        default_timeout=60
    ).run()

    assert not app.exception

    navigation = next(
        radio
        for radio in app.sidebar.radio
        if "Dependency Analysis" in radio.options
    )

    navigation.set_value(
        "Dependency Analysis"
    ).run()

    assert not app.exception

    return app


def get_metric(app, label):

    return next(
        metric.value
        for metric in app.metric
        if metric.label == label
    )


def select_value(app, key, value):

    app.selectbox(
        key=key
    ).set_value(value).run()

    assert not app.exception

    return app


def register_dependency(
    app,
    dependent_id=None,
    required_id=None,
    reason=""
):

    app.selectbox(
        key="dependency_dependent_id"
    ).set_value(dependent_id)

    app.selectbox(
        key="dependency_required_id"
    ).set_value(required_id)

    app.text_area(
        key="dependency_reason"
    ).set_value(reason)

    button = next(
        button
        for button in app.button
        if button.label == "Register Dependency"
    )

    button.click().run()

    assert not app.exception

    return app


def select_impact_memory(app, memory_id):

    return select_value(
        app,
        "dependency_impact_memory",
        memory_id
    )


def select_graph_focus(app, memory_id):

    return select_value(
        app,
        "dependency_graph_focus",
        memory_id
    )


def get_export_button(app):

    return next(
        button
        for button in app.get("download_button")
        if button.proto.label
        == "Export Dependency Report as JSON"
    )


def contains_message(elements, text):

    return any(
        text in str(element.value)
        for element in elements
    )


# =========================================================
# SECTION 3: DATA LOADING AND MEMORY LOOKUP
# =========================================================

def test_empty_data_loading():

    memories, dependencies = (
        load_dependency_data()
    )

    assert memories == []
    assert dependencies == []


def test_real_memory_loading(seeded_db):

    memories, dependencies = (
        load_dependency_data()
    )

    assert len(memories) == 5
    assert dependencies == []


def test_real_dependency_loading(seeded_network):

    memories, dependencies = (
        load_dependency_data()
    )

    assert len(memories) == 5
    assert len(dependencies) == 3


def test_memory_lookup(memories):

    lookup = build_memory_lookup(memories)

    assert len(lookup) == 5
    assert lookup[1]["subject"] == "Server A"
    assert lookup[3]["subject"] == "Server X"


def test_empty_lookup():

    assert build_memory_lookup([]) == {}


def test_memory_label(memories):

    assert format_memory_label(memories[0]) == (
        "#1 | Server A — "
        "python version: 3.13 (Active)"
    )


@pytest.mark.parametrize(
    "status, expected",
    [
        ("active", "Active"),
        ("historical", "Historical"),
        ("conflicting", "Conflicting"),
        ("rejected", "Rejected")
    ]
)
def test_memory_label_status(status, expected):

    memory = make_memory(
        1,
        status=status
    )

    assert (
        f"({expected})"
        in format_memory_label(memory)
    )


def test_existing_memory_label(memories):

    lookup = build_memory_lookup(memories)

    assert get_memory_label(1, lookup) == (
        format_memory_label(memories[0])
    )


def test_missing_memory_label():

    assert get_memory_label(999, {}) == (
        "Memory #999 — unavailable"
    )


# =========================================================
# SECTION 4: DEPENDENCY GRAPH
# =========================================================

def test_graph_type(graph):

    assert isinstance(graph, nx.DiGraph)


def test_graph_is_directed(graph):

    assert graph.is_directed()


def test_graph_nodes(graph):

    assert set(graph.nodes) == {
        1, 2, 3, 4
    }


def test_graph_edges(graph):

    assert set(graph.edges) == {
        (2, 1),
        (3, 2),
        (4, 1)
    }


def test_graph_direction(graph):

    assert graph.has_edge(2, 1)

    assert not graph.has_edge(1, 2)


def test_dependency_reason(graph):

    assert graph.edges[2, 1]["reason"] == (
        "Required for processing"
    )


def test_graph_is_acyclic(graph):

    assert nx.is_directed_acyclic_graph(graph)


def test_empty_graph():

    graph = create_dependency_graph([])

    assert graph.number_of_nodes() == 0
    assert graph.number_of_edges() == 0


def test_graph_cycle_detection():

    graph = create_dependency_graph([
        make_dependency(1, 1, 2),
        make_dependency(2, 2, 3),
        make_dependency(3, 3, 1)
    ])

    assert not nx.is_directed_acyclic_graph(
        graph
    )


def test_graph_does_not_mutate_data(dependencies):

    before = deepcopy(dependencies)

    create_dependency_graph(dependencies)

    assert dependencies == before


# =========================================================
# SECTION 5: DEPENDENCY STATISTICS
# =========================================================

def test_total_memories(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["total_memories"] == 5


def test_total_dependencies(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["total_dependencies"] == 3


def test_dependent_memories(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["dependent_memories"] == 3


def test_required_memories(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["required_memories"] == 2


def test_connected_memories(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["connected_memories"] == 4


def test_independent_memories(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["independent_memories"] == 1


def test_longest_chain(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["longest_chain"] == 2


def test_acyclic_statistics(memories, dependencies):

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["is_acyclic"] is True


def test_empty_statistics():

    stats = calculate_dependency_statistics(
        [],
        []
    )

    assert stats == {
        "total_memories": 0,
        "total_dependencies": 0,
        "dependent_memories": 0,
        "required_memories": 0,
        "connected_memories": 0,
        "independent_memories": 0,
        "is_acyclic": True,
        "longest_chain": 0
    }


def test_all_memories_independent(memories):

    stats = calculate_dependency_statistics(
        memories,
        []
    )

    assert stats["independent_memories"] == 5
    assert stats["connected_memories"] == 0
    assert stats["longest_chain"] == 0


def test_cyclic_statistics(memories):

    dependencies = [
        make_dependency(1, 1, 2),
        make_dependency(2, 2, 1)
    ]

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["is_acyclic"] is False
    assert stats["longest_chain"] == 0


def test_multiple_requirements(memories):

    dependencies = [
        make_dependency(1, 3, 1),
        make_dependency(2, 3, 2)
    ]

    stats = calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert stats["dependent_memories"] == 1
    assert stats["required_memories"] == 2
    assert stats["connected_memories"] == 3


def test_statistics_do_not_mutate_data(
    memories,
    dependencies
):

    original_memories = deepcopy(memories)
    original_dependencies = deepcopy(dependencies)

    calculate_dependency_statistics(
        memories,
        dependencies
    )

    assert memories == original_memories

    assert dependencies == original_dependencies


# =========================================================
# SECTION 6: MEMORY RELATIONSHIPS
# =========================================================

def test_direct_dependents(dependencies):

    result = get_memory_relationships(
        1,
        dependencies
    )

    assert result["direct_dependents"] == [
        2, 4
    ]


def test_indirect_dependents(dependencies):

    result = get_memory_relationships(
        1,
        dependencies
    )

    assert result["indirect_dependents"] == [
        3
    ]


def test_direct_requirements(dependencies):

    result = get_memory_relationships(
        3,
        dependencies
    )

    assert result["direct_requirements"] == [
        2
    ]


def test_indirect_requirements(dependencies):

    result = get_memory_relationships(
        3,
        dependencies
    )

    assert result["indirect_requirements"] == [
        1
    ]


def test_intermediate_memory(dependencies):

    result = get_memory_relationships(
        2,
        dependencies
    )

    assert result["direct_requirements"] == [1]

    assert result["direct_dependents"] == [3]

    assert result["indirect_requirements"] == []

    assert result["indirect_dependents"] == []


def test_root_has_no_requirements(dependencies):

    result = get_memory_relationships(
        1,
        dependencies
    )

    assert result["direct_requirements"] == []
    assert result["indirect_requirements"] == []


def test_leaf_has_no_dependents(dependencies):

    result = get_memory_relationships(
        3,
        dependencies
    )

    assert result["direct_dependents"] == []
    assert result["indirect_dependents"] == []


@pytest.mark.parametrize("memory_id", [5, 999])
def test_independent_memory(
    dependencies,
    memory_id
):

    result = get_memory_relationships(
        memory_id,
        dependencies
    )

    assert result == {
        "direct_requirements": [],
        "indirect_requirements": [],
        "direct_dependents": [],
        "indirect_dependents": []
    }


def test_empty_relationships():

    result = get_memory_relationships(
        1,
        []
    )

    assert all(
        value == []
        for value in result.values()
    )


def test_no_duplicate_indirect_dependents():

    dependencies = [
        make_dependency(1, 2, 1),
        make_dependency(2, 3, 1),
        make_dependency(3, 4, 2),
        make_dependency(4, 4, 3)
    ]

    result = get_memory_relationships(
        1,
        dependencies
    )

    assert result["direct_dependents"] == [
        2, 3
    ]

    assert result["indirect_dependents"] == [
        4
    ]


def test_direct_relationship_takes_priority():

    dependencies = [
        make_dependency(1, 2, 1),
        make_dependency(2, 3, 2),
        make_dependency(3, 3, 1)
    ]

    result = get_memory_relationships(
        1,
        dependencies
    )

    assert result["direct_dependents"] == [
        2, 3
    ]

    assert result["indirect_dependents"] == []


def test_relationships_handle_cycles():

    dependencies = [
        make_dependency(1, 1, 2),
        make_dependency(2, 2, 1)
    ]

    result = get_memory_relationships(
        1,
        dependencies
    )

    assert result["direct_requirements"] == [2]

    assert result["direct_dependents"] == [2]

    assert result["indirect_requirements"] == []

    assert result["indirect_dependents"] == []


# =========================================================
# SECTION 7: DEPENDENCY PATHS
# =========================================================

def test_direct_path(dependencies):

    assert get_dependency_paths(
        2,
        1,
        dependencies
    ) == [[2, 1]]


def test_indirect_path(dependencies):

    assert get_dependency_paths(
        3,
        1,
        dependencies
    ) == [[3, 2, 1]]


def test_reverse_path_not_available(dependencies):

    assert get_dependency_paths(
        1,
        3,
        dependencies
    ) == []


def test_unconnected_path(dependencies):

    assert get_dependency_paths(
        3,
        4,
        dependencies
    ) == []


def test_unknown_dependent(dependencies):

    assert get_dependency_paths(
        999,
        1,
        dependencies
    ) == []


def test_unknown_requirement(dependencies):

    assert get_dependency_paths(
        2,
        999,
        dependencies
    ) == []


def test_empty_dependency_path():

    assert get_dependency_paths(
        2,
        1,
        []
    ) == []


def test_shortest_path_preferred():

    dependencies = [
        make_dependency(1, 2, 1),
        make_dependency(2, 3, 2),
        make_dependency(3, 3, 1)
    ]

    assert get_dependency_paths(
        3,
        1,
        dependencies
    ) == [[3, 1]]


# =========================================================
# SECTION 8: JSON EXPORT
# =========================================================

def test_export_structure(memories, dependencies):

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies
        )
    )

    assert set(result) == {
        "memories",
        "dependencies",
        "statistics",
        "impact_analysis"
    }


def test_export_memories(memories, dependencies):

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies
        )
    )

    assert result["memories"] == memories


def test_export_dependencies(memories, dependencies):

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies
        )
    )

    assert result["dependencies"] == dependencies


def test_export_statistics(memories, dependencies):

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies
        )
    )

    assert result["statistics"] == (
        calculate_dependency_statistics(
            memories,
            dependencies
        )
    )


def test_export_without_impact(memories, dependencies):

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies
        )
    )

    assert result["impact_analysis"] is None


def test_export_with_impact(memories, dependencies):

    impact = {
        "changed_memory_id": 1,
        "direct_dependents": [2, 4],
        "indirect_dependents": [3],
        "total_affected": 3,
        "review_required": True
    }

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies,
            impact
        )
    )

    assert result["impact_analysis"] == impact


def test_empty_export():

    result = json.loads(
        serialize_dependencies([], [])
    )

    assert result["memories"] == []
    assert result["dependencies"] == []

    assert result["statistics"][
        "total_dependencies"
    ] == 0


def test_export_unicode():

    memory = make_memory(
        1,
        subject="सर्वर A"
    )

    result = serialize_dependencies(
        [memory],
        []
    )

    assert "सर्वर A" in result


def test_export_does_not_mutate_data(
    memories,
    dependencies
):

    before_memories = deepcopy(memories)
    before_dependencies = deepcopy(dependencies)

    serialize_dependencies(
        memories,
        dependencies
    )

    assert memories == before_memories

    assert dependencies == before_dependencies


# =========================================================
# SECTION 9: GRAPH HTML GENERATION
# =========================================================

def test_graph_html_generation(graph, memories):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories)
    )

    assert isinstance(html, str)

    assert "<html" in html.lower()

    assert len(html) > 1000


def test_graph_html_contains_memories(
    graph,
    memories
):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories)
    )

    assert "Server A" in html
    assert "Server B" in html
    assert "Server X" in html
    assert "Server C" in html


def test_graph_html_relationship_labels(
    graph,
    memories
):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories),
        show_labels=True
    )

    assert "DEPENDS_ON" in html


def test_graph_html_hide_labels(graph, memories):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories),
        show_labels=False
    )

    assert "DEPENDS_ON" not in html


def test_graph_html_height(graph, memories):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories),
        height=500
    )

    assert "500px" in html


def test_graph_html_selected_memory(
    graph,
    memories
):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories),
        selected_id=1
    )

    assert "#3b82f6" in html


def test_graph_html_direct_dependents(
    graph,
    memories
):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories),
        selected_id=1
    )

    assert "#f59e0b" in html


def test_graph_html_indirect_dependents(
    graph,
    memories
):

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories),
        selected_id=1
    )

    assert "#a855f7" in html


def test_graph_html_missing_memory(graph):

    html = generate_dependency_html(
        graph,
        {}
    )

    assert "Memory record unavailable" in html


def test_graph_html_empty():

    html = generate_dependency_html(
        nx.DiGraph(),
        {}
    )

    assert isinstance(html, str)


def test_graph_html_cyclic(memories):

    graph = create_dependency_graph([
        make_dependency(1, 1, 2),
        make_dependency(2, 2, 1)
    ])

    html = generate_dependency_html(
        graph,
        build_memory_lookup(memories)
    )

    assert isinstance(html, str)


# =========================================================
# SECTION 10: STREAMLIT PAGE INITIALIZATION
# =========================================================

def test_page_initialization():

    app = open_dependency_page()

    assert any(
        item.value == "Dependency Analysis"
        for item in app.title
    )


def test_all_tabs_available():

    app = open_dependency_page()

    labels = [
        tab.label
        for tab in app.tabs
    ]

    for label in [
        "Register Dependency",
        "Impact Analysis",
        "Dependency Network",
        "Dependency Records"
    ]:

        assert label in labels


def test_empty_database_statistics():

    app = open_dependency_page()

    for label in [
        "Total Dependencies",
        "Dependent Memories",
        "Required Memories",
        "Connected Memories",
        "Independent Memories",
        "Longest Dependency Chain"
    ]:

        assert get_metric(app, label) == "0"


def test_empty_network_status():

    app = open_dependency_page()

    assert get_metric(
        app,
        "Network Status"
    ) == "Acyclic"


def test_insufficient_memories():

    app = open_dependency_page()

    assert contains_message(
        app.info,
        "At least two stored memories"
    )


def test_empty_impact_analysis():

    app = open_dependency_page()

    assert contains_message(
        app.info,
        "No memories are available for impact analysis"
    )


def test_empty_network_message():

    app = open_dependency_page()

    assert contains_message(
        app.info,
        "No dependency relationships have been registered"
    )


def test_empty_records_message():

    app = open_dependency_page()

    assert contains_message(
        app.info,
        "No dependency records are available"
    )


def test_export_disabled_empty_database():

    app = open_dependency_page()

    assert get_export_button(
        app
    ).proto.disabled


def test_export_enabled_with_memories(seeded_db):

    app = open_dependency_page()

    assert not get_export_button(
        app
    ).proto.disabled


def test_independent_memory_overview(seeded_db):

    app = open_dependency_page()

    assert get_metric(
        app,
        "Independent Memories"
    ) == "5"

    assert get_metric(
        app,
        "Total Dependencies"
    ) == "0"


# =========================================================
# SECTION 11: DEPENDENCY REGISTRATION UI
# =========================================================

def test_successful_registration(seeded_db):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_db["Server B"],
        seeded_db["Server A"],
        "Required for processing."
    )

    dependencies = get_dependencies()

    assert len(dependencies) == 1

    assert dependencies[0][
        "dependent_memory_id"
    ] == seeded_db["Server B"]

    assert dependencies[0][
        "required_memory_id"
    ] == seeded_db["Server A"]

    assert contains_message(
        app.success,
        "registered successfully"
    )


def test_registration_updates_overview(seeded_db):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_db["Server B"],
        seeded_db["Server A"],
        "Required for processing."
    )

    assert get_metric(
        app,
        "Total Dependencies"
    ) == "1"

    assert get_metric(
        app,
        "Connected Memories"
    ) == "2"

    assert get_metric(
        app,
        "Independent Memories"
    ) == "3"

    assert get_metric(
        app,
        "Longest Dependency Chain"
    ) == "1"


def test_missing_memory_selection(seeded_db):

    app = open_dependency_page()

    register_dependency(
        app,
        reason="Required for processing."
    )

    assert contains_message(
        app.error,
        "Please select both memories"
    )

    assert get_dependencies() == []


def test_missing_dependent_memory(seeded_db):

    app = open_dependency_page()

    register_dependency(
        app,
        required_id=seeded_db["Server A"],
        reason="Required for processing."
    )

    assert contains_message(
        app.error,
        "Please select both memories"
    )

    assert get_dependencies() == []


def test_missing_required_memory(seeded_db):

    app = open_dependency_page()

    register_dependency(
        app,
        dependent_id=seeded_db["Server B"],
        reason="Required for processing."
    )

    assert contains_message(
        app.error,
        "Please select both memories"
    )

    assert get_dependencies() == []


def test_self_dependency_prevention(seeded_db):

    app = open_dependency_page()

    memory_id = seeded_db["Server A"]

    register_dependency(
        app,
        memory_id,
        memory_id,
        "Invalid self-dependency."
    )

    assert contains_message(
        app.error,
        "A memory cannot depend on itself"
    )

    assert get_dependencies() == []


@pytest.mark.parametrize("reason", ["", "   ", "\n"])
def test_empty_reason_validation(seeded_db, reason):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_db["Server B"],
        seeded_db["Server A"],
        reason
    )

    assert contains_message(
        app.error,
        "Dependency reason is required"
    )

    assert get_dependencies() == []


def test_reason_is_trimmed(seeded_db):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_db["Server B"],
        seeded_db["Server A"],
        "   Required for processing.   "
    )

    assert get_dependencies()[0]["reason"] == (
        "Required for processing."
    )


def test_duplicate_dependency_prevention(
    seeded_network
):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_network["Server B"],
        seeded_network["Server A"],
        "Duplicate relationship."
    )

    assert contains_message(
        app.error,
        "This dependency already exists"
    )

    assert len(get_dependencies()) == 3


def test_direct_cycle_prevention(seeded_network):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_network["Server A"],
        seeded_network["Server B"],
        "Invalid reverse relationship."
    )

    assert contains_message(
        app.error,
        "Circular dependency detected"
    )

    assert len(get_dependencies()) == 3


def test_indirect_cycle_prevention(seeded_network):

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_network["Server A"],
        seeded_network["Server X"],
        "Invalid circular relationship."
    )

    assert contains_message(
        app.error,
        "Circular dependency detected"
    )

    assert len(get_dependencies()) == 3


def test_registration_backend_failure(
    seeded_db,
    monkeypatch
):

    def raise_error(*args, **kwargs):

        raise RuntimeError(
            "Test registration failure"
        )

    monkeypatch.setattr(
        dependency_ui,
        "add_dependency",
        raise_error
    )

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_db["Server B"],
        seeded_db["Server A"],
        "Required for processing."
    )

    assert contains_message(
        app.error,
        "Unable to register dependency"
    )

    assert get_dependencies() == []


# =========================================================
# SECTION 12: IMPACT ANALYSIS UI
# =========================================================

def test_root_impact(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server A"]
    )

    assert get_metric(
        app,
        "Direct Dependents"
    ) == "2"

    assert get_metric(
        app,
        "Indirect Dependents"
    ) == "1"

    assert get_metric(
        app,
        "Total Affected"
    ) == "3"

    assert get_metric(
        app,
        "Review Required"
    ) == "Yes"


def test_intermediate_impact(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server B"]
    )

    assert get_metric(
        app,
        "Direct Dependents"
    ) == "1"

    assert get_metric(
        app,
        "Indirect Dependents"
    ) == "0"

    assert get_metric(
        app,
        "Total Affected"
    ) == "1"


def test_leaf_impact(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server X"]
    )

    assert get_metric(
        app,
        "Total Affected"
    ) == "0"

    assert get_metric(
        app,
        "Review Required"
    ) == "No"


def test_independent_impact(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server D"]
    )

    assert get_metric(
        app,
        "Direct Dependents"
    ) == "0"

    assert get_metric(
        app,
        "Indirect Dependents"
    ) == "0"

    assert get_metric(
        app,
        "Review Required"
    ) == "No"


def test_impact_warning(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server A"]
    )

    assert contains_message(
        app.warning,
        "3 memory record(s) may require review"
    )


def test_no_impact_message(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server D"]
    )

    assert contains_message(
        app.success,
        "No dependent memories were found"
    )


def test_direct_requirements_ui(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server X"]
    )

    assert get_metric(
        app,
        "Direct Requirements"
    ) == "1"


def test_indirect_requirements_ui(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server X"]
    )

    assert get_metric(
        app,
        "Indirect Requirements"
    ) == "1"


def test_root_requirements_ui(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server A"]
    )

    assert get_metric(
        app,
        "Direct Requirements"
    ) == "0"

    assert get_metric(
        app,
        "Indirect Requirements"
    ) == "0"


def test_impact_tabs(seeded_network):

    app = open_dependency_page()

    labels = [
        tab.label
        for tab in app.tabs
    ]

    assert "Direct Dependents" in labels
    assert "Indirect Dependents" in labels
    assert "Required Memories" in labels


def test_direct_dependency_path_ui(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server A"]
    )

    expected = (
        f"#{seeded_network['Server B']} Server B"
        " → DEPENDS_ON → "
        f"#{seeded_network['Server A']} Server A"
    )

    assert contains_message(
        app.code,
        expected
    )


def test_indirect_dependency_path_ui(seeded_network):

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server A"]
    )

    expected = (
        f"#{seeded_network['Server X']} Server X"
        " → DEPENDS_ON → "
        f"#{seeded_network['Server B']} Server B"
        " → DEPENDS_ON → "
        f"#{seeded_network['Server A']} Server A"
    )

    assert contains_message(
        app.code,
        expected
    )


def test_impact_backend_failure(
    seeded_db,
    monkeypatch
):

    def raise_error(memory_id):

        raise RuntimeError(
            "Test impact failure"
        )

    monkeypatch.setattr(
        dependency_ui,
        "analyze_impact",
        raise_error
    )

    app = open_dependency_page()

    assert contains_message(
        app.error,
        "Impact analysis failed"
    )


# =========================================================
# SECTION 13: INTERACTIVE NETWORK UI
# =========================================================

def test_network_graph_metrics(seeded_network):

    app = open_dependency_page()

    assert get_metric(
        app,
        "Graph Nodes"
    ) == "4"

    assert get_metric(
        app,
        "Graph Relationships"
    ) == "3"


def test_graph_root_focus(seeded_network):

    app = open_dependency_page()

    select_graph_focus(
        app,
        seeded_network["Server A"]
    )

    assert get_metric(
        app,
        "Graph Nodes"
    ) == "4"

    assert get_metric(
        app,
        "Graph Relationships"
    ) == "3"


def test_graph_intermediate_focus(seeded_network):

    app = open_dependency_page()

    select_graph_focus(
        app,
        seeded_network["Server B"]
    )

    assert get_metric(
        app,
        "Graph Nodes"
    ) == "3"

    assert get_metric(
        app,
        "Graph Relationships"
    ) == "2"


def test_graph_leaf_focus(seeded_network):

    app = open_dependency_page()

    select_graph_focus(
        app,
        seeded_network["Server X"]
    )

    assert get_metric(
        app,
        "Graph Nodes"
    ) == "3"

    assert get_metric(
        app,
        "Graph Relationships"
    ) == "2"


def test_graph_branch_focus(seeded_network):

    app = open_dependency_page()

    select_graph_focus(
        app,
        seeded_network["Server C"]
    )

    assert get_metric(
        app,
        "Graph Nodes"
    ) == "2"

    assert get_metric(
        app,
        "Graph Relationships"
    ) == "1"


def test_graph_restore_all_nodes(seeded_network):

    app = open_dependency_page()

    select_graph_focus(
        app,
        seeded_network["Server C"]
    )

    select_graph_focus(
        app,
        None
    )

    assert get_metric(
        app,
        "Graph Nodes"
    ) == "4"


def test_graph_label_setting(seeded_network):

    app = open_dependency_page()

    app.checkbox(
        key="dependency_show_labels"
    ).set_value(False).run()

    assert not app.exception

    assert app.checkbox(
        key="dependency_show_labels"
    ).value is False


def test_graph_height_setting(seeded_network):

    app = open_dependency_page()

    app.slider(
        key="dependency_graph_height"
    ).set_value(800).run()

    assert not app.exception

    assert app.slider(
        key="dependency_graph_height"
    ).value == 800


def test_graph_render_failure(
    seeded_network,
    monkeypatch
):

    def raise_error(*args, **kwargs):

        raise RuntimeError(
            "Test graph failure"
        )

    monkeypatch.setattr(
        dependency_ui,
        "generate_dependency_html",
        raise_error
    )

    app = open_dependency_page()

    assert contains_message(
        app.error,
        "Unable to render dependency graph"
    )


# =========================================================
# SECTION 14: RECORDS AND PERSISTENCE
# =========================================================

def test_registered_records_count(seeded_network):

    app = open_dependency_page()

    assert get_metric(
        app,
        "Stored Relationships"
    ) == "3"


def test_dependency_record_reasons(seeded_network):

    app = open_dependency_page()

    values = [
        item.value
        for item in app.markdown
    ]

    assert "Server B requires Server A." in values

    assert "Server X requires Server B." in values

    assert "Server C requires Server A." in values


def test_dependency_persistence_after_rerun(
    seeded_network
):

    app = open_dependency_page()

    app.run()

    assert not app.exception

    assert len(get_dependencies()) == 3

    assert get_metric(
        app,
        "Total Dependencies"
    ) == "3"


def test_dependency_persistence_new_session(
    seeded_network
):

    first = open_dependency_page()

    second = open_dependency_page()

    assert get_metric(
        first,
        "Total Dependencies"
    ) == "3"

    assert get_metric(
        second,
        "Total Dependencies"
    ) == "3"


def test_dependency_persistence_after_navigation(
    seeded_network
):

    app = open_dependency_page()

    navigation = app.sidebar.radio[0]

    navigation.set_value("Dashboard").run()

    assert not app.exception

    app.sidebar.radio[0].set_value(
        "Dependency Analysis"
    ).run()

    assert not app.exception

    assert get_metric(
        app,
        "Total Dependencies"
    ) == "3"


def test_dependency_export_enabled(seeded_network):

    app = open_dependency_page()

    assert not get_export_button(
        app
    ).proto.disabled


def test_real_dependency_export(seeded_network):

    memories, dependencies = load_dependency_data()

    impact = analyze_impact(
        seeded_network["Server A"]
    )

    result = json.loads(
        serialize_dependencies(
            memories,
            dependencies,
            impact
        )
    )

    assert len(result["memories"]) == 5

    assert len(result["dependencies"]) == 3

    assert result["impact_analysis"][
        "total_affected"
    ] == 3


# =========================================================
# SECTION 15: KNOWLEDGE GRAPH INTEGRATION
# =========================================================

def test_knowledge_graph_contains_dependencies(
    seeded_network
):

    from core.knowledge_graph import (
        build_memory_graph
    )

    graph = build_memory_graph()

    dependent = (
        f"memory:{seeded_network['Server B']}"
    )

    required = (
        f"memory:{seeded_network['Server A']}"
    )

    edges = graph.get_edge_data(
        dependent,
        required
    )

    assert edges is not None

    assert any(
        edge["relationship"] == "DEPENDS_ON"
        for edge in edges.values()
    )


def test_knowledge_graph_dependency_count(
    seeded_network
):

    from core.knowledge_graph import (
        build_memory_graph,
        get_graph_statistics
    )

    graph = build_memory_graph()

    statistics = get_graph_statistics(
        graph
    )

    assert statistics["relationships"][
        "DEPENDS_ON"
    ] == 3


# =========================================================
# SECTION 16: ERROR HANDLING AND DATA INTEGRITY
# =========================================================

def test_data_loading_failure(monkeypatch):

    def raise_error():

        raise RuntimeError(
            "Test database failure"
        )

    monkeypatch.setattr(
        dependency_ui,
        "load_dependency_data",
        raise_error
    )

    app = open_dependency_page()

    assert contains_message(
        app.error,
        "Unable to load dependency information"
    )


def test_analysis_does_not_modify_memories(
    seeded_network
):

    memories_before = deepcopy(
        database.get_all_memories()
    )

    app = open_dependency_page()

    for memory_id in seeded_network.values():

        select_impact_memory(
            app,
            memory_id
        )

    assert database.get_all_memories() == (
        memories_before
    )


def test_analysis_does_not_modify_dependencies(
    seeded_network
):

    dependencies_before = deepcopy(
        get_dependencies()
    )

    app = open_dependency_page()

    select_impact_memory(
        app,
        seeded_network["Server A"]
    )

    select_graph_focus(
        app,
        seeded_network["Server B"]
    )

    assert get_dependencies() == (
        dependencies_before
    )


def test_registration_preserves_memories(seeded_db):

    before = deepcopy(
        database.get_all_memories()
    )

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_db["Server B"],
        seeded_db["Server A"],
        "Required for processing."
    )

    assert database.get_all_memories() == before


def test_failed_registration_preserves_database(
    seeded_network
):

    memories_before = deepcopy(
        database.get_all_memories()
    )

    dependencies_before = deepcopy(
        get_dependencies()
    )

    app = open_dependency_page()

    register_dependency(
        app,
        seeded_network["Server A"],
        seeded_network["Server X"],
        "Circular relationship."
    )

    assert database.get_all_memories() == (
        memories_before
    )

    assert get_dependencies() == (
        dependencies_before
    )
