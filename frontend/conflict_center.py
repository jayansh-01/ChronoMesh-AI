
import json
from datetime import date

import pandas as pd
import streamlit as st

from backend import database

from core.memory_engine import get_memory_events
from core.provenance import get_memory_evidence
from core.temporal import get_current_memories


# =========================================================
# CONSTANTS
# =========================================================

MEMORY_STATUSES = [
    "Active",
    "Historical",
    "Conflicting",
    "Rejected"
]

DECISION_ACTIONS = [
    "REJECT",
    "REPLACE",
    "MODIFY",
    "COEXIST",
    "CREATE"
]

CONFLICT_STATUSES = {
    "conflicting",
    "rejected"
}

STATUS_DESCRIPTIONS = {
    "active": "Currently active memory.",
    "historical": "Previously valid historical memory.",
    "conflicting": "Recorded claim requiring verification.",
    "rejected": "Rejected memory."
}

DECISION_DESCRIPTIONS = {
    "CREATE": "A new memory was created.",
    "MODIFY": "Existing information was reinforced or modified.",
    "REPLACE": "Existing knowledge was superseded.",
    "COEXIST": "Information was preserved independently.",
    "REJECT": "Incoming information was not accepted as active knowledge."
}


# =========================================================
# DATA LOADING
# =========================================================

def load_conflict_data():
    """Load memories and recorded decision events."""

    memories = database.get_all_memories()

    events = get_memory_events()

    return memories, events


def normalize(value):
    """Normalize text for comparisons."""

    return str(value).strip().casefold()


