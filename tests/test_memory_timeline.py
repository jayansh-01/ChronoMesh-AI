
import json
from datetime import date
from pathlib import Path

import pytest

from streamlit.testing.v1 import AppTest

from backend import database

from frontend.memory_timeline import (
    filter_timeline_memories,
    get_timeline_events,
    get_timeline_statistics,
    serialize_timeline
)

from core.temporal import get_valid_memories


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)

ALL_STATUSES = [
    "Active",
    "Historical",
    "Conflicting",
    "Rejected"
]


# =========================================================
# TEST FIXTURES
# =========================================================

@pytest.fixture
def memories():

    return [
        {
            "id": 1,
            "subject": "Project Orion",
            "predicate": "project status",
            "object": "pending",
            "content": "Project Orion is pending.",
            "source": "Project tracker",
            "confidence": 0.90,
            "context": "general",
            "status": "historical",
            "valid_from": "2026-12-01",
            "valid_to": "2026-12-02",
            "created_at": "2026-12-01 10:00:00"
        },
        {
            "id": 2,
            "subject": "Project Orion",
            "predicate": "project status",
            "object": "completed",
            "content": "Project Orion is completed.",
            "source": "Verified project report",
            "confidence": 0.98,
            "context": "general",
            "status": "active",
            "valid_from": "2026-12-02",
            "valid_to": None,
            "created_at": "2026-12-02 10:00:00"
        },
        {
            "id": 3,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.12",
            "content": "Server A uses Python 3.12.",
            "source": "Deployment log",
            "confidence": 0.95,
            "context": "general",
            "status": "historical",
            "valid_from": "2026-12-01",
            "valid_to": "2026-12-05",
            "created_at": "2026-12-01 11:00:00"
        },
        {
            "id": 4,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.13",
            "content": "Server A uses Python 3.13.",
            "source": "Unverified report",
            "confidence": 0.30,
            "context": "general",
            "status": "conflicting",
            "valid_from": "2026-12-04",
            "valid_to": None,
            "created_at": "2026-12-04 11:00:00"
        },
        {
            "id": 5,
            "subject": "Server A",
            "predicate": "python version",
            "object": "3.13",
            "content": "Server A migrated to Python 3.13.",
            "source": "Verified deployment log",
            "confidence": 1.0,
            "context": "general",
            "status": "active",
            "valid_from": "2026-12-05",
            "valid_to": None,
            "created_at": "2026-12-05 11:00:00"
        },
        {
            "id": 6,
            "subject": "Server X",
            "predicate": "python version",
            "object": "3.12",
            "content": "Server X uses Python 3.12 in production.",
            "source": "Production deployment log",
            "confidence": 0.95,
            "context": "production",
            "status": "active",
            "valid_from": "2026-12-05",
            "valid_to": None,
            "created_at": "2026-12-05 12:00:00"
        },
        {
            "id": 7,
            "subject": "Server X",
            "predicate": "python version",
            "object": "3.13",
            "content": "Server X uses Python 3.13 in testing.",
            "source": "Testing deployment log",
            "confidence": 0.90,
            "context": "testing",
            "status": "active",
            "valid_from": "2026-12-05",
            "valid_to": None,
            "created_at": "2026-12-05 12:01:00"
        }
    ]


