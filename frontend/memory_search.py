from datetime import date

import streamlit as st

from backend.database import get_all_memories
from core.retrieval import semantic_search


def initialize_search_state():
    """Initialize session-specific search state."""

    defaults = {
        "memory_search_results": None,
        "memory_search_parameters": None,
        "memory_search_error": None
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = value


def get_available_contexts():
    """Retrieve available memory contexts."""

    memories = get_all_memories()

    contexts = {
        memory["context"]
        for memory in memories
        if memory.get("context")
    }

    return sorted(contexts)


def render_search_result(memory, position):
    """Display an individual explainable search result."""

    status = memory.get("status", "unknown")

    confidence = memory.get("confidence", 0.0)

    similarity = memory.get("similarity", 0.0)

    ranking = memory.get("ranking_score", 0.0)

    ranking_mode = memory.get(
        "ranking_mode", "SEMANTIC"
    )

    entity_match = memory.get(
        "entity_match", 0
    )

    matched_entities = memory.get(
        "matched_entities", []
    )

    entity_aware = (
        ranking_mode == "ENTITY_AWARE"
    )

    with st.container(border=True):

        left, right = st.columns([4, 1])

        with left:

            st.markdown(
                f"#### Result {position}"
            )

        with right:

            if status == "active":

                st.success("Active")

            elif status == "historical":

                st.info("Historical")

            else:

                st.warning(status.title())

        st.markdown(
            "#### Retrieved Information"
        )

        st.write(
            memory["subject"],
            "—",
            memory["predicate"],
            "—",
            memory["object"]
        )

        st.markdown("**Original Evidence**")

        st.info(memory["content"])

        # Entity-aware ranking metrics.

        if entity_aware:

            if entity_match == 1:

                st.success("Exact entity match")

            else:

                st.caption(
                    "Semantically related memory — "
                    "different subject from the detected entity."
                )

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Source Confidence",
                f"{confidence:.1%}"
            )

            col2.metric(
                "Semantic Similarity",
                f"{similarity:.3f}"
            )

            col3.metric(
                "Entity Match",
                "Yes" if entity_match == 1 else "No"
            )

            col4.metric(
                "Ranking Score",
                f"{ranking:.3f}"
            )

        else:

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Source Confidence",
                f"{confidence:.1%}"
            )

            col2.metric(
                "Semantic Similarity",
                f"{similarity:.3f}"
            )

            col3.metric(
                "Ranking Score",
                f"{ranking:.3f}"
            )

        st.progress(
            max(0.0, min(1.0, float(ranking)))
        )

        left, right = st.columns(2)

        with left:

            st.write(
                "**Memory ID:**",
                memory["id"]
            )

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
                "**Valid From:**",
                memory["valid_from"]
            )

            st.write(
                "**Valid To:**",
                memory.get("valid_to")
                or "Open-ended"
            )

            st.write(
                "**Status:**",
                status.title()
            )

        # Explain the adaptive ranking formula.

        with st.expander(
            "Explain relevance and ranking"
        ):

            if entity_aware:

                st.write(
                    "**Ranking Mode:** Entity-aware"
                )

                st.write(
                    "**Detected query entities:**",
                    ", ".join(matched_entities)
                    if matched_entities else "None"
                )

                st.write(
                    "**Exact entity match:**",
                    "Yes" if entity_match == 1 else "No"
                )

                semantic_contribution = (
                    0.60 * similarity
                )

                confidence_contribution = (
                    0.20 * confidence
                )

                entity_contribution = (
                    0.20 * entity_match
                )

                st.write(
                    "Semantic contribution (60%):",
                    f"{semantic_contribution:.4f}"
                )

                st.write(
                    "Source confidence contribution (20%):",
                    f"{confidence_contribution:.4f}"
                )

                st.write(
                    "Entity matching contribution (20%):",
                    f"{entity_contribution:.4f}"
                )

                st.code(
                    "Ranking = "
                    "0.60 × similarity "
                    "+ 0.20 × confidence "
                    "+ 0.20 × entity_match",
                    language=None
                )

            else:

                st.write(
                    "**Ranking Mode:** General semantic"
                )

                semantic_contribution = (
                    0.80 * similarity
                )

                confidence_contribution = (
                    0.20 * confidence
                )

                st.write(
                    "Semantic contribution (80%):",
                    f"{semantic_contribution:.4f}"
                )

                st.write(
                    "Source confidence contribution (20%):",
                    f"{confidence_contribution:.4f}"
                )

                st.code(
                    "Ranking = "
                    "0.80 × similarity "
                    "+ 0.20 × confidence",
                    language=None
                )

            st.write(
                "**Final ranking score:**",
                f"{ranking:.4f}"
            )

            st.caption(
                "Ranking measures retrieval relevance "
                "using semantic similarity, source confidence "
                "and entity matching when applicable. "
                "It is not a probability of correctness."
            )


