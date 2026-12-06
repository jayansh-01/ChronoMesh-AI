
import json
from copy import deepcopy
from pathlib import Path

import pytest

from streamlit.testing.v1 import AppTest

from backend import database
from core.memory_engine import process_memory
from core.provenance import get_memory_evidence

import frontend.provenance as provenance_ui

from frontend.provenance import (
    load_provenance_data,
    get_provenance_filter_options,
    filter_provenance_memories,
    filter_provenance_evidence,
    calculate_provenance_statistics,
    get_source_statistics,
    get_related_events,
    serialize_provenance,
    format_memory_label
)


APP_PATH = (
    Path(__file__).resolve().parents[1] / "app.py"
)


# =========================================================
# DATABASE FIXTURES
# =========================================================

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "provenance_ui_test.db")
    )

    database.initialize_database()


@pytest.fixture
def memories():

    records = [
        (1, "Server A", "3.12", "historical", "production", 0.90),
        (2, "Server A", "3.13", "active", "production", 1.00),
        (3, "Server A", "3.14", "conflicting", "production", 0.40),
        (4, "Server X", "3.12", "active", "production", 0.95),
        (5, "Server X", "3.13", "active", "testing", 0.90),
        (6, "Server B", "3.11", "rejected", "general", 0.30)
    ]

    return [
        {
            "id": memory_id,
            "subject": subject,
            "predicate": "python version",
            "object": value,
            "content": f"{subject} uses Python {value}.",
            "source": "Deployment log",
            "confidence": confidence,
            "context": context,
            "status": status,
            "valid_from": "2026-12-01",
            "valid_to": (
                "2026-12-02"
                if status == "historical"
                else None
            ),
            "created_at": "2026-12-01 10:00:00"
        }
        for (
            memory_id,
            subject,
            value,
            status,
            context,
            confidence
        ) in records
    ]


@pytest.fixture
def evidence():

    records = [
        (1, 1, "Deployment log", "original", 0.90),
        (2, 2, "Deployment log", "replacement", 1.00),
        (3, 2, "Independent audit", "supporting", 0.95),
        (4, 3, "Unverified report", "conflicting", 0.40),
        (5, 4, "Production log", "original", 0.95),
        (6, 5, "Testing log", "coexisting", 0.90)
    ]

    return [
        {
            "id": evidence_id,
            "memory_id": memory_id,
            "source": source,
            "evidence": f"Evidence statement {evidence_id}",
            "confidence": confidence,
            "evidence_type": evidence_type,
            "valid_from": "2026-12-01",
            "created_at": "2026-12-01 10:00:00"
        }
        for (
            evidence_id,
            memory_id,
            source,
            evidence_type,
            confidence
        ) in records
    ]


@pytest.fixture
def events():

    records = [
        (1, None, 1, "CREATE"),
        (2, 1, 2, "REPLACE"),
        (3, 2, 2, "MODIFY"),
        (4, 2, 3, "REJECT"),
        (5, None, 4, "CREATE"),
        (6, 4, 5, "COEXIST")
    ]

    return [
        {
            "id": event_id,
            "old_memory_id": old_id,
            "new_memory_id": new_id,
            "action": action,
            "reason": f"Explanation for {action}",
            "created_at": "2026-12-01 10:00:00"
        }
        for event_id, old_id, new_id, action in records
    ]


@pytest.fixture
def mock_data(monkeypatch, memories, evidence, events):

    monkeypatch.setattr(
        provenance_ui,
        "load_provenance_data",
        lambda: (memories, evidence)
    )

    monkeypatch.setattr(
        provenance_ui,
        "get_memory_events",
        lambda: events
    )

    return memories, evidence, events


# =========================================================
# APPLICATION HELPERS
# =========================================================

def open_provenance():

    app = AppTest.from_file(
        str(APP_PATH),
        default_timeout=60
    ).run()

    assert not app.exception

    navigation = next(
        radio for radio in app.sidebar.radio
        if "Provenance" in radio.options
    )

    navigation.set_value("Provenance").run()

    assert not app.exception

    return app


def get_metric(app, label):

    return next(
        metric.value
        for metric in app.metric
        if metric.label == label
    )


