

import json
import networkx as nx

from backend import database
from core.memory_engine import get_memory_events
from core.dependency_engine import get_dependencies


STATUS_COLORS = {
    "active": "#22c55e",
    "historical": "#94a3b8",
    "conflicting": "#ef4444",
    "rejected": "#f59e0b"
}


def build_memory_graph(
    memories=None,
    events=None,
    dependencies=None
):
    """Construct a graph from memories, events and dependencies."""

    use_database = memories is None

    if memories is None:
        memories = database.get_all_memories()

    if events is None:
        events = get_memory_events() if use_database else []

    if dependencies is None:
        dependencies = get_dependencies() if use_database else []

    graph = nx.MultiDiGraph()

    for memory in memories:

        memory_id = f"memory:{memory['id']}"
        subject_id = f"subject:{memory['subject']}"
        source_id = f"source:{memory['source']}"

        status = memory["status"]

        # Subject node
        graph.add_node(
            subject_id,
            label=memory["subject"],
            node_type="subject",
            color="#3b82f6"
        )

        # Memory node
        graph.add_node(
            memory_id,
            label=memory["content"],
            node_type="memory",
            predicate=memory["predicate"],
            value=memory["object"],
            status=status,
            confidence=memory["confidence"],
            context=memory["context"],
            valid_from=memory["valid_from"],
            valid_to=memory["valid_to"],
            color=STATUS_COLORS.get(status, "#64748b")
        )

        # Source node
        graph.add_node(
            source_id,
            label=memory["source"],
            node_type="source",
            color="#a855f7"
        )

        # Subject-to-memory relationship
        graph.add_edge(
            subject_id,
            memory_id,
            relationship="HAS_MEMORY",
            label=memory["predicate"]
        )

        # Provenance relationship
        graph.add_edge(
            memory_id,
            source_id,
            relationship="REPORTED_BY",
            label="Reported by"
        )

    # Build relationships using actual audit events.
    for event in events:

        old_id = event["old_memory_id"]
        new_id = event["new_memory_id"]

        if old_id is None:
            continue

        old_node = f"memory:{old_id}"
        new_node = f"memory:{new_id}"

        if old_node not in graph or new_node not in graph:
            continue

        action = event["action"]

        relationships = {
            "REPLACE": "SUPERSEDED_BY",
            "MODIFY": "UPDATED_BY",
            "COEXIST": "COEXISTS_WITH",
            "REJECT": "REJECTED_IN_FAVOR_OF"
        }

        relationship = relationships.get(
            action,
            action
        )

        # A rejected incoming claim conflicts with
        # the existing memory.
        if action == "REJECT":

            graph.add_edge(
                new_node,
                old_node,
                relationship=relationship,
                label=relationship,
                reason=event["reason"]
            )

        else:

            graph.add_edge(
                old_node,
                new_node,
                relationship=relationship,
                label=relationship,
                reason=event["reason"]
            )
        # Add persistent dependency relationships.
    for dependency in dependencies:

        dependent_node = (
            f"memory:{dependency['dependent_memory_id']}"
        )

        required_node = (
            f"memory:{dependency['required_memory_id']}"
        )

        if (
            dependent_node not in graph
            or required_node not in graph
        ):
            continue

        graph.add_edge(
            dependent_node,
            required_node,
            relationship="DEPENDS_ON",
            label="Depends on",
            reason=dependency["reason"]
        )

    return graph        

    


def get_graph_statistics(graph):
    """Return useful statistics about the memory graph."""

    node_types = {}
    memory_statuses = {}
    relationships = {}

    for _, attributes in graph.nodes(data=True):

        node_type = attributes["node_type"]

        node_types[node_type] = (
            node_types.get(node_type, 0) + 1
        )

        if node_type == "memory":

            status = attributes["status"]

            memory_statuses[status] = (
                memory_statuses.get(status, 0) + 1
            )

    for _, _, attributes in graph.edges(data=True):

        relationship = attributes["relationship"]

        relationships[relationship] = (
            relationships.get(relationship, 0) + 1
        )

    return {
        "total_nodes": graph.number_of_nodes(),
        "total_edges": graph.number_of_edges(),
        "node_types": node_types,
        "memory_statuses": memory_statuses,
        "relationships": relationships
    }


def export_graph(graph, output_path):
    """Export the memory graph to a JSON file."""

    data = {
        "nodes": [
            {"id": node_id, **attributes}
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

    with open(output_path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    return data


if __name__ == "__main__":

    database.initialize_database()

    graph = build_memory_graph()

    print("\n===== MEMORY KNOWLEDGE GRAPH =====")

    print("\nGraph statistics:")

    statistics = get_graph_statistics(graph)

    for key, value in statistics.items():

        print(f"{key}: {value}")

    print("\nGraph nodes:")

    for node, attributes in graph.nodes(data=True):

        print(
            node,
            "|",
            attributes["label"]
        )

    print("\nGraph relationships:")

    for source, target, attributes in graph.edges(data=True):

        print(
            source,
            "--",
            attributes["relationship"],
            "-->",
            target
        )