@pytest.fixture
def events():

    return [
        {
            "id": 1,
            "old_memory_id": None,
            "new_memory_id": 1,
            "action": "CREATE",
            "reason": "No existing active memory found.",
            "created_at": "2026-12-01 10:00:00"
        },
        {
            "id": 2,
            "old_memory_id": 1,
            "new_memory_id": 2,
            "action": "REPLACE",
            "reason": "A newer, trusted update.",
            "created_at": "2026-12-02 10:00:00"
        },
        {
            "id": 3,
            "old_memory_id": None,
            "new_memory_id": 3,
            "action": "CREATE",
            "reason": "New information.",
            "created_at": "2026-12-01 11:00:00"
        },
        {
            "id": 4,
            "old_memory_id": 3,
            "new_memory_id": 4,
            "action": "REJECT",
            "reason": "Unverified conflicting information.",
            "created_at": "2026-12-04 11:00:00"
        },
        {
            "id": 5,
            "old_memory_id": 3,
            "new_memory_id": 5,
            "action": "REPLACE",
            "reason": "Verified explicit update.",
            "created_at": "2026-12-05 11:00:00"
        },
        {
            "id": 6,
            "old_memory_id": None,
            "new_memory_id": 6,
            "action": "CREATE",
            "reason": "Production information.",
            "created_at": "2026-12-05 12:00:00"
        },
        {
            "id": 7,
            "old_memory_id": 6,
            "new_memory_id": 7,
            "action": "COEXIST",
            "reason": "Different operational context.",
            "created_at": "2026-12-05 12:01:00"
        }
    ]


@pytest.fixture
def empty_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "timeline_test.db")
    )

    database.initialize_database()


@pytest.fixture
def seeded_db(empty_db, memories, events):

    conn = database.get_connection()

    try:

        for memory in memories:

            conn.execute(
                """
                INSERT INTO memories (
                    id,
                    subject,
                    predicate,
                    object,
                    content,
                    source,
                    confidence,
                    context,
                    status,
                    valid_from,
                    valid_to,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    memory["id"],
                    memory["subject"],
                    memory["predicate"],
                    memory["object"],
                    memory["content"],
                    memory["source"],
                    memory["confidence"],
                    memory["context"],
                    memory["status"],
                    memory["valid_from"],
                    memory["valid_to"],
                    memory["created_at"]
                )
            )

        for event in events:

            conn.execute(
                """
                INSERT INTO memory_events (
                    id,
                    old_memory_id,
                    new_memory_id,
                    action,
                    reason,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event["id"],
                    event["old_memory_id"],
                    event["new_memory_id"],
                    event["action"],
                    event["reason"],
                    event["created_at"]
                )
            )

        conn.commit()

    finally:

        conn.close()


# =========================================================
# APPLICATION HELPERS
# =========================================================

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


def open_timeline():

    app = open_application()

    return navigate(app, "Memory Timeline")


def select_entity(app, subject):

    app.selectbox(
        key="timeline_subject"
    ).set_value(subject).run()

    assert not app.exception

    return app


def select_property(app, predicate):

    app.selectbox(
        key="timeline_predicate"
    ).set_value(predicate).run()

    assert not app.exception

    return app


def select_context(app, context):

    app.selectbox(
        key="timeline_context"
    ).set_value(context).run()

    assert not app.exception

    return app


def select_statuses(app, statuses):

    app.multiselect(
        key="timeline_statuses"
    ).set_value(statuses).run()

    assert not app.exception

    return app


def get_metric(app, label):

    metric = next(
        metric for metric in app.metric
        if metric.label == label
    )

    return metric.value


def select_historical_date(app, selected_date):

    app.date_input(
        key="timeline_as_of_date"
    ).set_value(selected_date).run()

    assert not app.exception

    return app


# =========================================================
# SECTION 1: TIMELINE FILTERING
# =========================================================

# 1. All statuses are included.

def test_filter_all_statuses(memories):

    result = filter_timeline_memories(
        memories,
        ALL_STATUSES
    )

    assert len(result) == 7


# 2. Active memories only.

def test_filter_active(memories):

    result = filter_timeline_memories(
        memories,
        ["Active"]
    )

    assert len(result) == 4

    assert all(
        memory["status"] == "active"
        for memory in result
    )


# 3. Historical memories only.

def test_filter_historical(memories):

    result = filter_timeline_memories(
        memories,
        ["Historical"]
    )

    assert len(result) == 2

    assert all(
        memory["status"] == "historical"
        for memory in result
    )


# 4. Conflicting memories only.

def test_filter_conflicting(memories):

    result = filter_timeline_memories(
        memories,
        ["Conflicting"]
    )

    assert len(result) == 1

    assert result[0]["id"] == 4


# 5. No rejected memories.

