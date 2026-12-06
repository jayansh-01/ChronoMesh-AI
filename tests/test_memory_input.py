
from pathlib import Path

import pytest

from streamlit.testing.v1 import AppTest

from backend import database
import core.ai_ingestion as ingestion


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)

SOURCE = "Frontend test deployment log"

UPDATE_TEXT = "Server H migrated to Python 3.12."


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "frontend_test.db")
    )

    database.initialize_database()

    with ingestion._pending_lock:

        ingestion._pending_confirmations.clear()

    yield

    with ingestion._pending_lock:

        ingestion._pending_confirmations.clear()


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


def open_memory_input():

    app = open_application()

    return navigate(app, "Add Memory")


def click_button(app, label):

    button = next(
        button for button in app.button
        if button.label == label
    )

    button.click().run()

    assert not app.exception

    return app


def submit_memory(app, text, source=SOURCE):

    app.text_area(
        key="memory_text"
    ).set_value(text)

    app.text_input(
        key="memory_source"
    ).set_value(source)

    return click_button(
        app,
        "Process Memory"
    )


def assert_empty_form(app):

    assert app.text_area(
        key="memory_text"
    ).value == ""

    assert app.text_input(
        key="memory_source"
    ).value == ""


def assert_preserved_form(app, text, source=SOURCE):

    assert app.text_area(
        key="memory_text"
    ).value == text

    assert app.text_input(
        key="memory_source"
    ).value == source


# 1. Application initialization.

def test_application_initialization():

    app = open_application()

    assert app.session_state["database_initialized"]

    session_id = app.session_state["session_id"]

    assert isinstance(session_id, str)

    assert len(session_id) >= 32


# 2. Session ID remains stable during reruns.

def test_session_id_stability():

    app = open_application()

    session_id = app.session_state["session_id"]

    app.run()

    assert not app.exception

    assert app.session_state["session_id"] == session_id


# 3. Independent sessions receive different IDs.

def test_unique_session_ids():

    first = open_application()

    second = open_application()

    assert (
        first.session_state["session_id"]
        != second.session_state["session_id"]
    )


# 4. Successful direct memory creation.

def test_direct_memory_creation():

    app = open_memory_input()

    submit_memory(
        app,
        "Server C has 32 GB of RAM."
    )

    result = app.session_state["memory_result"]

    assert result["action"] == "CREATE"

    assert len(database.get_all_memories()) == 1

    assert_empty_form(app)


# 5. Explicit updates require confirmation.

def test_confirmation_preview():

    app = open_memory_input()

    submit_memory(app, UPDATE_TEXT)

    pending = app.session_state["pending_memory"]

    assert pending is not None

    assert pending["action"] == "CONFIRMATION_REQUIRED"

    assert pending["fact"]["subject"] == "Server H"

    assert database.get_all_memories() == []

    assert_preserved_form(app, UPDATE_TEXT)


# 6. Confirming stores the memory.

def test_confirm_and_store():

    app = open_memory_input()

    submit_memory(app, UPDATE_TEXT)

    click_button(app, "Confirm and Store")

    result = app.session_state["memory_result"]

    assert result["action"] == "CREATE"

    assert result["user_confirmed"] is True

    assert app.session_state["pending_memory"] is None

    assert len(database.get_all_memories()) == 1

    assert_empty_form(app)


# 7. Cancellation prevents insertion.

def test_cancel_pending_memory():

    app = open_memory_input()

    submit_memory(app, UPDATE_TEXT)

    click_button(app, "Cancel")

    result = app.session_state["memory_result"]

    assert result["action"] == "CANCELLED"

    assert app.session_state["pending_memory"] is None

    assert database.get_all_memories() == []


# 8. Cancellation preserves original inputs.

def test_cancellation_preserves_form():

    app = open_memory_input()

    submit_memory(app, UPDATE_TEXT)

    click_button(app, "Cancel")

    assert_preserved_form(app, UPDATE_TEXT)


# 9. Uncertain information is rejected.

def test_extraction_rejection():

    app = open_memory_input()

    submit_memory(
        app,
        "Server A might use Python 3.14."
    )

    result = app.session_state["memory_result"]

    assert result["action"] == "EXTRACTION_REJECTED"

    assert app.session_state["pending_memory"] is None

    assert database.get_all_memories() == []


# 10. Rejection preserves original information.

def test_rejection_preserves_form():

    app = open_memory_input()

    text = "Server A might use Python 3.14."

    submit_memory(app, text)

    assert_preserved_form(app, text)


# 11. Full rejection label is displayed.

def test_full_rejection_label():

    app = open_memory_input()

    submit_memory(
        app,
        "Server A might use Python 3.14."
    )

    assert any(
        element.value == "**EXTRACTION_REJECTED**"
        for element in app.markdown
    )


# 12. Navigation preserves pending confirmation.

def test_pending_navigation():

    app = open_memory_input()

    submit_memory(app, UPDATE_TEXT)

    token = app.session_state[
        "pending_memory"
    ]["confirmation_token"]

    navigate(app, "Dashboard")

    navigate(app, "Add Memory")

    pending = app.session_state["pending_memory"]

    assert pending is not None

    assert pending["confirmation_token"] == token

    assert_preserved_form(app, UPDATE_TEXT)

    assert database.get_all_memories() == []


# 13. Cancellation works after navigation.

def test_cancel_after_navigation():

    app = open_memory_input()

    submit_memory(app, UPDATE_TEXT)

    navigate(app, "Dashboard")

    navigate(app, "Add Memory")

    click_button(app, "Cancel")

    assert (
        app.session_state["memory_result"]["action"]
        == "CANCELLED"
    )

    assert_preserved_form(app, UPDATE_TEXT)

    assert database.get_all_memories() == []


# 14. Two sessions maintain independent previews.

def test_independent_session_previews():

    first = open_memory_input()

    second = open_memory_input()

    submit_memory(
        first,
        "Server F migrated to Python 3.12."
    )

    submit_memory(
        second,
        "Server G migrated to Python 3.13."
    )

    first_pending = first.session_state["pending_memory"]

    second_pending = second.session_state["pending_memory"]

    assert (
        first_pending["confirmation_token"]
        != second_pending["confirmation_token"]
    )

    assert first_pending["fact"]["subject"] == "Server F"

    assert second_pending["fact"]["subject"] == "Server G"

    click_button(first, "Cancel")

    click_button(second, "Confirm and Store")

    memories = database.get_all_memories()

    assert len(memories) == 1

    assert memories[0]["subject"] == "Server G"


# 15. Empty input is handled without crashing.

def test_empty_input_validation():

    app = open_memory_input()

    submit_memory(app, "")

    assert app.session_state["memory_input_error"]

    assert database.get_all_memories() == []


# 16. Missing source is handled safely.

def test_empty_source_validation():

    app = open_memory_input()

    submit_memory(
        app,
        "Server C has 32 GB of RAM.",
        source=""
    )

    assert app.session_state["memory_input_error"]

    assert database.get_all_memories() == []
