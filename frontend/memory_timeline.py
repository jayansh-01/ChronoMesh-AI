
from datetime import date
from collections import Counter
import json

import pandas as pd
import streamlit as st

from backend import database

from core.temporal import (
    get_memory_history,
    get_valid_memories
)

from core.memory_engine import get_memory_events

from core.provenance import get_provenance_summary


STATUS_COLORS = {
    "active": "#22c55e",
    "historical": "#94a3b8",
    "conflicting": "#ef4444",
    "rejected": "#f59e0b"
}


ACTION_DESCRIPTIONS = {
    "CREATE": "A new memory was created.",
    "MODIFY": "Existing information was reinforced.",
    "REPLACE": "New information superseded older knowledge.",
    "COEXIST": "Information was preserved alongside existing knowledge.",
    "REJECT": "A conflicting claim was recorded for verification."
}


def get_timeline_filter_options(memories, subject=None):
    """Collect available timeline filter options."""

    subjects = sorted(
        {memory["subject"] for memory in memories},
        key=str.casefold
    )

    selected = [
        memory for memory in memories
        if subject is None
        or memory["subject"].casefold() == subject.casefold()
    ]

    predicates = sorted(
        {memory["predicate"] for memory in selected},
        key=str.casefold
    )

    contexts = sorted(
        {memory["context"] for memory in selected},
        key=str.casefold
    )

    return {
        "subjects": subjects,
        "predicates": predicates,
        "contexts": contexts
    }


def filter_timeline_memories(memories, statuses=None):
    """Filter and chronologically order memory records."""

    selected = memories

    if statuses is not None:

        allowed = {
            status.lower() for status in statuses
        }

        selected = [
            memory for memory in selected
            if memory["status"].lower() in allowed
        ]

    return sorted(
        selected,
        key=lambda memory: (
            memory["valid_from"],
            memory["id"]
        )
    )


def get_timeline_events(memories, events):
    """Select audit events associated with displayed memories."""

    memory_ids = {
        memory["id"] for memory in memories
    }

    selected = [
        event for event in events
        if event.get("old_memory_id") in memory_ids
        or event.get("new_memory_id") in memory_ids
    ]

    return sorted(
        selected,
        key=lambda event: event["id"]
    )


def get_timeline_statistics(memories):
    """Calculate statistics for displayed memories."""

    counts = Counter(
        memory["status"] for memory in memories
    )

    average_confidence = (
        sum(
            memory["confidence"]
            for memory in memories
        ) / len(memories)
        if memories else 0.0
    )

    return {
        "total": len(memories),
        "active": counts.get("active", 0),
        "historical": counts.get("historical", 0),
        "conflicting": counts.get("conflicting", 0),
        "rejected": counts.get("rejected", 0),
        "average_confidence": average_confidence
    }


def render_status(status):
    """Display the status of a memory."""

    status = status.lower()

    if status == "active":
        st.success("Active")

    elif status == "historical":
        st.info("Historical")

    elif status == "conflicting":
        st.error("Conflicting — requires verification")

    elif status == "rejected":
        st.warning("Rejected")

    else:
        st.info(status.title())


def render_timeline_statistics(memories):
    """Display timeline summary metrics."""

    statistics = get_timeline_statistics(memories)

    columns = st.columns(5)

    columns[0].metric(
        "Total Memories",
        statistics["total"]
    )

    columns[1].metric(
        "Active",
        statistics["active"]
    )

    columns[2].metric(
        "Historical",
        statistics["historical"]
    )

    columns[3].metric(
        "Conflicting",
        statistics["conflicting"]
    )

    columns[4].metric(
        "Rejected",
        statistics["rejected"]
    )

    if memories:

        st.caption(
            "Average source confidence: "
            f"{statistics['average_confidence']:.1%}"
        )