def set_selectbox(app, key, value):

    app.selectbox(key=key).set_value(value).run()

    assert not app.exception

    return app


def set_multiselect(app, key, values):

    app.multiselect(key=key).set_value(values).run()

    assert not app.exception

    return app


def set_confidence(app, value):

    app.slider(
        key="provenance_min_confidence"
    ).set_value(value).run()

    assert not app.exception

    return app


def get_export_button(app):

    return next(
        button
        for button in app.get("download_button")
        if button.proto.label == "Export Provenance as JSON"
    )


# =========================================================
# SECTION 1: FILTER OPTIONS
# =========================================================

def test_filter_subject_options(memories, evidence):

    result = get_provenance_filter_options(
        memories, evidence
    )

    assert result["subjects"] == [
        "Server A",
        "Server B",
        "Server X"
    ]


def test_filter_context_options(memories, evidence):

    result = get_provenance_filter_options(
        memories, evidence
    )

    assert result["contexts"] == [
        "general",
        "production",
        "testing"
    ]


def test_filter_source_options(memories, evidence):

    result = get_provenance_filter_options(
        memories, evidence
    )

    assert len(result["sources"]) == 5

    assert "Independent audit" in result["sources"]


def test_empty_filter_options():

    assert get_provenance_filter_options([], []) == {
        "subjects": [],
        "contexts": [],
        "sources": []
    }


# =========================================================
# SECTION 2: MEMORY FILTERING
# =========================================================

def test_all_memories(memories):

    result = filter_provenance_memories(memories)

    assert len(result) == 6

    assert [item["id"] for item in result] == [
        6, 5, 4, 3, 2, 1
    ]


def test_subject_filter(memories):

    result = filter_provenance_memories(
        memories,
        subject="Server A"
    )

    assert len(result) == 3

    assert all(
        item["subject"] == "Server A"
        for item in result
    )


def test_subject_case_insensitive(memories):

    result = filter_provenance_memories(
        memories,
        subject="SERVER A"
    )

    assert len(result) == 3


def test_unknown_subject(memories):

    assert filter_provenance_memories(
        memories,
        subject="Unknown server"
    ) == []


def test_context_filter(memories):

    result = filter_provenance_memories(
        memories,
        context="testing"
    )

    assert len(result) == 1

    assert result[0]["id"] == 5


def test_context_case_insensitive(memories):

    result = filter_provenance_memories(
        memories,
        context="PRODUCTION"
    )

    assert len(result) == 4


@pytest.mark.parametrize(
    "status, expected",
    [
        ("Active", 3),
        ("Historical", 1),
        ("Conflicting", 1),
        ("Rejected", 1)
    ]
)
def test_status_filter(memories, status, expected):

    result = filter_provenance_memories(
        memories,
        statuses=[status]
    )

    assert len(result) == expected

    assert all(
        item["status"] == status.lower()
        for item in result
    )


def test_multiple_statuses(memories):

    result = filter_provenance_memories(
        memories,
        statuses=["Active", "Historical"]
    )

    assert len(result) == 4


def test_empty_status_selection(memories):

    assert filter_provenance_memories(
        memories,
        statuses=[]
    ) == []


def test_combined_memory_filters(memories):

    result = filter_provenance_memories(
        memories,
        subject="Server A",
        context="production",
        statuses=["Active"]
    )

    assert len(result) == 1

    assert result[0]["id"] == 2


def test_empty_memory_input():

    assert filter_provenance_memories([]) == []


def test_memory_filter_does_not_mutate(memories):

    original = deepcopy(memories)

    filter_provenance_memories(
        memories,
        subject="Server A",
        statuses=["Active"]
    )

    assert memories == original


# =========================================================
# SECTION 3: EVIDENCE FILTERING
# =========================================================

def test_all_evidence(evidence):

    result = filter_provenance_evidence(evidence)

    assert len(result) == 6


def test_evidence_memory_filter(evidence):

    result = filter_provenance_evidence(
        evidence,
        memory_ids=[2]
    )

    assert len(result) == 2

    assert all(
        item["memory_id"] == 2
        for item in result
    )


def test_multiple_memory_ids(evidence):

    result = filter_provenance_evidence(
        evidence,
        memory_ids=[2, 4]
    )

    assert len(result) == 3


