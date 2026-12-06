
import json

from collections import Counter

import pandas as pd
import streamlit as st

from backend import database

from core.provenance import get_provenance_summary

from core.memory_engine import get_memory_events


EVIDENCE_TYPES = [
    "original",
    "supporting",
    "conflicting",
    "replacement",
    "coexisting"
]


EVIDENCE_DESCRIPTIONS = {
    "original": (
        "Original information that created this memory."
    ),
    "supporting": (
        "Additional evidence supporting existing knowledge."
    ),
    "conflicting": (
        "Evidence contradicting existing knowledge."
    ),
    "replacement": (
        "Evidence supporting a newer version of knowledge."
    ),
    "coexisting": (
        "Evidence supporting knowledge in another context."
    )
}


STATUS_DESCRIPTIONS = {
    "active": "Currently active memory.",
    "historical": "Previously valid historical memory.",
    "conflicting": "Unresolved conflicting information.",
    "rejected": "Rejected memory."
}


# =========================================================
# DATA PROCESSING HELPERS
# =========================================================

def load_provenance_data():
    """Load memories and their structured evidence."""

    memories = database.get_all_memories()

    evidence = []

    for memory in memories:

        summary = get_provenance_summary(
            memory["id"]
        )

        evidence.extend(
            summary["evidence"]
        )

    evidence.sort(
        key=lambda item: item["id"]
    )

    return memories, evidence


def get_provenance_filter_options(
    memories,
    evidence
):
    """Return available provenance filters."""

    return {
        "subjects": sorted({
            memory["subject"]
            for memory in memories
        }, key=str.casefold),

        "contexts": sorted({
            memory["context"]
            for memory in memories
        }, key=str.casefold),

        "sources": sorted({
            item["source"]
            for item in evidence
        }, key=str.casefold)
    }


def filter_provenance_memories(
    memories,
    subject=None,
    context=None,
    statuses=None
):
    """Filter memories without modifying original data."""

    selected_statuses = None

    if statuses is not None:

        selected_statuses = {
            status.casefold()
            for status in statuses
        }

    result = []

    for memory in memories:

        if subject is not None:

            if (
                memory["subject"].casefold()
                != subject.casefold()
            ):
                continue

        if context is not None:

            if (
                memory["context"].casefold()
                != context.casefold()
            ):
                continue

        if selected_statuses is not None:

            if (
                memory["status"].casefold()
                not in selected_statuses
            ):
                continue

        result.append(memory)

    return sorted(
        result,
        key=lambda item: item["id"],
        reverse=True
    )


def filter_provenance_evidence(
    evidence,
    memory_ids=None,
    sources=None,
    evidence_types=None,
    minimum_confidence=0.0
):
    """Filter structured evidence records."""

    if not 0 <= minimum_confidence <= 1:

        raise ValueError(
            "Minimum confidence must be between 0 and 1."
        )

    allowed_ids = (
        set(memory_ids)
        if memory_ids is not None
        else None
    )

    allowed_sources = (
        {source.casefold() for source in sources}
        if sources is not None
        else None
    )

    allowed_types = (
        {kind.casefold() for kind in evidence_types}
        if evidence_types is not None
        else None
    )

    result = []

    for item in evidence:

        if allowed_ids is not None:

            if item["memory_id"] not in allowed_ids:
                continue

        if allowed_sources is not None:

            if (
                item["source"].casefold()
                not in allowed_sources
            ):
                continue

        if allowed_types is not None:

            if (
                item["evidence_type"].casefold()
                not in allowed_types
            ):
                continue

        if item["confidence"] < minimum_confidence:
            continue

        result.append(item)

    return sorted(
        result,
        key=lambda item: item["id"]
    )


def calculate_provenance_statistics(evidence):
    """Calculate statistics for selected evidence."""

    sources = sorted({
        item["source"]
        for item in evidence
    }, key=str.casefold)

    evidence_types = Counter(
        item["evidence_type"]
        for item in evidence
    )

    average_confidence = (
        sum(
            item["confidence"]
            for item in evidence
        ) / len(evidence)
        if evidence
        else 0.0
    )

    return {
        "total_evidence": len(evidence),

        "unique_sources": len(sources),

        "covered_memories": len({
            item["memory_id"]
            for item in evidence
        }),

        "average_confidence": average_confidence,

        "sources": sources,

        "evidence_types": dict(evidence_types)
    }