def test_filter_rejected(memories):

    result = filter_timeline_memories(
        memories,
        ["Rejected"]
    )

    assert result == []


# 6. Multiple selected statuses.

def test_filter_multiple_statuses(memories):

    result = filter_timeline_memories(
        memories,
        ["Active", "Historical"]
    )

    assert len(result) == 6

    assert all(
        memory["status"] in {
            "active",
            "historical"
        }
        for memory in result
    )


# 7. Empty status selection.

def test_filter_empty_statuses(memories):

    result = filter_timeline_memories(
        memories,
        []
    )

    assert result == []


# 8. Case-insensitive status matching.

def test_filter_case_insensitive(memories):

    result = filter_timeline_memories(
        memories,
        ["ACTIVE"]
    )

    assert len(result) == 4


# 9. Empty memory list.

def test_filter_empty_memories():

    result = filter_timeline_memories(
        [],
        ALL_STATUSES
    )

    assert result == []


# 10. Chronological ordering.

def test_filter_chronological_order(memories):

    result = filter_timeline_memories(
        list(reversed(memories)),
        ALL_STATUSES
    )

    dates = [
        (memory["valid_from"], memory["id"])
        for memory in result
    ]

    assert dates == sorted(dates)


# 11. Filtering does not mutate the original data.

def test_filter_does_not_mutate(memories):

    original = json.loads(
        json.dumps(memories)
    )

    filter_timeline_memories(
        memories,
        ["Active"]
    )

    assert memories == original


# =========================================================
# SECTION 2: TIMELINE STATISTICS
# =========================================================

# 12. Complete statistics.

def test_complete_statistics(memories):

    result = get_timeline_statistics(memories)

    assert result["total"] == 7

    assert result["active"] == 4

    assert result["historical"] == 2

    assert result["conflicting"] == 1

    assert result["rejected"] == 0


# 13. Project Orion statistics.

def test_project_orion_statistics(memories):

    selected = [
        memory for memory in memories
        if memory["subject"] == "Project Orion"
    ]

    result = get_timeline_statistics(selected)

    assert result["total"] == 2

    assert result["active"] == 1

    assert result["historical"] == 1

    assert result["average_confidence"] == (
        pytest.approx(0.94)
    )


# 14. Server X statistics.

def test_server_x_statistics(memories):

    selected = [
        memory for memory in memories
        if memory["subject"] == "Server X"
    ]

    result = get_timeline_statistics(selected)

    assert result["total"] == 2

    assert result["active"] == 2

    assert result["conflicting"] == 0

    assert result["average_confidence"] == (
        pytest.approx(0.925)
    )


# 15. Average confidence calculation.

def test_average_confidence(memories):

    result = get_timeline_statistics(memories)

    expected = sum(
        memory["confidence"]
        for memory in memories
    ) / len(memories)

    assert result["average_confidence"] == (
        pytest.approx(expected)
    )


# 16. Empty statistics.

def test_empty_statistics():

    result = get_timeline_statistics([])

    assert result["total"] == 0

    assert result["active"] == 0

    assert result["historical"] == 0

    assert result["conflicting"] == 0

    assert result["rejected"] == 0


# 17. Status counts equal total count.

def test_statistics_consistency(memories):

    result = get_timeline_statistics(memories)

    total = (
        result["active"]
        + result["historical"]
        + result["conflicting"]
        + result["rejected"]
    )

    assert total == result["total"]


# 18. Statistics for rejected memories.

def test_rejected_statistics(memories):

    rejected = dict(memories[0])

    rejected["status"] = "rejected"

    result = get_timeline_statistics(
        [rejected]
    )

    assert result["total"] == 1

    assert result["rejected"] == 1

    assert result["active"] == 0


# =========================================================
# SECTION 3: DECISION HISTORY
# =========================================================

# 19. Project Orion audit events.

def test_project_orion_events(memories, events):

    selected = [
        memory for memory in memories
        if memory["subject"] == "Project Orion"
    ]

    result = get_timeline_events(
        selected,
        events
    )

    assert len(result) == 2

    assert result[0]["action"] == "CREATE"

    assert result[1]["action"] == "REPLACE"


