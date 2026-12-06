
import streamlit as st

from core.ai_ingestion import (
    ingest_hybrid_memory,
    ingest_hybrid_with_reliability,
    confirm_hybrid_memory,
    cancel_hybrid_memory
)


ACTION_DESCRIPTIONS = {
    "CREATE": "A new memory has been created.",
    "MODIFY": "Existing information has been reinforced.",
    "REPLACE": "New information supersedes an older memory.",
    "COEXIST": "The information can coexist with existing knowledge.",
    "REJECT": "Conflicting information requires verification.",
    "EXTRACTION_REJECTED": "The input could not be safely extracted.",
    "CANCELLED": "The pending memory was discarded."
}




def initialize_input_state():
    """Initialize and restore memory form state."""

    defaults = {
        "pending_memory": None,
        "memory_result": None,
        "memory_input_error": None,
        "reset_memory_form": False,
        "restore_memory_form": False,
        "memory_text": "",
        "memory_source": "",
        "draft_text": "",
        "draft_source": ""
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = value

    if st.session_state["reset_memory_form"]:

        st.session_state["memory_text"] = ""
        st.session_state["memory_source"] = ""

        st.session_state["draft_text"] = ""
        st.session_state["draft_source"] = ""

        st.session_state["reset_memory_form"] = False
        st.session_state["restore_memory_form"] = False

    elif (
        st.session_state["restore_memory_form"]
        or st.session_state["pending_memory"] is not None
    ):

        st.session_state["memory_text"] = (
            st.session_state["draft_text"]
        )

        st.session_state["memory_source"] = (
            st.session_state["draft_source"]
        )

        st.session_state["restore_memory_form"] = False




def render_fact(fact):
    """Display structured information extracted from text."""

    if not fact:
        return

    st.markdown("#### Extracted Information")

    left, right = st.columns(2)

    with left:

        st.write("**Subject:**", fact["subject"])

        st.write("**Property:**", fact["predicate"])

        st.write("**Value:**", fact["object_value"])

    with right:

        st.write("**Context:**", fact["context"])

        st.write("**Valid From:**", fact["valid_from"])

        st.write(
            "**Explicit Update:**",
            "Yes" if fact["is_update"] else "No"
        )

    st.markdown("**Original Evidence**")

    st.info(fact["content"])


def render_extraction_details(result):
    """Display extraction and validation information."""

    method = result.get("extraction_method")

    validation = result.get("validation_level")

    confidence = result.get("source_confidence")

    col1, col2, col3 = st.columns(3)

    col1.metric(
    "Extraction Method",
    (
        "AI"
        if method and method.lower() == "ai"
        else method.title() if method else "N/A"
    )
)

    col2.metric(
        "Validation Level",
        validation or "N/A"
    )

    col3.metric(
        "Source Confidence",
        f"{confidence:.1%}"
        if confidence is not None else "N/A"
    )

    for warning in result.get("warnings", []):

        st.warning(warning)

    if result.get("normalized_text"):

        with st.expander("View normalized statement"):

            st.write(result["normalized_text"])

    semantic = result.get("semantic_confidence")

    support = result.get("support_confidence")

    if semantic is not None or support is not None:

        with st.expander("Semantic validation scores"):

            if semantic is not None:

                st.write(
                    "Semantic confidence:",
                    f"{semantic:.1%}"
                )

            if support is not None:

                st.write(
                    "Support confidence:",
                    f"{support:.1%}"
                )


def render_memory_result(result):
    """Display the final memory processing decision."""

    if not result:
        return

    st.divider()

    st.subheader("Memory Processing Result")

    action = result.get("action", "UNKNOWN")

    description = ACTION_DESCRIPTIONS.get(
        action,
        "Memory processing completed."
    )

    if action == "EXTRACTION_REJECTED":

        st.error(description)

    elif action == "REJECT":

        st.warning(description)

    elif action == "CANCELLED":

        st.info(description)

    else:

        st.success(description)

    col1, col2, col3 = st.columns(3)

    with col1:

      st.caption("Decision")

      st.markdown(f"**{action}**")

    col2.metric(
        "Memory ID",
        result.get("memory_id")
        if result.get("memory_id") is not None
        else "N/A"
    )

    col3.metric(
        "Memory Status",
        (result.get("status") or "N/A").title()
    )

    if result.get("reason"):

        st.markdown("#### Decision Explanation")

        st.write(result["reason"])

    if result.get("fact"):

        render_fact(result["fact"])

        render_extraction_details(result)

    if result.get("user_confirmed"):

        st.caption(
            "This candidate was explicitly confirmed."
        )

    if result.get("dependency_impact"):

        with st.expander("Dependency Impact Report"):

            st.json(result["dependency_impact"])

    if result.get("source_reliability"):

        with st.expander("Source Reliability Details"):

            st.json(result["source_reliability"])



def render_pending_confirmation():
    """Display a pending fact and confirmation controls."""

    pending = st.session_state["pending_memory"]

    if pending is None:
        return

    st.divider()

    st.subheader("Review Before Storing")

    st.warning(
        "AI-assisted facts and explicit updates "
        "require your confirmation before storage."
    )

    render_fact(pending["fact"])

    render_extraction_details(pending)

    if pending.get("source_reliability"):

        with st.expander("Source Reliability Details"):

            st.json(pending["source_reliability"])

    st.caption(
        "Confirmation requests expire after 10 minutes. "
        "Review the extracted fact carefully."
    )

    token = pending["confirmation_token"]

    left, right = st.columns(2)

    with left:

        confirm = st.button(
            "Confirm and Store",
            type="primary",
            key="confirm_memory_button"
        )

    with right:

        cancel = st.button(
            "Cancel",
            key="cancel_memory_button"
        )

    if confirm:

        try:

            with st.spinner(
                "Processing confirmed memory..."
            ):

                result = confirm_hybrid_memory(
                    token,
                    session_id=st.session_state["session_id"]
                )

            if pending.get("source_reliability"):

                result["source_reliability"] = pending[
                    "source_reliability"
                ]

            st.session_state["memory_result"] = result

            if result["action"] in {
                "CREATE",
                "MODIFY",
                "REPLACE",
                "COEXIST"
            }:

                st.session_state[
                    "reset_memory_form"
                ] = True

            else:

                st.session_state[
                    "restore_memory_form"
                ] = True

        except Exception as error:

            st.session_state["memory_input_error"] = str(
                error
            )

            st.session_state[
                "restore_memory_form"
            ] = True

        finally:

            st.session_state["pending_memory"] = None

        st.rerun()

    elif cancel:

        try:

            result = cancel_hybrid_memory(
                token,
                session_id=st.session_state["session_id"]
            )

            st.session_state["memory_result"] = result

        except Exception as error:

            st.session_state["memory_input_error"] = str(
                error
            )

        finally:

            st.session_state["pending_memory"] = None

            st.session_state[
                "restore_memory_form"
            ] = True

        st.rerun()



def render_memory_input():
    """Render the natural-language memory ingestion page."""

    initialize_input_state()

    st.title("Add Memory")

    st.caption(
        "Teach ChronoMesh AI new information using "
        "natural language."
    )

    with st.expander("Supported information examples"):

        st.markdown("""
- Server A uses Python 3.12.
- Server B has 32 GB of RAM.
- Application Alpha uses PostgreSQL.
- Project Orion is now completed.
- Rahul moved to Delhi yesterday.
- Ananya now prefers Java.
- Server A migrated to Python 3.13 in production.
        """)

        st.caption(
            "Enter one clear factual statement at a time. "
            "Uncertain and unsupported statements "
            "may be rejected."
        )

    pending_exists = (
        st.session_state["pending_memory"] is not None
    )

    confidence_mode = st.radio(
        "Confidence Calculation",
        [
            "Manual confidence",
            "Automatic source reliability"
        ],
        horizontal=True,
        disabled=pending_exists,
        key="memory_confidence_mode"
    )

    with st.form(
    "memory_ingestion_form",
    clear_on_submit=False
):

        text = st.text_area(
    "Enter factual information",
    placeholder="Enter a factual statement...",
    height=120,
    disabled=pending_exists,
    key="memory_text"
)

        source = st.text_input(
    "Information source",
    placeholder="Example: Deployment log",
    disabled=pending_exists,
    key="memory_source"
)

        confidence = 0.5

        source_type = "unknown"

        verified = False

        correct_claims = 0

        incorrect_claims = 0

        if confidence_mode == "Manual confidence":

            confidence = st.slider(
                "Source confidence",
                min_value=0.0,
                max_value=1.0,
                value=0.90,
                step=0.05,
                disabled=pending_exists
            )

            st.caption(
                "An estimated measure of source "
                "reliability, not AI extraction accuracy."
            )

        else:

            source_type = st.selectbox(
                "Source type",
                ["unknown", "system_log"],
                disabled=pending_exists
            )

            verified = st.checkbox(
                "Source has been independently verified",
                disabled=pending_exists
            )

            left, right = st.columns(2)

            with left:

                correct_claims = st.number_input(
                    "Previously verified correct claims",
                    min_value=0,
                    value=0,
                    step=1,
                    disabled=pending_exists
                )

            with right:

                incorrect_claims = st.number_input(
                    "Previously verified incorrect claims",
                    min_value=0,
                    value=0,
                    step=1,
                    disabled=pending_exists
                )

        allow_ai = st.checkbox(
            "Enable local AI-assisted extraction",
            value=True,
            disabled=pending_exists
        )

        submitted = st.form_submit_button(
            "Process Memory",
            type="primary",
            disabled=pending_exists
        )

    
    if submitted and not pending_exists:

        st.session_state["memory_result"] = None

        st.session_state["memory_input_error"] = None

        # Preserve original submitted information.
        st.session_state["draft_text"] = text

        st.session_state["draft_source"] = source

        try:

            if not text.strip():

                raise ValueError(
                    "Please enter factual information."
                )

            if not source.strip():

                raise ValueError(
                    "Please provide an information source."
                )

            with st.spinner(
                "Analyzing information with ChronoMesh AI..."
            ):

                if confidence_mode == "Manual confidence":

                    result = ingest_hybrid_memory(
                        text=text,
                        source=source,
                        confidence=confidence,
                        allow_ai=allow_ai,
                        session_id=st.session_state["session_id"]
                    )

                else:

                    result = ingest_hybrid_with_reliability(
                        text=text,
                        source=source,
                        source_type=source_type,
                        verified=verified,
                        correct_claims=int(correct_claims),
                        incorrect_claims=int(incorrect_claims),
                        allow_ai=allow_ai,
                        session_id=st.session_state["session_id"]
                    )

            action = result["action"]

            if action == "CONFIRMATION_REQUIRED":

                st.session_state["pending_memory"] = result

                st.session_state[
                    "restore_memory_form"
                ] = True

            else:

                st.session_state["memory_result"] = result

                if action in {
                    "CREATE",
                    "MODIFY",
                    "REPLACE",
                    "COEXIST"
                }:

                    st.session_state[
                        "reset_memory_form"
                    ] = True

                else:

                    st.session_state[
                        "restore_memory_form"
                    ] = True

        except Exception as error:

            st.session_state["memory_input_error"] = str(
                error
            )

            st.session_state[
                "restore_memory_form"
            ] = True

        st.rerun()

    if st.session_state["memory_input_error"]:

        st.error(
            st.session_state["memory_input_error"]
        )

    render_pending_confirmation()

    render_memory_result(
        st.session_state["memory_result"]
    )