def get_source_statistics(evidence):
    """Group evidence records by information source."""

    grouped = {}

    for item in evidence:

        source = item["source"]

        if source not in grouped:

            grouped[source] = []

        grouped[source].append(item)

    result = []

    for source, records in grouped.items():

        result.append({
            "source": source,

            "evidence_count": len(records),

            "memory_count": len({
                item["memory_id"]
                for item in records
            }),

            "average_confidence": (
                sum(
                    item["confidence"]
                    for item in records
                ) / len(records)
            ),

            "supporting_count": sum(
                item["evidence_type"] == "supporting"
                for item in records
            ),

            "conflicting_count": sum(
                item["evidence_type"] == "conflicting"
                for item in records
            )
        })

    return sorted(
        result,
        key=lambda item: (
            -item["evidence_count"],
            item["source"].casefold()
        )
    )


def get_related_events(memory_ids, events):
    """Retrieve audit events connected to selected memories."""

    selected_ids = set(memory_ids)

    if not selected_ids:

        return []

    result = [
        event
        for event in events
        if (
            event.get("old_memory_id") in selected_ids
            or event.get("new_memory_id") in selected_ids
        )
    ]

    return sorted(
        result,
        key=lambda item: item["id"]
    )


def serialize_provenance(
    memories,
    evidence,
    events
):
    """Serialize selected provenance information as JSON."""

    data = {
        "memories": memories,

        "evidence": evidence,

        "events": events,

        "statistics": (
            calculate_provenance_statistics(evidence)
        ),

        "source_statistics": (
            get_source_statistics(evidence)
        )
    }

    return json.dumps(
        data,
        indent=4,
        ensure_ascii=False
    )


def format_memory_label(memory):
    """Create a readable memory selection label."""

    return (
        f"#{memory['id']} | "
        f"{memory['subject']} — "
        f"{memory['predicate']}: "
        f"{memory['object']} "
        f"({memory['status'].title()})"
    )


# =========================================================
# DISPLAY HELPERS
# =========================================================

def render_memory_status(status):
    """Display a memory status indicator."""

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


def render_evidence_type(evidence_type):
    """Display the evidence classification."""

    label = evidence_type.title()

    if evidence_type == "supporting":

        st.success(label)

    elif evidence_type == "conflicting":

        st.error(label)

    elif evidence_type == "replacement":

        st.info(label)

    elif evidence_type == "coexisting":

        st.success(label)

    else:

        st.info(label)


def render_provenance_statistics(evidence):
    """Display provenance overview metrics."""

    statistics = calculate_provenance_statistics(
        evidence
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Evidence Records",
        statistics["total_evidence"]
    )

    col2.metric(
        "Unique Sources",
        statistics["unique_sources"]
    )

    col3.metric(
        "Memories with Evidence",
        statistics["covered_memories"]
    )

    col4.metric(
        "Average Evidence Confidence",
        (
            f"{statistics['average_confidence']:.1%}"
            if evidence
            else "N/A"
        )
    )

    st.caption(
        "Evidence confidence represents the recorded "
        "confidence of an information source. "
        "It is not independently measured AI accuracy."
    )

    st.divider()

    st.subheader("Evidence Type Distribution")

    columns = st.columns(5)

    for column, evidence_type in zip(
        columns,
        EVIDENCE_TYPES
    ):

        column.metric(
            evidence_type.title(),
            statistics["evidence_types"].get(
                evidence_type,
                0
            )
        )


