
import json
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

import pytest

from streamlit.testing.v1 import AppTest

from backend import database
from core.memory_engine import process_memory
from core.provenance import get_memory_evidence

import frontend.conflict_center as conflict_ui

from frontend.conflict_center import (
    load_conflict_data,
    normalize,
    memory_key,
    format_memory_label,
    get_conflict_filter_options,
    filter_conflict_memories,
    get_conflict_claims,
    get_related_events,
    get_competing_memories,
    get_recorded_counterparts,
    get_current_counterparts,
    calculate_conflict_statistics,
    serialize_conflicts
)


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)

TODAY = date.today().isoformat()

YESTERDAY = (
    date.today() - timedelta(days=1)
).isoformat()

TOMORROW = (
    date.today() + timedelta(days=1)
).isoformat()

LAST_WEEK = (
    date.today() - timedelta(days=7)
).isoformat()


# =========================================================
# SECTION 1: DATABASE AND TEST FIXTURES
# =========================================================

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "conflict_center_test.db")
    )

    database.initialize_database()


def make_memory(
    memory_id,
    subject="Server A",
    value="3.12",
    status="active",
    context="general",
    confidence=0.95,
    predicate="python version",
    valid_from=YESTERDAY,
    valid_to=None
):

    return {
        "id": memory_id,
        "subject": subject,
        "predicate": predicate,
        "object": value,
        "content": (
            f"{subject} uses {predicate} {value}."
        ),
        "source": "Deployment log",
        "confidence": confidence,
        "context": context,
        "status": status,
        "valid_from": valid_from,
        "valid_to": valid_to,
        "created_at": f"{valid_from} 10:00:00"
    }


@pytest.fixture
def memories():

    return [
        make_memory(
            1,
            value="3.12",
            status="historical",
            confidence=0.95,
            valid_from=LAST_WEEK,
            valid_to=YESTERDAY
        ),
        make_memory(
            2,
            value="3.13",
            status="conflicting",
            confidence=1.0
        ),
        make_memory(
            3,
            value="3.13",
            status="active",
            confidence=1.0
        ),
        make_memory(
            4,
            subject="Server X",
            value="3.12",
            context="production",
            confidence=0.95
        ),
        make_memory(
            5,
            subject="Server X",
            value="3.13",
            context="testing",
            confidence=0.90
        ),
        make_memory(
            6,
            subject="Server B",
            value="3.14",
            status="rejected",
            confidence=0.30
        ),
        make_memory(
            7,
            subject="Server B",
            value="3.11",
            confidence=0.90
        ),
        make_memory(
            8,
            subject="Server C",
            predicate="ram capacity",
            value="32 GB",
            confidence=0.95
        )
    ]


def make_event(
    event_id,
    old_id,
    new_id,
    action
):

    return {
        "id": event_id,
        "old_memory_id": old_id,
        "new_memory_id": new_id,
        "action": action,
        "reason": f"Recorded reason for {action}",
        "created_at": f"{TODAY} 10:00:00"
    }


@pytest.fixture
def events():

    return [
        make_event(1, None, 1, "CREATE"),
        make_event(2, 1, 1, "MODIFY"),
        make_event(3, 1, 2, "REJECT"),
        make_event(4, 1, 3, "REPLACE"),
        make_event(5, None, 4, "CREATE"),
        make_event(6, 4, 5, "COEXIST"),
        make_event(7, None, 7, "CREATE"),
        make_event(8, 7, 6, "REJECT"),
        make_event(9, None, 8, "CREATE")
    ]


@pytest.fixture
def evidence():

    return [
        {
            "id": 1,
            "memory_id": 1,
            "source": "Deployment log",
            "evidence": "Server A uses Python 3.12.",
            "confidence": 0.95,
            "evidence_type": "original",
            "valid_from": LAST_WEEK
        },
        {
            "id": 2,
            "memory_id": 2,
            "source": "Incoming deployment report",
            "evidence": "Server A migrated to Python 3.13.",
            "confidence": 1.0,
            "evidence_type": "conflicting",
            "valid_from": YESTERDAY
        },
        {
            "id": 3,
            "memory_id": 3,
            "source": "Verified deployment report",
            "evidence": "Server A uses Python 3.13.",
            "confidence": 1.0,
            "evidence_type": "replacement",
            "valid_from": YESTERDAY
        }
    ]


@pytest.fixture
def mock_data(
    monkeypatch,
    memories,
    events,
    evidence
):

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: (memories, events)
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: [
            item for item in evidence
            if item["memory_id"] == memory_id
        ]
    )

    return memories, events, evidence


# =========================================================
# SECTION 2: STREAMLIT TEST HELPERS
# =========================================================

def open_conflict_center():

    app = AppTest.from_file(
        str(APP_PATH),
        default_timeout=60
    ).run()

    assert not app.exception

    navigation = next(
        radio for radio in app.sidebar.radio
        if "Conflict Center" in radio.options
    )

    navigation.set_value(
        "Conflict Center"
    ).run()

    assert not app.exception

    return app


def get_metric(app, label):

    return next(
        metric.value
        for metric in app.metric
        if metric.label == label
    )


