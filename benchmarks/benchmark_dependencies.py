
import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import networkx as nx
import psutil

from core.dependency_engine import (
    initialize_dependencies,
    get_connection,
    get_dependencies,
    build_dependency_graph,
    add_dependency,
    analyze_impact
)

from core.temporal import get_valid_memories

from evaluation.retrieval_setup import (
    evaluation_database
)

from benchmarks.benchmark_models import (
    summarize_latencies,
    get_system_information
)


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"

OUTPUT_FILE = (
    RESULTS_DIR / "dependency_benchmark_results.json"
)

DATASET_SIZES = [
    10,
    100,
    500,
    1000,
    5000
]

BENCHMARK_RUNS = 30

WARMUP_RUNS = 3

PROCESS = psutil.Process()


# =========================================================
# RESOURCE MONITORING
# =========================================================

def get_memory_mib():

    return (
        PROCESS.memory_info().rss
        / (1024 ** 2)
    )


# =========================================================
# SYNTHETIC MEMORY DATASET
# =========================================================

def generate_corpus(size):

    return [
        {
            "id": f"D{index:06d}",

            "subject": f"Component {index:06d}",

            "predicate": "project status",

            "object": "active",

            "content": (
                f"Component {index:06d} is active."
            ),

            "context": "production",

            "status": "active",

            "valid_from": "2026-01-01",

            "valid_to": None,

            "confidence": 0.95,

            "source": "Synthetic dependency benchmark"
        }

        for index in range(1, size + 1)
    ]


# =========================================================
# DEPENDENCY GENERATION
# =========================================================

def generate_edges(memory_ids, topology):

    if topology == "chain":

        return [
            (
                memory_ids[index],
                memory_ids[index - 1]
            )

            for index in range(
                1,
                len(memory_ids)
            )
        ]

    if topology == "star":

        return [
            (
                memory_id,
                memory_ids[0]
            )

            for memory_id in memory_ids[1:]
        ]

    raise ValueError(
        "Unsupported graph topology."
    )


def seed_dependencies(edges):
    """Populate synthetic edges outside measured operations."""

    initialize_dependencies()

    conn = get_connection()

    try:

        conn.execute(
            "DELETE FROM memory_dependencies"
        )

        conn.executemany(
            """
            INSERT INTO memory_dependencies (
                dependent_memory_id,
                required_memory_id,
                reason
            )
            VALUES (?, ?, ?)
            """,
            [
                (
                    dependent,
                    required,
                    "Synthetic benchmark dependency"
                )

                for dependent, required in edges
            ]
        )

        conn.commit()

    finally:

        conn.close()


def delete_dependency(dependent, required):

    conn = get_connection()

    try:

        conn.execute(
            """
            DELETE FROM memory_dependencies

            WHERE dependent_memory_id = ?

            AND required_memory_id = ?
            """,
            (dependent, required)
        )

        conn.commit()

    finally:

        conn.close()


# =========================================================
# TIMING UTILITIES
# =========================================================

def time_operation(function):

    start = perf_counter()

    result = function()

    elapsed = (
        perf_counter() - start
    ) * 1000

    return result, elapsed


def benchmark_operation(
    name,
    operation,
    validator,
    runs,
    prepare=None
):

    latencies = []

    memory_samples = []

    correct = 0

    for index in range(
        WARMUP_RUNS + runs
    ):

        if prepare is not None:

            prepare()

        result, latency = time_operation(
            operation
        )

        valid = bool(
            validator(result)
        )

        if index < WARMUP_RUNS:

            if not valid:

                raise RuntimeError(
                    f"Warm-up failed: {name}"
                )

            continue

        latencies.append(latency)

        correct += int(valid)

        memory_samples.append(
            get_memory_mib()
        )

    return {
        "operation": name,

        "measured_runs": runs,

        "correct_runs": correct,

        "accuracy": correct / runs,

        "latency": summarize_latencies(
            latencies
        ),

        "maximum_sampled_rss_mib": max(
            memory_samples
        ),

        "individual_latencies_ms": latencies
    }


# =========================================================
# IMPACT VALIDATION
# =========================================================

def validate_impact(
    result,
    changed_id,
    direct_ids,
    indirect_ids
):

    return (
        result["changed_memory_id"]
        == changed_id

        and set(
            result["direct_dependents"]
        ) == set(direct_ids)

        and set(
            result["indirect_dependents"]
        ) == set(indirect_ids)

        and result["total_affected"]
        == len(
            set(direct_ids)
            | set(indirect_ids)
        )

        and result["review_required"]
        == bool(
            direct_ids or indirect_ids
        )
    )


# =========================================================
# CYCLE DETECTION
# =========================================================