def render_memory_details(memory):
    """Display the selected memory record."""

    st.subheader("Selected Memory")

    with st.container(border=True):

        left, right = st.columns([4, 1])

        with left:

            st.markdown(
                f"### Memory #{memory['id']}"
            )

            st.write(
                f"{memory['subject']} — "
                f"{memory['predicate']} — "
                f"{memory['object']}"
            )

        with right:

            render_memory_status(
                memory["status"]
            )

        st.markdown("**Stored Memory Statement**")

        st.info(memory["content"])

        col1, col2 = st.columns(2)

        with col1:

            st.write(
                "**Subject:**",
                memory["subject"]
            )

            st.write(
                "**Property:**",
                memory["predicate"]
            )

            st.write(
                "**Value:**",
                memory["object"]
            )

            st.write(
                "**Context:**",
                memory["context"]
            )

        with col2:

            st.write(
                "**Recorded Source:**",
                memory["source"]
            )

            st.write(
                "**Valid From:**",
                memory["valid_from"]
            )

            st.write(
                "**Valid To:**",
                memory["valid_to"] or "Open-ended"
            )

            st.write(
                "**Created At:**",
                memory.get("created_at", "N/A")
            )

        st.metric(
            "Stored Memory Confidence",
            f"{memory['confidence']:.1%}"
        )

        st.progress(
            float(memory["confidence"])
        )

        st.caption(
            STATUS_DESCRIPTIONS.get(
                memory["status"],
                "Unknown memory status."
            )
        )


def render_evidence_chart(evidence):
    """Visualize evidence confidence by evidence record."""

    if not evidence:

        return

    st.markdown("#### Evidence Confidence Comparison")

    rows = [
        {
            "Evidence": (
                f"#{item['id']} — {item['source']}"
            ),

            "Confidence": (
                item["confidence"] * 100
            )
        }
        for item in evidence
    ]

    dataframe = pd.DataFrame(rows)

    st.bar_chart(
        dataframe,
        x="Evidence",
        y="Confidence",
        color="#818cf8",
        horizontal=True
    )

    st.caption(
        "Confidence values are expressed as percentages."
    )


def render_evidence_record(
    item,
    memory_lookup=None
):
    """Display an individual structured evidence record."""

    with st.container(border=True):

        left, right = st.columns([4, 1])

        with left:

            st.markdown(
                f"#### Evidence #{item['id']}"
            )

            st.write(
                "**Information Source:**",
                item["source"]
            )

        with right:

            render_evidence_type(
                item["evidence_type"]
            )

        if memory_lookup is not None:

            memory = memory_lookup.get(
                item["memory_id"]
            )

            if memory is not None:

                st.caption(
                    f"Associated memory #{memory['id']}: "
                    f"{memory['subject']} — "
                    f"{memory['predicate']} — "
                    f"{memory['object']}"
                )

        st.markdown("**Original Evidence**")

        st.info(item["evidence"])

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Evidence Confidence",
            f"{item['confidence']:.1%}"
        )

        col2.metric(
            "Memory ID",
            item["memory_id"]
        )

        col3.metric(
            "Valid From",
            item["valid_from"]
        )

        st.progress(
            float(item["confidence"])
        )

        st.caption(
            EVIDENCE_DESCRIPTIONS.get(
                item["evidence_type"],
                "Stored evidence record."
            )
        )

        st.caption(
            f"Recorded at: "
            f"{item.get('created_at', 'N/A')}"
        )


def render_evidence_records(
    evidence,
    memory_lookup=None
):
    """Display structured evidence records."""

    if not evidence:

        st.warning(
            "No evidence matches the selected filters."
        )

        return

    st.success(
        f"{len(evidence)} evidence record(s) found."
    )

    render_evidence_chart(evidence)

    st.markdown("#### Evidence Records")

    for item in evidence:

        render_evidence_record(
            item,
            memory_lookup
        )


def render_decision_event(
    event,
    memory_lookup
):
    """Display an audit event and connected memories."""

    with st.container(border=True):

        action = event["action"]

        left, right = st.columns([3, 1])

        with left:

            st.markdown(
                f"#### Decision #{event['id']}"
            )

        with right:

            if action == "REJECT":

                st.warning(action)

            elif action == "REPLACE":

                st.info(action)

            else:

                st.success(action)

        st.caption(
            event.get("created_at", "N/A")
        )

        old_id = event.get("old_memory_id")

        new_id = event.get("new_memory_id")

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("**Previous Memory**")

            if old_id is None:

                st.write("None")

            else:

                st.code(
                    f"Memory #{old_id}"
                )

                old_memory = memory_lookup.get(
                    old_id
                )

                if old_memory is not None:

                    st.write(
                        old_memory["content"]
                    )

        with col2:

            st.markdown("**Resulting Memory**")

            if new_id is None:

                st.write("None")

            else:

                st.code(
                    f"Memory #{new_id}"
                )

                new_memory = memory_lookup.get(
                    new_id
                )

                if new_memory is not None:

                    st.write(
                        new_memory["content"]
                    )

        st.markdown("**Decision Explanation**")

        st.write(
            event.get("reason")
            or "No explanation recorded."
        )


