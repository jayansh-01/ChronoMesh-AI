
import json
from html import escape

import networkx as nx
import streamlit as st
import streamlit.components.v1 as components

from pyvis.network import Network

from backend import database

from core.dependency_engine import (
    add_dependency,
    get_dependencies,
    analyze_impact
)


STATUS_COLORS = {
    "active": "#22c55e",
    "historical": "#94a3b8",
    "conflicting": "#ef4444",
    "rejected": "#f59e0b"
}


# =========================================================
# DATA LOADING
# =========================================================

def load_dependency_data():
    """Load existing memories and persistent dependencies."""

    memories = database.get_all_memories()

    dependencies = get_dependencies()

    return memories, dependencies


def build_memory_lookup(memories):
    """Index memories by their database IDs."""

    return {
        memory["id"]: memory
        for memory in memories
    }


def format_memory_label(memory):
    """Create a readable memory selection label."""

    return (
        f"#{memory['id']} | "
        f"{memory['subject']} — "
        f"{memory['predicate']}: "
        f"{memory['object']} "
        f"({memory['status'].title()})"
    )


def get_memory_label(memory_id, lookup):

    memory = lookup.get(memory_id)

    if memory is None:

        return f"Memory #{memory_id} — unavailable"

    return format_memory_label(memory)


# =========================================================
# DEPENDENCY GRAPH AND STATISTICS
# =========================================================

def create_dependency_graph(dependencies):
    """Construct a directed graph from stored relationships."""

    graph = nx.DiGraph()

    for dependency in dependencies:

        graph.add_edge(
            dependency["dependent_memory_id"],
            dependency["required_memory_id"],
            reason=dependency["reason"]
        )

    return graph


def calculate_dependency_statistics(
    memories,
    dependencies
):
    """Calculate dependency network statistics."""

    graph = create_dependency_graph(
        dependencies
    )

    dependent_ids = {
        item["dependent_memory_id"]
        for item in dependencies
    }

    required_ids = {
        item["required_memory_id"]
        for item in dependencies
    }

    connected_ids = (
        dependent_ids | required_ids
    )

    memory_ids = {
        memory["id"]
        for memory in memories
    }

    is_acyclic = (
        nx.is_directed_acyclic_graph(graph)
    )

    longest_chain = 0

    if graph.number_of_nodes() and is_acyclic:

        longest_chain = (
            nx.dag_longest_path_length(graph)
        )

    return {
        "total_memories": len(memories),
        "total_dependencies": len(dependencies),
        "dependent_memories": len(dependent_ids),
        "required_memories": len(required_ids),
        "connected_memories": len(connected_ids),
        "independent_memories": len(
            memory_ids - connected_ids
        ),
        "is_acyclic": is_acyclic,
        "longest_chain": longest_chain
    }


def get_memory_relationships(
    memory_id,
    dependencies
):
    """Find direct and indirect dependency relationships."""

    graph = create_dependency_graph(
        dependencies
    )

    if memory_id not in graph:

        return {
            "direct_requirements": [],
            "indirect_requirements": [],
            "direct_dependents": [],
            "indirect_dependents": []
        }

    direct_requirements = set(
        graph.successors(memory_id)
    )

    all_requirements = nx.descendants(
        graph,
        memory_id
    )

    direct_dependents = set(
        graph.predecessors(memory_id)
    )

    all_dependents = nx.ancestors(
        graph,
        memory_id
    )

    return {
        "direct_requirements": sorted(
            direct_requirements
        ),
        "indirect_requirements": sorted(
            all_requirements
            - direct_requirements
        ),
        "direct_dependents": sorted(
            direct_dependents
        ),
        "indirect_dependents": sorted(
            all_dependents
            - direct_dependents
        )
    }


def get_dependency_paths(
    dependent_id,
    required_id,
    dependencies
):
    """Find one shortest path for a dependency relationship."""

    graph = create_dependency_graph(
        dependencies
    )

    if (
        dependent_id not in graph
        or required_id not in graph
    ):

        return []

    if not nx.has_path(
        graph,
        dependent_id,
        required_id
    ):

        return []

    return [
        nx.shortest_path(
            graph,
            dependent_id,
            required_id
        )
    ]


# =========================================================
# JSON EXPORT
# =========================================================

def serialize_dependencies(
    memories,
    dependencies,
    impact=None
):
    """Serialize dependency data without modifying it."""

    data = {
        "memories": memories,
        "dependencies": dependencies,
        "statistics": (
            calculate_dependency_statistics(
                memories,
                dependencies
            )
        ),
        "impact_analysis": impact
    }

    return json.dumps(
        data,
        indent=4,
        ensure_ascii=False
    )


