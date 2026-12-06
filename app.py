
import streamlit as st

from secrets import token_urlsafe

from backend.database import initialize_database

from frontend.dashboard import render_dashboard
from frontend.memory_input import render_memory_input
from frontend.memory_search import render_memory_search
from frontend.knowledge_graph import render_knowledge_graph
from frontend.memory_timeline import render_memory_timeline
from frontend.provenance import render_provenance
from frontend.conflict_center import render_conflict_center
from frontend.dependency_analysis import render_dependency_analysis


st.set_page_config(
    page_title="ChronoMesh AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)


def initialize_application():
    """Initialize database and browser session identity."""

    if "session_id" not in st.session_state:

        st.session_state["session_id"] = token_urlsafe(32)

    if not st.session_state.get(
        "database_initialized", False
    ):

        initialize_database()

        st.session_state["database_initialized"] = True


def render_sidebar():
    """Display the application navigation."""

    with st.sidebar:

        st.title("🧠 ChronoMesh AI")

        st.caption(
            "Intelligent Long-Term Memory System"
        )

        st.divider()

        page = st.radio(
            "Navigation",
            [
                "Dashboard",
                "Add Memory",
                "Memory Search",
                "Knowledge Graph",
                "Memory Timeline",
                "Provenance",
                "Conflict Center",
                "Dependency Analysis"
            ]
        )

        st.divider()

        st.markdown("### System Information")

        st.caption("Database: SQLite")

        st.caption("Configured AI: Qwen2.5-1.5B")

        st.caption("Architecture: Hybrid AI")

        st.caption("Deployment: Local")

        st.divider()

        st.caption(
            "SpectoV National Hackathon 2026"
        )

        st.caption(
            "SNH-AI-03 — MemoryMesh"
        )

        return page


def main():
    """Main application entry point."""

    try:

        initialize_application()

    except Exception as error:

        st.error(
            f"Database initialization failed: {error}"
        )

        st.stop()

    page = render_sidebar()

    if page == "Dashboard":

        render_dashboard()

    elif page == "Add Memory":

        render_memory_input()

    elif page == "Memory Search":

        render_memory_search()

    elif page == "Knowledge Graph":

        render_knowledge_graph()

    elif page == "Memory Timeline":

        render_memory_timeline()

    elif page == "Provenance":

        render_provenance()

    elif page == "Conflict Center":

        render_conflict_center()

    elif page == "Dependency Analysis":

        render_dependency_analysis()


if __name__ == "__main__":

    main()