def render_validity_chart(memories):
    """Visualize accepted memory validity intervals."""

    today = date.today()

    rows = []

    same_day_records = []

    for memory in memories:

        if memory["status"] not in {
            "active", "historical"
        }:
            continue

        start = date.fromisoformat(
            memory["valid_from"]
        )

        end = (
            date.fromisoformat(memory["valid_to"])
            if memory["valid_to"]
            else today
        )

        label = (
            f"#{memory['id']} | "
            f"{memory['predicate']}: "
            f"{memory['object']} "
            f"({memory['context']})"
        )

        if end <= start:

            same_day_records.append({
                "Memory ID": memory["id"],
                "Value": memory["object"],
                "Valid From": memory["valid_from"],
                "Valid To": (
                    memory["valid_to"] or "Open-ended"
                ),
                "Status": memory["status"].title()
            })

            continue

        rows.append({
            "Memory": label,
            "Start": start.isoformat(),
            "End": end.isoformat(),
            "Status": memory["status"].title(),
            "Value": memory["object"],
            "Context": memory["context"],
            "Confidence": memory["confidence"],
            "Validity End": (
                memory["valid_to"] or "Open-ended"
            )
        })

    st.subheader("Memory Validity Timeline")

    st.caption(
        "Historical intervals end at the exclusive "
        "valid-to date. Open-ended intervals are "
        "displayed up to today's date."
    )

    st.caption(
        "Conflicting and rejected claims are excluded "
        "from accepted validity intervals."
    )

    if rows:

        import altair as alt

        frame = pd.DataFrame(rows)

        chart = alt.Chart(frame).mark_bar(
            cornerRadius=4,
            size=25
        ).encode(
            x=alt.X(
                "Start:T",
                title="Validity period",
                scale=alt.Scale(zero=False)
            ),
            x2=alt.X2("End:T"),
            y=alt.Y(
                "Memory:N",
                title=None,
                sort=None
            ),
            color=alt.Color(
                "Status:N",
                scale=alt.Scale(
                    domain=["Active", "Historical"],
                    range=[
                        STATUS_COLORS["active"],
                        STATUS_COLORS["historical"]
                    ]
                ),
                legend=alt.Legend(
                    title="Memory status"
                )
            ),
            tooltip=[
                "Memory:N",
                "Value:N",
                "Context:N",
                "Status:N",
                alt.Tooltip(
                    "Confidence:Q",
                    format=".1%"
                ),
                alt.Tooltip(
                    "Start:T",
                    format="%Y-%m-%d"
                ),
                "Validity End:N"
            ]
        ).properties(
            height=max(180, len(rows) * 45)
        ).interactive()

        st.altair_chart(
            chart,
            width="stretch"
        )

    else:

        st.info(
            "No non-zero accepted validity intervals "
            "are available to plot."
        )

    if same_day_records:

        st.markdown("#### Same-day records")

        st.caption(
            "These records are displayed separately "
            "because they have no elapsed day-length "
            "interval to visualize."
        )

        st.dataframe(
            pd.DataFrame(same_day_records),
            hide_index=True,
            width="stretch"
        )


def render_memory_evidence(memory_id):
    """Display structured evidence associated with a memory."""

    summary = get_provenance_summary(memory_id)

    if not summary["total_evidence"]:

        st.info(
            "No additional structured evidence "
            "is available for this memory."
        )

        return

    left, right = st.columns(2)

    left.metric(
        "Evidence Records",
        summary["total_evidence"]
    )

    right.metric(
        "Unique Sources",
        summary["unique_sources"]
    )

    for item in summary["evidence"]:

        st.markdown(
            f"**Evidence #{item['id']} — "
            f"{item['evidence_type'].title()}**"
        )

        st.write(
            "Source:",
            item["source"]
        )

        st.write(
            "Evidence:",
            item["evidence"]
        )

        st.write(
            "Confidence:",
            f"{item['confidence']:.1%}"
        )

        st.caption(
            f"Valid from: {item['valid_from']} | "
            f"Recorded: {item.get('created_at') or 'N/A'}"
        )

        st.divider()