def render_search_results():
    """Display stored search results."""

    results = st.session_state[
        "memory_search_results"
    ]

    parameters = st.session_state[
        "memory_search_parameters"
    ]

    if results is None:

        return

    st.divider()

    st.subheader("Search Results")

    st.write(
        "**Query:**",
        parameters["query"]
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Retrieved Memories",
        len(results)
    )

    col2.metric(
        "Search Mode",
        parameters["mode"]
    )

    col3.metric(
        "Effective Date",
        parameters["effective_date"]
    )

    st.caption(
        f"Context: "
        f"{parameters['context'] or 'All contexts'}"
    )

    st.caption(
        "Subject filter: "
        f"{parameters['subject'] or 'All subjects'}"
    )

    st.caption(
        "Property filter: "
        f"{parameters['predicate'] or 'All properties'}"
    )

    # Handle empty search results safely.

    if not results:

        st.warning(
            "No relevant memories were found "
            "for the selected date, context "
            "and similarity threshold."
        )

        st.info(
            "Try changing your query, removing "
            "filters or reducing the minimum "
            "similarity threshold."
        )

        return

    # Display the adaptive ranking mode.

    ranking_mode = results[0].get(
        "ranking_mode", "SEMANTIC"
    )

    matched_entities = results[0].get(
        "matched_entities", []
    )

    if ranking_mode == "ENTITY_AWARE":

        st.info(
            "Entity-aware ranking is enabled "
            "for this query."
        )

        st.write(
            "**Detected entities:**",
            ", ".join(matched_entities)
            if matched_entities else "None"
        )

        exact_matches = sum(
            1
            for memory in results
            if memory.get("entity_match") == 1
        )

        st.caption(
            f"Exact entity matches: "
            f"{exact_matches} of {len(results)} "
            "retrieved memories."
        )

    else:

        st.caption(
            "Ranking mode: General semantic search"
        )

    st.success(
        f"{len(results)} relevant "
        "memory record(s) retrieved."
    )

    st.caption(
        "Only memories valid on the selected date "
        "are included. Unresolved conflicting "
        "memories are excluded."
    )

    for position, memory in enumerate(
        results,
        start=1
    ):

        render_search_result(
            memory,
            position
        )