def select_value(app, key, value):

    app.selectbox(
        key=key
    ).set_value(value).run()

    assert not app.exception

    return app


def select_multiple(app, key, values):

    app.multiselect(
        key=key
    ).set_value(values).run()

    assert not app.exception

    return app


def set_confidence(app, value):

    app.slider(
        key="conflict_min_confidence"
    ).set_value(value).run()

    assert not app.exception

    return app


def get_export_button(app):

    return next(
        button
        for button in app.get("download_button")
        if button.proto.label
        == "Export Conflict Report as JSON"
    )


def select_server_a(app):

    return select_value(
        app,
        "conflict_subject",
        "Server A"
    )


def select_server_x(app):

    return select_value(
        app,
        "conflict_subject",
        "Server X"
    )


# =========================================================
# SECTION 3: NORMALIZATION AND FILTER OPTIONS
# =========================================================

@pytest.mark.parametrize(
    "value, expected",
    [
        ("Server A", "server a"),
        (" SERVER A ", "server a"),
        ("PYTHON VERSION", "python version"),
        ("General", "general"),
        (123, "123")
    ]
)
def test_normalization(value, expected):

    assert normalize(value) == expected


def test_memory_key(memories):

    assert memory_key(memories[0]) == (
        "server a",
        "python version",
        "general"
    )


def test_memory_key_context_isolation(memories):

    assert (
        memory_key(memories[3])
        != memory_key(memories[4])
    )


def test_memory_label(memories):

    assert format_memory_label(memories[1]) == (
        "#2 | Server A — "
        "python version: 3.13 (Conflicting)"
    )


def test_subject_options(memories):

    result = get_conflict_filter_options(memories)

    assert result["subjects"] == [
        "Server A",
        "Server B",
        "Server C",
        "Server X"
    ]


def test_predicate_options(memories):

    result = get_conflict_filter_options(memories)

    assert result["predicates"] == [
        "python version",
        "ram capacity"
    ]


def test_context_options(memories):

    result = get_conflict_filter_options(memories)

    assert result["contexts"] == [
        "general",
        "production",
        "testing"
    ]


def test_empty_filter_options():

    assert get_conflict_filter_options([]) == {
        "subjects": [],
        "predicates": [],
        "contexts": []
    }


# =========================================================
# SECTION 4: MEMORY FILTERING
# =========================================================

def test_all_memories(memories):

    result = filter_conflict_memories(memories)

    assert len(result) == 8

    assert [item["id"] for item in result] == [
        8, 7, 6, 5, 4, 3, 2, 1
    ]


def test_subject_filter(memories):

    result = filter_conflict_memories(
        memories,
        subject="Server A"
    )

    assert len(result) == 3

    assert all(
        item["subject"] == "Server A"
        for item in result
    )


def test_subject_case_insensitive(memories):

    result = filter_conflict_memories(
        memories,
        subject="SERVER A"
    )

    assert len(result) == 3


def test_unknown_subject(memories):

    assert filter_conflict_memories(
        memories,
        subject="Unknown server"
    ) == []


def test_property_filter(memories):

    result = filter_conflict_memories(
        memories,
        predicate="python version"
    )

    assert len(result) == 7


def test_ram_property_filter(memories):

    result = filter_conflict_memories(
        memories,
        predicate="RAM CAPACITY"
    )

    assert len(result) == 1

    assert result[0]["id"] == 8


def test_production_filter(memories):

    result = filter_conflict_memories(
        memories,
        context="production"
    )

    assert len(result) == 1

    assert result[0]["id"] == 4


def test_testing_filter(memories):

    result = filter_conflict_memories(
        memories,
        context="TESTING"
    )

    assert len(result) == 1

    assert result[0]["id"] == 5


def test_general_context_filter(memories):

    result = filter_conflict_memories(
        memories,
        context="general"
    )

    assert len(result) == 6


@pytest.mark.parametrize(
    "status, count",
    [
        ("Active", 5),
        ("Historical", 1),
        ("Conflicting", 1),
        ("Rejected", 1)
    ]
)
def test_status_filter(memories, status, count):

    result = filter_conflict_memories(
        memories,
        statuses=[status]
    )

    assert len(result) == count

    assert all(
        item["status"] == status.lower()
        for item in result
    )


def test_multiple_statuses(memories):

    result = filter_conflict_memories(
        memories,
        statuses=["Conflicting", "Rejected"]
    )

    assert len(result) == 2


def test_empty_status_selection(memories):

    assert filter_conflict_memories(
        memories,
        statuses=[]
    ) == []


def test_unknown_status(memories):

    assert filter_conflict_memories(
        memories,
        statuses=["Unknown"]
    ) == []


def test_minimum_confidence(memories):

    result = filter_conflict_memories(
        memories,
        minimum_confidence=0.95
    )

    assert len(result) == 5

    assert all(
        item["confidence"] >= 0.95
        for item in result
    )


def test_maximum_confidence(memories):

    result = filter_conflict_memories(
        memories,
        minimum_confidence=1.0
    )

    assert {item["id"] for item in result} == {
        2, 3
    }