def attempt_cycle(root, leaf):

    try:

        add_dependency(
            root,
            leaf,
            "Invalid circular dependency"
        )

    except ValueError as error:

        return {
            "rejected": True,

            "reason": str(error)
        }

    return {
        "rejected": False,

        "reason": None
    }


# =========================================================
# BENCHMARK GRAPH TOPOLOGY
# =========================================================

def benchmark_topology(
    size,
    topology,
    runs
):

    corpus = generate_corpus(size)

    results = []

    print(
        f"\n===== {topology.upper()} GRAPH "
        f"| {size} MEMORIES =====",
        flush=True
    )

    with evaluation_database(corpus):

        memories = get_valid_memories(
            as_of="2026-12-05",
            context="production"
        )

        memories.sort(
            key=lambda row: row["subject"]
        )

        memory_ids = [
            memory["id"]
            for memory in memories
        ]

        if len(memory_ids) != size:

            raise RuntimeError(
                "Unexpected memory count."
            )

        root = memory_ids[0]

        leaf = memory_ids[-1]

        edges = generate_edges(
            memory_ids,
            topology
        )

        seed_dependencies(edges)

        expected_edges = set(edges)

        graph = build_dependency_graph()

        if set(graph.edges()) != expected_edges:

            raise RuntimeError(
                "Dependency seeding failed."
            )

        if not nx.is_directed_acyclic_graph(
            graph
        ):

            raise RuntimeError(
                "Benchmark graph contains a cycle."
            )

        chain_length = (
            nx.dag_longest_path_length(graph)
        )

        if topology == "chain":

            direct_ids = memory_ids[1:2]

            indirect_ids = memory_ids[2:]

        else:

            direct_ids = memory_ids[1:]

            indirect_ids = []

        # 1. Retrieve dependency records.

        results.append(
            benchmark_operation(
                "dependency_read",

                get_dependencies,

                lambda rows: (
                    len(rows) == len(edges)

                    and {
                        (
                            row["dependent_memory_id"],
                            row["required_memory_id"]
                        )

                        for row in rows
                    } == expected_edges
                ),

                runs
            )
        )

        # 2. Build the dependency graph.

        results.append(
            benchmark_operation(
                "graph_construction",

                build_dependency_graph,

                lambda value: (
                    value.number_of_nodes()
                    == size

                    and set(value.edges())
                    == expected_edges
                ),

                runs
            )
        )

        # 3. Analyze the maximum-impact memory.

        results.append(
            benchmark_operation(
                "root_impact_analysis",

                lambda: analyze_impact(root),

                lambda result: validate_impact(
                    result,
                    root,
                    direct_ids,
                    indirect_ids
                ),

                runs
            )
        )

        # 4. Analyze a memory without dependents.

        results.append(
            benchmark_operation(
                "leaf_impact_analysis",

                lambda: analyze_impact(leaf),

                lambda result: validate_impact(
                    result,
                    leaf,
                    [],
                    []
                ),

                runs
            )
        )

        # 5. Reject a circular dependency.

        def valid_cycle_rejection(result):

            return (
                result["rejected"]

                and "circular" in (
                    result["reason"] or ""
                ).lower()

                and set(
                    build_dependency_graph().edges()
                ) == expected_edges
            )

        results.append(
            benchmark_operation(
                "cycle_rejection",

                lambda: attempt_cycle(
                    root,
                    leaf
                ),

                valid_cycle_rejection,

                runs
            )
        )

        # 6. Measure valid dependency registration.
        # Remove one existing edge before each measurement.

        dependent, required = edges[-1]

        def prepare_registration():

            delete_dependency(
                dependent,
                required
            )

        def register_dependency():

            return add_dependency(
                dependent,
                required,
                "Benchmark registration"
            )

        def validate_registration(result):

            return (
                isinstance(result, int)

                and result > 0

                and set(
                    build_dependency_graph().edges()
                ) == expected_edges
            )

        results.append(
            benchmark_operation(
                "dependency_registration",

                register_dependency,

                validate_registration,

                runs,

                prepare=prepare_registration
            )
        )

        # Final graph integrity verification.

        final_graph = build_dependency_graph()

        if (
            set(final_graph.edges())
            != expected_edges

            or not nx.is_directed_acyclic_graph(
                final_graph
            )
        ):

            raise RuntimeError(
                "Final dependency integrity check failed."
            )

    total_operations = sum(
        result["measured_runs"]
        for result in results
    )

    correct_operations = sum(
        result["correct_runs"]
        for result in results
    )

    for result in results:

        print(
            f"{result['operation']:<30}"
            f"{result['latency']['average_ms']:>12.4f} ms"
            f" | Accuracy: "
            f"{result['accuracy']:.2%}",
            flush=True
        )

    return {
        "dataset_size": size,

        "topology": topology,

        "dependency_count": len(edges),

        "longest_chain": chain_length,

        "direct_dependents": len(
            direct_ids
        ),

        "indirect_dependents": len(
            indirect_ids
        ),

        "total_operations": total_operations,

        "correct_operations": correct_operations,

        "accuracy": (
            correct_operations
            / total_operations
        ),

        "experiments": results
    }


