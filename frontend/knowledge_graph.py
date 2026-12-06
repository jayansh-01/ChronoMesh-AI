import json
from html import escape

import streamlit as st
import streamlit.components.v1 as components

from pyvis.network import Network

from core.knowledge_graph import (
    build_memory_graph,
    get_graph_statistics
)


STATUS_OPTIONS = [
    "active",
    "historical",
    "conflicting",
    "rejected"
]


RELATIONSHIP_COLORS = {
    "HAS_MEMORY": "#64748b",
    "REPORTED_BY": "#a855f7",
    "SUPERSEDED_BY": "#38bdf8",
    "UPDATED_BY": "#22c55e",
    "COEXISTS_WITH": "#14b8a6",
    "REJECTED_IN_FAVOR_OF": "#ef4444",
    "DEPENDS_ON": "#f59e0b"
}


def get_filter_options(graph):
    """Extract available entities and contexts."""

    subjects = sorted({
        data["label"]
        for _, data in graph.nodes(data=True)
        if data["node_type"] == "subject"
    })

    contexts = sorted({
        data["context"]
        for _, data in graph.nodes(data=True)
        if data["node_type"] == "memory"
    })

    return subjects, contexts


def filter_memory_graph(
    graph,
    subjects=None,
    contexts=None,
    statuses=None,
    include_sources=True
):
    """Create a filtered copy of the memory graph."""

    selected_nodes = set()

    for node_id, data in graph.nodes(data=True):

        if data["node_type"] != "memory":
            continue

        if statuses is not None:
            if data["status"] not in statuses:
                continue

        if contexts:
            if data["context"] not in contexts:
                continue

        subject_nodes = [
            parent
            for parent in graph.predecessors(node_id)
            if graph.nodes[parent]["node_type"] == "subject"
        ]

        if subjects:

            matched = any(
                graph.nodes[parent]["label"] in subjects
                for parent in subject_nodes
            )

            if not matched:
                continue

        selected_nodes.add(node_id)

        selected_nodes.update(subject_nodes)

        if include_sources:

            for neighbor in graph.successors(node_id):

                if graph.nodes[neighbor]["node_type"] == "source":

                    selected_nodes.add(neighbor)

    return graph.subgraph(selected_nodes).copy()


def build_node_tooltip(node_id, data):
    """Generate escaped hover information."""

    node_type = data["node_type"]

    lines = [
        escape(str(data["label"])),
        f"Type: {escape(node_type.title())}"
    ]

    if node_type == "memory":

        lines.extend([
            f"Memory ID: {escape(node_id.split(':', 1)[1])}",
            f"Property: {escape(str(data['predicate']))}",
            f"Value: {escape(str(data['value']))}",
            f"Status: {escape(str(data['status']).title())}",
            f"Confidence: {data['confidence']:.1%}",
            f"Context: {escape(str(data['context']))}",
            f"Valid From: {escape(str(data['valid_from']))}",
            f"Valid To: {escape(str(data['valid_to'] or 'Open-ended'))}"
        ])

    return "<br>".join(lines)