def test_zero_confidence_threshold(memories):

    assert len(
        filter_conflict_memories(
            memories,
            minimum_confidence=0.0
        )
    ) == 8


@pytest.mark.parametrize(
    "confidence",
    [-0.01, -1.0, 1.01, 2.0]
)
def test_invalid_confidence(
    memories,
    confidence
):

    with pytest.raises(ValueError):

        filter_conflict_memories(
            memories,
            minimum_confidence=confidence
        )


def test_combined_filters(memories):

    result = filter_conflict_memories(
        memories,
        subject="Server A",
        predicate="python version",
        context="general",
        statuses=["Conflicting"],
        minimum_confidence=0.95
    )

    assert len(result) == 1

    assert result[0]["id"] == 2


def test_incompatible_filters(memories):

    result = filter_conflict_memories(
        memories,
        subject="Server A",
        context="production"
    )

    assert result == []


def test_empty_memories():

    assert filter_conflict_memories([]) == []


def test_filter_does_not_mutate_memories(memories):

    original = deepcopy(memories)

    filter_conflict_memories(
        memories,
        subject="Server A",
        statuses=["Active"]
    )

    assert memories == original


# =========================================================
# SECTION 5: CONFLICT CLAIMS
# =========================================================

def test_conflict_claims(memories):

    result = get_conflict_claims(memories)

    assert len(result) == 2

    assert {
        item["id"] for item in result
    } == {2, 6}


def test_active_memories_not_conflicts(memories):

    active = filter_conflict_memories(
        memories,
        statuses=["Active"]
    )

    assert get_conflict_claims(active) == []


def test_historical_memories_not_conflicts(memories):

    historical = filter_conflict_memories(
        memories,
        statuses=["Historical"]
    )

    assert get_conflict_claims(historical) == []


def test_conflicting_status_case_insensitive():

    memory = make_memory(
        1,
        status="CONFLICTING"
    )

    assert get_conflict_claims([memory]) == [
        memory
    ]


def test_rejected_status_case_insensitive():

    memory = make_memory(
        1,
        status="REJECTED"
    )

    assert get_conflict_claims([memory]) == [
        memory
    ]


def test_empty_conflict_claims():

    assert get_conflict_claims([]) == []


# =========================================================
# SECTION 6: COMPETING MEMORY ANALYSIS
# =========================================================

def test_competing_memories(memories):

    claim = memories[1]

    result = get_competing_memories(
        claim,
        memories
    )

    assert len(result) == 1

    assert result[0]["id"] == 1


def test_same_value_is_excluded(memories):

    claim = memories[1]

    result = get_competing_memories(
        claim,
        memories
    )

    assert 3 not in [
        item["id"] for item in result
    ]


def test_claim_itself_is_excluded(memories):

    claim = memories[1]

    result = get_competing_memories(
        claim,
        memories
    )

    assert claim["id"] not in [
        item["id"] for item in result
    ]


def test_different_subject_excluded(memories):

    result = get_competing_memories(
        memories[1],
        memories
    )

    assert all(
        item["subject"] == "Server A"
        for item in result
    )


def test_different_property_excluded():

    claim = make_memory(
        1,
        status="conflicting",
        value="3.13"
    )

    other = make_memory(
        2,
        predicate="ram capacity",
        value="32 GB"
    )

    assert get_competing_memories(
        claim,
        [claim, other]
    ) == []


def test_different_context_excluded(memories):

    production = memories[3]

    result = get_competing_memories(
        production,
        memories
    )

    assert result == []


def test_case_insensitive_competing_memory():

    claim = make_memory(
        1,
        value="3.13",
        status="conflicting"
    )

    counterpart = make_memory(
        2,
        subject="SERVER A",
        predicate="PYTHON VERSION",
        context="GENERAL",
        value="3.12"
    )

    assert get_competing_memories(
        claim,
        [counterpart]
    ) == [counterpart]


def test_competing_memories_sorting():

    claim = make_memory(
        1,
        value="3.14"
    )

    older = make_memory(
        2,
        value="3.10",
        valid_from=LAST_WEEK
    )

    newer = make_memory(
        3,
        value="3.12",
        valid_from=YESTERDAY
    )

    result = get_competing_memories(
        claim,
        [older, newer]
    )

    assert [item["id"] for item in result] == [
        3, 2
    ]


def test_no_competing_memories(memories):

    assert get_competing_memories(
        memories[1],
        []
    ) == []


def test_competing_analysis_does_not_mutate(memories):

    original = deepcopy(memories)

    get_competing_memories(
        memories[1],
        memories
    )

    assert memories == original


# =========================================================
# SECTION 7: RECORDED COUNTERPARTS
# =========================================================

def test_recorded_counterparts(memories, events):

    result = get_recorded_counterparts(
        memories[1],
        memories,
        events
    )

    assert len(result) == 1

    assert result[0]["id"] == 1


def test_rejected_claim_counterpart(memories, events):

    result = get_recorded_counterparts(
        memories[5],
        memories,
        events
    )

    assert len(result) == 1

    assert result[0]["id"] == 7