def render_memory_card(memory):
    """Render a memory in the chronological history."""

    with st.container(border=True):

        left, right = st.columns([4, 1])

        with left:

            st.caption(
                f"Valid from: {memory['valid_from']}"
            )

            st.subheader(
                f"{memory['predicate'].title()}: "
                f"{memory['object']}"
            )

        with right:

            render_status(memory["status"])

        st.caption(
            f"Memory #{memory['id']} — "
            f"{memory['subject']}"
        )

        st.markdown("**Original Evidence**")

        st.info(memory["content"])

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Source Confidence",
            f"{memory['confidence']:.1%}"
        )

        col2.metric(
            "Valid From",
            memory["valid_from"]
        )

        col3.metric(
            "Valid To",
            memory["valid_to"] or "Open-ended"
        )

        st.progress(
            float(memory["confidence"])
        )

        left, right = st.columns(2)

        with left:

            st.write(
                "**Source:**",
                memory["source"]
            )

            st.write(
                "**Context:**",
                memory["context"]
            )

        with right:

            st.write(
                "**Memory ID:**",
                memory["id"]
            )

            st.write(
                "**Recorded At:**",
                memory.get("created_at") or "N/A"
            )

        if memory["status"] == "conflicting":

            st.warning(
                "This claim is retained for verification "
                "and is not accepted knowledge."
            )

        with st.expander("View supporting evidence"):

            render_memory_evidence(
                memory["id"]
            )


def render_decision_history(events, all_memories):
    """Display actual audit events without inferring transitions."""

    st.subheader("Memory Decision History")

    st.caption(
        "Recorded system decisions in audit-event order."
    )

    if not events:

        st.info(
            "No recorded decisions are available "
            "for the selected memories."
        )

        return

    lookup = {
        memory["id"]: memory
        for memory in all_memories
    }

    for event in events:

        action = event["action"]

        old_id = event.get("old_memory_id")

        new_id = event.get("new_memory_id")

        with st.container(border=True):

            left, right = st.columns([3, 1])

            with left:

                st.markdown(
                    f"#### {action}"
                )

                st.caption(
                    ACTION_DESCRIPTIONS.get(
                        action,
                        "Recorded memory decision."
                    )
                )

            with right:

                st.caption(
                    f"Event #{event['id']}"
                )

            old_memory = lookup.get(old_id)

            new_memory = lookup.get(new_id)

            if old_id is not None:

                st.write(
                    "**Previous memory:**",
                    f"#{old_id}",
                    (
                        old_memory["object"]
                        if old_memory else ""
                    )
                )

            if new_id is not None:

                st.write(
                    "**Incoming or affected memory:**",
                    f"#{new_id}",
                    (
                        new_memory["object"]
                        if new_memory else ""
                    )
                )

            if action == "MODIFY" and old_id == new_id:

                st.caption(
                    "Existing memory reinforced "
                    "without creating a duplicate record."
                )

            if action == "REJECT":

                st.caption(
                    "This decision does not establish "
                    "an accepted change in knowledge."
                )

            if event.get("reason"):

                st.markdown("**Decision Explanation**")

                st.write(event["reason"])

            if event.get("created_at"):

                st.caption(
                    f"Recorded: {event['created_at']}"
                )


def render_point_in_time(subject, predicate, context):
    """Retrieve accepted knowledge valid on a selected date."""

    st.subheader("Point-in-Time Knowledge")

    st.caption(
        "Inspect what information was valid "
        "on a particular date."
    )

    selected_date = st.date_input(
        "Select a historical date",
        value=date.today(),
        max_value=date.today(),
        key="timeline_as_of_date"
    )

    results = get_valid_memories(
        as_of=selected_date.isoformat(),
        subject=subject,
        predicate=predicate,
        context=context
    )

    st.metric(
        "Valid Memories",
        len(results)
    )

    if not results:

        st.warning(
            "No accepted memories were valid "
            "on the selected date."
        )

        return

    for memory in results:

        with st.container(border=True):

            st.markdown(
                f"**{memory['subject']} — "
                f"{memory['predicate']} — "
                f"{memory['object']}**"
            )

            st.write(
                "**Context:**",
                memory["context"]
            )

            st.write(
                "**Source:**",
                memory["source"]
            )

            st.write(
                "**Confidence:**",
                f"{memory['confidence']:.1%}"
            )

            st.caption(
                f"Memory #{memory['id']} | "
                f"Valid from: {memory['valid_from']} | "
                f"Valid to: "
                f"{memory['valid_to'] or 'Open-ended'}"
            )

    st.caption(
        "Validity is determined by effective dates, "
        "not by the date the information was recorded. "
        "Confidence reflects the currently stored value."
    )