# 20. Server A conflict history.

def test_server_a_events(memories, events):

    selected = [
        memory for memory in memories
        if memory["subject"] == "Server A"
    ]

    result = get_timeline_events(
        selected,
        events
    )

    actions = [
        event["action"]
        for event in result
    ]

    assert actions == [
        "CREATE",
        "REJECT",
        "REPLACE"
    ]


# 21. Context coexistence event.

def test_coexist_event(memories, events):

    selected = [
        memory for memory in memories
        if memory["subject"] == "Server X"
    ]

    result = get_timeline_events(
        selected,
        events
    )

    assert any(
        event["action"] == "COEXIST"
        for event in result
    )


# 22. Events are ordered chronologically by ID.

def test_event_order(memories, events):

    result = get_timeline_events(
        memories,
        list(reversed(events))
    )

    ids = [
        event["id"]
        for event in result
    ]

    assert ids == sorted(ids)


# 23. Events associated with the old memory.

def test_old_memory_event_match(memories, events):

    result = get_timeline_events(
        [memories[0]],
        events
    )

    assert any(
        event["action"] == "REPLACE"
        for event in result
    )


# 24. Events associated with the new memory.

def test_new_memory_event_match(memories, events):

    result = get_timeline_events(
        [memories[1]],
        events
    )

    assert len(result) == 1

    assert result[0]["action"] == "REPLACE"


# 25. Empty memory selection.

def test_events_empty_memories(events):

    result = get_timeline_events(
        [],
        events
    )

    assert result == []


# 26. Empty event collection.

def test_events_empty_collection(memories):

    result = get_timeline_events(
        memories,
        []
    )

    assert result == []


# 27. Decision explanations remain intact.

def test_event_reason_preserved(memories, events):

    result = get_timeline_events(
        memories,
        events
    )

    assert result[1]["reason"] == (
        "A newer, trusted update."
    )


# =========================================================
# SECTION 4: JSON EXPORT
# =========================================================

# 28. Export returns valid JSON.

def test_json_export_valid(memories, events):

    exported = serialize_timeline(
        memories,
        events
    )

    data = json.loads(exported)

    assert isinstance(data, dict)


# 29. All required JSON sections exist.

def test_json_export_sections(memories, events):

    data = json.loads(
        serialize_timeline(
            memories,
            events
        )
    )

    assert "memories" in data

    assert "events" in data

    assert "statistics" in data


# 30. Memory records remain unchanged.

def test_json_memory_integrity(memories, events):

    data = json.loads(
        serialize_timeline(
            memories,
            events
        )
    )

    assert data["memories"] == memories


# 31. Audit events remain unchanged.

def test_json_event_integrity(memories, events):

    data = json.loads(
        serialize_timeline(
            memories,
            events
        )
    )

    assert data["events"] == events


# 32. Exported statistics are accurate.

def test_json_statistics(memories, events):

    data = json.loads(
        serialize_timeline(
            memories,
            events
        )
    )

    expected = get_timeline_statistics(
        memories
    )

    assert data["statistics"] == expected


# 33. Open-ended validity becomes JSON null.

def test_json_open_ended_validity(memories, events):

    data = json.loads(
        serialize_timeline(
            memories,
            events
        )
    )

    assert data["memories"][1]["valid_to"] is None


# 34. Empty timeline export.

def test_json_empty_export():

    data = json.loads(
        serialize_timeline([], [])
    )

    assert data["memories"] == []

    assert data["events"] == []

    assert data["statistics"]["total"] == 0


# 35. Unicode content is preserved.

def test_json_unicode_export(memories):

    memory = dict(memories[0])

    memory["content"] = "Project Orion — pending"

    data = json.loads(
        serialize_timeline(
            [memory],
            []
        )
    )

    assert data["memories"][0]["content"] == (
        "Project Orion — pending"
    )


