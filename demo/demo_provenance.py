
"""Demonstrate ChronoMesh AI provenance and conflict tracking."""

import json
import sqlite3
import sys

from pathlib import Path
from contextlib import closing


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database


DEMO_DIR = ROOT / "demo"

DEMO_DB = DEMO_DIR / "chronomesh_lifecycle.db"

RESULTS_PATH = DEMO_DIR / "provenance_results.json"


def heading(title):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


def read_records():

    with closing(sqlite3.connect(
        DEMO_DB.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as conn:

        conn.row_factory = sqlite3.Row

        memories = [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM memories

                WHERE subject = 'Server Atlas'
                    COLLATE NOCASE

                AND predicate = 'python version'
                    COLLATE NOCASE

                ORDER BY valid_from, id
            """).fetchall()
        ]

        evidence = [
            dict(row)
            for row in conn.execute("""
                SELECT e.*
                FROM memory_evidence AS e

                JOIN memories AS m
                    ON e.memory_id = m.id

                WHERE m.subject = 'Server Atlas'
                    COLLATE NOCASE

                AND m.predicate = 'python version'
                    COLLATE NOCASE

                ORDER BY e.id
            """).fetchall()
        ]

        integrity = [
            tuple(row)
            for row in conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()
        ]

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    return (
        memories,
        evidence,
        integrity,
        violations
    )


def find_memory(
    memories,
    version,
    status,
    context="production"
):

    matches = [

        memory for memory in memories

        if memory["object"] == version

        and memory["status"] == status

        and memory["context"] == context

    ]

    if len(matches) != 1:

        raise RuntimeError(
            f"Expected one memory for "
            f"Python {version}, {status}, "
            f"{context}. Found {len(matches)}."
        )

    return matches[0]


def show_evidence(memory, evidence):

    records = [

        item for item in evidence

        if item["memory_id"] == memory["id"]

    ]

    print("\nMemory ID:", memory["id"])
    print("Content:", memory["content"])
    print("Status:", memory["status"])
    print("Confidence:", memory["confidence"])
    print("Evidence records:", len(records))

    for item in records:

        print("\n  Evidence ID:", item["id"])
        print("  Source:", item["source"])
        print("  Evidence:", item["evidence"])
        print("  Type:", item["evidence_type"])
        print("  Confidence:", item["confidence"])
        print("  Valid from:", item["valid_from"])

    return records


def has_evidence(records, evidence_type):

    return any(

        item["evidence_type"] == evidence_type

        for item in records

    )


def has_event(
    events,
    action,
    old_id,
    new_id
):

    return any(

        event["action"] == action

        and event["old_memory_id"] == old_id

        and event["new_memory_id"] == new_id

        and bool(event["reason"].strip())

        for event in events

    )


def main():

    if not DEMO_DB.is_file():

        raise FileNotFoundError(
            "Run demo/demo_lifecycle.py first."
        )

    original_path = database.DB_PATH

    try:

        database.DB_PATH = DEMO_DB.resolve()

        from core.memory_engine import (
            get_memory_events
        )

        from core.temporal import (
            get_conflicting_memories,
            get_valid_memories
        )

        (
            memories,
            evidence,
            integrity,
            violations
        ) = read_records()

        events = get_memory_events()

        historical = find_memory(
            memories,
            "3.12",
            "historical"
        )

        current = find_memory(
            memories,
            "3.13",
            "active"
        )

        conflicting = find_memory(
            memories,
            "3.10",
            "conflicting"
        )

        heading("ORIGINAL AND SUPPORTING EVIDENCE")

        historical_evidence = show_evidence(
            historical,
            evidence
        )

        heading("CURRENT ACCEPTED KNOWLEDGE")

        current_evidence = show_evidence(
            current,
            evidence
        )

        heading("CONFLICTING CLAIM")

        conflict_evidence = show_evidence(
            conflicting,
            evidence
        )

        heading("MEMORY DECISION AUDIT HISTORY")

        memory_ids = {
            memory["id"]
            for memory in memories
        }

        relevant_events = [

            event for event in events

            if event["old_memory_id"] in memory_ids

            or event["new_memory_id"] in memory_ids

        ]

        for event in relevant_events:

            print("\nEvent ID:", event["id"])
            print("Action:", event["action"])
            print("Old memory:", event["old_memory_id"])
            print("New memory:", event["new_memory_id"])
            print("Reason:", event["reason"])

        conflict_records = get_conflicting_memories(
            context="production"
        )

        accepted_records = get_valid_memories(
            as_of="2026-12-06",
            context="production",
            subject="Server Atlas",
            predicate="python version"
        )

        accepted_values = {

            item["object"]

            for item in accepted_records

        }

        checks = {

            "Original evidence preserved":
                has_evidence(
                    historical_evidence,
                    "original"
                ),

            "Supporting evidence preserved":
                has_evidence(
                    historical_evidence,
                    "supporting"
                ),

            "Supporting confidence reinforced":
                historical["confidence"] >= 0.94,

            "Replacement evidence recorded":
                has_evidence(
                    current_evidence,
                    "replacement"
                ),

            "Conflicting evidence preserved":
                has_evidence(
                    conflict_evidence,
                    "conflicting"
                ),

            "CREATE event recorded":
                has_event(
                    events,
                    "CREATE",
                    None,
                    historical["id"]
                ),

            "MODIFY event recorded":
                has_event(
                    events,
                    "MODIFY",
                    historical["id"],
                    historical["id"]
                ),

            "REPLACE event recorded":
                has_event(
                    events,
                    "REPLACE",
                    historical["id"],
                    current["id"]
                ),

            "REJECT event recorded":
                has_event(
                    events,
                    "REJECT",
                    current["id"],
                    conflicting["id"]
                ),

            "COEXIST event recorded":
                any(
                    event["action"] == "COEXIST"
                    for event in relevant_events
                ),

            "Conflict API returns disputed claim":
                any(
                    record["id"] == conflicting["id"]
                    for record in conflict_records
                ),

            "Conflicting knowledge excluded":
                accepted_values == {"3.13"},

            "Database integrity":
                integrity == [("ok",)],

            "Foreign key consistency":
                len(violations) == 0

        }

        heading("PROVENANCE VERIFICATION")

        for name, passed in checks.items():

            status = "PASS" if passed else "FAIL"

            print(f"[{status}] {name}")

        passed_count = sum(checks.values())

        report = {

            "total_checks": len(checks),

            "passed_checks": passed_count,

            "failed_checks": (
                len(checks) - passed_count
            ),

            "checks": checks,

            "historical_memory": historical,

            "current_memory": current,

            "conflicting_memory": conflicting,

            "historical_evidence": historical_evidence,

            "current_evidence": current_evidence,

            "conflicting_evidence": conflict_evidence,

            "decision_events": relevant_events,

            "accepted_values": sorted(
                accepted_values
            )

        }

        RESULTS_PATH.write_text(

            json.dumps(
                report,
                indent=2,
                default=str
            ) + "\n",

            encoding="utf-8"

        )

        heading("PROVENANCE DEMONSTRATION SUMMARY")

        print("Total checks:", len(checks))

        print("Passed:", passed_count)

        print("Failed:", len(checks) - passed_count)

        print("Results:", RESULTS_PATH)

        if not all(checks.values()):

            raise SystemExit(
                "PROVENANCE DEMONSTRATION REQUIRES REVIEW"
            )

        print("\nALL PROVENANCE CHECKS PASSED")

    finally:

        database.DB_PATH = original_path

        print(
            "Original database configuration restored."
        )


if __name__ == "__main__":

    main()