def render_memory_search():
    """Render the semantic and temporal search page."""

    initialize_search_state()

    st.title("Memory Search")

    st.caption(
        "Retrieve relevant knowledge across "
        "time, context and information sources."
    )

    with st.expander("How memory search works"):

        st.markdown("""
ChronoMesh AI combines:

- Semantic similarity using sentence embeddings.
- Temporal validity filtering.
- Context-aware knowledge retrieval.
- Source confidence-based ranking.
- Automatic identification of known query entities.
- Entity-aware adaptive ranking.
- Explainable ranking score contributions.
- Exclusion of unresolved conflicting memories.
        """)

        st.caption(
            "Search retrieves existing evidence. "
            "It does not generate new factual claims."
        )

    try:

        contexts = get_available_contexts()

    except Exception as error:

        st.error(
            f"Unable to load contexts: {error}"
        )

        return

    mode = st.radio(
        "Search Mode",
        [
            "Current knowledge",
            "Historical knowledge"
        ],
        horizontal=True,
        key="memory_search_mode"
    )

    as_of = None

    if mode == "Historical knowledge":

        selected_date = st.date_input(
            "Retrieve knowledge as of",
            value=date.today(),
            max_value=date.today(),
            key="memory_search_date"
        )

        as_of = selected_date.isoformat()

        st.caption(
            "Only information valid on this "
            "date will be retrieved."
        )

    else:

        st.caption(
            "Retrieve knowledge valid today."
        )

    with st.form(
        "semantic_search_form",
        clear_on_submit=False
    ):

        query = st.text_area(
            "Enter your search query",
            placeholder=(
                "What Python version "
                "does Server A use?"
            ),
            height=100,
            key="semantic_search_query"
        )

        left, right = st.columns(2)

        with left:

            selected_context = st.selectbox(
                "Context",
                [None] + contexts,
                format_func=lambda value: (
                    value
                    if value is not None
                    else "All contexts"
                ),
                key="semantic_search_context"
            )

        with right:

            top_k = st.slider(
                "Maximum results",
                min_value=1,
                max_value=20,
                value=5,
                key="semantic_search_limit"
            )

        with st.expander("Advanced Search Filters"):

            subject = st.text_input(
                "Subject",
                placeholder="Example: Server A",
                key="semantic_search_subject"
            )

            predicate = st.text_input(
                "Property",
                placeholder="Example: python version",
                key="semantic_search_predicate"
            )

            min_similarity = st.slider(
                "Minimum semantic similarity",
                min_value=0.0,
                max_value=1.0,
                value=0.30,
                step=0.05,
                key="semantic_search_threshold"
            )

            st.caption(
                "Higher thresholds provide stricter "
                "semantic relevance filtering. "
                "Subject and property filters "
                "use exact, case-insensitive matching."
            )

        submitted = st.form_submit_button(
            "Search Memories",
            type="primary"
        )

    if submitted:

        st.session_state[
            "memory_search_error"
        ] = None

        st.session_state[
            "memory_search_results"
        ] = None

        st.session_state[
            "memory_search_parameters"
        ] = None

        try:

            if not query.strip():

                raise ValueError(
                    "Please enter a search query."
                )

            subject_filter = (
                subject.strip() or None
            )

            predicate_filter = (
                predicate.strip() or None
            )

            with st.spinner(
                "Searching relevant memories..."
            ):

                results = semantic_search(
                    query=query.strip(),
                    top_k=top_k,
                    as_of=as_of,
                    context=selected_context,
                    subject=subject_filter,
                    predicate=predicate_filter,
                    min_similarity=min_similarity
                )

            st.session_state[
                "memory_search_results"
            ] = results

            st.session_state[
                "memory_search_parameters"
            ] = {
                "query": query.strip(),
                "mode": mode,
                "effective_date": (
                    as_of or date.today().isoformat()
                ),
                "context": selected_context,
                "subject": subject_filter,
                "predicate": predicate_filter,
                "top_k": top_k,
                "min_similarity": min_similarity
            }

        except Exception as error:

            st.session_state[
                "memory_search_error"
            ] = str(error)

    if st.session_state["memory_search_error"]:

        st.error(
            st.session_state["memory_search_error"]
        )

    if st.session_state[
        "memory_search_results"
    ] is not None:

        if st.button(
            "Clear Search Results",
            key="clear_memory_search"
        ):

            st.session_state[
                "memory_search_results"
            ] = None

            st.session_state[
                "memory_search_parameters"
            ] = None

            st.session_state[
                "memory_search_error"
            ] = None

            st.rerun()

    render_search_results()