# =========================================================
# SECTION 5: TEMPORAL INTEGRATION
# =========================================================

# 36. Before the first memory existed.

def test_temporal_before_first_memory(seeded_db):

    result = get_valid_memories(
        as_of="2026-11-30",
        subject="Project Orion"
    )

    assert result == []


# 37. Original historical information.

def test_temporal_original_value(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-01",
        subject="Project Orion",
        predicate="project status"
    )

    assert len(result) == 1

    assert result[0]["object"] == "pending"


# 38. Exact transition boundary.

def test_temporal_transition_date(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-02",
        subject="Project Orion",
        predicate="project status"
    )

    assert len(result) == 1

    assert result[0]["object"] == "completed"


# 39. Open-ended memory remains valid.

def test_temporal_open_ended(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-06",
        subject="Project Orion"
    )

    assert len(result) == 1

    assert result[0]["object"] == "completed"


# 40. Conflicting claims are excluded.

def test_temporal_excludes_conflicts(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-04",
        subject="Server A"
    )

    assert len(result) == 1

    assert result[0]["id"] == 3

    assert result[0]["object"] == "3.12"


# 41. Latest verified update.

def test_temporal_latest_update(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-06",
        subject="Server A"
    )

    assert len(result) == 1

    assert result[0]["id"] == 5

    assert result[0]["object"] == "3.13"


# 42. Production context.

def test_temporal_production_context(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-06",
        subject="Server X",
        context="production"
    )

    assert len(result) == 1

    assert result[0]["object"] == "3.12"


# 43. Testing context.

def test_temporal_testing_context(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-06",
        subject="Server X",
        context="testing"
    )

    assert len(result) == 1

    assert result[0]["object"] == "3.13"


# 44. Both contexts remain valid.

def test_temporal_all_contexts(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-06",
        subject="Server X"
    )

    assert len(result) == 2

    assert {
        memory["context"]
        for memory in result
    } == {
        "production",
        "testing"
    }


# 45. Unknown entity.

def test_temporal_unknown_entity(seeded_db):

    result = get_valid_memories(
        as_of="2026-12-06",
        subject="Unknown Server"
    )

    assert result == []


# =========================================================
# SECTION 6: STREAMLIT FRONTEND
# =========================================================

# 46. Memory Timeline navigation.

def test_timeline_navigation(seeded_db):

    app = open_timeline()

    assert any(
        title.value == "Memory Timeline"
        for title in app.title
    )


# 47. Required timeline tabs.

def test_timeline_tabs(seeded_db):

    app = open_timeline()

    labels = {
        tab.label
        for tab in app.tabs
    }

    assert "Memory Evolution" in labels

    assert "Decision History" in labels

    assert "Point-in-Time Knowledge" in labels


# 48. Project Orion UI statistics.