def test_empty_memory_ids(evidence):

    assert filter_provenance_evidence(
        evidence,
        memory_ids=[]
    ) == []


def test_source_filter(evidence):

    result = filter_provenance_evidence(
        evidence,
        sources=["Deployment log"]
    )

    assert len(result) == 2


def test_source_case_insensitive(evidence):

    result = filter_provenance_evidence(
        evidence,
        sources=["INDEPENDENT AUDIT"]
    )

    assert len(result) == 1

    assert result[0]["id"] == 3


def test_empty_source_selection(evidence):

    assert filter_provenance_evidence(
        evidence,
        sources=[]
    ) == []


@pytest.mark.parametrize(
    "evidence_type, expected",
    [
        ("original", 2),
        ("supporting", 1),
        ("conflicting", 1),
        ("replacement", 1),
        ("coexisting", 1)
    ]
)
def test_evidence_type_filter(
    evidence, evidence_type, expected
):

    result = filter_provenance_evidence(
        evidence,
        evidence_types=[evidence_type]
    )

    assert len(result) == expected


def test_evidence_type_case_insensitive(evidence):

    result = filter_provenance_evidence(
        evidence,
        evidence_types=["SUPPORTING"]
    )

    assert len(result) == 1


def test_empty_evidence_types(evidence):

    assert filter_provenance_evidence(
        evidence,
        evidence_types=[]
    ) == []


def test_confidence_filter(evidence):

    result = filter_provenance_evidence(
        evidence,
        minimum_confidence=0.95
    )

    assert len(result) == 3

    assert all(
        item["confidence"] >= 0.95
        for item in result
    )


def test_confidence_lower_boundary(evidence):

    assert len(filter_provenance_evidence(
        evidence,
        minimum_confidence=0.0
    )) == 6


def test_confidence_upper_boundary(evidence):

    result = filter_provenance_evidence(
        evidence,
        minimum_confidence=1.0
    )

    assert len(result) == 1

    assert result[0]["confidence"] == 1.0


@pytest.mark.parametrize(
    "confidence",
    [-0.1, 1.1, -1.0, 2.0]
)
def test_invalid_confidence(evidence, confidence):

    with pytest.raises(ValueError):

        filter_provenance_evidence(
            evidence,
            minimum_confidence=confidence
        )


def test_combined_evidence_filters(evidence):

    result = filter_provenance_evidence(
        evidence,
        memory_ids=[2],
        sources=["Independent audit"],
        evidence_types=["supporting"],
        minimum_confidence=0.95
    )

    assert len(result) == 1

    assert result[0]["id"] == 3


def test_evidence_sorted_by_id(evidence):

    result = filter_provenance_evidence(
        list(reversed(evidence))
    )

    assert [item["id"] for item in result] == [
        1, 2, 3, 4, 5, 6
    ]


def test_evidence_filter_does_not_mutate(evidence):

    original = deepcopy(evidence)

    filter_provenance_evidence(
        evidence,
        minimum_confidence=0.95
    )

    assert evidence == original


# =========================================================
# SECTION 4: PROVENANCE STATISTICS
# =========================================================

def test_total_evidence(evidence):

    result = calculate_provenance_statistics(evidence)

    assert result["total_evidence"] == 6


def test_unique_sources(evidence):

    result = calculate_provenance_statistics(evidence)

    assert result["unique_sources"] == 5


def test_covered_memories(evidence):

    result = calculate_provenance_statistics(evidence)

    assert result["covered_memories"] == 5


def test_average_confidence(evidence):

    result = calculate_provenance_statistics(evidence)

    assert result["average_confidence"] == pytest.approx(
        5.10 / 6
    )


def test_evidence_distribution(evidence):

    result = calculate_provenance_statistics(evidence)

    assert result["evidence_types"] == {
        "original": 2,
        "replacement": 1,
        "supporting": 1,
        "conflicting": 1,
        "coexisting": 1
    }


def test_empty_statistics():

    result = calculate_provenance_statistics([])

    assert result["total_evidence"] == 0

    assert result["unique_sources"] == 0

    assert result["covered_memories"] == 0

    assert result["average_confidence"] == 0.0

    assert result["evidence_types"] == {}

    assert result["sources"] == []