def memory_key(memory):
    """Identify the entity, property and context of a memory."""

    return (
        normalize(memory["subject"]),
        normalize(memory["predicate"]),
        normalize(memory.get("context", "general"))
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
# FILTER OPTIONS
# =========================================================

def get_conflict_filter_options(memories):
    """Return available entity, property and context filters."""

    return {
        "subjects": sorted({
            memory["subject"]
            for memory in memories
        }, key=str.casefold),

        "predicates": sorted({
            memory["predicate"]
            for memory in memories
        }, key=str.casefold),

        "contexts": sorted({
            memory.get("context", "general")
            for memory in memories
        }, key=str.casefold)
    }


def filter_conflict_memories(
    memories,
    subject=None,
    predicate=None,
    context=None,
    statuses=None,
    minimum_confidence=0.0
):
    """Filter memories without modifying the original data."""

    if not 0 <= minimum_confidence <= 1:

        raise ValueError(
            "Minimum confidence must be between 0 and 1."
        )

    allowed_statuses = (
        {normalize(status) for status in statuses}
        if statuses is not None
        else None
    )

    results = []

    for memory in memories:

        if subject is not None:

            if normalize(memory["subject"]) != normalize(subject):

                continue

        if predicate is not None:

            if normalize(memory["predicate"]) != normalize(predicate):

                continue

        if context is not None:

            if (
                normalize(memory.get("context", "general"))
                != normalize(context)
            ):

                continue

        if allowed_statuses is not None:

            if normalize(memory["status"]) not in allowed_statuses:

                continue

        if memory["confidence"] < minimum_confidence:

            continue

        results.append(memory)

    return sorted(
        results,
        key=lambda item: item["id"],
        reverse=True
    )


def get_conflict_claims(memories):
    """Retrieve recorded conflicting and rejected claims."""

    return [
        memory
        for memory in memories
        if normalize(memory["status"]) in CONFLICT_STATUSES
    ]


def get_related_events(
    memory_ids,
    events,
    actions=None
):
    """Retrieve audit events associated with selected memories."""

    allowed_ids = set(memory_ids)

    allowed_actions = (
        {str(action).upper() for action in actions}
        if actions is not None
        else None
    )

    results = []

    seen_ids = set()

    for event in events:

        if allowed_actions is not None:

            if event["action"].upper() not in allowed_actions:

                continue

        if (
            event["old_memory_id"] not in allowed_ids
            and event["new_memory_id"] not in allowed_ids
        ):

            continue

        event_id = event["id"]

        if event_id in seen_ids:

            continue

        seen_ids.add(event_id)

        results.append(event)

    return sorted(
        results,
        key=lambda item: item["id"]
    )


# =========================================================
# COMPETING MEMORY ANALYSIS
# =========================================================

def get_competing_memories(
    claim,
    memories
):
    """
    Retrieve other claims with the same entity,
    property and context.

    Different contexts are not treated as competing claims.
    """

    target_key = memory_key(claim)

    target_value = normalize(claim["object"])

    results = []

    for memory in memories:

        if memory["id"] == claim["id"]:

            continue

        if memory_key(memory) != target_key:

            continue

        if normalize(memory["object"]) == target_value:

            continue

        results.append(memory)

    return sorted(
        results,
        key=lambda item: (
            item["valid_from"],
            item["id"]
        ),
        reverse=True
    )


def get_recorded_counterparts(
    claim,
    memories,
    events
):
    """
    Retrieve the actual previous memories linked
    to a disputed claim through REJECT events.
    """

    memory_lookup = {
        memory["id"]: memory
        for memory in memories
    }

    results = []

    seen_ids = set()

    for event in events:

        if event["action"].upper() != "REJECT":

            continue

        if event["new_memory_id"] != claim["id"]:

            continue

        old_id = event["old_memory_id"]

        if old_id is None or old_id == claim["id"]:

            continue

        if old_id not in memory_lookup:

            continue

        if old_id in seen_ids:

            continue

        seen_ids.add(old_id)

        results.append(
            memory_lookup[old_id]
        )

    return sorted(
        results,
        key=lambda item: item["id"],
        reverse=True
    )


def get_current_counterparts(
    claim,
    memories
):
    """Retrieve currently valid knowledge for the claim's scope."""

    today = date.today().isoformat()

    return [
        memory
        for memory in memories
        if memory_key(memory) == memory_key(claim)
        and normalize(memory["status"]) in {
            "active",
            "historical"
        }
        and memory["valid_from"] <= today
        and (
            memory["valid_to"] is None
            or memory["valid_to"] > today
        )
    ]


# =========================================================
# STATISTICS
# =========================================================

def calculate_conflict_statistics(
    memories,
    events
):
    """Calculate conflict and decision statistics."""

    claims = get_conflict_claims(memories)

    conflicting_count = sum(
        normalize(memory["status"]) == "conflicting"
        for memory in memories
    )

    rejected_count = sum(
        normalize(memory["status"]) == "rejected"
        for memory in memories
    )

    affected_entities = {
        normalize(memory["subject"])
        for memory in claims
    }

    affected_groups = {
        memory_key(memory)
        for memory in claims
    }

    action_counts = {
        action: 0
        for action in DECISION_ACTIONS
    }

    for event in events:

        action = event["action"].upper()

        action_counts[action] = (
            action_counts.get(action, 0) + 1
        )

    average_confidence = (
        sum(memory["confidence"] for memory in claims)
        / len(claims)
        if claims
        else 0.0
    )

    return {
        "total_memories": len(memories),
        "total_conflict_claims": len(claims),
        "conflicting_count": conflicting_count,
        "rejected_count": rejected_count,
        "affected_entities": len(affected_entities),
        "affected_groups": len(affected_groups),
        "average_claim_confidence": average_confidence,
        "total_events": len(events),
        "decision_counts": action_counts
    }


# =========================================================
# JSON EXPORT
# =========================================================

def serialize_conflicts(
    memories,
    events
):
    """Serialize the filtered conflict investigation."""

    claims = get_conflict_claims(memories)

    return json.dumps(
        {
            "memories": memories,
            "conflict_claims": claims,
            "events": events,
            "statistics": calculate_conflict_statistics(
                memories,
                events
            )
        },
        indent=4,
        ensure_ascii=False,
        default=str
    )


# =========================================================
# STATUS AND ACTION DISPLAY
# =========================================================

def render_status(status):

    status = normalize(status)

    if status == "active":

        st.success("Active")

    elif status == "historical":

        st.info("Historical")

    elif status == "conflicting":

        st.error("Conflicting")

    elif status == "rejected":

        st.warning("Rejected")

    else:

        st.info(status.title())


def render_decision_action(action):

    action = action.upper()

    if action in {"CREATE", "MODIFY"}:

        st.success(action)

    elif action == "REJECT":

        st.warning(action)

    elif action == "REPLACE":

        st.info(action)

    else:

        st.info(action)


# =========================================================
# MEMORY DISPLAY
# =========================================================

def render_memory_card(
    memory,
    heading=None
):
    """Display an individual memory."""

    with st.container(border=True):

        if heading:

            st.markdown(f"#### {heading}")

        left, right = st.columns([4, 1])

        with left:

            st.markdown(
                f"### Memory #{memory['id']}"
            )

        with right:

            render_status(memory["status"])

        st.write(
            f"{memory['subject']} — "
            f"{memory['predicate']} — "
            f"{memory['object']}"
        )

        st.markdown("**Recorded Statement**")

        st.info(memory["content"])

        st.metric(
            "Stored Memory Confidence",
            f"{memory['confidence']:.1%}"
        )

        st.progress(
            float(memory["confidence"])
        )

        first, second = st.columns(2)

        with first:

            st.markdown("**Subject**")
            st.write(memory["subject"])

            st.markdown("**Property**")
            st.write(memory["predicate"])

            st.markdown("**Value**")
            st.write(memory["object"])

            st.markdown("**Context**")
            st.write(memory.get("context", "general"))

        with second:

            st.markdown("**Information Source**")
            st.write(memory["source"])

            st.markdown("**Valid From**")
            st.write(memory["valid_from"])

            st.markdown("**Valid To**")
            st.write(
                memory["valid_to"] or "Open-ended"
            )

            st.markdown("**Created At**")
            st.write(
                memory.get("created_at") or "Not recorded"
            )

        st.caption(
            STATUS_DESCRIPTIONS.get(
                normalize(memory["status"]),
                "Recorded memory."
            )
        )


# =========================================================
# EVIDENCE DISPLAY
# =========================================================

def render_memory_evidence(memory):
    """Display recorded evidence behind a memory."""

    st.markdown(
        f"#### Evidence for Memory #{memory['id']}"
    )

    try:

        evidence = get_memory_evidence(
            memory["id"]
        )

    except Exception as error:

        st.error(
            f"Unable to load memory evidence: {error}"
        )

        return

    if not evidence:

        st.info(
            "No structured evidence is recorded "
            "for this memory."
        )

        return

    st.caption(
        f"{len(evidence)} evidence record(s)"
    )

    for item in evidence:

        with st.container(border=True):

            st.markdown(
                f"**Evidence #{item['id']}**"
            )

            st.write(
                f"Source: {item['source']}"
            )

            st.write(
                "Evidence type: "
                f"{item['evidence_type'].title()}"
            )

            st.info(item["evidence"])

            first, second = st.columns(2)

            first.metric(
                "Evidence Confidence",
                f"{item['confidence']:.1%}"
            )

            second.metric(
                "Valid From",
                item["valid_from"]
            )

            st.progress(
                float(item["confidence"])
            )


# =========================================================
# DECISION EVENT DISPLAY
# =========================================================

def render_decision_event(
    event,
    memory_lookup
):
    """Display a recorded decision and its explanation."""

    with st.container(border=True):

        first, second = st.columns([4, 1])

        with first:

            st.markdown(
                f"### Decision #{event['id']}"
            )

            st.caption(
                event.get("created_at") or "Time not recorded"
            )

        with second:

            render_decision_action(
                event["action"]
            )

        previous, resulting = st.columns(2)

        with previous:

            st.markdown("**Previous Memory**")

            old_id = event["old_memory_id"]

            old_memory = memory_lookup.get(old_id)

            if old_id is None:

                st.write("None")

            elif old_memory is None:

                st.write(
                    f"Memory #{old_id} — unavailable"
                )

            else:

                st.code(
                    f"Memory #{old_id}",
                    language=None
                )

                st.write(
                    old_memory["content"]
                )

        with resulting:

            st.markdown("**Resulting Memory**")

            new_id = event["new_memory_id"]

            new_memory = memory_lookup.get(new_id)

            if new_id is None:

                st.write("None")

            elif new_memory is None:

                st.write(
                    f"Memory #{new_id} — unavailable"
                )

            else:

                st.code(
                    f"Memory #{new_id}",
                    language=None
                )

                st.write(
                    new_memory["content"]
                )

        st.markdown("**Decision Explanation**")

        st.write(
            event.get("reason") or
            "No explanation was recorded."
        )

        st.caption(
            DECISION_DESCRIPTIONS.get(
                event["action"].upper(),
                "Recorded decision event."
            )
        )


# =========================================================
# OVERVIEW METRICS
# =========================================================

def render_conflict_statistics(
    memories,
    events
):
    """Display summary metrics."""

    statistics = calculate_conflict_statistics(
        memories,
        events
    )

    first, second, third, fourth = st.columns(4)

    first.metric(
        "Conflict Claims",
        statistics["total_conflict_claims"]
    )

    second.metric(
        "Conflicting",
        statistics["conflicting_count"]
    )

    third.metric(
        "Rejected",
        statistics["rejected_count"]
    )

    fourth.metric(
        "Affected Entities",
        statistics["affected_entities"]
    )

    st.caption(
        "Conflict counts reflect recorded memory statuses. "
        "A previously disputed claim may have subsequently "
        "been supported by a separate trusted update."
    )

    st.divider()

    st.subheader("Decision Distribution")

    columns = st.columns(5)

    for column, action in zip(
        columns,
        DECISION_ACTIONS
    ):

        column.metric(
            action,
            statistics["decision_counts"].get(
                action, 0
            )
        )

    return statistics


# =========================================================
# CONFIDENCE COMPARISON
# =========================================================

def render_confidence_comparison(memories):
    """Compare recorded confidence scores visually."""

    if not memories:

        return

    st.subheader("Memory Confidence Comparison")

    rows = [
        {
            "Memory": (
                f"#{memory['id']} — "
                f"{memory['object']} "
                f"({memory['status'].title()})"
            ),
            "Confidence": round(
                memory["confidence"] * 100,
                2
            )
        }
        for memory in memories
    ]

    frame = pd.DataFrame(rows)

    st.bar_chart(
        frame,
        x="Memory",
        y="Confidence",
        horizontal=True
    )

    st.caption(
        "Confidence values are recorded scores expressed "
        "as percentages. They are not independently "
        "measured probabilities of correctness."
    )


# =========================================================
# CONFLICT INVESTIGATION TAB
# =========================================================

def render_conflict_investigation(
    filtered_memories,
    all_memories,
    events
):
    """Inspect disputed claims and their counterparts."""

    st.subheader("Investigate Recorded Conflicts")

    claims = get_conflict_claims(
        filtered_memories
    )

    if not claims:

        st.info(
            "No conflicting or rejected memories "
            "match the selected filters."
        )

        return

    claim_lookup = {
        memory["id"]: memory
        for memory in claims
    }

    selected_id = st.selectbox(
        "Select a disputed claim",
        options=list(claim_lookup),
        format_func=lambda memory_id: (
            format_memory_label(
                claim_lookup[memory_id]
            )
        ),
        key="conflict_selected_claim"
    )

    claim = claim_lookup[selected_id]

    recorded_counterparts = get_recorded_counterparts(
        claim,
        all_memories,
        events
    )

    competing_memories = get_competing_memories(
        claim,
        all_memories
    )

    current_memories = get_current_counterparts(
        claim,
        all_memories
    )

    st.divider()

    first, second, third = st.columns(3)

    first.metric(
        "Recorded Counterparts",
        len(recorded_counterparts)
    )

    second.metric(
        "Different-Value Claims",
        len(competing_memories)
    )

    third.metric(
        "Currently Valid Memories",
        len(current_memories)
    )

    st.caption(
        "Comparisons include related memories outside "
        "the selected status and confidence filters."
    )

    st.subheader("Competing Claims")

    if recorded_counterparts:

        counterparts = recorded_counterparts

        st.info(
            "The comparison uses previous memories "
            "linked through recorded REJECT decisions."
        )

    elif competing_memories:

        counterparts = competing_memories

        st.info(
            "No direct REJECT counterpart was found. "
            "Showing related different-value memories "
            "from the same entity, property and context."
        )

    else:

        counterparts = []

    if counterparts:

        counterpart_lookup = {
            memory["id"]: memory
            for memory in counterparts
        }

        counterpart_id = st.selectbox(
            "Select comparison memory",
            options=list(counterpart_lookup),
            format_func=lambda memory_id: (
                format_memory_label(
                    counterpart_lookup[memory_id]
                )
            ),
            key="conflict_comparison_memory"
        )

        counterpart = counterpart_lookup[
            counterpart_id
        ]

        left, right = st.columns(2)

        with left:

            render_memory_card(
                counterpart,
                heading="Comparison Memory"
            )

        with right:

            render_memory_card(
                claim,
                heading="Disputed Claim"
            )

        render_confidence_comparison(
            [counterpart, claim]
        )

        with st.expander(
            "Inspect evidence behind both claims"
        ):

            evidence_left, evidence_right = (
                st.columns(2)
            )

            with evidence_left:

                render_memory_evidence(counterpart)

            with evidence_right:

                render_memory_evidence(claim)

    else:

        render_memory_card(
            claim,
            heading="Disputed Claim"
        )

        st.warning(
            "No comparison memory is available "
            "for this claim."
        )

        with st.expander("Inspect claim evidence"):

            render_memory_evidence(claim)

    # Current accepted knowledge.

    st.divider()

    st.subheader("Current Accepted Knowledge")

    if current_memories:

        same_value_exists = any(
            normalize(memory["object"])
            == normalize(claim["object"])
            for memory in current_memories
        )

        if same_value_exists:

            st.info(
                "Currently valid knowledge includes "
                "the same value as this disputed claim. "
                "This does not automatically change "
                "the original claim's recorded status."
            )

        else:

            st.warning(
                "The disputed value is not represented "
                "in the currently valid memories "
                "for this entity, property and context."
            )

        for memory in current_memories:

            render_memory_card(memory)

    else:

        st.info(
            "No currently valid memory was found "
            "for this claim's entity, property and context."
        )

    # Actual decision events connected to the claim.

    st.divider()

    st.subheader("Claim Decision History")

    related_events = get_related_events(
        [claim["id"]],
        events
    )

    if not related_events:

        st.info(
            "No recorded decision events are associated "
            "with this claim."
        )

    else:

        lookup = {
            memory["id"]: memory
            for memory in all_memories
        }

        for event in related_events:

            render_decision_event(
                event,
                lookup
            )


# =========================================================
# DECISION HISTORY TAB
# =========================================================

def render_conflict_history(
    filtered_events,
    all_memories
):
    """Display filtered decision events."""

    st.subheader("Decision History")

    st.caption(
        "Review recorded decisions that created, "
        "reinforced, replaced or challenged knowledge."
    )

    st.metric(
        "Related Decision Events",
        len(filtered_events)
    )

    if not filtered_events:

        st.info(
            "No decision events match the selected filters."
        )

        return

    lookup = {
        memory["id"]: memory
        for memory in all_memories
    }

    for event in filtered_events:

        render_decision_event(
            event,
            lookup
        )


# =========================================================
# CONTEXT ANALYSIS TAB
# =========================================================

def render_context_analysis(memories):
    """Compare current values across different contexts."""

    st.subheader("Context-Aware Knowledge")

    st.caption(
        "Different values in different contexts "
        "are not automatically contradictions."
    )

    today = date.today().isoformat()

    current = [
        memory
        for memory in memories
        if normalize(memory["status"]) in {
            "active",
            "historical"
        }
        and memory["valid_from"] <= today
        and (
            memory["valid_to"] is None
            or memory["valid_to"] > today
        )
    ]

    grouped = {}

    for memory in current:

        key = (
            normalize(memory["subject"]),
            normalize(memory["predicate"])
        )

        grouped.setdefault(
            key,
            []
        ).append(memory)

    groups = []

    for records in grouped.values():

        contexts = {
            normalize(memory["context"])
            for memory in records
        }

        values = {
            normalize(memory["object"])
            for memory in records
        }

        if len(contexts) > 1 and len(values) > 1:

            groups.append(records)

    st.metric(
        "Context-Diverse Knowledge Groups",
        len(groups)
    )

    if not groups:

        st.info(
            "No different-value, multi-context knowledge "
            "groups match the selected memory filters."
        )

        return

    for records in groups:

        first = records[0]

        with st.container(border=True):

            st.markdown(
                f"### {first['subject']}"
            )

            st.write(
                f"Property: {first['predicate']}"
            )

            rows = [
                {
                    "Memory ID": memory["id"],
                    "Context": memory["context"],
                    "Value": memory["object"],
                    "Confidence": (
                        f"{memory['confidence']:.1%}"
                    ),
                    "Source": memory["source"]
                }
                for memory in records
            ]

            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                use_container_width=True
            )

            st.info(
                "These values belong to different contexts. "
                "Cross-context differences alone do not "
                "establish a contradiction."
            )