def test_project_orion_ui_statistics(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_property(app, "project status")

    select_statuses(app, ALL_STATUSES)

    assert get_metric(
        app,
        "Total Memories"
    ) == "2"

    assert get_metric(
        app,
        "Active"
    ) == "1"

    assert get_metric(
        app,
        "Historical"
    ) == "1"


# 49. Server A conflict statistics.

def test_server_a_ui_statistics(seeded_db):

    app = open_timeline()

    select_entity(app, "Server A")

    select_property(app, "python version")

    select_statuses(app, ALL_STATUSES)

    assert get_metric(
        app,
        "Total Memories"
    ) == "3"

    assert get_metric(
        app,
        "Active"
    ) == "1"

    assert get_metric(
        app,
        "Historical"
    ) == "1"

    assert get_metric(
        app,
        "Conflicting"
    ) == "1"


# 50. Server X production filtering.

def test_server_x_production_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Server X")

    select_property(app, "python version")

    select_context(app, "production")

    select_statuses(app, ALL_STATUSES)

    assert get_metric(
        app,
        "Total Memories"
    ) == "1"

    assert get_metric(
        app,
        "Active"
    ) == "1"


# 51. Server X testing filtering.

def test_server_x_testing_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Server X")

    select_property(app, "python version")

    select_context(app, "testing")

    select_statuses(app, ALL_STATUSES)

    assert get_metric(
        app,
        "Total Memories"
    ) == "1"

    assert get_metric(
        app,
        "Active"
    ) == "1"


# 52. Server X all contexts.

def test_server_x_all_contexts_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Server X")

    select_property(app, "python version")

    select_context(app, None)

    select_statuses(app, ALL_STATUSES)

    assert get_metric(
        app,
        "Total Memories"
    ) == "2"

    assert get_metric(
        app,
        "Active"
    ) == "2"


# 53. Active status filtering.

def test_active_status_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_statuses(app, ["Active"])

    assert get_metric(
        app,
        "Total Memories"
    ) == "1"

    assert get_metric(
        app,
        "Historical"
    ) == "0"


# 54. Historical status filtering.

def test_historical_status_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_statuses(app, ["Historical"])

    assert get_metric(
        app,
        "Total Memories"
    ) == "1"

    assert get_metric(
        app,
        "Active"
    ) == "0"

    assert get_metric(
        app,
        "Historical"
    ) == "1"


# 55. Rejected status empty state.

def test_rejected_status_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_statuses(app, ["Rejected"])

    assert get_metric(
        app,
        "Total Memories"
    ) == "0"

    assert any(
        "No memories match" in warning.value
        for warning in app.warning
    )


# 56. No selected statuses.

def test_empty_status_selection_ui(seeded_db):

    app = open_timeline()

    select_entity(app, "Server X")

    select_statuses(app, [])

    assert get_metric(
        app,
        "Total Memories"
    ) == "0"

    assert any(
        "No memories match" in warning.value
        for warning in app.warning
    )


# 57. Historical date widget integration.

def test_historical_date_widget(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_property(app, "project status")

    selected_date = date(2026, 12, 1)

    select_historical_date(
        app,
        selected_date
    )

    assert app.date_input(
        key="timeline_as_of_date"
    ).value == selected_date


# 58. Transition date widget integration.

def test_transition_date_widget(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_property(app, "project status")

    selected_date = date(2026, 12, 2)

    select_historical_date(
        app,
        selected_date
    )

    assert app.date_input(
        key="timeline_as_of_date"
    ).value == selected_date


# 59. Empty database does not crash.

def test_empty_database_ui(empty_db):

    app = open_timeline()

    assert not app.exception

    assert database.get_all_memories() == []


# 60. Timeline is read-only.

def test_timeline_read_only(seeded_db):

    before = database.get_all_memories()

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_statuses(app, ["Historical"])

    select_statuses(app, ["Active"])

    after = database.get_all_memories()

    assert before == after


# 61. Navigation away and back.

def test_timeline_navigation_round_trip(seeded_db):

    app = open_timeline()

    select_entity(app, "Server A")

    navigate(app, "Dashboard")

    navigate(app, "Memory Timeline")

    assert not app.exception

    assert len(database.get_all_memories()) == 7


# 62. Independent browser sessions.

def test_timeline_independent_sessions(seeded_db):

    first = open_timeline()

    second = open_timeline()

    select_entity(first, "Project Orion")

    select_entity(second, "Server X")

    assert first.selectbox(
        key="timeline_subject"
    ).value == "Project Orion"

    assert second.selectbox(
        key="timeline_subject"
    ).value == "Server X"

    assert not first.exception

    assert not second.exception


# 63. Export button is present.

def test_export_button_present(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_statuses(app, ALL_STATUSES)

    buttons = app.get("download_button")

    assert any(
        button.proto.label == "Export Timeline as JSON"
        for button in buttons
    )


# 64. Export disabled when nothing is selected.

def test_export_disabled_empty_selection(seeded_db):

    app = open_timeline()

    select_entity(app, "Project Orion")

    select_statuses(app, [])

    buttons = app.get("download_button")

    button = next(
        button for button in buttons
        if button.proto.label == "Export Timeline as JSON"
    )

    assert button.proto.disabled
