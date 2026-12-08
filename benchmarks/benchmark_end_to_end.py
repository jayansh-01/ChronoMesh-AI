
"""Measure ChronoMesh AI end-to-end ingestion latency."""

import json
from datetime import date
import sqlite3
import statistics
import sys
import tempfile
import time

from pathlib import Path
from contextlib import closing
from secrets import token_urlsafe


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database
from core.ai_ingestion import (
    ingest_hybrid_memory,
    confirm_hybrid_memory
)


OUTPUT = (
    ROOT
    / "benchmarks"
    / "results"
    / "end_to_end_results.json"
)


CASES = [
    {
        "id": "E2E001",
        "scenario": "Standard fact extraction",
        "text": "Server Atlas uses Python 3.12.",
        "subject": "Server Atlas",
        "predicate": "python version",
        "object": "3.12"
    },
    {
        "id": "E2E002",
        "scenario": "AI-assisted extraction",
        "text": "Python 3.13 is installed on Server Grove.",
        "subject": "Server Grove",
        "predicate": "python version",
        "object": "3.13"
    },
    {
        "id": "E2E003",
        "scenario": "Reversed sentence extraction",
        "text": "Ubuntu is the operating system used by Server Birch.",
        "subject": "Server Birch",
        "predicate": "operating system",
        "object": "Ubuntu"
    }
]


def normalize(value):

    return str(value).strip().lower()


def run_case(case, repetition, directory):

    path = directory / (
        f"{case['id']}_{repetition}.db"
    )

    database.DB_PATH = path

    database.initialize_database()

    session_id = token_urlsafe(32)

    start = time.perf_counter()

    initial = ingest_hybrid_memory(
        text=case["text"],
        source="End-to-end benchmark",
        confidence=0.95,
        reference_date=date(2026, 12, 7),
        allow_ai=True,
        session_id=session_id
    )

    extraction_finished = time.perf_counter()

    final = initial

    confirmed = False

    token = initial.get("confirmation_token")

    if token:

        final = confirm_hybrid_memory(
            confirmation_token=token,
            session_id=session_id
        )

        confirmed = True

    finished = time.perf_counter()

    with closing(sqlite3.connect(path)) as conn:

        conn.row_factory = sqlite3.Row

        records = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM memories"
            ).fetchall()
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

    exact_match = any(

        normalize(record["subject"])
        == normalize(case["subject"])

        and normalize(record["predicate"])
        == normalize(case["predicate"])

        and normalize(record["object"])
        == normalize(case["object"])

        and record["status"] == "active"

        for record in records

    )

    result = {
        "case_id": case["id"],
        "scenario": case["scenario"],
        "input": case["text"],
        "repetition": repetition,
        "ingestion_ms": round(
            (extraction_finished - start) * 1000,
            3
        ),
        "confirmation_ms": round(
            (finished - extraction_finished) * 1000,
            3
        ) if confirmed else 0,
        "end_to_end_ms": round(
            (finished - start) * 1000,
            3
        ),
        "confirmation_required": confirmed,
        "exact_match": exact_match,
        "stored_memories": len(records),
        "database_integrity": (
            integrity == [("ok",)]
        ),
        "foreign_key_violations": len(violations),
        "initial_status": initial.get("status"),
        "final_action": final.get("action"),
        "initial_result": initial,
        "final_result": final
    }

    print("\nCase:", case["id"])
    print("Scenario:", case["scenario"])
    print("Repetition:", repetition)

    print(
        "Ingestion:",
        result["ingestion_ms"],
        "ms"
    )

    print(
        "Confirmation:",
        result["confirmation_ms"],
        "ms"
    )

    print(
        "End-to-end:",
        result["end_to_end_ms"],
        "ms"
    )

    print("Correct:", exact_match)

    return result


def main():

    original_path = database.DB_PATH

    results = []
    errors = []

    try:

        with tempfile.TemporaryDirectory(
            prefix="chronomesh_e2e_"
        ) as temporary:

            directory = Path(temporary)

            for repetition in range(1, 4):

                for case in CASES:

                    try:

                        result = run_case(
                            case,
                            repetition,
                            directory
                        )

                        results.append(result)

                    except Exception as error:

                        errors.append({
                            "case_id": case["id"],
                            "repetition": repetition,
                            "error": str(error)
                        })

                        print(
                            "[ERROR]",
                            case["id"],
                            error
                        )

    finally:

        database.DB_PATH = original_path

    summaries = []

    print("\n" + "=" * 60)
    print("END-TO-END BENCHMARK SUMMARY")
    print("=" * 60)

    for case in CASES:

        matching = [
            row for row in results
            if row["case_id"] == case["id"]
        ]

        successful = [
            row for row in matching
            if row["exact_match"]
            and row["database_integrity"]
            and row["foreign_key_violations"] == 0
        ]

        latencies = [
            row["end_to_end_ms"]
            for row in successful
        ]

        summary = {
            "case_id": case["id"],
            "scenario": case["scenario"],
            "completed_runs": len(matching),
            "successful_runs": len(successful),
            "average_latency_ms": round(
                statistics.mean(latencies), 3
            ) if latencies else None,
            "median_latency_ms": round(
                statistics.median(latencies), 3
            ) if latencies else None,
            "minimum_latency_ms": min(
                latencies
            ) if latencies else None,
            "maximum_latency_ms": max(
                latencies
            ) if latencies else None
        }

        summaries.append(summary)

        print("\n", case["id"], "-", case["scenario"])

        print(
            "Successful runs:",
            f"{len(successful)}/3"
        )

        print(
            "Average latency:",
            summary["average_latency_ms"],
            "ms"
        )

        print(
            "Median latency:",
            summary["median_latency_ms"],
            "ms"
        )

    passed = sum(
        row["exact_match"]
        and row["database_integrity"]
        and row["foreign_key_violations"] == 0
        for row in results
    )

    report = {
        "total_runs": 9,
        "completed_runs": len(results),
        "successful_runs": passed,
        "runtime_errors": len(errors),
        "measurement_scope": (
            "Application ingestion, validation, "
            "confirmation, decision and storage; "
            "excludes human waiting time and browser rendering."
        ),
        "summaries": summaries,
        "results": results,
        "errors": errors
    }

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT.write_text(
        json.dumps(report, indent=2, default=str),
        encoding="utf-8"
    )

    print("\n===== FINAL RESULTS =====")

    print("Total runs:", 9)
    print("Successful runs:", passed)
    print("Runtime errors:", len(errors))
    print("Report:", OUTPUT)

    if errors or passed != 9:

        print(
            "BENCHMARK COMPLETED WITH FAILURES"
        )

        raise SystemExit(1)

    print("END-TO-END BENCHMARK COMPLETED")


if __name__ == "__main__":

    main()