def test_duplicate_counterparts_removed(
    memories,
    events
):

    duplicate = make_event(
        10, 1, 2, "REJECT"
    )

    result = get_recorded_counterparts(
        memories[1],
        memories,
        events + [duplicate]
    )

    assert len(result) == 1


def test_non_reject_events_ignored(memories):

    event = make_event(
        1, 1, 2, "REPLACE"
    )

    assert get_recorded_counterparts(
        memories[1],
        memories,
        [event]
    ) == []


def test_missing_counterpart_ignored(memories):

    event = make_event(
        1, 999, 2, "REJECT"
    )

    assert get_recorded_counterparts(
        memories[1],
        memories,
        [event]
    ) == []


def test_none_counterpart_ignored(memories):

    event = make_event(
        1, None, 2, "REJECT"
    )

    assert get_recorded_counterparts(
        memories[1],
        memories,
        [event]
    ) == []


def test_self_counterpart_ignored(memories):

    event = make_event(
        1, 2, 2, "REJECT"
    )

    assert get_recorded_counterparts(
        memories[1],
        memories,
        [event]
    ) == []


def test_unrelated_reject_ignored(memories):

    event = make_event(
        1, 7, 6, "REJECT"
    )

    assert get_recorded_counterparts(
        memories[1],
        memories,
        [event]
    ) == []


def test_lowercase_reject_action(memories):

    event = make_event(
        1, 1, 2, "reject"
    )

    result = get_recorded_counterparts(
        memories[1],
        memories,
        [event]
    )

    assert result[0]["id"] == 1


def test_empty_recorded_counterparts(memories):

    assert get_recorded_counterparts(
        memories[1],
        memories,
        []
    ) == []


# =========================================================
# SECTION 8: CURRENT ACCEPTED KNOWLEDGE
# =========================================================

def test_current_counterparts(memories):

    result = get_current_counterparts(
        memories[1],
        memories
    )

    assert len(result) == 1

    assert result[0]["id"] == 3


def test_current_value_matches_disputed_value(memories):

    claim = memories[1]

    result = get_current_counterparts(
        claim,
        memories
    )

    assert result[0]["object"] == claim["object"]

    assert claim["status"] == "conflicting"


def test_expired_memory_excluded():

    claim = make_memory(
        1,
        status="conflicting"
    )

    expired = make_memory(
        2,
        status="historical",
        valid_from=LAST_WEEK,
        valid_to=YESTERDAY
    )

    assert get_current_counterparts(
        claim,
        [expired]
    ) == []


def test_future_memory_excluded():

    claim = make_memory(
        1,
        status="conflicting"
    )

    future = make_memory(
        2,
        valid_from=TOMORROW
    )

    assert get_current_counterparts(
        claim,
        [future]
    ) == []


def test_valid_from_today_included():

    claim = make_memory(
        1,
        status="conflicting"
    )

    current = make_memory(
        2,
        valid_from=TODAY
    )

    assert get_current_counterparts(
        claim,
        [current]
    ) == [current]


def test_valid_to_today_excluded():

    claim = make_memory(
        1,
        status="conflicting"
    )

    historical = make_memory(
        2,
        status="historical",
        valid_from=LAST_WEEK,
        valid_to=TODAY
    )

    assert get_current_counterparts(
        claim,
        [historical]
    ) == []


def test_valid_to_tomorrow_included():

    claim = make_memory(
        1,
        status="conflicting"
    )

    current = make_memory(
        2,
        valid_to=TOMORROW
    )

    assert get_current_counterparts(
        claim,
        [current]
    ) == [current]


def test_conflicting_current_memory_excluded():

    claim = make_memory(
        1,
        status="conflicting"
    )

    assert get_current_counterparts(
        claim,
        [claim]
    ) == []


def test_rejected_current_memory_excluded():

    claim = make_memory(
        1,
        status="conflicting"
    )

    rejected = make_memory(
        2,
        status="rejected"
    )

    assert get_current_counterparts(
        claim,
        [rejected]
    ) == []


def test_current_context_isolation(memories):

    result = get_current_counterparts(
        memories[3],
        memories
    )

    assert len(result) == 1

    assert result[0]["context"] == "production"


def test_empty_current_counterparts(memories):

    assert get_current_counterparts(
        memories[1],
        []
    ) == []


# =========================================================
# SECTION 9: DECISION HISTORY
# =========================================================

def test_all_related_events(memories, events):

    result = get_related_events(
        [item["id"] for item in memories],
        events
    )

    assert len(result) == 9


def test_claim_related_events(events):

    result = get_related_events(
        [2],
        events
    )

    assert len(result) == 1

    assert result[0]["action"] == "REJECT"


def test_previous_memory_events(events):

    result = get_related_events(
        [1],
        events
    )

    assert [item["id"] for item in result] == [
        1, 2, 3, 4
    ]


