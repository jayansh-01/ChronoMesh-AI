
"""Final ChronoMesh AI demonstration verification."""

import json
import sqlite3

from pathlib import Path
from contextlib import closing


DEMO = Path(__file__).resolve().parent
ROOT = DEMO.parent

checks = {}
errors = []


def load_report(filename):

    path = DEMO / filename

    if not path.is_file():
        raise FileNotFoundError(
            f"Missing report: {filename}"
        )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def check_lifecycle():

    report = load_report(
        "lifecycle_results.json"
    )

    checks["All six lifecycle operations"] = (
        report["total_operations"] == 6
        and report["passed_operations"] == 6
        and report["failed_operations"] == 0
    )

    actions = {
        item["actual_action"]
        for item in report["operations"]
    }

    checks["All five memory decision types"] = (
        actions == {
            "CREATE",
            "MODIFY",
            "REPLACE",
            "COEXIST",
            "REJECT"
        }
    )

    checks["All lifecycle state checks"] = (
        len(report["state_checks"]) == 7
        and all(report["state_checks"].values())
    )


def check_search():

    report = load_report(
        "search_results.json"
    )

    semantic = report["semantic_summary"]
    temporal = report["temporal_summary"]

    checks["Semantic search 6/6"] = (
        semantic["total"] == 6
        and semantic["passed"] == 6
        and semantic["failed"] == 0
    )

    checks["Temporal retrieval 7/7"] = (
        temporal["total"] == 7
        and temporal["passed"] == 7
        and temporal["failed"] == 0
    )

    checks["Zero historical overlaps"] = (
        report["historical_overlaps"] == []
    )


def check_provenance():

    report = load_report(
        "provenance_results.json"
    )

    checks["Provenance checks 14/14"] = (
        report["total_checks"] == 14
        and report["passed_checks"] == 14
        and report["failed_checks"] == 0
        and all(report["checks"].values())
    )


def check_dependencies():

    report = load_report(
        "dependency_results.json"
    )

    checks["Dependency graph checks 12/12"] = (
        report["total_checks"] == 12
        and report["passed_checks"] == 12
        and report["failed_checks"] == 0
        and all(report["graph_checks"].values())
    )

    checks["Two direct dependents"] = (
        report["direct_count"] == 2
    )

    checks["Three indirect dependents"] = (
        report["indirect_count"] == 3
    )

    checks["Five affected memories"] = (
        report["total_affected"] == 5
    )

    print("\n===== APPLICATION DEPENDENCY ENGINE =====")

    print(json.dumps(
        report["application_engine_result"],
        indent=2
    ))


def connect_readonly(path):

    return sqlite3.connect(
        path.resolve().as_uri() + "?mode=ro",
        uri=True
    )


def check_databases():

    databases = [
        ROOT / "chronomesh.db",
        DEMO / "chronomesh_demo.db",
        DEMO / "chronomesh_lifecycle.db",
        DEMO / "chronomesh_live.db"
    ]

    for path in databases:

        with closing(connect_readonly(path)) as conn:

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            violations = conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

        checks[f"{path.name}: integrity"] = (
            integrity == [("ok",)]
        )

        checks[f"{path.name}: foreign keys"] = (
            not violations
        )


def check_live_ai():

    with closing(connect_readonly(
        DEMO / "chronomesh_live.db"
    )) as conn:

        records = conn.execute("""
            SELECT subject, predicate, object, status
            FROM memories
            WHERE subject = 'Server Grove'
                COLLATE NOCASE
            AND predicate = 'python version'
                COLLATE NOCASE
            AND object = '3.13'
            AND status = 'active'
        """).fetchall()

        checks["Live AI memory stored correctly"] = (
            len(records) == 1
        )

    with closing(connect_readonly(
        ROOT / "chronomesh.db"
    )) as conn:

        count = conn.execute("""
            SELECT COUNT(*)
            FROM memories
            WHERE subject = 'Server Grove'
                COLLATE NOCASE
        """).fetchone()[0]

        checks["Live fact absent from original database"] = (
            count == 0
        )

    with closing(connect_readonly(
        DEMO / "chronomesh_demo.db"
    )) as conn:

        count = conn.execute("""
            SELECT COUNT(*)
            FROM memories
        """).fetchone()[0]

        grove = conn.execute("""
            SELECT COUNT(*)
            FROM memories
            WHERE subject = 'Server Grove'
                COLLATE NOCASE
        """).fetchone()[0]

        checks["Initial demonstration database preserved"] = (
            count == 15 and grove == 0
        )


def main():

    checks.clear()
    errors.clear()

    functions = [
        check_lifecycle,
        check_search,
        check_provenance,
        check_dependencies,
        check_databases,
        check_live_ai
    ]

    for function in functions:

        try:
            function()

        except Exception as error:

            errors.append(
                f"{function.__name__}: {error}"
            )

    print("\n" + "=" * 65)

    print("FINAL DEMONSTRATION VERIFICATION")

    print("=" * 65)

    for name, passed in checks.items():

        status = "PASS" if passed else "FAIL"

        print(f"[{status}] {name}")

    for error in errors:

        print("[ERROR]", error)

    passed = sum(checks.values())
    failed = len(checks) - passed

    report = {
        "total_checks": len(checks),
        "passed_checks": passed,
        "failed_checks": failed,
        "errors": errors,
        "checks": checks
    }

    output = DEMO / "final_demo_results.json"

    output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print("\n===== FINAL SUMMARY =====")

    print("Total checks:", len(checks))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Runtime errors:", len(errors))
    print("Report:", output)

    if failed or errors or len(checks) != 22:

        raise SystemExit(
            "DEMONSTRATION REQUIRES REVIEW"
        )

    print("\nALL AUTOMATED DEMO CHECKS PASSED")


if __name__ == "__main__":
    main()