def test_filtered_statistics(evidence):

    filtered = filter_provenance_evidence(
        evidence,
        memory_ids=[2]
    )

    result = calculate_provenance_statistics(filtered)

    assert result["total_evidence"] == 2

    assert result["unique_sources"] == 2

    assert result["covered_memories"] == 1

    assert result["average_confidence"] == pytest.approx(
        0.975
    )


# =========================================================
# SECTION 5: SOURCE ANALYSIS
# =========================================================

def test_source_group_count(evidence):

    assert len(get_source_statistics(evidence)) == 5


def test_source_statistics(evidence):

    result = get_source_statistics(evidence)

    deployment = next(
        item for item in result
        if item["source"] == "Deployment log"
    )

    assert deployment["evidence_count"] == 2

    assert deployment["memory_count"] == 2

    assert deployment["average_confidence"] == pytest.approx(
        0.95
    )


def test_supporting_source_count(evidence):

    result = get_source_statistics(evidence)

    audit = next(
        item for item in result
        if item["source"] == "Independent audit"
    )

    assert audit["supporting_count"] == 1

    assert audit["conflicting_count"] == 0


def test_conflicting_source_count(evidence):

    result = get_source_statistics(evidence)

    report = next(
        item for item in result
        if item["source"] == "Unverified report"
    )

    assert report["conflicting_count"] == 1

    assert report["supporting_count"] == 0


def test_source_sorting(evidence):

    result = get_source_statistics(evidence)

    assert result[0]["source"] == "Deployment log"

    assert result[0]["evidence_count"] == 2

    assert [
        item["source"] for item in result[1:]
    ] == [
        "Independent audit",
        "Production log",
        "Testing log",
        "Unverified report"
    ]


def test_empty_source_statistics():

    assert get_source_statistics([]) == []


# =========================================================
# SECTION 6: DECISION HISTORY
# =========================================================

def test_related_events(events):

    result = get_related_events([2], events)

    assert [item["id"] for item in result] == [
        2, 3, 4
    ]


def test_creation_event(events):

    result = get_related_events([1], events)

    assert any(
        item["action"] == "CREATE"
        for item in result
    )


def test_coexistence_event(events):

    result = get_related_events([5], events)

    assert len(result) == 1

    assert result[0]["action"] == "COEXIST"


def test_no_duplicate_events(events):

    result = get_related_events([1, 2], events)

    ids = [item["id"] for item in result]

    assert len(ids) == len(set(ids))


def test_empty_event_selection(events):

    assert get_related_events([], events) == []


def test_unknown_memory_events(events):

    assert get_related_events([999], events) == []


def test_event_order(events):

    result = get_related_events(
        [1, 2, 3],
        list(reversed(events))
    )

    assert [item["id"] for item in result] == [
        1, 2, 3, 4
    ]


# =========================================================
# SECTION 7: JSON EXPORT
# =========================================================

def test_export_structure(memories, evidence, events):

    result = json.loads(
        serialize_provenance(
            memories, evidence, events
        )
    )

    assert set(result) == {
        "memories",
        "evidence",
        "events",
        "statistics",
        "source_statistics"
    }


def test_export_preserves_memories(
    memories, evidence, events
):

    result = json.loads(
        serialize_provenance(
            memories, evidence, events
        )
    )

    assert result["memories"] == memories


def test_export_preserves_evidence(
    memories, evidence, events
):

    result = json.loads(
        serialize_provenance(
            memories, evidence, events
        )
    )

    assert result["evidence"] == evidence


def test_export_preserves_events(
    memories, evidence, events
):

    result = json.loads(
        serialize_provenance(
            memories, evidence, events
        )
    )

    assert result["events"] == events


def test_export_statistics(memories, evidence, events):

    result = json.loads(
        serialize_provenance(
            memories, evidence, events
        )
    )

    assert result["statistics"] == (
        calculate_provenance_statistics(evidence)
    )

    assert result["source_statistics"] == (
        get_source_statistics(evidence)
    )