@pytest.mark.parametrize(
    "action, expected",
    [
        ("CREATE", 4),
        ("MODIFY", 1),
        ("REPLACE", 1),
        ("REJECT", 2),
        ("COEXIST", 1)
    ]
)
def test_action_filter(
    memories,
    events,
    action,
    expected
):

    result = get_related_events(
        [item["id"] for item in memories],
        events,
        actions=[action]
    )

    assert len(result) == expected

    assert all(
        item["action"] == action
        for item in result
    )


def test_action_filter_case_insensitive(
    memories,
    events
):

    result = get_related_events(
        [item["id"] for item in memories],
        events,
        actions=["reject"]
    )

    assert len(result) == 2


def test_multiple_action_filters(
    memories,
    events
):

    result = get_related_events(
        [item["id"] for item in memories],
        events,
        actions=["REJECT", "REPLACE"]
    )

    assert len(result) == 3


def test_empty_action_filters(memories, events):

    assert get_related_events(
        [item["id"] for item in memories],
        events,
        actions=[]
    ) == []


def test_empty_memory_event_filter(events):

    assert get_related_events([], events) == []


def test_unknown_memory_event_filter(events):

    assert get_related_events(
        [999],
        events
    ) == []


def test_no_duplicate_events(events):

    result = get_related_events(
        [1, 2, 3],
        events + events
    )

    assert len(result) == 4

    assert len({
        item["id"] for item in result
    }) == 4


def test_event_order(events):

    result = get_related_events(
        [1, 2, 3],
        list(reversed(events))
    )

    assert [item["id"] for item in result] == [
        1, 2, 3, 4
    ]


# =========================================================
# SECTION 10: CONFLICT STATISTICS
# =========================================================