def render_decision_history(
    events,
    memory_lookup
):
    """Display provenance-related decision history."""

    st.subheader("Decision History")

    st.caption(
        "Trace the decisions that created, reinforced, "
        "replaced or challenged selected memories."
    )

    if not events:

        st.info(
            "No related decision events were found."
        )

        return

    st.metric(
        "Related Decision Events",
        len(events)
    )

    for event in events:

        render_decision_event(
            event,
            memory_lookup
        )


# =========================================================
# SOURCE ANALYSIS
# =========================================================

def render_source_analysis(
    evidence,
    memory_lookup
):
    """Display information source statistics and evidence."""

    st.subheader("Information Source Analysis")

    st.caption(
        "Compare recorded sources and inspect the "
        "evidence associated with each source."
    )

    source_statistics = get_source_statistics(
        evidence
    )

    if not source_statistics:

        st.warning(
            "No information sources match the selected filters."
        )

        return

    rows = []

    for item in source_statistics:

        rows.append({
            "Information Source": item["source"],

            "Evidence Records": item["evidence_count"],

            "Associated Memories": item["memory_count"],

            "Average Confidence": (
                f"{item['average_confidence']:.1%}"
            ),

            "Supporting": item["supporting_count"],

            "Conflicting": item["conflicting_count"]
        })

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch"
    )

    st.markdown("#### Evidence Records by Source")

    chart_data = pd.DataFrame([
        {
            "Source": item["source"],
            "Evidence Records": item["evidence_count"]
        }
        for item in source_statistics
    ])

    st.bar_chart(
        chart_data,
        x="Source",
        y="Evidence Records",
        color="#a855f7",
        horizontal=True
    )

    st.caption(
        "Average confidence summarizes recorded evidence "
        "scores; it does not establish a source's "
        "independently verified reliability."
    )

    selected_source = st.selectbox(
        "Inspect information source",
        [
            item["source"]
            for item in source_statistics
        ],
        key="provenance_inspect_source"
    )

    source_evidence = [
        item
        for item in evidence
        if item["source"] == selected_source
    ]

    statistics = calculate_provenance_statistics(
        source_evidence
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Source Evidence",
        statistics["total_evidence"]
    )

    col2.metric(
        "Associated Memories",
        statistics["covered_memories"]
    )

    col3.metric(
        "Average Confidence",
        f"{statistics['average_confidence']:.1%}"
    )

    for item in source_evidence:

        render_evidence_record(
            item,
            memory_lookup
        )


# =========================================================
# MAIN PROVENANCE PAGE
# =========================================================