# =========================================================
# MAIN CONFLICT CENTER PAGE
# =========================================================

def render_conflict_center():
    """Render the complete Conflict Center frontend."""

    st.title("Conflict Center")

    st.caption(
        "Investigate contradictory information, "
        "compare competing claims and understand "
        "memory decisions."
    )

    with st.expander(
        "How conflict handling works"
    ):

        st.markdown(
            """
            ChronoMesh AI evaluates incoming information
            against relevant existing memories.

            **CREATE:** Store a previously unknown fact.

            **MODIFY:** Reinforce an existing fact.

            **REPLACE:** Supersede existing knowledge
            using an eligible trusted update.

            **COEXIST:** Preserve independent information.

            **REJECT:** Prevent disputed information
            from becoming accepted active knowledge.

            Conflict handling considers structured facts,
            semantic contradiction detection, context,
            temporal ordering and recorded source confidence.

            This page is read-only and does not directly
            modify stored memories.
            """
        )

    try:

        memories, events = load_conflict_data()

    except Exception as error:

        st.error(
            f"Unable to load conflict information: {error}"
        )

        return

    if not memories:

        st.info(
            "No memories are available. "
            "Add information before investigating conflicts."
        )

        return

    options = get_conflict_filter_options(
        memories
    )

    st.header("Conflict Filters")

    first, second = st.columns(2)

    with first:

        subject = st.selectbox(
            "Entity",
            options=[None] + options["subjects"],
            format_func=lambda value: (
                "All entities"
                if value is None
                else value
            ),
            key="conflict_subject"
        )

    with second:

        predicate = st.selectbox(
            "Property",
            options=[None] + options["predicates"],
            format_func=lambda value: (
                "All properties"
                if value is None
                else value
            ),
            key="conflict_predicate"
        )

    context = st.selectbox(
        "Context",
        options=[None] + options["contexts"],
        format_func=lambda value: (
            "All contexts"
            if value is None
            else value
        ),
        key="conflict_context"
    )

    statuses = st.multiselect(
        "Memory statuses",
        options=MEMORY_STATUSES,
        default=MEMORY_STATUSES,
        key="conflict_statuses"
    )

    with st.expander(
        "Advanced Conflict Filters"
    ):

        actions = st.multiselect(
            "Decision actions",
            options=DECISION_ACTIONS,
            default=DECISION_ACTIONS,
            key="conflict_actions"
        )

        minimum_confidence = st.slider(
            "Minimum memory confidence",
            min_value=0.0,
            max_value=1.0,
            value=0.0,
            step=0.05,
            key="conflict_min_confidence"
        )

        st.caption(
            "Decision actions filter audit events. "
            "Memory confidence filters recorded memories."
        )

    filtered_memories = filter_conflict_memories(
        memories,
        subject=subject,
        predicate=predicate,
        context=context,
        statuses=statuses,
        minimum_confidence=minimum_confidence
    )

    filtered_ids = [
        memory["id"]
        for memory in filtered_memories
    ]

    filtered_events = get_related_events(
        filtered_ids,
        events,
        actions=actions
    )

    st.divider()

    render_conflict_statistics(
        filtered_memories,
        filtered_events
    )

    st.divider()

    investigation_tab, history_tab, context_tab = (
        st.tabs([
            "Conflict Investigation",
            "Decision History",
            "Context Analysis"
        ])
    )

    with investigation_tab:

        render_conflict_investigation(
            filtered_memories,
            memories,
            events
        )

    with history_tab:

        render_conflict_history(
            filtered_events,
            memories
        )

    with context_tab:

        render_context_analysis(
            filtered_memories
        )

    st.divider()

    st.download_button(
        label="Export Conflict Report as JSON",
        data=serialize_conflicts(
            filtered_memories,
            filtered_events
        ),
        file_name="chronomesh_conflict_report.json",
        mime="application/json",
        disabled=not filtered_memories,
        key="conflict_export_json"
    )
