
"""Verify ChronoMesh AI semantic and temporal retrieval."""

import json
import sqlite3
import sys
import time

from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database


DEMO_DIR = ROOT / "demo"

DATASET_PATH = DEMO_DIR / "demo_dataset.json"

DEMO_DB = DEMO_DIR / "chronomesh_lifecycle.db"

RESULTS_PATH = DEMO_DIR / "search_results.json"


EXPECTED_SUBJECTS = {

    1: "Server Atlas",

    2: "Server Atlas",

    3: "Server Atlas",

    4: "Server Birch",

    5: "Server Birch"

}


def normalize(value):

    return str(value).strip().lower()


def serialize_record(record):

    return dict(record)


def print_heading(title):

    print("\n" + "=" * 65)

    print(title)

    print("=" * 65)


def verify_database():

    if not DEMO_DB.is_file():

        raise FileNotFoundError(
            "Run demo/demo_lifecycle.py first."
        )

    with closing(sqlite3.connect(
        DEMO_DB.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as conn:

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    if integrity != [("ok",)]:

        raise RuntimeError(
            f"Database integrity failure: {integrity}"
        )

    if violations:

        raise RuntimeError(
            f"Foreign key violations: {violations}"
        )

    print("[PASS] Database integrity")

    print("[PASS] Foreign key consistency")


def run_semantic_queries(dataset):

    from core.retrieval import semantic_search

    print_heading("SEMANTIC SEARCH DEMONSTRATION")

    results = []

    for index, item in enumerate(
        dataset["search_queries"],
        start=1
    ):

        query = item["query"]

        print_heading(f"QUERY {index}")

        print("Query:", query)

        print("Context:", item["context"])

        print("Target date:", item["target_date"])

        start = time.perf_counter()

        returned = semantic_search(

            query=query,

            top_k=5,

            as_of=item["target_date"],

            context=item["context"],

            min_similarity=0.3

        )

        elapsed_ms = (
            time.perf_counter() - start
        ) * 1000

        records = [

            serialize_record(record)

            for record in returned

        ]

        print("Returned memories:", len(records))

        print(
            "Latency:",
            f"{elapsed_ms:.2f} ms"
        )

        for rank, record in enumerate(
            records,
            start=1
        ):

            print(
                f"Rank {rank}:",
                record
            )

        if item.get("expected_result") == "empty":

            passed = len(records) == 0

            expected = "Empty result"

            actual = (
                "Empty result"
                if not records
                else f"{len(records)} results"
            )

        else:

            expected = item["expected_object"]

            expected_subject = EXPECTED_SUBJECTS[index]

            first = records[0] if records else {}

            actual = first.get("object")

            passed = (

                bool(records)

                and normalize(actual)
                == normalize(expected)

                and normalize(first.get("subject"))
                == normalize(expected_subject)

                and normalize(first.get("context"))
                == normalize(item["context"])

                and first.get("status")
                in {"active", "historical"}

            )

        print("\nExpected:", expected)

        print("Actual:", actual)

        print(
            "Result:",
            "PASS" if passed else "FAIL"
        )

        results.append({

            "query_id": index,

            "query": query,

            "context": item["context"],

            "target_date": item["target_date"],

            "expected": expected,

            "actual": actual,

            "returned_count": len(records),

            "returned_memories": records,

            "latency_ms": round(elapsed_ms, 4),

            "passed": passed

        })

    return results


def run_temporal_checks():

    from core.temporal import get_valid_memories

    print_heading("TEMPORAL AND CONTEXTUAL VERIFICATION")

    cases = [

        {
            "name": "Current production",
            "date": "2026-12-06",
            "context": "production",
            "expected": {"3.13"}
        },

        {
            "name": "Early historical knowledge",
            "date": "2026-08-15",
            "context": "production",
            "expected": {"3.11"}
        },

        {
            "name": "October historical knowledge",
            "date": "2026-10-15",
            "context": "production",
            "expected": {"3.12"}
        },

        {
            "name": "Replacement date boundary",
            "date": "2026-11-01",
            "context": "production",
            "expected": {"3.13"}
        },

        {
            "name": "Testing context",
            "date": "2026-12-06",
            "context": "testing",
            "expected": {"3.14"}
        },

        {
            "name": "Development context",
            "date": "2026-12-06",
            "context": "development",
            "expected": {"3.14"}
        },

        {
            "name": "Before all recorded knowledge",
            "date": "2026-07-01",
            "context": "production",
            "expected": set()
        }

    ]

    results = []

    for case in cases:

        returned = get_valid_memories(

            as_of=case["date"],

            context=case["context"],

            subject="Server Atlas",

            predicate="python version"

        )

        records = [

            serialize_record(record)

            for record in returned

        ]

        actual = {

            str(record["object"])

            for record in records

        }

        expected = case["expected"]

        status_valid = all(

            record["status"] in {

                "active",

                "historical"

            }

            for record in records

        )

        context_valid = all(

            normalize(record["context"])
            == normalize(case["context"])

            for record in records

        )

        subject_valid = all(

            normalize(record["subject"])
            == "server atlas"

            and normalize(record["predicate"])
            == "python version"

            for record in records

        )

        passed = (

            actual == expected

            and status_valid

            and context_valid

            and subject_valid

        )

        print("\nCase:", case["name"])

        print("Date:", case["date"])

        print("Context:", case["context"])

        print("Expected:", sorted(expected))

        print("Actual:", sorted(actual))

        print("Valid statuses:", status_valid)

        print("Context isolation:", context_valid)

        print("Subject and predicate:", subject_valid)

        print(
            "Result:",
            "PASS" if passed else "FAIL"
        )

        results.append({

            "name": case["name"],

            "date": case["date"],

            "context": case["context"],

            "expected": sorted(expected),

            "actual": sorted(actual),

            "status_valid": status_valid,

            "context_valid": context_valid,

            "subject_valid": subject_valid,

            "returned_memories": records,

            "passed": passed

        })

    return results


def investigate_historical_overlap():

    print_heading("HISTORICAL OVERLAP ANALYSIS")

    with closing(sqlite3.connect(
        DEMO_DB.resolve().as_uri() + "?mode=ro",
        uri=True
    )) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute(
            """
            SELECT
                a.id AS first_id,
                a.object AS first_value,
                a.valid_from AS first_start,
                a.valid_to AS first_end,

                b.id AS second_id,
                b.object AS second_value,
                b.valid_from AS second_start,
                b.valid_to AS second_end

            FROM memories AS a

            JOIN memories AS b
                ON a.id < b.id

                AND a.subject = b.subject
                    COLLATE NOCASE

                AND a.predicate = b.predicate
                    COLLATE NOCASE

                AND a.context = b.context
                    COLLATE NOCASE

                AND a.object != b.object

            WHERE a.subject = 'Server Atlas'
                COLLATE NOCASE

            AND a.predicate = 'python version'
                COLLATE NOCASE

            AND a.context = 'production'
                COLLATE NOCASE

            AND a.status IN (
                'active',
                'historical'
            )

            AND b.status IN (
                'active',
                'historical'
            )

            AND a.valid_from <
                COALESCE(b.valid_to, '9999-12-31')

            AND b.valid_from <
                COALESCE(a.valid_to, '9999-12-31')
            """
        ).fetchall()

        overlaps = [dict(row) for row in rows]

    print("Overlapping intervals:", len(overlaps))

    for overlap in overlaps:

        print(overlap)

    if overlaps:

        print(
            "WARNING: Multiple values have "
            "overlapping accepted validity intervals."
        )

    else:

        print("No historical overlap detected.")

    return overlaps


def main():

    original_path = database.DB_PATH

    dataset = json.loads(

        DATASET_PATH.read_text(
            encoding="utf-8"
        )

    )

    verify_database()

    try:

        database.DB_PATH = DEMO_DB.resolve()

        print("Search database:", database.DB_PATH)

        semantic_results = run_semantic_queries(
            dataset
        )

        temporal_results = run_temporal_checks()

        overlaps = investigate_historical_overlap()

        semantic_passed = sum(

            result["passed"]

            for result in semantic_results

        )

        temporal_passed = sum(

            result["passed"]

            for result in temporal_results

        )

        report = {

            "scenario": dataset["scenario"],

            "semantic_summary": {

                "total": len(semantic_results),

                "passed": semantic_passed,

                "failed": (
                    len(semantic_results)
                    - semantic_passed
                )

            },

            "temporal_summary": {

                "total": len(temporal_results),

                "passed": temporal_passed,

                "failed": (
                    len(temporal_results)
                    - temporal_passed
                )

            },

            "semantic_results": semantic_results,

            "temporal_results": temporal_results,

            "historical_overlaps": overlaps

        }

        RESULTS_PATH.write_text(

            json.dumps(
                report,
                indent=2,
                default=str
            ) + "\n",

            encoding="utf-8"

        )

        print_heading("SEARCH DEMONSTRATION SUMMARY")

        print(
            "Semantic queries:",
            f"{semantic_passed}/{len(semantic_results)}"
        )

        print(
            "Temporal checks:",
            f"{temporal_passed}/{len(temporal_results)}"
        )

        print(
            "Historical overlaps:",
            len(overlaps)
        )

        print("Results:", RESULTS_PATH)

        if (

            semantic_passed == len(semantic_results)

            and temporal_passed == len(temporal_results)

            and not overlaps

        ):

            print("\nALL SEARCH CHECKS PASSED")

        else:

            print(
                "\nSEARCH DEMONSTRATION REQUIRES REVIEW"
            )

            raise SystemExit(1)

    finally:

        database.DB_PATH = original_path

        print(
            "Original database configuration restored."
        )


if __name__ == "__main__":

    main()