def generate_graph_html(
    graph,
    show_edge_labels=True,
    enable_physics=True,
    height=650
):
    """Convert a NetworkX graph into interactive HTML."""

    network = Network(
        height=f"{height}px",
        width="100%",
        directed=True,
        bgcolor="#0e1322",
        font_color="#e2e8f0",
        cdn_resources="in_line"
    )

    # Create graph nodes.
    for node_id, data in graph.nodes(data=True):

        node_type = data["node_type"]

        if node_type == "subject":

            label = data["label"]
            shape = "dot"
            size = 32

        elif node_type == "memory":

            label = (
                f"{data['predicate']}: "
                f"{data['value']}"
            )

            shape = "box"
            size = 24

        else:

            label = data["label"]
            shape = "diamond"
            size = 22

        label = str(label)

        if len(label) > 45:

            label = label[:42] + "..."

        network.add_node(
            node_id,
            label=label,
            title=build_node_tooltip(node_id, data),
            color=data["color"],
            shape=shape,
            size=size,
            borderWidth=2,
            margin=12,
            font={
                "size": 16,
                "color": "#e2e8f0",
                "face": "Arial",
                "strokeWidth": 2,
                "strokeColor": "#0e1322"
            }
        )

    # Create graph relationships.
    for index, (source, target, key, data) in enumerate(
        graph.edges(keys=True, data=True)
    ):

        relationship = data["relationship"]

        label = (
            data.get("label", relationship)
            if show_edge_labels
            else ""
        )

        tooltip = escape(relationship)

        if data.get("reason"):

            tooltip += (
                "<br>"
                + escape(str(data["reason"]))
            )

        network.add_edge(
            source,
            target,
            id=f"edge:{index}",
            label=label,
            title=tooltip,
            color=RELATIONSHIP_COLORS.get(
                relationship,
                "#94a3b8"
            ),
            arrows="to",
            width=2
        )

    # Configure interactive graph behavior.
    options = {

        "autoResize": True,

        "interaction": {
            "hover": True,
            "dragNodes": True,
            "dragView": True,
            "zoomView": True,
            "navigationButtons": True,
            "tooltipDelay": 150,
            "keyboard": {
                "enabled": False
            }
        },

        "layout": {
            "randomSeed": 42,
            "improvedLayout": True
        },

        "physics": {
            "enabled": enable_physics,
            "solver": "barnesHut",

            "barnesHut": {
                "gravitationalConstant": -1800,
                "centralGravity": 0.8,
                "springLength": 140,
                "springConstant": 0.06,
                "damping": 0.4,
                "avoidOverlap": 0.6
            },

            "maxVelocity": 30,
            "minVelocity": 0.5,

            "stabilization": {
                "enabled": True,
                "iterations": 1000,
                "updateInterval": 50,
                "fit": True
            }
        },

        "edges": {

            "smooth": {
                "enabled": True,
                "type": "continuous"
            },

            "font": {
                "size": 12,
                "color": "#cbd5e1",
                "strokeWidth": 4,
                "strokeColor": "#0e1322",
                "align": "middle"
            },

            "arrows": {
                "to": {
                    "enabled": True,
                    "scaleFactor": 0.7
                }
            }
        }
    }

    network.set_options(json.dumps(options))

    graph_html = network.generate_html(
        notebook=False
    )

    # Match the Streamlit dark theme.
    custom_style = """
    <style>

        html, body {
            background-color: #0e1322 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden;
        }

        .card {
            background-color: #0e1322 !important;
            border: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }

        #mynetwork {
            background-color: #0e1322 !important;
            border: 1px solid #334155 !important;
            border-radius: 12px;
            box-sizing: border-box;
        }

    </style>
    """

    graph_html = graph_html.replace(
        "</head>",
        custom_style + "</head>",
        1
    )

    # Automatically fit and center the graph.
    fit_script = """
    <script>

        if (typeof network !== "undefined" && network) {

            function fitChronoMeshGraph() {

                network.fit({
                    animation: false
                });

            }

            network.once(
                "stabilizationIterationsDone",
                fitChronoMeshGraph
            );

            network.once(
                "stabilized",
                fitChronoMeshGraph
            );

            requestAnimationFrame(function () {

                requestAnimationFrame(
                    fitChronoMeshGraph
                );

            });

        }

    </script>
    """

    graph_html = graph_html.replace(
        "</body>",
        fit_script + "</body>",
        1
    )

    return graph_html


def serialize_graph(graph):
    """Serialize the displayed graph for JSON download."""

    data = {
        "nodes": [
            {
                "id": node_id,
                **attributes
            }
            for node_id, attributes
            in graph.nodes(data=True)
        ],

        "edges": [
            {
                "source": source,
                "target": target,
                "key": key,
                **attributes
            }
            for source, target, key, attributes
            in graph.edges(keys=True, data=True)
        ]
    }

    return json.dumps(
        data,
        indent=4,
        ensure_ascii=False
    )


def render_graph_statistics(graph):
    """Display statistics for the visible graph."""

    statistics = get_graph_statistics(graph)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Graph Nodes",
        statistics["total_nodes"]
    )

    col2.metric(
        "Relationships",
        statistics["total_edges"]
    )

    col3.metric(
        "Entities",
        statistics["node_types"].get("subject", 0)
    )

    col4.metric(
        "Memory Nodes",
        statistics["node_types"].get("memory", 0)
    )

    with st.expander("Relationship Distribution"):

        if statistics["relationships"]:

            rows = [
                {
                    "Relationship": relationship,
                    "Count": count
                }
                for relationship, count
                in sorted(
                    statistics["relationships"].items()
                )
            ]

            st.dataframe(
                rows,
                hide_index=True,
                width="stretch"
            )

        else:

            st.caption("No relationships available.")


def render_graph_legend():
    """Explain graph node colors."""

    st.markdown("""
**Graph Legend**

🔵 Entity / Subject  
🟢 Active memory  
⚪ Historical memory  
🔴 Conflicting memory  
🟠 Rejected memory  
🟣 Information source
    """)