def test_total_memories(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["total_memories"] == 8


def test_total_conflict_claims(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["total_conflict_claims"] == 2


def test_conflicting_count(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["conflicting_count"] == 1


def test_rejected_count(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["rejected_count"] == 1


def test_affected_entities(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["affected_entities"] == 2


def test_affected_groups(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["affected_groups"] == 2


def test_average_claim_confidence(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["average_claim_confidence"] == (
        pytest.approx(0.65)
    )


def test_decision_counts(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["decision_counts"] == {
        "CREATE": 4,
        "MODIFY": 1,
        "REJECT": 2,
        "REPLACE": 1,
        "COEXIST": 1
    }


def test_total_events(memories, events):

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["total_events"] == 9


def test_empty_statistics():

    result = calculate_conflict_statistics(
        [],
        []
    )

    assert result["total_memories"] == 0

    assert result["total_conflict_claims"] == 0

    assert result["conflicting_count"] == 0

    assert result["rejected_count"] == 0

    assert result["affected_entities"] == 0

    assert result["affected_groups"] == 0

    assert result["average_claim_confidence"] == 0.0

    assert result["total_events"] == 0

    assert all(
        value == 0
        for value in result[
            "decision_counts"
        ].values()
    )


def test_filtered_statistics(memories, events):

    filtered = filter_conflict_memories(
        memories,
        subject="Server A"
    )

    related = get_related_events(
        [item["id"] for item in filtered],
        events
    )

    result = calculate_conflict_statistics(
        filtered,
        related
    )

    assert result["total_memories"] == 3

    assert result["total_conflict_claims"] == 1

    assert result["conflicting_count"] == 1

    assert result["rejected_count"] == 0

    assert result["affected_entities"] == 1

    assert result["average_claim_confidence"] == 1.0

    assert result["total_events"] == 4


def test_multiple_claims_same_group():

    claims = [
        make_memory(
            1,
            status="conflicting",
            value="3.12"
        ),
        make_memory(
            2,
            status="conflicting",
            value="3.13"
        )
    ]

    result = calculate_conflict_statistics(
        claims,
        []
    )

    assert result["total_conflict_claims"] == 2

    assert result["affected_entities"] == 1

    assert result["affected_groups"] == 1


def test_multiple_context_groups():

    claims = [
        make_memory(
            1,
            status="conflicting",
            context="production"
        ),
        make_memory(
            2,
            status="conflicting",
            context="testing"
        )
    ]

    result = calculate_conflict_statistics(
        claims,
        []
    )

    assert result["affected_entities"] == 1

    assert result["affected_groups"] == 2


# =========================================================
# SECTION 11: JSON EXPORT
# =========================================================

def test_export_structure(memories, events):

    result = json.loads(
        serialize_conflicts(
            memories,
            events
        )
    )

    assert set(result) == {
        "memories",
        "conflict_claims",
        "events",
        "statistics"
    }


def test_export_preserves_memories(memories, events):

    result = json.loads(
        serialize_conflicts(memories, events)
    )

    assert result["memories"] == memories


def test_export_preserves_events(memories, events):

    result = json.loads(
        serialize_conflicts(memories, events)
    )

    assert result["events"] == events


def test_export_conflict_claims(memories, events):

    result = json.loads(
        serialize_conflicts(memories, events)
    )

    assert len(result["conflict_claims"]) == 2

    assert {
        item["id"]
        for item in result["conflict_claims"]
    } == {2, 6}


def test_export_statistics(memories, events):

    result = json.loads(
        serialize_conflicts(memories, events)
    )

    assert result["statistics"] == (
        calculate_conflict_statistics(
            memories,
            events
        )
    )


def test_empty_export():

    result = json.loads(
        serialize_conflicts([], [])
    )

    assert result["memories"] == []

    assert result["conflict_claims"] == []

    assert result["events"] == []

    assert result["statistics"][
        "total_conflict_claims"
    ] == 0


def test_filtered_export(memories, events):

    filtered = filter_conflict_memories(
        memories,
        subject="Server A"
    )

    related = get_related_events(
        [item["id"] for item in filtered],
        events
    )

    result = json.loads(
        serialize_conflicts(
            filtered,
            related
        )
    )

    assert len(result["memories"]) == 3

    assert len(result["conflict_claims"]) == 1

    assert len(result["events"]) == 4


def test_export_does_not_mutate_data(
    memories,
    events
):

    original_memories = deepcopy(memories)

    original_events = deepcopy(events)

    serialize_conflicts(
        memories,
        events
    )

    assert memories == original_memories

    assert events == original_events


# =========================================================
# SECTION 12: STREAMLIT FRONTEND TESTS
# =========================================================

def test_empty_database_page():

    app = open_conflict_center()

    assert any(
        "No memories are available" in item.value
        for item in app.info
    )


def test_page_initialization(mock_data):

    app = open_conflict_center()

    assert any(
        item.value == "Conflict Center"
        for item in app.title
    )


def test_all_tabs_available(mock_data):

    app = open_conflict_center()

    labels = [tab.label for tab in app.tabs]

    assert "Conflict Investigation" in labels

    assert "Decision History" in labels

    assert "Context Analysis" in labels


def test_ui_overview_statistics(mock_data):

    app = open_conflict_center()

    assert get_metric(app, "Conflict Claims") == "2"

    assert get_metric(app, "Conflicting") == "1"

    assert get_metric(app, "Rejected") == "1"

    assert get_metric(
        app, "Affected Entities"
    ) == "2"


def test_ui_decision_distribution(mock_data):

    app = open_conflict_center()

    assert get_metric(app, "REJECT") == "2"

    assert get_metric(app, "REPLACE") == "1"

    assert get_metric(app, "MODIFY") == "1"

    assert get_metric(app, "COEXIST") == "1"

    assert get_metric(app, "CREATE") == "4"


def test_ui_subject_filter(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    assert get_metric(app, "Conflict Claims") == "1"

    assert get_metric(app, "Conflicting") == "1"

    assert get_metric(app, "Rejected") == "0"

    assert get_metric(
        app, "Affected Entities"
    ) == "1"


def test_ui_server_b_filter(mock_data):

    app = open_conflict_center()

    select_value(
        app,
        "conflict_subject",
        "Server B"
    )

    assert get_metric(app, "Conflict Claims") == "1"

    assert get_metric(app, "Conflicting") == "0"

    assert get_metric(app, "Rejected") == "1"


def test_ui_property_filter(mock_data):

    app = open_conflict_center()

    select_value(
        app,
        "conflict_predicate",
        "ram capacity"
    )

    assert get_metric(app, "Conflict Claims") == "0"


def test_ui_context_filter(mock_data):

    app = open_conflict_center()

    select_value(
        app,
        "conflict_context",
        "production"
    )

    assert get_metric(app, "Conflict Claims") == "0"


def test_ui_conflicting_status(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        ["Conflicting"]
    )

    assert get_metric(app, "Conflict Claims") == "1"

    assert get_metric(app, "Rejected") == "0"


def test_ui_rejected_status(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        ["Rejected"]
    )

    assert get_metric(app, "Conflict Claims") == "1"

    assert get_metric(app, "Conflicting") == "0"


def test_ui_active_status(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        ["Active"]
    )

    assert get_metric(app, "Conflict Claims") == "0"


def test_ui_historical_status(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        ["Historical"]
    )

    assert get_metric(app, "Conflict Claims") == "0"


def test_ui_empty_statuses(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        []
    )

    assert get_metric(app, "Conflict Claims") == "0"

    assert get_metric(
        app, "Related Decision Events"
    ) == "0"

    assert get_metric(
        app, "Context-Diverse Knowledge Groups"
    ) == "0"


def test_ui_restore_statuses(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        []
    )

    select_multiple(
        app,
        "conflict_statuses",
        [
            "Active",
            "Historical",
            "Conflicting",
            "Rejected"
        ]
    )

    assert get_metric(app, "Conflict Claims") == "2"


def test_ui_reject_action(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_actions",
        ["REJECT"]
    )

    assert get_metric(app, "REJECT") == "2"

    assert get_metric(app, "REPLACE") == "0"

    assert get_metric(app, "CREATE") == "0"

    assert get_metric(
        app, "Related Decision Events"
    ) == "2"


def test_ui_replace_action(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_actions",
        ["REPLACE"]
    )

    assert get_metric(app, "REPLACE") == "1"

    assert get_metric(app, "REJECT") == "0"

    assert get_metric(
        app, "Related Decision Events"
    ) == "1"


def test_ui_empty_actions(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_actions",
        []
    )

    assert get_metric(app, "Conflict Claims") == "2"

    assert get_metric(
        app, "Related Decision Events"
    ) == "0"

    assert all(
        get_metric(app, action) == "0"
        for action in [
            "CREATE",
            "MODIFY",
            "REPLACE",
            "REJECT",
            "COEXIST"
        ]
    )


def test_ui_confidence_filter(mock_data):

    app = open_conflict_center()

    set_confidence(app, 0.95)

    assert get_metric(app, "Conflict Claims") == "1"

    assert get_metric(app, "Conflicting") == "1"

    assert get_metric(app, "Rejected") == "0"


def test_ui_maximum_confidence(mock_data):

    app = open_conflict_center()

    set_confidence(app, 1.0)

    assert get_metric(app, "Conflict Claims") == "1"

    assert get_metric(
        app, "Recorded Counterparts"
    ) == "1"

    assert app.selectbox(
        key="conflict_comparison_memory"
    ).value == 1


def test_ui_disputed_claim_selection(mock_data):

    app = open_conflict_center()

    select_value(
        app,
        "conflict_selected_claim",
        2
    )

    assert get_metric(
        app, "Recorded Counterparts"
    ) == "1"

    assert get_metric(
        app, "Different-Value Claims"
    ) == "1"

    assert get_metric(
        app, "Currently Valid Memories"
    ) == "1"


def test_ui_recorded_counterpart(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    assert app.selectbox(
        key="conflict_comparison_memory"
    ).value == 1


def test_ui_competing_confidences(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    values = [
        metric.value
        for metric in app.metric
        if metric.label == "Stored Memory Confidence"
    ]

    assert "95.0%" in values

    assert "100.0%" in values


def test_ui_current_accepted_knowledge(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    assert any(
        "Currently valid knowledge includes "
        "the same value" in item.value
        for item in app.info
    )


def test_ui_claim_decision_history(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    assert any(
        item.value == "### Decision #3"
        for item in app.markdown
    )


def test_ui_evidence_sections(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    values = [
        item.value
        for item in app.markdown
    ]

    assert (
        "#### Evidence for Memory #1"
        in values
    )

    assert (
        "#### Evidence for Memory #2"
        in values
    )


def test_ui_evidence_types(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    values = [
        item.value
        for item in app.markdown
    ]

    assert "Evidence type: Original" in values

    assert "Evidence type: Conflicting" in values


def test_ui_context_coexistence(mock_data):

    app = open_conflict_center()

    select_server_x(app)

    assert get_metric(app, "Conflict Claims") == "0"

    assert get_metric(
        app, "Context-Diverse Knowledge Groups"
    ) == "1"


def test_ui_production_context_isolation(mock_data):

    app = open_conflict_center()

    select_server_x(app)

    select_value(
        app,
        "conflict_context",
        "production"
    )

    assert get_metric(
        app, "Context-Diverse Knowledge Groups"
    ) == "0"


def test_ui_testing_context_isolation(mock_data):

    app = open_conflict_center()

    select_server_x(app)

    select_value(
        app,
        "conflict_context",
        "testing"
    )

    assert get_metric(
        app, "Context-Diverse Knowledge Groups"
    ) == "0"


def test_ui_restore_all_contexts(mock_data):

    app = open_conflict_center()

    select_server_x(app)

    select_value(
        app,
        "conflict_context",
        "production"
    )

    select_value(
        app,
        "conflict_context",
        None
    )

    assert get_metric(
        app, "Context-Diverse Knowledge Groups"
    ) == "1"


def test_ui_no_conflict_message(mock_data):

    app = open_conflict_center()

    select_server_x(app)

    assert any(
        "No conflicting or rejected memories"
        in item.value
        for item in app.info
    )


def test_ui_decision_history(mock_data):

    app = open_conflict_center()

    assert get_metric(
        app, "Related Decision Events"
    ) == "9"


def test_ui_filtered_decision_history(mock_data):

    app = open_conflict_center()

    select_server_a(app)

    assert get_metric(
        app, "Related Decision Events"
    ) == "4"


def test_ui_export_enabled(mock_data):

    app = open_conflict_center()

    assert not get_export_button(
        app
    ).proto.disabled


def test_ui_export_disabled(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_statuses",
        []
    )

    assert get_export_button(
        app
    ).proto.disabled


def test_ui_export_without_conflicts(mock_data):

    app = open_conflict_center()

    select_server_x(app)

    assert get_metric(app, "Conflict Claims") == "0"

    assert not get_export_button(
        app
    ).proto.disabled


def test_ui_export_without_events(mock_data):

    app = open_conflict_center()

    select_multiple(
        app,
        "conflict_actions",
        []
    )

    assert not get_export_button(
        app
    ).proto.disabled


# =========================================================
# SECTION 13: FRONTEND EDGE CASES
# =========================================================

def test_ui_load_error(monkeypatch):

    def raise_error():

        raise RuntimeError(
            "Test database failure"
        )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        raise_error
    )

    app = open_conflict_center()

    assert any(
        "Unable to load conflict information"
        in item.value
        for item in app.error
    )


def test_ui_claim_without_counterpart(monkeypatch):

    claim = make_memory(
        1,
        status="conflicting"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([claim], [])
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: []
    )

    app = open_conflict_center()

    assert get_metric(
        app, "Recorded Counterparts"
    ) == "0"

    assert any(
        "No comparison memory is available"
        in item.value
        for item in app.warning
    )


def test_ui_claim_without_current_memory(
    monkeypatch
):

    claim = make_memory(
        1,
        status="conflicting"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([claim], [])
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: []
    )

    app = open_conflict_center()

    assert get_metric(
        app, "Currently Valid Memories"
    ) == "0"


def test_ui_missing_evidence(monkeypatch):

    claim = make_memory(
        1,
        status="conflicting"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([claim], [])
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: []
    )

    app = open_conflict_center()

    assert any(
        "No structured evidence is recorded"
        in item.value
        for item in app.info
    )


def test_ui_evidence_loading_error(
    monkeypatch,
    mock_data
):

    def raise_error(memory_id):

        raise RuntimeError(
            "Test evidence failure"
        )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        raise_error
    )

    app = open_conflict_center()

    assert any(
        "Unable to load memory evidence"
        in item.value
        for item in app.error
    )


def test_ui_no_recorded_events(monkeypatch):

    claim = make_memory(
        1,
        status="conflicting"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([claim], [])
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: []
    )

    app = open_conflict_center()

    assert any(
        "No recorded decision events"
        in item.value
        for item in app.info
    )


def test_ui_fallback_comparison(monkeypatch):

    claim = make_memory(
        1,
        value="3.13",
        status="conflicting"
    )

    previous = make_memory(
        2,
        value="3.12"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([claim, previous], [])
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: []
    )

    app = open_conflict_center()

    assert get_metric(
        app, "Recorded Counterparts"
    ) == "0"

    assert get_metric(
        app, "Different-Value Claims"
    ) == "1"

    assert any(
        "No direct REJECT counterpart was found"
        in item.value
        for item in app.info
    )


def test_ui_disputed_value_not_accepted(
    monkeypatch
):

    claim = make_memory(
        1,
        value="3.14",
        status="conflicting"
    )

    active = make_memory(
        2,
        value="3.12"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([claim, active], [])
    )

    monkeypatch.setattr(
        conflict_ui,
        "get_memory_evidence",
        lambda memory_id: []
    )

    app = open_conflict_center()

    assert any(
        "The disputed value is not represented"
        in item.value
        for item in app.warning
    )


def test_ui_missing_event_memory(monkeypatch):

    memory = make_memory(1)

    event = make_event(
        1, 999, 1, "REPLACE"
    )

    monkeypatch.setattr(
        conflict_ui,
        "load_conflict_data",
        lambda: ([memory], [event])
    )

    app = open_conflict_center()

    assert any(
        "Memory #999 — unavailable"
        in item.value
        for item in app.markdown
    )


# =========================================================
# SECTION 14: REAL DATABASE INTEGRATION
# =========================================================

def create_real_memory():

    return process_memory(
        subject="Server A",
        predicate="python version",
        object_value="3.12",
        content="Server A uses Python 3.12.",
        source="Deployment log",
        confidence=0.95,
        valid_from=YESTERDAY
    )


def test_real_conflict_data_loading():

    create_real_memory()

    memories, events = load_conflict_data()

    assert len(memories) == 1

    assert len(events) == 1

    assert events[0]["action"] == "CREATE"


def test_real_database_statistics():

    create_real_memory()

    memories, events = load_conflict_data()

    result = calculate_conflict_statistics(
        memories,
        events
    )

    assert result["total_memories"] == 1

    assert result["total_conflict_claims"] == 0

    assert result["decision_counts"]["CREATE"] == 1


def test_real_frontend_integration():

    create_real_memory()

    app = open_conflict_center()

    assert get_metric(
        app, "Conflict Claims"
    ) == "0"

    assert get_metric(
        app, "CREATE"
    ) == "1"

    assert get_metric(
        app, "Related Decision Events"
    ) == "1"


def test_real_export():

    create_real_memory()

    memories, events = load_conflict_data()

    result = json.loads(
        serialize_conflicts(
            memories,
            events
        )
    )

    assert len(result["memories"]) == 1

    assert len(result["events"]) == 1

    assert result["conflict_claims"] == []


def test_frontend_does_not_modify_database():

    result = create_real_memory()

    memory_id = result["memory_id"]

    memories_before = deepcopy(
        database.get_all_memories()
    )

    evidence_before = deepcopy(
        get_memory_evidence(memory_id)
    )

    _, events_before = load_conflict_data()

    events_before = deepcopy(events_before)

    app = open_conflict_center()

    set_confidence(app, 1.0)

    select_multiple(
        app,
        "conflict_statuses",
        []
    )

    select_multiple(
        app,
        "conflict_actions",
        []
    )

    assert database.get_all_memories() == (
        memories_before
    )

    assert get_memory_evidence(memory_id) == (
        evidence_before
    )

    _, events_after = load_conflict_data()

    assert events_after == events_before