# =========================================================
# MEMORY DISPLAY
# =========================================================

def render_memory_status(status):

    label = status.title()

    if status == "active":

        st.success(label)

    elif status == "historical":

        st.info(label)

    elif status == "conflicting":

        st.error(label)

    elif status == "rejected":

        st.warning(label)

    else:

        st.write(label)


def render_memory_card(memory):

    with st.container(border=True):

        left, right = st.columns([4, 1])

        with left:

            st.markdown(
                f"### Memory #{memory['id']}"
            )

        with right:

            render_memory_status(
                memory["status"]
            )

        st.write(
            f"{memory['subject']} — "
            f"{memory['predicate']} — "
            f"{memory['object']}"
        )

        st.markdown("**Recorded statement**")

        st.info(memory["content"])

        first, second = st.columns(2)

        with first:

            st.markdown("**Information source**")

            st.write(memory["source"])

            st.markdown("**Context**")

            st.write(memory["context"])

        with second:

            st.markdown("**Valid from**")

            st.write(memory["valid_from"])

            st.markdown("**Valid to**")

            st.write(
                memory["valid_to"]
                or "Open-ended"
            )

        confidence = float(
            memory["confidence"]
        )

        st.metric(
            "Stored memory confidence",
            f"{confidence:.1%}"
        )

        st.progress(
            max(0.0, min(confidence, 1.0))
        )


def render_memory_group(
    title,
    memory_ids,
    lookup,
    empty_message
):

    st.subheader(title)

    if not memory_ids:

        st.info(empty_message)

        return

    for memory_id in memory_ids:

        memory = lookup.get(memory_id)

        if memory is None:

            st.warning(
                f"Memory #{memory_id} "
                "is unavailable."
            )

            continue

        render_memory_card(memory)


# =========================================================
# OVERVIEW
# =========================================================

def render_dependency_overview(
    memories,
    dependencies
):

    st.subheader("Dependency Overview")

    statistics = (
        calculate_dependency_statistics(
            memories,
            dependencies
        )
    )

    first, second, third, fourth = (
        st.columns(4)
    )

    first.metric(
        "Total Dependencies",
        statistics["total_dependencies"]
    )

    second.metric(
        "Dependent Memories",
        statistics["dependent_memories"]
    )

    third.metric(
        "Required Memories",
        statistics["required_memories"]
    )

    fourth.metric(
        "Connected Memories",
        statistics["connected_memories"]
    )

    first, second, third = st.columns(3)

    first.metric(
        "Independent Memories",
        statistics["independent_memories"]
    )

    second.metric(
        "Longest Dependency Chain",
        statistics["longest_chain"]
    )

    third.metric(
        "Network Status",
        (
            "Acyclic"
            if statistics["is_acyclic"]
            else "Cycle detected"
        )
    )

    st.caption(
        "Dependency counts represent explicitly "
        "registered memory relationships. "
        "Chain length is measured in edges."
    )

    if not statistics["is_acyclic"]:

        st.warning(
            "A circular dependency exists in "
            "the stored network. Review the "
            "relationships before adding more."
        )


# =========================================================
# DEPENDENCY REGISTRATION
# =========================================================

def render_dependency_registration(
    memories,
    dependencies
):

    st.subheader("Register Dependency")

    st.caption(
        "Connect a dependent memory to another "
        "memory that it requires."
    )

    if len(memories) < 2:

        st.info(
            "At least two stored memories are "
            "required to register a dependency."
        )

        return

    lookup = build_memory_lookup(
        memories
    )

    memory_ids = sorted(
        lookup.keys()
    )

    if "dependency_success_message" in st.session_state:

        st.success(
            st.session_state.pop(
                "dependency_success_message"
            )
        )

    with st.form(
        "dependency_registration_form",
        clear_on_submit=False
    ):

        first, second = st.columns(2)

        with first:

            dependent_id = st.selectbox(
                "Dependent memory",
                options=memory_ids,
                index=None,
                format_func=lambda item: (
                    get_memory_label(
                        item,
                        lookup
                    )
                ),
                key="dependency_dependent_id",
                placeholder="Select dependent memory"
            )

        with second:

            required_id = st.selectbox(
                "Required memory",
                options=memory_ids,
                index=None,
                format_func=lambda item: (
                    get_memory_label(
                        item,
                        lookup
                    )
                ),
                key="dependency_required_id",
                placeholder="Select required memory"
            )

        reason = st.text_area(
            "Dependency reason",
            placeholder=(
                "Example: Application X requires "
                "the Python environment on Server A."
            ),
            key="dependency_reason"
        )

        st.caption(
            "Direction: Dependent memory "
            "→ DEPENDS_ON → Required memory"
        )

        submitted = st.form_submit_button(
            "Register Dependency",
            type="primary"
        )

    if not submitted:

        return

    if (
        dependent_id is None
        or required_id is None
    ):

        st.error(
            "Please select both memories."
        )

        return

    if dependent_id == required_id:

        st.error(
            "A memory cannot depend on itself."
        )

        return

    if not reason.strip():

        st.error(
            "Dependency reason is required."
        )

        return

    duplicate = any(
        item["dependent_memory_id"] == dependent_id
        and item["required_memory_id"] == required_id
        for item in dependencies
    )

    if duplicate:

        st.error(
            "This dependency already exists."
        )

        return

    try:

        dependency_id = add_dependency(
            dependent_id,
            required_id,
            reason.strip()
        )

    except ValueError as error:

        st.error(str(error))

        return

    except Exception as error:

        st.error(
            f"Unable to register dependency: {error}"
        )

        return

    st.session_state[
        "dependency_success_message"
    ] = (
        f"Dependency #{dependency_id} "
        "registered successfully."
    )

    st.rerun()


