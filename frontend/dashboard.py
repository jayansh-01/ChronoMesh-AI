
from collections import Counter

import pandas as pd
import streamlit as st

from backend import database
from core.memory_engine import get_memory_events


STATUS_COLORS = {
    "active": "#22c55e",
    "historical": "#94a3b8",
    "conflicting": "#ef4444",
    "rejected": "#f59e0b"
}


def calculate_statistics(memories):
    """Calculate analytics from stored memories."""

    statuses = Counter(
        memory["status"]
        for memory in memories
    )

    subjects = {
        memory["subject"].strip().casefold()
        for memory in memories
    }

    sources = {
        memory["source"].strip().casefold()
        for memory in memories
    }

    average_confidence = (
        sum(
            memory["confidence"]
            for memory in memories
        ) / len(memories)
        if memories else 0.0
    )

    return {
        "total": len(memories),
        "active": statuses.get("active", 0),
        "historical": statuses.get("historical", 0),
        "conflicting": statuses.get("conflicting", 0),
        "rejected": statuses.get("rejected", 0),
        "unique_subjects": len(subjects),
        "unique_sources": len(sources),
        "average_confidence": average_confidence
    }


def get_dashboard_statistics():
    """Retrieve analytics from the database."""

    memories = database.get_all_memories()

    return calculate_statistics(memories)


def render_metrics(statistics):
    """Display primary and secondary metrics."""

    columns = st.columns(5)

    metrics = [
        ("Total Memories", "total"),
        ("Active", "active"),
        ("Historical", "historical"),
        ("Conflicting", "conflicting"),
        ("Rejected", "rejected")
    ]

    for column, (label, key) in zip(columns, metrics):

        column.metric(
            label,
            statistics[key]
        )

    st.divider()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Average Confidence",
        (
            f"{statistics['average_confidence']:.1%}"
            if statistics["total"] else "N/A"
        )
    )

    col2.metric(
        "Unique Entities",
        statistics["unique_subjects"]
    )

    col3.metric(
        "Information Sources",
        statistics["unique_sources"]
    )


def render_status_distribution(statistics):
    """Visualize memory status distribution."""

    st.subheader("Memory Status Distribution")

    if statistics["total"] == 0:

        st.info("No memory statistics available yet.")

        return

    chart_data = pd.DataFrame({
        "Status": [
            "Active",
            "Historical",
            "Conflicting",
            "Rejected"
        ],
        "Active": [
            statistics["active"], 0, 0, 0
        ],
        "Historical": [
            0, statistics["historical"], 0, 0
        ],
        "Conflicting": [
            0, 0, statistics["conflicting"], 0
        ],
        "Rejected": [
            0, 0, 0, statistics["rejected"]
        ]
    })

    st.bar_chart(
        chart_data,
        x="Status",
        y=[
            "Active",
            "Historical",
            "Conflicting",
            "Rejected"
        ],
        color=list(STATUS_COLORS.values()),
        height=300
    )

    active_percentage = (
        statistics["active"]
        / statistics["total"]
    )

    st.caption(
        f"Active memories: {active_percentage:.1%}"
    )

    st.progress(active_percentage)


def render_decision_distribution(events):
    """Display AI memory decision statistics."""

    st.subheader("Memory Decision Distribution")

    if not events:

        st.info("No recorded memory decisions yet.")

        return

    decisions = Counter(
        event["action"]
        for event in events
    )

    chart_data = pd.DataFrame({
        "Decision": list(decisions.keys()),
        "Count": list(decisions.values())
    })

    st.bar_chart(
        chart_data,
        x="Decision",
        y="Count",
        height=300
    )

    st.caption(
        f"Total recorded decisions: {len(events)}"
    )


def filter_memories(memories, status):
    """Filter memories by their current status."""

    if status == "All":

        return memories

    return [
        memory
        for memory in memories
        if memory["status"] == status.lower()
    ]


def render_recent_memories(memories):
    """Display recent persistent memories."""

    st.subheader("Recent Memories")

    left, right = st.columns(2)

    with left:

        selected_status = st.selectbox(
            "Filter by status",
            [
                "All",
                "Active",
                "Historical",
                "Conflicting",
                "Rejected"
            ],
            key="dashboard_status_filter"
        )

    with right:

        limit = st.selectbox(
            "Number of records",
            [5, 10, 20, 50],
            key="dashboard_record_limit"
        )

    filtered = filter_memories(
        memories,
        selected_status
    )

    recent = sorted(
        filtered,
        key=lambda memory: memory["id"],
        reverse=True
    )[:limit]

    if not recent:

        st.info(
            "No memories match the selected status."
        )

        return

    table = pd.DataFrame([
        {
            "ID": memory["id"],
            "Subject": memory["subject"],
            "Property": memory["predicate"],
            "Value": memory["object"],
            "Status": memory["status"].title(),
            "Confidence": (
                f"{memory['confidence']:.1%}"
            ),
            "Source": memory["source"],
            "Valid From": memory["valid_from"],
            "Valid To": (
                memory["valid_to"] or "Open-ended"
            )
        }
        for memory in recent
    ])

    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True
    )


def render_recent_decisions(events):
    """Display the most recent audit events."""

    st.subheader("Recent Memory Decisions")

    if not events:

        st.info("No memory decisions recorded yet.")

        return

    recent = sorted(
        events,
        key=lambda event: event["id"],
        reverse=True
    )[:10]

    for event in recent:

        action = event["action"]

        title = (
            f"{action} | Memory "
            f"#{event['new_memory_id']}"
        )

        with st.expander(title):

            st.write(
                "Decision reason:",
                event["reason"]
            )

            st.write(
                "Previous memory:",
                event["old_memory_id"]
                if event["old_memory_id"] is not None
                else "None"
            )

            st.write(
                "New memory:",
                event["new_memory_id"]
            )

            st.caption(
                f"Recorded at: {event['created_at']}"
            )


def render_dashboard():
    """Render the complete analytics dashboard."""

    st.title("Memory Overview")

    st.caption(
        "Explore the evolution, reliability and "
        "intelligence of your knowledge base."
    )

    if st.button(
        "Refresh Dashboard",
        key="refresh_dashboard"
    ):

        st.rerun()

    memories = database.get_all_memories()

    events = get_memory_events()

    statistics = calculate_statistics(memories)

    render_metrics(statistics)

    st.divider()

    left, right = st.columns(2)

    with left:

        render_status_distribution(statistics)

    with right:

        render_decision_distribution(events)

    st.divider()

    render_recent_memories(memories)

    st.divider()

    render_recent_decisions(events)

    st.divider()

    st.caption(
        "ChronoMesh AI | Local, conflict-aware "
        "and temporally grounded memory intelligence"
    )