# =========================================================
# REPORTING
# =========================================================

def print_summary(results):

    print(
        "\n===== DEPENDENCY SCALABILITY SUMMARY ====="
    )

    print(
        f"{'Nodes':>7}"
        f"{'Graph':>9}"
        f"{'Edges':>8}"
        f"{'Build ms':>12}"
        f"{'Impact ms':>12}"
        f"{'Cycle ms':>12}"
        f"{'Add ms':>12}"
    )

    for result in results:

        operations = {
            item["operation"]: item
            for item in result["experiments"]
        }

        def average(name):

            return operations[
                name
            ]["latency"]["average_ms"]

        print(
            f"{result['dataset_size']:>7}"
            f"{result['topology']:>9}"
            f"{result['dependency_count']:>8}"
            f"{average('graph_construction'):>12.3f}"
            f"{average('root_impact_analysis'):>12.3f}"
            f"{average('cycle_rejection'):>12.3f}"
            f"{average('dependency_registration'):>12.3f}"
        )


def save_report(report):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_file = OUTPUT_FILE.with_suffix(
        ".json.tmp"
    )

    temporary_file.write_text(
        json.dumps(
            report,
            indent=4,
            allow_nan=False
        ),

        encoding="utf-8"
    )

    temporary_file.replace(
        OUTPUT_FILE
    )

    return OUTPUT_FILE


# =========================================================
# MAIN BENCHMARK
# =========================================================

def run_benchmark(sizes, runs):

    system = get_system_information()

    results = []

    errors = []

    print(
        "\n===== CHRONOMESH DEPENDENCY BENCHMARK ====="
    )

    print("Processor:", system["processor"])

    print("Dataset sizes:", sizes)

    print("Measured runs:", runs)

    for size in sizes:

        for topology in [
            "chain",
            "star"
        ]:

            try:

                result = benchmark_topology(
                    size,
                    topology,
                    runs
                )

                results.append(result)

            except Exception as error:

                errors.append({
                    "dataset_size": size,

                    "topology": topology,

                    "error": str(error)
                })

                print(
                    "Benchmark failed:",
                    error,
                    flush=True
                )

    total = sum(
        result["total_operations"]
        for result in results
    )

    correct = sum(
        result["correct_operations"]
        for result in results
    )

    report = {
        "benchmark": (
            "chronomesh_dependency_scalability"
        ),

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "system": system,

        "methodology": {
            "dataset_sizes": sizes,

            "topologies": [
                "chain",
                "star"
            ],

            "measured_runs": runs,

            "warmup_runs": WARMUP_RUNS,

            "temporary_database": True,

            "synthetic_dataset": True,

            "bulk_seeding_excluded": True,

            "validation_excluded_from_latency": True,

            "percentile_method": "nearest_rank",

            "memory_measurement": (
                "Sampled process RSS in MiB"
            )
        },

        "total_operations": total,

        "correct_operations": correct,

        "accuracy": (
            correct / total
            if total else None
        ),

        "results": results,

        "errors": errors
    }

    print_summary(results)

    output = save_report(report)

    print(
        "\n===== FINAL BENCHMARK STATUS ====="
    )

    print(
        "Completed graph experiments:",
        len(results)
    )

    print(
        "Failed graph experiments:",
        len(errors)
    )

    print(
        "Total measured operations:",
        total
    )

    print(
        "Correct operations:",
        correct
    )

    print(
        "Incorrect operations:",
        total - correct
    )

    if total:

        print(
            "Overall accuracy:",
            f"{correct / total:.2%}"
        )

    print("Report:", output)

    return report


# =========================================================
# ENTRY POINT
# =========================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "ChronoMesh dependency scalability benchmark"
        )
    )

    parser.add_argument(
        "--sizes",

        nargs="+",

        type=int,

        default=DATASET_SIZES
    )

    parser.add_argument(
        "--runs",

        type=int,

        default=BENCHMARK_RUNS
    )

    args = parser.parse_args()

    if args.runs <= 0:

        parser.error(
            "Runs must be positive."
        )

    if any(
        size < 2
        for size in args.sizes
    ):

        parser.error(
            "Graph sizes must be at least two."
        )

    report = run_benchmark(
        args.sizes,
        args.runs
    )

    if (
        report["errors"]

        or report["accuracy"] != 1.0
    ):

        raise SystemExit(1)
