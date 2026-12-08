
"""Demonstrate ChronoMesh AI dependency impact analysis."""

import json
import sqlite3
import sys
import time

from pathlib import Path
from contextlib import closing

import networkx as nx


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database


DEMO_DIR = ROOT / "demo"

DEMO_DB = DEMO_DIR / "chronomesh_lifecycle.db"

DATASET_PATH = DEMO_DIR / "demo_dataset.json"

MAPPING_PATH = DEMO_DIR / "memory_mapping.json"

RESULTS_PATH = DEMO_DIR / "dependency_results.json"


def heading(title):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


def read_dependencies(conn):

    return [
        dict(row)

        for row in conn.execute("""
            SELECT *
            FROM memory_dependencies
            ORDER BY id
        """).fetchall()
    ]


def build_dependency_graph(dependencies):

    graph = nx.DiGraph()

    for dependency in dependencies:

        graph.add_edge(

            dependency["dependent_memory_id"],

            dependency["required_memory_id"],

            reason=dependency["reason"]

        )

    return graph


def calculate_expected_impact(graph, memory_id):

    direct = set(
        graph.predecessors(memory_id)
    )

    all_dependents = nx.ancestors(
        graph,
        memory_id
    )

    indirect = all_dependents - direct

    return direct, indirect, all_dependents


def get_memory(conn, memory_id):

    row = conn.execute(
        "SELECT * FROM memories WHERE id = ?",
        (memory_id,)
    ).fetchone()

    if row is None:

        raise RuntimeError(
            f"Memory {memory_id} not found."
        )

    return dict(row)


def display_memories(conn, memory_ids):

    records = []

    for memory_id in sorted(memory_ids):

        record = get_memory(
            conn,
            memory_id
        )

        records.append(record)

        print(
            f"ID {memory_id} | "
            f"{record['subject']} | "
            f"{record['content']}"
        )

    return records


def main():

    if not DEMO_DB.is_file():

        raise FileNotFoundError(
            "Run demo/demo_lifecycle.py first."
        )

    dataset = json.loads(

        DATASET_PATH.read_text(
            encoding="utf-8"
        )

    )

    mapping = json.loads(

        MAPPING_PATH.read_text(
            encoding="utf-8"
        )

    )

    expected = dataset[
        "expected_dependency_impact"
    ]

    target_id = mapping[
        expected["changed_memory"]
    ]

    expected_direct = {

        mapping[key]

        for key in expected[
            "direct_dependents"
        ]

    }

    expected_indirect = {

        mapping[key]

        for key in expected[
            "indirect_dependents"
        ]

    }

    original_path = database.DB_PATH

    try:

        database.DB_PATH = DEMO_DB.resolve()

        from core.dependency_engine import (
            analyze_impact
        )

        with closing(sqlite3.connect(

            DEMO_DB.resolve().as_uri()
            + "?mode=ro",

            uri=True

        )) as conn:

            conn.row_factory = sqlite3.Row

            heading("DEPENDENCY IMPACT DEMONSTRATION")

            target = get_memory(
                conn,
                target_id
            )

            print("Target memory ID:", target_id)

            print("Target:", target["content"])

            print("Target status:", target["status"])

            dependencies = read_dependencies(conn)

            graph = build_dependency_graph(
                dependencies
            )

            heading("APPLICATION IMPACT ENGINE")

            start = time.perf_counter()

            engine_result = analyze_impact(

                target_id,

                conn=conn

            )

            elapsed_ms = (
                time.perf_counter() - start
            ) * 1000

            print(
                json.dumps(
                    engine_result,
                    indent=2,
                    default=str
                )
            )

            print(
                "Engine latency:",
                f"{elapsed_ms:.3f} ms"
            )

            heading("DIRECT DEPENDENTS")

            direct, indirect, total = (
                calculate_expected_impact(
                    graph,
                    target_id
                )
            )

            direct_records = display_memories(
                conn,
                direct
            )

            heading("INDIRECT DEPENDENTS")

            indirect_records = display_memories(
                conn,
                indirect
            )

            heading("DEPENDENCY PROPAGATION PATHS")

            paths = []

            for dependent_id in sorted(total):

                path = nx.shortest_path(

                    graph,

                    source=dependent_id,

                    target=target_id

                )

                names = [

                    get_memory(conn, mid)["subject"]

                    for mid in path

                ]

                print(" -> ".join(names))

                paths.append({

                    "memory_ids": path,

                    "subjects": names,

                    "depth": len(path) - 1

                })

            integrity = [

                tuple(row)

                for row in conn.execute(
                    "PRAGMA integrity_check"
                ).fetchall()

            ]

            violations = conn.execute(

                "PRAGMA foreign_key_check"

            ).fetchall()

            checks = {

                "Dependency count":
                    len(dependencies)
                    == len(dataset["dependencies"]),

                "Graph is acyclic":
                    nx.is_directed_acyclic_graph(graph),

                "Direct dependent count":
                    len(direct)
                    == expected["direct_count"],

                "Indirect dependent count":
                    len(indirect)
                    == expected["indirect_count"],

                "Total affected count":
                    len(total)
                    == expected["total_count"],

                "Exact direct dependents":
                    direct == expected_direct,

                "Exact indirect dependents":
                    indirect == expected_indirect,

                "No duplicate impact records":
                    not direct.intersection(indirect),

                "Target excluded from impact":
                    target_id not in total,

                "All propagation paths valid":
                    all(
                        path["depth"] >= 1
                        and path["memory_ids"][-1]
                        == target_id
                        for path in paths
                    ),

                "Database integrity":
                    integrity == [("ok",)],

                "Foreign key consistency":
                    len(violations) == 0

            }

            heading("DEPENDENCY VERIFICATION")

            for name, passed in checks.items():

                print(

                    "[PASS]" if passed else "[FAIL]",

                    name

                )

            passed_count = sum(
                checks.values()
            )

            report = {

                "scenario": dataset["scenario"],

                "target_memory": target,

                "application_engine_result":
                    engine_result,

                "engine_latency_ms":
                    round(elapsed_ms, 4),

                "direct_count": len(direct),

                "indirect_count": len(indirect),

                "total_affected": len(total),

                "direct_dependents":
                    direct_records,

                "indirect_dependents":
                    indirect_records,

                "propagation_paths": paths,

                "graph_checks": checks,

                "total_checks": len(checks),

                "passed_checks": passed_count,

                "failed_checks":
                    len(checks) - passed_count

            }

            RESULTS_PATH.write_text(

                json.dumps(
                    report,
                    indent=2,
                    default=str
                ) + "\n",

                encoding="utf-8"

            )

            heading("DEPENDENCY DEMONSTRATION SUMMARY")

            print("Direct dependents:", len(direct))

            print("Indirect dependents:", len(indirect))

            print("Total affected:", len(total))

            print("Total checks:", len(checks))

            print("Passed:", passed_count)

            print("Failed:", len(checks) - passed_count)

            print("Results:", RESULTS_PATH)

            if not all(checks.values()):

                raise SystemExit(
                    "DEPENDENCY CHECKS REQUIRE REVIEW"
                )

            print("\nALL DEPENDENCY GRAPH CHECKS PASSED")

            print(
                "Application engine output recorded "
                "for comparison."
            )

    finally:

        database.DB_PATH = original_path

        print(
            "Original database configuration restored."
        )


if __name__ == "__main__":

    main()