def render_provenance():
    """Render the ChronoMesh AI provenance page."""

    st.title("Provenance")

    st.caption(
        "Trace the origin, supporting evidence and "
        "decision history behind stored knowledge."
    )

    with st.expander("How provenance works"):

        st.markdown("""
ChronoMesh AI records structured evidence alongside
stored memories.

- **Original:** Evidence that initially created a memory.
- **Supporting:** Additional evidence reinforcing knowledge.
- **Conflicting:** Evidence that challenges existing knowledge.
- **Replacement:** Evidence supporting a newer memory.
- **Coexisting:** Evidence supporting another valid context.

Unlike a system that simply overwrites information,
ChronoMesh AI preserves evidence and decision history
so that knowledge remains traceable and explainable.
        """)

        st.caption(
            "Provenance establishes traceability, "
            "not independent proof that a claim is true."
        )

    try:

        memories, evidence = load_provenance_data()

        events = get_memory_events()

    except Exception as error:

        st.error(
            f"Unable to load provenance information: {error}"
        )

        return

    if not memories:

        st.info(
            "No memories are available. Add a memory "
            "to begin exploring provenance."
        )

        return

    memory_lookup = {
        memory["id"]: memory
        for memory in memories
    }

    options = get_provenance_filter_options(
        memories,
        evidence
    )

    st.subheader("Provenance Filters")

    left, right = st.columns(2)

    with left:

        subject = st.selectbox(
            "Entity",
            [None] + options["subjects"],
            format_func=lambda value: (
                "All entities"
                if value is None
                else value
            ),
            key="provenance_subject"
        )

    with right:

        context = st.selectbox(
            "Context",
            [None] + options["contexts"],
            format_func=lambda value: (
                "All contexts"
                if value is None
                else value
            ),
            key="provenance_context"
        )

    statuses = st.multiselect(
        "Memory statuses",
        [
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
        key="provenance_statuses"
    )

    selected_memories = filter_provenance_memories(
        memories,
        subject=subject,
        context=context,
        statuses=statuses
    )

    selected_ids = [
        memory["id"]
        for memory in selected_memories
    ]

    with st.expander(
        "Advanced Evidence Filters",
        expanded=True
    ):

        source_options = options["sources"]

        sources = st.multiselect(
            "Information sources",
            source_options,
            default=source_options,
            key="provenance_sources"
        )

        evidence_types = st.multiselect(
            "Evidence types",
            EVIDENCE_TYPES,
            default=EVIDENCE_TYPES,
            format_func=str.title,
            key="provenance_evidence_types"
        )

        minimum_confidence = st.slider(
            "Minimum evidence confidence",
            min_value=0.0,
            max_value=1.0,
            value=0.0,
            step=0.05,
            key="provenance_min_confidence"
        )

    selected_evidence = filter_provenance_evidence(
        evidence,
        memory_ids=selected_ids,
        sources=sources,
        evidence_types=evidence_types,
        minimum_confidence=minimum_confidence
    )

    selected_events = get_related_events(
        selected_ids,
        events
    )

    st.divider()

    render_provenance_statistics(
        selected_evidence
    )

    st.divider()

    if not selected_memories:

        st.warning(
            "No memories match the selected provenance filters."
        )

        st.download_button(
            "Export Provenance as JSON",
            data=serialize_provenance([], [], []),
            file_name="chronomesh_provenance.json",
            mime="application/json",
            disabled=True
        )

        return

    memory_tab, source_tab, decision_tab = st.tabs([
        "Memory Provenance",
        "Source Analysis",
        "Decision History"
    ])

    with memory_tab:

        st.subheader("Inspect Memory Provenance")

        selected_lookup = {
            memory["id"]: memory
            for memory in selected_memories
        }

        memory_id = st.selectbox(
            "Select a memory",
            list(selected_lookup),
            format_func=lambda value: (
                format_memory_label(
                    selected_lookup[value]
                )
            ),
            key="provenance_memory_id"
        )

        selected_memory = selected_lookup[memory_id]

        render_memory_details(
            selected_memory
        )

        all_memory_evidence = [
            item
            for item in evidence
            if item["memory_id"] == memory_id
        ]

        memory_evidence = [
            item
            for item in selected_evidence
            if item["memory_id"] == memory_id
        ]

        st.subheader("Evidence Behind This Memory")

        statistics = calculate_provenance_statistics(
            memory_evidence
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Recorded Evidence",
            len(all_memory_evidence)
        )

        col2.metric(
            "Matching Evidence",
            statistics["total_evidence"]
        )

        col3.metric(
            "Matching Sources",
            statistics["unique_sources"]
        )

        if not all_memory_evidence:

            st.info(
                "This memory has no structured evidence "
                "records. Its stored statement and source "
                "are available above."
            )

        else:

            render_evidence_records(
                memory_evidence,
                memory_lookup
            )

    with source_tab:

        render_source_analysis(
            selected_evidence,
            memory_lookup
        )

    with decision_tab:

        st.info(
            "Decision history follows the selected "
            "memory filters independently of the "
            "advanced evidence filters."
        )

        render_decision_history(
            selected_events,
            memory_lookup
        )

    st.divider()

    st.subheader("Export Provenance")

    st.caption(
        "Export the selected memories, matching evidence, "
        "related audit events and source statistics."
    )

    st.download_button(
        "Export Provenance as JSON",

        data=serialize_provenance(
            selected_memories,
            selected_evidence,
            selected_events
        ),

        file_name="chronomesh_provenance.json",

        mime="application/json",

        key="provenance_export"
    )