# =========================================================
# IMPACT ANALYSIS
# =========================================================

def render_dependency_path(
    memory_id,
    changed_id,
    dependencies,
    lookup
):

    paths = get_dependency_paths(
        memory_id,
        changed_id,
        dependencies
    )

    if not paths:

        return

    for path in paths:

        labels = [
            (
                f"#{item} "
                f"{lookup[item]['subject']}"
                if item in lookup
                else f"Memory #{item}"
            )
            for item in path
        ]

        st.code(
            " → DEPENDS_ON → ".join(labels),
            language=None
        )


def render_impact_analysis(
    memories,
    dependencies
):

    st.subheader("Memory Impact Analysis")

    st.caption(
        "Identify memories potentially affected "
        "if a selected memory changes."
    )

    if not memories:

        st.info(
            "No memories are available for "
            "impact analysis."
        )

        return None

    lookup = build_memory_lookup(
        memories
    )

    selected_id = st.selectbox(
        "Select a memory to analyze",
        options=sorted(lookup.keys()),
        format_func=lambda item: (
            get_memory_label(item, lookup)
        ),
        key="dependency_impact_memory"
    )

    st.markdown("### Selected Memory")

    render_memory_card(
        lookup[selected_id]
    )

    try:

        impact = analyze_impact(
            selected_id
        )

    except Exception as error:

        st.error(
            f"Impact analysis failed: {error}"
        )

        return None

    relationships = get_memory_relationships(
        selected_id,
        dependencies
    )

    st.divider()

    st.subheader("Potential Change Impact")

    first, second, third, fourth = (
        st.columns(4)
    )

    first.metric(
        "Direct Dependents",
        len(impact["direct_dependents"])
    )

    second.metric(
        "Indirect Dependents",
        len(impact["indirect_dependents"])
    )

    third.metric(
        "Total Affected",
        impact["total_affected"]
    )

    fourth.metric(
        "Review Required",
        (
            "Yes"
            if impact["review_required"]
            else "No"
        )
    )

    if impact["review_required"]:

        st.warning(
            f"{impact['total_affected']} "
            "memory record(s) may require review "
            "if the selected memory changes."
        )

    else:

        st.success(
            "No dependent memories were found "
            "for the selected memory."
        )

    st.caption(
        "Potential impact does not prove that "
        "a dependent memory is incorrect. "
        "Analysis does not modify memory statuses."
    )

    direct_tab, indirect_tab, requirements_tab = (
        st.tabs([
            "Direct Dependents",
            "Indirect Dependents",
            "Required Memories"
        ])
    )

    with direct_tab:

        render_memory_group(
            "Directly Affected Memories",
            impact["direct_dependents"],
            lookup,
            "No direct dependent memories found."
        )

        for memory_id in impact["direct_dependents"]:

            render_dependency_path(
                memory_id,
                selected_id,
                dependencies,
                lookup
            )

    with indirect_tab:

        render_memory_group(
            "Indirectly Affected Memories",
            impact["indirect_dependents"],
            lookup,
            "No indirect dependent memories found."
        )

        if impact["indirect_dependents"]:

            st.markdown(
                "### Dependency Propagation Paths"
            )

        for memory_id in impact["indirect_dependents"]:

            render_dependency_path(
                memory_id,
                selected_id,
                dependencies,
                lookup
            )

    with requirements_tab:

        first, second = st.columns(2)

        first.metric(
            "Direct Requirements",
            len(
                relationships[
                    "direct_requirements"
                ]
            )
        )

        second.metric(
            "Indirect Requirements",
            len(
                relationships[
                    "indirect_requirements"
                ]
            )
        )

        render_memory_group(
            "Direct Requirements",
            relationships["direct_requirements"],
            lookup,
            "No direct requirements found."
        )

        render_memory_group(
            "Indirect Requirements",
            relationships["indirect_requirements"],
            lookup,
            "No indirect requirements found."
        )

    return impact