def test_empty_export():

    result = json.loads(
        serialize_provenance([], [], [])
    )

    assert result["memories"] == []

    assert result["evidence"] == []

    assert result["events"] == []

    assert result["statistics"]["total_evidence"] == 0

    assert result["source_statistics"] == []


def test_memory_label(memories):

    label = format_memory_label(memories[1])

    assert label == (
        "#2 | Server A — "
        "python version: 3.13 (Active)"
    )


# =========================================================
# SECTION 8: STREAMLIT FRONTEND
# =========================================================

def test_empty_database_page():

    app = open_provenance()

    assert any(
        "No memories are available" in item.value
        for item in app.info
    )


def test_page_load(mock_data):

    app = open_provenance()

    assert any(
        item.value == "Provenance"
        for item in app.title
    )


def test_provenance_tabs(mock_data):

    app = open_provenance()

    labels = [tab.label for tab in app.tabs]

    assert "Memory Provenance" in labels

    assert "Source Analysis" in labels

    assert "Decision History" in labels


def test_overview_metrics(mock_data):

    app = open_provenance()

    assert get_metric(app, "Evidence Records") == "6"

    assert get_metric(app, "Unique Sources") == "5"

    assert get_metric(
        app, "Memories with Evidence"
    ) == "5"

    assert get_metric(
        app, "Average Evidence Confidence"
    ) == "85.0%"


def test_distribution_metrics(mock_data):

    app = open_provenance()

    assert get_metric(app, "Original") == "2"

    assert get_metric(app, "Supporting") == "1"

    assert get_metric(app, "Conflicting") == "1"

    assert get_metric(app, "Replacement") == "1"

    assert get_metric(app, "Coexisting") == "1"


def test_ui_subject_filter(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_subject",
        "Server A"
    )

    assert get_metric(app, "Evidence Records") == "4"

    assert get_metric(app, "Unique Sources") == "3"


def test_ui_context_filter(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_context",
        "testing"
    )

    assert get_metric(app, "Evidence Records") == "1"

    assert get_metric(app, "Coexisting") == "1"


def test_ui_active_status(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_statuses",
        ["Active"]
    )

    assert get_metric(app, "Evidence Records") == "4"

    assert get_metric(
        app, "Memories with Evidence"
    ) == "3"


def test_ui_historical_status(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_statuses",
        ["Historical"]
    )

    assert get_metric(app, "Evidence Records") == "1"


def test_ui_conflicting_status(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_statuses",
        ["Conflicting"]
    )

    assert get_metric(app, "Evidence Records") == "1"

    assert get_metric(app, "Conflicting") == "1"


def test_ui_empty_statuses(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_statuses",
        []
    )

    assert get_metric(app, "Evidence Records") == "0"

    assert any(
        "No memories match" in item.value
        for item in app.warning
    )


def test_ui_source_filter(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_sources",
        ["Independent audit"]
    )

    assert get_metric(app, "Evidence Records") == "1"

    assert get_metric(app, "Unique Sources") == "1"

    assert get_metric(app, "Supporting") == "1"


def test_ui_empty_source_filter(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_sources",
        []
    )

    assert get_metric(app, "Evidence Records") == "0"

    assert get_metric(
        app, "Average Evidence Confidence"
    ) == "N/A"


def test_ui_evidence_type_filter(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_evidence_types",
        ["supporting"]
    )

    assert get_metric(app, "Evidence Records") == "1"

    assert get_metric(app, "Supporting") == "1"


def test_ui_confidence_filter(mock_data):

    app = open_provenance()

    set_confidence(app, 0.95)

    assert get_metric(app, "Evidence Records") == "3"

    assert get_metric(app, "Unique Sources") == "3"


def test_ui_maximum_confidence(mock_data):

    app = open_provenance()

    set_confidence(app, 1.0)

    assert get_metric(app, "Evidence Records") == "1"

    assert get_metric(
        app, "Average Evidence Confidence"
    ) == "100.0%"


def test_ui_memory_inspection(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_memory_id",
        2
    )

    assert get_metric(
        app, "Stored Memory Confidence"
    ) == "100.0%"

    assert get_metric(
        app, "Total Recorded Evidence"
    ) == "2"

    assert get_metric(app, "Matching Evidence") == "2"

    assert get_metric(app, "Matching Sources") == "2"