def render_node_details(graph):
    """Display structured details of selected memory nodes."""

    memories = {
        node_id: data
        for node_id, data in graph.nodes(data=True)
        if data["node_type"] == "memory"
    }

    if not memories:

        return

    with st.expander("Inspect Memory Nodes"):

        selected = st.selectbox(
            "Select a memory",
            options=list(memories),
            format_func=lambda node_id: (
                f"Memory #{node_id.split(':', 1)[1]}"
                f" — {memories[node_id]['label']}"
            ),
            key="graph_inspected_memory"
        )

        data = memories[selected]

        st.write(
            "**Original Evidence:**",
            data["label"]
        )

        left, right = st.columns(2)

        with left:

            st.write(
                "**Property:**",
                data["predicate"]
            )

            st.write(
                "**Value:**",
                data["value"]
            )

            st.write(
                "**Status:**",
                data["status"].title()
            )

            st.write(
                "**Confidence:**",
                f"{data['confidence']:.1%}"
            )

        with right:

            st.write(
                "**Context:**",
                data["context"]
            )

            st.write(
                "**Valid From:**",
                data["valid_from"]
            )

            st.write(
                "**Valid To:**",
                data["valid_to"] or "Open-ended"
            )

        st.markdown("#### Connected Relationships")

        relationships = []

        for source, target, attributes in graph.in_edges(
            selected,
            data=True
        ):

            relationships.append({
                "Direction": "Incoming",
                "Connected Node": graph.nodes[source]["label"],
                "Relationship": attributes["relationship"]
            })

        for source, target, attributes in graph.out_edges(
            selected,
            data=True
        ):

            relationships.append({
                "Direction": "Outgoing",
                "Connected Node": graph.nodes[target]["label"],
                "Relationship": attributes["relationship"]
            })

        if relationships:

            st.dataframe(
                relationships,
                hide_index=True,
                width="stretch"
            )

        else:

            st.caption("No visible relationships.")


def render_knowledge_graph():
    """Render the interactive knowledge graph page."""

    st.title("Knowledge Graph")

    st.caption(
        "Explore connections between entities, "
        "memories, information sources and "
        "knowledge evolution."
    )

    with st.expander("How the knowledge graph works"):

        st.markdown("""
- Entities represent subjects in stored knowledge.
- Memory nodes represent factual statements.
- Source nodes identify where information originated.
- Directed edges represent actual stored relationships.
- Historical relationships show knowledge evolution.
- Conflict relationships expose disputed information.
- Dependency relationships connect related memories.
        """)

    try:

        graph = build_memory_graph()

    except Exception as error:

        st.error(
            f"Unable to build knowledge graph: {error}"
        )

        return

    if graph.number_of_nodes() == 0:

        st.info(
            "No memories are available yet. "
            "Add information to generate a knowledge graph."
        )

        return

    subjects, contexts = get_filter_options(graph)

    st.markdown("### Graph Filters")

    left, right = st.columns(2)

    with left:

        selected_subjects = st.multiselect(
            "Entities",
            options=subjects,
            placeholder="All entities",
            key="graph_subject_filter"
        )

    with right:

        selected_contexts = st.multiselect(
            "Contexts",
            options=contexts,
            placeholder="All contexts",
            key="graph_context_filter"
        )

    selected_statuses = st.multiselect(
        "Memory statuses",
        options=STATUS_OPTIONS,
        default=STATUS_OPTIONS,
        format_func=str.title,
        key="graph_status_filter"
    )

    with st.expander("Visualization Settings"):

        col1, col2, col3 = st.columns(3)

        include_sources = col1.checkbox(
            "Show information sources",
            value=True,
            key="graph_show_sources"
        )

        show_edge_labels = col2.checkbox(
            "Show relationship labels",
            value=True,
            key="graph_show_labels"
        )

        enable_physics = col3.checkbox(
            "Enable graph physics",
            value=True,
            key="graph_physics"
        )

        height = st.slider(
            "Graph height",
            min_value=400,
            max_value=1000,
            value=650,
            step=50,
            key="graph_height"
        )

    filtered_graph = filter_memory_graph(
        graph,
        subjects=selected_subjects,
        contexts=selected_contexts,
        statuses=selected_statuses,
        include_sources=include_sources
    )

    st.divider()

    render_graph_statistics(filtered_graph)

    if filtered_graph.number_of_nodes() == 0:

        st.warning(
            "No memories match the selected graph filters."
        )

        return

    st.markdown("### Interactive Memory Network")

    st.caption(
        "Drag nodes to reposition them, scroll to zoom, "
        "and hover over nodes or relationships "
        "to view additional information."
    )

    try:

        graph_html = generate_graph_html(
            filtered_graph,
            show_edge_labels=show_edge_labels,
            enable_physics=enable_physics,
            height=height
        )

        components.html(
            graph_html,
            height=height + 20,
            scrolling=False
        )

    except Exception as error:

        st.error(
            f"Graph visualization failed: {error}"
        )

    render_graph_legend()

    render_node_details(filtered_graph)

    st.divider()

    st.download_button(
        "Download Graph JSON",
        data=serialize_graph(filtered_graph),
        file_name="chronomesh_knowledge_graph.json",
        mime="application/json",
        key="download_knowledge_graph"
    )