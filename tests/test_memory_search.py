
from datetime import date
from pathlib import Path

import pytest

from streamlit.testing.v1 import AppTest

from backend import database

import frontend.memory_search as search_page
import core.ai_ingestion as ingestion


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)

QUERY = "What Python version does Server A use?"

RESULTS_KEY = "memory_search_results"
PARAMETERS_KEY = "memory_search_parameters"
ERROR_KEY = "memory_search_error"


# --------------------------------------------------
# Test fixtures
# --------------------------------------------------


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "search_test.db")
    )

    database.initialize_database()

    with ingestion._pending_lock:
        ingestion._pending_confirmations.clear()

    yield

    with ingestion._pending_lock:
        ingestion._pending_confirmations.clear()


def make_memory(
    memory_id=6,
    subject="Server A",
    object_value="3.13",
    context="general",
    status="active",
    confidence=1.0,
    similarity=0.686,
    entity_match=1,
    ranking_mode="ENTITY_AWARE",
    valid_from="2026-12-05",
    valid_to=None
):

    if ranking_mode == "ENTITY_AWARE":

        ranking_score = (
            0.60 * similarity
            + 0.20 * confidence
            + 0.20 * entity_match
        )

    else:

        ranking_score = (
            0.80 * similarity
            + 0.20 * confidence
        )

    return {
        "id": memory_id,
        "subject": subject,
        "predicate": "python version",
        "object": object_value,
        "content": (
            f"{subject} uses Python {object_value}."
        ),
        "source": "Deployment log",
        "context": context,
        "status": status,
        "confidence": confidence,
        "similarity": similarity,
        "ranking_score": ranking_score,
        "ranking_mode": ranking_mode,
        "entity_match": entity_match,
        "matched_entities": (
            ["server a"]
            if ranking_mode == "ENTITY_AWARE"
            else []
        ),
        "valid_from": valid_from,
        "valid_to": valid_to
    }


@pytest.fixture
def mock_search(monkeypatch):

    calls = []

    configuration = {
        "results": [make_memory()],
        "error": None
    }

    def fake_search(**kwargs):

        calls.append(kwargs)

        if configuration["error"] is not None:

            raise configuration["error"]

        return [
            dict(memory)
            for memory in configuration["results"]
        ]

    monkeypatch.setattr(
        search_page,
        "semantic_search",
        fake_search
    )

    monkeypatch.setattr(
        search_page,
        "get_available_contexts",
        lambda: [
            "general",
            "production",
            "testing"
        ]
    )

    return configuration, calls


# --------------------------------------------------
# Application helpers
# --------------------------------------------------


def open_application():

    app = AppTest.from_file(
        str(APP_PATH),
        default_timeout=60
    ).run()

    assert not app.exception

    return app


def navigate(app, page):

    navigation = next(
        radio for radio in app.sidebar.radio
        if page in radio.options
    )

    navigation.set_value(page).run()

    assert not app.exception

    return app


def open_memory_search():

    app = open_application()

    return navigate(app, "Memory Search")


def click_button(app, label):

    button = next(
        button for button in app.button
        if button.label == label
    )

    button.click().run()

    assert not app.exception

    return app


def submit_search(app, query=QUERY):

    app.text_area(
        key="semantic_search_query"
    ).set_value(query)

    return click_button(
        app,
        "Search Memories"
    )


def get_metric(app, label):

    return next(
        metric.value
        for metric in app.metric
        if metric.label == label
    )


# --------------------------------------------------
# 1. Page initialization
# --------------------------------------------------


def test_search_page_initialization():

    app = open_memory_search()

    assert app.session_state[RESULTS_KEY] is None

    assert app.session_state[PARAMETERS_KEY] is None

    assert app.session_state[ERROR_KEY] is None

    assert any(
        title.value == "Memory Search"
        for title in app.title
    )


# --------------------------------------------------
# 2. Default search controls
# --------------------------------------------------


