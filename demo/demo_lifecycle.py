
"""Demonstrate the ChronoMesh AI memory lifecycle."""

import json
import sqlite3
import sys

from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database


DEMO_DIR = ROOT / "demo"

DATASET_PATH = DEMO_DIR / "demo_dataset.json"

SOURCE_DB = DEMO_DIR / "chronomesh_demo.db"

LIFECYCLE_DB = DEMO_DIR / "chronomesh_lifecycle.db"

RESULTS_PATH = DEMO_DIR / "lifecycle_results.json"


STRUCTURED_FACTS = {
    1: ("Server Delta", "ram capacity", "32 GB"),
    2: ("Server Atlas", "python version", "3.12"),
    3: ("Server Atlas", "python version", "3.13"),
    4: ("Server Atlas", "python version", "3.14"),
    5: ("Server Atlas", "python version", "3.10"),
    7: ("Server Atlas", "python version", "3.11")
}


def prepare_database():

    if not SOURCE_DB.is_file():

        raise FileNotFoundError(
            "Run demo/load_demo.py first."
        )

    if LIFECYCLE_DB.exists():

        raise FileExistsError(
            "Lifecycle database already exists. "
            "Rename it before repeating the demo."
        )

    with closing(sqlite3.connect(
        SOURCE_DB.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as source:

        count = source.execute(
            "SELECT COUNT(*) FROM memories"
        ).fetchone()[0]

        if count != 15:

            raise RuntimeError(
                f"Expected 15 initial memories, found {count}."
            )

        with closing(sqlite3.connect(
            LIFECYCLE_DB
        )) as destination:

            source.backup(destination)

    database.DB_PATH = LIFECYCLE_DB.resolve()

    print("Source database:", SOURCE_DB)

    print("Lifecycle database:", LIFECYCLE_DB)


def get_latest_event():

    with closing(sqlite3.connect(
        LIFECYCLE_DB
    )) as conn:

        conn.row_factory = sqlite3.Row

        row = conn.execute(
            """
            SELECT *
            FROM memory_events
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()

    return dict(row) if row else None


def run_operations(dataset):

    from core.memory_engine import process_memory

    results = []

    for operation in dataset["live_demo_operations"]:

        step = operation["step"]

        if step not in STRUCTURED_FACTS:

            continue

        subject, predicate, object_value = (
            STRUCTURED_FACTS[step]
        )

        expected = operation["expected_action"]

        print("\n" + "=" * 65)

        print(f"STEP {step}: {expected}")

        print("=" * 65)

        print("Input:", operation["content"])

        print("Context:", operation["context"])

        print("Source:", operation["source"])

        print("Confidence:", operation["confidence"])

        print("Valid from:", operation["valid_from"])

        previous_event = get_latest_event()

        result = process_memory(

            subject=subject,

            predicate=predicate,

            object_value=object_value,

            content=operation["content"],

            source=operation["source"],

            confidence=operation["confidence"],

            context=operation["context"],

            valid_from=operation["valid_from"],

            is_update=operation["explicit_update"]

        )

        event = get_latest_event()

        if event is None:

            raise RuntimeError(
                "No decision event was recorded."
            )

        if (
            previous_event is not None
            and event["id"] <= previous_event["id"]
        ):

            raise RuntimeError(
                "No new decision event was recorded."
            )

        actual = event["action"].upper()

        success = actual == expected

        print("\nExpected action:", expected)

        print("Actual action:", actual)

        print("Reason:", event["reason"])

        print("Engine response:", result)

        print(
            "Verification:",
            "PASS" if success else "FAIL"
        )

        results.append({

            "step": step,

            "content": operation["content"],

            "expected_action": expected,

            "actual_action": actual,

            "reason": event["reason"],

            "passed": success

        })

    return results


def verify_temporal_state():

    print("\n===== SERVER ATLAS MEMORY STATE =====")

    with closing(sqlite3.connect(
        LIFECYCLE_DB
    )) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute(
            """
            SELECT
                id,
                subject,
                predicate,
                object,
                context,
                confidence,
                valid_from,
                valid_to,
                status

            FROM memories

            WHERE subject = 'Server Atlas'
                COLLATE NOCASE

            AND predicate = 'python version'
                COLLATE NOCASE

            ORDER BY valid_from, id
            """
        ).fetchall()

        records = [dict(row) for row in rows]

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    for record in records:

        print(
            f"ID {record['id']} | "
            f"Python {record['object']} | "
            f"{record['context']} | "
            f"{record['status']} | "
            f"{record['valid_from']} -> "
            f"{record['valid_to']}"
        )

    checks = {

        "Historical Python 3.12": any(

            row["object"] == "3.12"

            and row["context"] == "production"

            and row["status"] == "historical"

            and row["valid_to"] == "2026-11-01"

            for row in records

        ),

        "Active Python 3.13": any(

            row["object"] == "3.13"

            and row["context"] == "production"

            and row["status"] == "active"

            and row["valid_from"] == "2026-11-01"

            for row in records

        ),

        "Testing Python 3.14 preserved": any(

            row["object"] == "3.14"

            and row["context"] == "testing"

            and row["status"] == "active"

            for row in records

        ),

        "Development Python 3.14 preserved": any(

            row["object"] == "3.14"

            and row["context"] == "development"

            and row["status"] == "active"

            for row in records

        ),

        "Untrusted Python 3.10 not active": not any(

            row["object"] == "3.10"

            and row["context"] == "production"

            and row["status"] == "active"

            for row in records

        ),

        "Database integrity":

            list(map(tuple, integrity)) == [("ok",)],

        "Foreign key consistency":

            len(violations) == 0

    }

    print("\n===== MEMORY STATE VERIFICATION =====")

    for name, passed in checks.items():

        status = "PASS" if passed else "FAIL"

        print(f"[{status}] {name}")

    return records, checks


def main():

    original_path = database.DB_PATH

    dataset = json.loads(

        DATASET_PATH.read_text(
            encoding="utf-8"
        )

    )

    try:

        prepare_database()

        results = run_operations(dataset)

        records, state_checks = (
            verify_temporal_state()
        )

        passed = sum(
            result["passed"]
            for result in results
        )

        report = {

            "scenario": dataset["scenario"],

            "total_operations": len(results),

            "passed_operations": passed,

            "failed_operations": len(results) - passed,

            "operations": results,

            "memory_state": records,

            "state_checks": state_checks

        }

        RESULTS_PATH.write_text(

            json.dumps(report, indent=2) + "\n",

            encoding="utf-8"

        )

        print("\n===== LIFECYCLE DEMONSTRATION SUMMARY =====")

        print("Total operations:", len(results))

        print("Passed operations:", passed)

        print("Failed operations:", len(results) - passed)

        print("Results:", RESULTS_PATH)

        if (
            len(results) != 6 or passed != 6
            or not all(state_checks.values())
        ):

            raise SystemExit(
                "LIFECYCLE DEMONSTRATION REQUIRES REVIEW"
            )

        print("\nALL LIFECYCLE CHECKS PASSED")

    finally:

        database.DB_PATH = original_path

        print("Original database configuration restored.")


if __name__ == "__main__":

    main()