# =========================================================
# INTERACTIVE GRAPH
# =========================================================

def generate_dependency_html(
    graph,
    lookup,
    selected_id=None,
    height=650,
    show_labels=True
):

    network = Network(
        height=f"{height}px",
        width="100%",
        directed=True,
        bgcolor="#0f1422",
        font_color="#e2e8f0",
        cdn_resources="in_line"
    )

    direct = set()

    indirect = set()

    if selected_id in graph:

        direct = set(
            graph.predecessors(selected_id)
        )

        indirect = (
            nx.ancestors(graph, selected_id)
            - direct
        )

    for memory_id in graph.nodes:

        memory = lookup.get(memory_id)

        if memory:

            label = (
                f"#{memory_id} {memory['subject']}\n"
                f"{memory['predicate']}: "
                f"{memory['object']}"
            )

            title = (
                f"<b>Memory #{memory_id}</b><br>"
                f"{escape(str(memory['content']))}<br>"
                f"Context: "
                f"{escape(str(memory['context']))}<br>"
                f"Status: "
                f"{escape(str(memory['status']))}<br>"
                f"Source: "
                f"{escape(str(memory['source']))}"
            )

            color = STATUS_COLORS.get(
                memory["status"],
                "#64748b"
            )

        else:

            label = f"Memory #{memory_id}"

            title = "Memory record unavailable"

            color = "#64748b"

        if memory_id == selected_id:

            color = "#3b82f6"

        elif memory_id in direct:

            color = "#f59e0b"

        elif memory_id in indirect:

            color = "#a855f7"

        network.add_node(
            memory_id,
            label=label,
            title=title,
            color=color,
            shape="box",
            margin=12,
            font={
                "size": 16,
                "color": "#ffffff"
            }
        )

    for dependent, required, attributes in (
        graph.edges(data=True)
    ):

        network.add_edge(
            dependent,
            required,
            label=(
                "DEPENDS_ON"
                if show_labels
                else ""
            ),
            title=escape(
                str(attributes.get("reason", ""))
            ),
            color="#94a3b8",
            arrows="to",
            width=2
        )

    options = {
        "layout": {
            "hierarchical": {
                "enabled": True,
                "direction": "DU",
                "sortMethod": "directed",
                "levelSeparation": 190,
                "nodeSpacing": 220,
                "treeSpacing": 250
            }
        },
        "physics": {
            "enabled": False
        },
        "interaction": {
            "hover": True,
            "navigationButtons": True,
            "dragNodes": True,
            "dragView": True,
            "zoomView": True
        },
        "edges": {
            "smooth": False,
            "font": {
                "size": 12,
                "color": "#e2e8f0",
                "strokeWidth": 0
            }
        }
    }

    if not nx.is_directed_acyclic_graph(graph):

        options["layout"]["hierarchical"][
            "enabled"
        ] = False

    network.set_options(
        json.dumps(options)
    )

    return network.generate_html()


def render_dependency_network(
    memories,
    dependencies
):

    st.subheader("Interactive Dependency Network")

    if not dependencies:

        st.info(
            "No dependency relationships have "
            "been registered yet."
        )

        return

    lookup = build_memory_lookup(
        memories
    )

    graph = create_dependency_graph(
        dependencies
    )

    selected_id = st.selectbox(
        "Focus on a memory",
        options=[
            None,
            *sorted(graph.nodes)
        ],
        format_func=lambda item: (
            "All connected memories"
            if item is None
            else get_memory_label(
                item,
                lookup
            )
        ),
        key="dependency_graph_focus"
    )

    with st.expander(
        "Visualization Settings"
    ):

        show_labels = st.checkbox(
            "Show relationship labels",
            value=True,
            key="dependency_show_labels"
        )

        height = st.slider(
            "Graph height",
            min_value=350,
            max_value=1000,
            value=650,
            step=50,
            key="dependency_graph_height"
        )

    if selected_id is not None:

        related_nodes = (
            {selected_id}
            | nx.ancestors(
                graph,
                selected_id
            )
            | nx.descendants(
                graph,
                selected_id
            )
        )

        graph = graph.subgraph(
            related_nodes
        ).copy()

    first, second = st.columns(2)

    first.metric(
        "Graph Nodes",
        graph.number_of_nodes()
    )

    second.metric(
        "Graph Relationships",
        graph.number_of_edges()
    )

    st.caption(
        "Arrows point from dependent memories "
        "toward their requirements. "
        "Hover over nodes and relationships "
        "to inspect recorded details."
    )

    try:

        html = generate_dependency_html(
            graph,
            lookup,
            selected_id=selected_id,
            height=height,
            show_labels=show_labels
        )

        components.html(
            html,
            height=height + 30,
            scrolling=False
        )

    except Exception as error:

        st.error(
            f"Unable to render dependency graph: "
            f"{error}"
        )

    st.markdown("### Graph Legend")

    if selected_id is not None:

        st.markdown(
            "🔵 Selected memory  \n"
            "🟠 Direct dependent  \n"
            "🟣 Indirect dependent"
        )

    st.markdown(
        "🟢 Active memory  \n"
        "⚪ Historical memory  \n"
        "🔴 Conflicting memory  \n"
        "🟡 Rejected memory"
    )