def test_default_search_controls(mock_search):

    app = open_memory_search()

    assert app.radio(
        key="memory_search_mode"
    ).value == "Current knowledge"

    assert app.slider(
        key="semantic_search_limit"
    ).value == 5

    assert app.slider(
        key="semantic_search_threshold"
    ).value == pytest.approx(0.30)

    assert app.text_area(
        key="semantic_search_query"
    ).value == ""


# --------------------------------------------------
# 3. Current knowledge search
# --------------------------------------------------


def test_current_knowledge_search(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    submit_search(app)

    results = app.session_state[RESULTS_KEY]

    parameters = app.session_state[PARAMETERS_KEY]

    assert len(results) == 1

    assert results[0]["subject"] == "Server A"

    assert results[0]["object"] == "3.13"

    assert parameters["mode"] == "Current knowledge"

    assert parameters["effective_date"] == (
        date.today().isoformat()
    )

    assert calls[-1]["as_of"] is None

    assert get_metric(
        app, "Retrieved Memories"
    ) == "1"


# --------------------------------------------------
# 4. Historical knowledge search
# --------------------------------------------------


def test_historical_knowledge_search(mock_search):

    configuration, calls = mock_search

    configuration["results"] = [
        make_memory(
            memory_id=3,
            object_value="3.12",
            status="historical",
            valid_from="2026-12-01",
            valid_to="2026-12-05"
        )
    ]

    app = open_memory_search()

    app.radio(
        key="memory_search_mode"
    ).set_value(
        "Historical knowledge"
    ).run()

    app.date_input(
        key="memory_search_date"
    ).set_value(
        date(2026, 12, 2)
    )

    submit_search(app)

    results = app.session_state[RESULTS_KEY]

    assert len(results) == 1

    assert results[0]["status"] == "historical"

    assert results[0]["object"] == "3.12"

    assert calls[-1]["as_of"] == "2026-12-02"

    assert get_metric(
        app, "Effective Date"
    ) == "2026-12-02"


# --------------------------------------------------
# 5. Available context options
# --------------------------------------------------


def test_context_options(mock_search):

    app = open_memory_search()

    options = app.selectbox(
        key="semantic_search_context"
    ).options

    assert "All contexts" in options

    assert "general" in options

    assert "production" in options

    assert "testing" in options


# --------------------------------------------------
# 6. Production context filtering
# --------------------------------------------------


def test_production_context(mock_search):

    configuration, calls = mock_search

    configuration["results"] = [
        make_memory(
            subject="Server X",
            object_value="3.12",
            context="production"
        )
    ]

    app = open_memory_search()

    app.selectbox(
        key="semantic_search_context"
    ).set_value("production")

    submit_search(
        app,
        "What Python version does Server X use?"
    )

    assert calls[-1]["context"] == "production"

    assert (
        app.session_state[RESULTS_KEY][0]["context"]
        == "production"
    )


# --------------------------------------------------
# 7. Testing context filtering
# --------------------------------------------------


def test_testing_context(mock_search):

    configuration, calls = mock_search

    configuration["results"] = [
        make_memory(
            subject="Server X",
            object_value="3.13",
            context="testing"
        )
    ]

    app = open_memory_search()

    app.selectbox(
        key="semantic_search_context"
    ).set_value("testing")

    submit_search(
        app,
        "What Python version does Server X use?"
    )

    assert calls[-1]["context"] == "testing"

    assert (
        app.session_state[RESULTS_KEY][0]["object"]
        == "3.13"
    )


# --------------------------------------------------
# 8. All contexts
# --------------------------------------------------


def test_all_contexts(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    submit_search(app)

    assert calls[-1]["context"] is None

    assert (
        app.session_state[PARAMETERS_KEY]["context"]
        is None
    )


# --------------------------------------------------
# 9. Subject filtering
# --------------------------------------------------


def test_subject_filter(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    app.text_input(
        key="semantic_search_subject"
    ).set_value("Server A")

    submit_search(app)

    assert calls[-1]["subject"] == "Server A"


# --------------------------------------------------
# 10. Property filtering
# --------------------------------------------------


def test_property_filter(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    app.text_input(
        key="semantic_search_predicate"
    ).set_value("python version")

    submit_search(app)

    assert (
        calls[-1]["predicate"]
        == "python version"
    )


# --------------------------------------------------
# 11. Maximum results parameter
# --------------------------------------------------


def test_maximum_results(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    app.slider(
        key="semantic_search_limit"
    ).set_value(2)

    submit_search(app)

    assert calls[-1]["top_k"] == 2

    assert (
        app.session_state[PARAMETERS_KEY]["top_k"]
        == 2
    )


# --------------------------------------------------
# 12. Minimum similarity parameter
# --------------------------------------------------


def test_similarity_threshold(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    app.slider(
        key="semantic_search_threshold"
    ).set_value(0.80)

    submit_search(app)

    assert (
        calls[-1]["min_similarity"]
        == pytest.approx(0.80)
    )


# --------------------------------------------------
# 13. Whitespace normalization
# --------------------------------------------------


def test_filter_whitespace_normalization(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    app.text_input(
        key="semantic_search_subject"
    ).set_value("  Server A  ")

    app.text_input(
        key="semantic_search_predicate"
    ).set_value("  python version  ")

    submit_search(
        app,
        f"  {QUERY}  "
    )

    assert calls[-1]["query"] == QUERY

    assert calls[-1]["subject"] == "Server A"

    assert (
        calls[-1]["predicate"]
        == "python version"
    )


# --------------------------------------------------
# 14. Empty search validation
# --------------------------------------------------


def test_empty_search_validation(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    submit_search(app, "")

    assert (
        app.session_state[ERROR_KEY]
        == "Please enter a search query."
    )

    assert app.session_state[RESULTS_KEY] is None

    assert calls == []


# --------------------------------------------------
# 15. Whitespace-only query
# --------------------------------------------------


def test_whitespace_only_query(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    submit_search(app, "   ")

    assert (
        app.session_state[ERROR_KEY]
        == "Please enter a search query."
    )

    assert calls == []


# --------------------------------------------------
# 16. No relevant results
# --------------------------------------------------


def test_no_relevant_results(mock_search):

    configuration, calls = mock_search

    configuration["results"] = []

    app = open_memory_search()

    submit_search(
        app,
        "What is the distance between Earth and Mars?"
    )

    assert app.session_state[RESULTS_KEY] == []

    assert app.session_state[ERROR_KEY] is None

    assert get_metric(
        app, "Retrieved Memories"
    ) == "0"

    assert any(
        "No relevant memories were found"
        in warning.value
        for warning in app.warning
    )


# --------------------------------------------------
# 17. Entity-aware ranking display
# --------------------------------------------------


def test_entity_aware_ranking_display(mock_search):

    app = open_memory_search()

    submit_search(app)

    result = app.session_state[RESULTS_KEY][0]

    assert result["ranking_mode"] == "ENTITY_AWARE"

    assert result["entity_match"] == 1

    assert get_metric(
        app, "Entity Match"
    ) == "Yes"

    assert any(
        "Entity-aware ranking is enabled"
        in info.value
        for info in app.info
    )

    assert any(
        element.value == "Exact entity match"
        for element in app.success
    )


# --------------------------------------------------
# 18. Related non-matching entities
# --------------------------------------------------


def test_non_matching_entity_display(mock_search):

    configuration, calls = mock_search

    configuration["results"] = [

        make_memory(),

        make_memory(
            memory_id=4,
            subject="Server B",
            object_value="3.11",
            confidence=0.95,
            similarity=0.760,
            entity_match=0
        )
    ]

    app = open_memory_search()

    submit_search(app)

    entity_metrics = [

        metric.value

        for metric in app.metric

        if metric.label == "Entity Match"
    ]

    assert entity_metrics == ["Yes", "No"]

    assert any(
        "different subject from the detected entity"
        in caption.value
        for caption in app.caption
    )


# --------------------------------------------------
# 19. General semantic ranking display
# --------------------------------------------------


def test_general_semantic_ranking(mock_search):

    configuration, calls = mock_search

    configuration["results"] = [
        make_memory(
            ranking_mode="SEMANTIC",
            entity_match=0
        )
    ]

    app = open_memory_search()

    submit_search(
        app,
        "Python version"
    )

    assert not any(
        metric.label == "Entity Match"
        for metric in app.metric
    )

    assert any(
        "General semantic search"
        in caption.value
        for caption in app.caption
    )


# --------------------------------------------------
# 20. Ranking score presentation
# --------------------------------------------------


def test_ranking_score_display(mock_search):

    app = open_memory_search()

    submit_search(app)

    result = app.session_state[RESULTS_KEY][0]

    expected = (
        0.60 * result["similarity"]
        + 0.20 * result["confidence"]
        + 0.20 * result["entity_match"]
    )

    assert get_metric(
        app, "Ranking Score"
    ) == f"{expected:.3f}"

    assert get_metric(
        app, "Semantic Similarity"
    ) == "0.686"

    assert get_metric(
        app, "Source Confidence"
    ) == "100.0%"


# --------------------------------------------------
# 21. Ranking explanation availability
# --------------------------------------------------


def test_ranking_explanation(mock_search):

    app = open_memory_search()

    submit_search(app)

    assert any(
        expander.label
        == "Explain relevance and ranking"
        for expander in app.expander
    )

    assert any(
        "Entity matching contribution"
        in markdown.value
        for markdown in app.markdown
    )


# --------------------------------------------------
# 22. Multiple search results
# --------------------------------------------------


def test_multiple_search_results(mock_search):

    configuration, calls = mock_search

    configuration["results"] = [

        make_memory(memory_id=6),

        make_memory(
            memory_id=4,
            subject="Server B",
            entity_match=0
        ),

        make_memory(
            memory_id=10,
            subject="Server X",
            entity_match=0
        )
    ]

    app = open_memory_search()

    submit_search(app)

    assert len(
        app.session_state[RESULTS_KEY]
    ) == 3

    assert get_metric(
        app, "Retrieved Memories"
    ) == "3"


# --------------------------------------------------
# 23. Clearing search results
# --------------------------------------------------


def test_clear_search_results(mock_search):

    app = open_memory_search()

    submit_search(app)

    click_button(
        app,
        "Clear Search Results"
    )

    assert app.session_state[RESULTS_KEY] is None

    assert app.session_state[PARAMETERS_KEY] is None

    assert app.session_state[ERROR_KEY] is None


# --------------------------------------------------
# 24. Search results survive reruns
# --------------------------------------------------


def test_search_result_persistence(mock_search):

    app = open_memory_search()

    submit_search(app)

    original = app.session_state[RESULTS_KEY]

    app.run()

    assert not app.exception

    assert (
        app.session_state[RESULTS_KEY]
        == original
    )


# --------------------------------------------------
# 25. Navigation preserves search results
# --------------------------------------------------


def test_search_navigation_persistence(mock_search):

    app = open_memory_search()

    submit_search(app)

    original = app.session_state[RESULTS_KEY]

    navigate(app, "Dashboard")

    navigate(app, "Memory Search")

    assert (
        app.session_state[RESULTS_KEY]
        == original
    )


# --------------------------------------------------
# 26. A new search replaces previous results
# --------------------------------------------------


def test_new_search_replaces_results(mock_search):

    configuration, calls = mock_search

    app = open_memory_search()

    submit_search(app)

    configuration["results"] = [
        make_memory(
            memory_id=4,
            subject="Server B",
            object_value="3.11"
        )
    ]

    submit_search(
        app,
        "What Python version does Server B use?"
    )

    results = app.session_state[RESULTS_KEY]

    assert len(results) == 1

    assert results[0]["subject"] == "Server B"

    assert len(calls) == 2


# --------------------------------------------------
# 27. Invalid search clears previous results
# --------------------------------------------------


def test_invalid_search_clears_old_results(mock_search):

    app = open_memory_search()

    submit_search(app)

    assert app.session_state[RESULTS_KEY]

    submit_search(app, "")

    assert app.session_state[RESULTS_KEY] is None

    assert app.session_state[PARAMETERS_KEY] is None

    assert app.session_state[ERROR_KEY]


# --------------------------------------------------
# 28. Backend error handling
# --------------------------------------------------


def test_search_backend_error(mock_search):

    configuration, calls = mock_search

    configuration["error"] = RuntimeError(
        "Embedding model unavailable."
    )

    app = open_memory_search()

    submit_search(app)

    assert (
        app.session_state[ERROR_KEY]
        == "Embedding model unavailable."
    )

    assert app.session_state[RESULTS_KEY] is None

    assert any(
        "Embedding model unavailable."
        in error.value
        for error in app.error
    )


# --------------------------------------------------
# 29. Recovery after a search error
# --------------------------------------------------


def test_search_error_recovery(mock_search):

    configuration, calls = mock_search

    configuration["error"] = RuntimeError(
        "Temporary retrieval error."
    )

    app = open_memory_search()

    submit_search(app)

    assert app.session_state[ERROR_KEY]

    configuration["error"] = None

    submit_search(app)

    assert app.session_state[ERROR_KEY] is None

    assert len(
        app.session_state[RESULTS_KEY]
    ) == 1


# --------------------------------------------------
# 30. Independent browser search sessions
# --------------------------------------------------


def test_independent_search_sessions(mock_search):

    first = open_memory_search()

    second = open_memory_search()

    submit_search(first)

    assert first.session_state[RESULTS_KEY]

    assert second.session_state[RESULTS_KEY] is None

    assert (
        first.session_state["session_id"]
        != second.session_state["session_id"]
    )


# --------------------------------------------------
# 31. Search against an actual empty database
# --------------------------------------------------


def test_real_empty_database_search():

    app = open_memory_search()

    submit_search(app)

    assert app.session_state[RESULTS_KEY] == []

    assert app.session_state[ERROR_KEY] is None

    assert get_metric(
        app, "Retrieved Memories"
    ) == "0"


# --------------------------------------------------
# 32. Search does not modify stored memories
# --------------------------------------------------


def test_search_does_not_modify_database(mock_search):

    app = open_memory_search()

    before = database.get_all_memories()

    submit_search(app)

    after = database.get_all_memories()

    assert before == after


# --------------------------------------------------
# 33. Real ingestion and retrieval integration
# --------------------------------------------------


def test_real_memory_search_integration(monkeypatch):

    import numpy as np
    import core.retrieval as retrieval

    app = open_application()

    navigate(app, "Add Memory")

    app.text_area(
        key="memory_text"
    ).set_value(
        "Server A uses Python 3.12."
    )

    app.text_input(
        key="memory_source"
    ).set_value(
        "Integration test deployment log"
    )

    click_button(
        app,
        "Process Memory"
    )

    if app.session_state["pending_memory"]:

        click_button(
            app,
            "Confirm and Store"
        )

    assert (
        app.session_state["memory_result"]["action"]
        == "CREATE"
    )

    assert len(database.get_all_memories()) == 1

    monkeypatch.setattr(
        retrieval,
        "generate_embedding",
        lambda text: np.array([1.0, 0.0])
    )

    navigate(app, "Memory Search")

    app.text_input(
        key="semantic_search_subject"
    ).set_value("Server A")

    app.text_input(
        key="semantic_search_predicate"
    ).set_value("python version")

    submit_search(app)

    results = app.session_state[RESULTS_KEY]

    assert len(results) == 1

    assert results[0]["subject"] == "Server A"

    assert results[0]["object"] == "3.12"

    assert results[0]["status"] == "active"

    assert app.session_state[ERROR_KEY] is None

    assert len(database.get_all_memories()) == 1