def test_ui_filtered_memory_evidence(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_memory_id",
        2
    )

    set_multiselect(
        app,
        "provenance_sources",
        ["Independent audit"]
    )

    assert get_metric(
        app, "Total Recorded Evidence"
    ) == "2"

    assert get_metric(app, "Matching Evidence") == "1"

    assert get_metric(app, "Matching Sources") == "1"


def test_ui_memory_without_evidence(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_memory_id",
        6
    )

    assert get_metric(
        app, "Total Recorded Evidence"
    ) == "0"

    assert any(
        "no structured evidence" in item.value
        for item in app.info
    )


def test_ui_source_inspection(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_inspect_source",
        "Deployment log"
    )

    assert get_metric(app, "Source Evidence") == "2"

    assert get_metric(
        app, "Associated Memories"
    ) == "2"

    assert get_metric(app, "Average Confidence") == "95.0%"


def test_ui_decision_history(mock_data):

    app = open_provenance()

    assert get_metric(
        app, "Related Decision Events"
    ) == "6"


def test_ui_decision_history_subject_filter(mock_data):

    app = open_provenance()

    set_selectbox(
        app,
        "provenance_subject",
        "Server A"
    )

    assert get_metric(
        app, "Related Decision Events"
    ) == "4"


def test_decisions_independent_of_evidence(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_sources",
        []
    )

    assert get_metric(app, "Evidence Records") == "0"

    assert get_metric(
        app, "Related Decision Events"
    ) == "6"


def test_ui_export_enabled(mock_data):

    app = open_provenance()

    assert not get_export_button(app).proto.disabled


def test_ui_export_disabled(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_statuses",
        []
    )

    assert get_export_button(app).proto.disabled


def test_ui_export_without_matching_evidence(mock_data):

    app = open_provenance()

    set_multiselect(
        app,
        "provenance_sources",
        []
    )

    assert not get_export_button(app).proto.disabled


def test_ui_load_error(monkeypatch):

    def raise_error():

        raise RuntimeError("Test database failure")

    monkeypatch.setattr(
        provenance_ui,
        "load_provenance_data",
        raise_error
    )

    app = open_provenance()

    assert any(
        "Unable to load provenance information"
        in item.value
        for item in app.error
    )


# =========================================================
# SECTION 9: REAL DATABASE INTEGRATION
# =========================================================

def create_real_memory():

    return process_memory(
        subject="Server A",
        predicate="python version",
        object_value="3.12",
        content="Server A uses Python 3.12.",
        source="Deployment log",
        confidence=0.95,
        valid_from="2026-12-01"
    )


def test_real_provenance_loading():

    result = create_real_memory()

    memories, evidence = load_provenance_data()

    assert len(memories) == 1

    assert len(evidence) == 1

    assert evidence[0]["memory_id"] == result["memory_id"]

    assert evidence[0]["source"] == "Deployment log"


def test_real_supporting_evidence():

    result = create_real_memory()

    process_memory(
        subject="Server A",
        predicate="python version",
        object_value="3.12",
        content="Server A uses Python 3.12.",
        source="Independent audit",
        confidence=0.98,
        valid_from="2026-12-02"
    )

    evidence = get_memory_evidence(
        result["memory_id"]
    )

    assert len(evidence) == 2

    assert any(
        item["evidence_type"] == "supporting"
        for item in evidence
    )

    assert len(database.get_all_memories()) == 1


def test_real_frontend_integration():

    create_real_memory()

    app = open_provenance()

    assert get_metric(app, "Evidence Records") == "1"

    assert get_metric(app, "Unique Sources") == "1"

    assert get_metric(app, "Original") == "1"

    assert get_metric(
        app, "Related Decision Events"
    ) == "1"


def test_frontend_does_not_modify_database():

    result = create_real_memory()

    memories_before = deepcopy(
        database.get_all_memories()
    )

    evidence_before = deepcopy(
        get_memory_evidence(result["memory_id"])
    )

    app = open_provenance()

    set_confidence(app, 1.0)

    set_multiselect(
        app,
        "provenance_sources",
        []
    )

    assert database.get_all_memories() == memories_before

    assert get_memory_evidence(
        result["memory_id"]
    ) == evidence_before