# =========================================================
# DEPENDENCY RECORDS
# =========================================================

def render_dependency_records(
    memories,
    dependencies
):

    st.subheader("Registered Dependency Records")

    if not dependencies:

        st.info(
            "No dependency records are available."
        )

        return

    lookup = build_memory_lookup(
        memories
    )

    st.metric(
        "Stored Relationships",
        len(dependencies)
    )

    for dependency in dependencies:

        dependent_id = dependency[
            "dependent_memory_id"
        ]

        required_id = dependency[
            "required_memory_id"
        ]

        with st.container(border=True):

            st.markdown(
                f"### Dependency #{dependency['id']}"
            )

            first, second = st.columns(2)

            with first:

                st.markdown(
                    "**Dependent memory**"
                )

                st.write(
                    get_memory_label(
                        dependent_id,
                        lookup
                    )
                )

            with second:

                st.markdown(
                    "**Required memory**"
                )

                st.write(
                    get_memory_label(
                        required_id,
                        lookup
                    )
                )

            st.code(
                f"Memory #{dependent_id} "
                f"→ DEPENDS_ON → "
                f"Memory #{required_id}",
                language=None
            )

            st.markdown(
                "**Dependency reason**"
            )

            st.write(
                dependency["reason"]
            )

            st.caption(
                f"Created at: "
                f"{dependency.get('created_at', 'Unknown')}"
            )


# =========================================================
# MAIN PAGE
# =========================================================

def render_dependency_analysis():
    """Render the complete Dependency Analysis page."""

    st.title("Dependency Analysis")

    st.caption(
        "Explore memory relationships, "
        "dependency chains and potential "
        "change propagation."
    )

    with st.expander(
        "How dependency analysis works"
    ):

        st.markdown(
            """
            A dependency connects a memory to
            another memory that it requires.

            **Direct dependency:** A memory directly
            requires another memory.

            **Indirect dependency:** A memory depends
            on another through an intermediate memory.

            **Impact analysis:** Identifies memories
            that may require review when a required
            memory changes.

            **Circular dependency protection:**
            Relationships that create dependency
            cycles are rejected.

            Dependencies are associated with memory
            record IDs, not just entity names.
            Historical records and their relationships
            remain available for auditing.

            Impact analysis does not automatically
            invalidate dependent memories.
            """
        )

    try:

        memories, dependencies = (
            load_dependency_data()
        )

    except Exception as error:

        st.error(
            "Unable to load dependency information: "
            f"{error}"
        )

        return

    render_dependency_overview(
        memories,
        dependencies
    )

    st.divider()

    (
        registration_tab,
        impact_tab,
        graph_tab,
        records_tab
    ) = st.tabs([
        "Register Dependency",
        "Impact Analysis",
        "Dependency Network",
        "Dependency Records"
    ])

    with registration_tab:

        render_dependency_registration(
            memories,
            dependencies
        )

    with impact_tab:

        impact = render_impact_analysis(
            memories,
            dependencies
        )

    with graph_tab:

        render_dependency_network(
            memories,
            dependencies
        )

    with records_tab:

        render_dependency_records(
            memories,
            dependencies
        )

    st.divider()

    st.download_button(
        label="Export Dependency Report as JSON",
        data=serialize_dependencies(
            memories,
            dependencies,
            impact
        ),
        file_name=(
            "chronomesh_dependency_report.json"
        ),
        mime="application/json",
        disabled=not bool(memories),
        key="dependency_export"
    )