def serialize_timeline(memories, events):
    """Serialize the selected timeline for export."""

    return json.dumps(
        {
            "memories": memories,
            "events": events,
            "statistics": get_timeline_statistics(
                memories
            )
        },
        indent=4,
        ensure_ascii=False
    )


def render_memory_timeline():
    """Render the complete memory timeline page."""

    st.title("Memory Timeline")

    st.caption(
        "Explore how knowledge evolves across "
        "time, context and information sources."
    )

    with st.expander("How the memory timeline works"):

        st.markdown("""
- **Active:** Accepted knowledge with an active status.
- **Historical:** Previously accepted information retained for history.
- **Conflicting:** Unresolved information requiring verification.
- **Rejected:** Information marked as rejected in storage.
- **Valid From:** The beginning of a memory's effective validity.
- **Valid To:** The exclusive end of its effective validity.
- **Recorded At:** When the memory was stored.
        """)

        st.caption(
            "Decision history is derived from actual "
            "audit events rather than inferred from "
            "adjacent memory records."
        )

    try:

        all_memories = database.get_all_memories()

        if not all_memories:

            st.info(
                "No memories are available. "
                "Add a memory to begin exploring its history."
            )

            return

        options = get_timeline_filter_options(
            all_memories
        )

        st.subheader("Timeline Filters")

        subject = st.selectbox(
            "Entity",
            options["subjects"],
            key="timeline_subject"
        )

        entity_options = get_timeline_filter_options(
            all_memories,
            subject=subject
        )

        left, right = st.columns(2)

        with left:

            predicate = st.selectbox(
                "Property",
                [None] + entity_options["predicates"],
                format_func=lambda value: (
                    "All properties"
                    if value is None else value
                ),
                key="timeline_predicate"
            )

        with right:

            context = st.selectbox(
                "Context",
                [None] + entity_options["contexts"],
                format_func=lambda value: (
                    "All contexts"
                    if value is None else value
                ),
                key="timeline_context"
            )

        statuses = st.multiselect(
            "Memory statuses",
            options=[
                "Active",
                "Historical",
                "Conflicting",
                "Rejected"
            ],
            default=[
                "Active",
                "Historical",
                "Conflicting",
                "Rejected"
            ],
            key="timeline_statuses"
        )

        history = get_memory_history(
            subject=subject,
            predicate=predicate,
            context=context
        )

        memories = filter_timeline_memories(
            history,
            statuses=statuses
        )

        events = get_timeline_events(
            memories,
            get_memory_events()
        )

        st.divider()

        render_timeline_statistics(memories)

        st.divider()

        history_tab, decisions_tab, snapshot_tab = st.tabs(
            [
                "Memory Evolution",
                "Decision History",
                "Point-in-Time Knowledge"
            ]
        )

        with history_tab:

            if not memories:

                st.warning(
                    "No memories match "
                    "the selected timeline filters."
                )

            else:

                render_validity_chart(memories)

                st.divider()

                st.subheader("Chronological Memory History")

                st.caption(
                    "Ordered by effective date "
                    "and memory ID, oldest first."
                )

                for memory in memories:

                    render_memory_card(memory)

        with decisions_tab:

            render_decision_history(
                events,
                all_memories
            )

        with snapshot_tab:

            render_point_in_time(
                subject,
                predicate,
                context
            )

        st.divider()

        st.download_button(
            "Export Timeline as JSON",
            data=serialize_timeline(
                memories,
                events
            ),
            file_name="chronomesh_timeline.json",
            mime="application/json",
            disabled=not memories
        )

    except Exception as error:

        st.error(
            f"Unable to load memory timeline: {error}"
        )
