
import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import psutil

from core.temporal import (
    get_valid_memories,
    get_memory_history,
    get_conflicting_memories
)

from evaluation.retrieval_setup import (
    evaluation_database
)

from benchmarks.benchmark_models import (
    summarize_latencies,
    get_system_information
)


# =========================================================
# SECTION 1: CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"

OUTPUT_FILE = (
    RESULTS_DIR / "temporal_benchmark_results.json"
)

DATASET_SIZES = [
    100,
    500,
    1000,
    5000,
    10000
]

BENCHMARK_RUNS = 30

WARMUP_RUNS = 3

CURRENT_DATE = "2026-12-05"

HISTORICAL_DATE = "2026-09-15"

PROCESS = psutil.Process()


# =========================================================
# SECTION 2: MEMORY MONITORING
# =========================================================

def get_memory_mib():

    return (
        PROCESS.memory_info().rss
        / (1024 ** 2)
    )


# =========================================================
# SECTION 3: SYNTHETIC TEMPORAL DATASET
# =========================================================

def generate_temporal_corpus(size):
    """Generate historical, active and conflicting facts."""

    if size <= 0 or size % 5 != 0:

        raise ValueError(
            "Dataset size must be a positive "
            "multiple of five."
        )

    corpus = []

    entity_count = size // 5

    def add_record(
        subject,
        value,
        context,
        status,
        valid_from,
        valid_to,
        confidence
    ):

        corpus.append({
            "id": f"T{len(corpus) + 1:06d}",

            "subject": subject,

            "predicate": "python version",

            "object": value,

            "content": (
                f"{subject} uses Python {value} "
                f"in {context}."
            ),

            "context": context,

            "status": status,

            "valid_from": valid_from,

            "valid_to": valid_to,

            "confidence": confidence,

            "source": "Synthetic temporal benchmark"
        })

    for index in range(
        1,
        entity_count + 1
    ):

        subject = f"Server Node{index:05d}"

        # Historical production knowledge.

        add_record(
            subject,
            "3.10",
            "production",
            "historical",
            "2026-01-01",
            "2026-10-01",
            0.90
        )

        # Current production knowledge.

        add_record(
            subject,
            "3.12",
            "production",
            "active",
            "2026-10-01",
            None,
            0.95
        )

        # Historical testing knowledge.

        add_record(
            subject,
            "3.11",
            "testing",
            "historical",
            "2026-01-01",
            "2026-11-01",
            0.90
        )

        # Current testing knowledge.

        add_record(
            subject,
            "3.13",
            "testing",
            "active",
            "2026-11-01",
            None,
            0.95
        )

        # Disputed knowledge.

        add_record(
            subject,
            "3.14",
            "production",
            "conflicting",
            "2026-12-01",
            None,
            0.60
        )

    return corpus


# =========================================================
# SECTION 4: TIMING UTILITIES
# =========================================================

def time_operation(
    function,
    *args,
    **kwargs
):

    start = perf_counter()

    result = function(
        *args,
        **kwargs
    )

    elapsed = (
        perf_counter() - start
    ) * 1000

    return result, elapsed


# =========================================================
# SECTION 5: RESULT VALIDATION
# =========================================================

def validate_records(
    records,
    expected_count,
    expected_value=None,
    expected_context=None,
    expected_status=None,
    expected_subject=None
):

    if len(records) != expected_count:

        return False

    for record in records:

        if (
            expected_value is not None
            and str(record["object"])
            != expected_value
        ):

            return False

        if (
            expected_context is not None
            and record["context"]
            != expected_context
        ):

            return False

        if (
            expected_status is not None
            and record["status"]
            != expected_status
        ):

            return False

        if (
            expected_subject is not None
            and record["subject"]
            != expected_subject
        ):

            return False

    return True


# =========================================================
# SECTION 6: BENCHMARK EXPERIMENTS
# =========================================================

def build_experiments(entity_count):

    target = (
        f"Server Node{entity_count:05d}"
    )

    return [

        {
            "name": "current_all_contexts",

            "operation": lambda: get_valid_memories(
                as_of=CURRENT_DATE
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    entity_count * 2,
                    expected_status="active"
                )
                and all(
                    (
                        row["context"],
                        str(row["object"])
                    ) in {
                        ("production", "3.12"),
                        ("testing", "3.13")
                    }
                    for row in rows
                )
            )
        },

        {
            "name": "historical_production",

            "operation": lambda: get_valid_memories(
                as_of=HISTORICAL_DATE,
                context="production"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    entity_count,
                    expected_value="3.10",
                    expected_context="production",
                    expected_status="historical"
                )
            )
        },

        {
            "name": "current_production",

            "operation": lambda: get_valid_memories(
                as_of=CURRENT_DATE,
                context="production"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    entity_count,
                    expected_value="3.12",
                    expected_context="production",
                    expected_status="active"
                )
            )
        },

        {
            "name": "current_testing",

            "operation": lambda: get_valid_memories(
                as_of=CURRENT_DATE,
                context="testing"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    entity_count,
                    expected_value="3.13",
                    expected_context="testing",
                    expected_status="active"
                )
            )
        },

        {
            "name": "entity_specific_current",

            "operation": lambda: get_valid_memories(
                as_of=CURRENT_DATE,
                context="production",
                subject=target,
                predicate="python version"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    1,
                    expected_value="3.12",
                    expected_context="production",
                    expected_status="active",
                    expected_subject=target
                )
            )
        },

        {
            "name": "entity_specific_historical",

            "operation": lambda: get_valid_memories(
                as_of=HISTORICAL_DATE,
                context="production",
                subject=target,
                predicate="python version"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    1,
                    expected_value="3.10",
                    expected_status="historical",
                    expected_subject=target
                )
            )
        },

        {
            "name": "entity_history",

            "operation": lambda: get_memory_history(
                subject=target,
                predicate="python version",
                context="production"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    3,
                    expected_subject=target,
                    expected_context="production"
                )
                and {
                    (
                        str(row["object"]),
                        row["status"]
                    )
                    for row in rows
                } == {
                    ("3.10", "historical"),
                    ("3.12", "active"),
                    ("3.14", "conflicting")
                }
            )
        },

        {
            "name": "conflicting_memories",

            "operation": lambda: (
                get_conflicting_memories(
                    context="production"
                )
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    entity_count,
                    expected_value="3.14",
                    expected_context="production",
                    expected_status="conflicting"
                )
            )
        },

        {
            "name": "unknown_entity",

            "operation": lambda: get_valid_memories(
                as_of=CURRENT_DATE,
                subject="Server Unregistered"
            ),

            "validator": lambda rows: rows == []
        },

        {
            "name": "before_first_memory",

            "operation": lambda: get_valid_memories(
                as_of="2025-01-01"
            ),

            "validator": lambda rows: rows == []
        },

        {
            "name": "transition_date",

            "operation": lambda: get_valid_memories(
                as_of="2026-10-01",
                subject=target,
                context="production"
            ),

            "validator": lambda rows: (
                validate_records(
                    rows,
                    1,
                    expected_value="3.12",
                    expected_status="active",
                    expected_subject=target
                )
            )
        }
    ]


# =========================================================
# SECTION 7: EXECUTE INDIVIDUAL EXPERIMENT
# =========================================================

def benchmark_experiment(
    experiment,
    runs
):

    operation = experiment["operation"]

    validator = experiment["validator"]

    # Warm-up operations are excluded from timing.

    for _ in range(WARMUP_RUNS):

        records = operation()

        if not validator(records):

            raise RuntimeError(
                "Warm-up validation failed: "
                + experiment["name"]
            )

    latencies = []

    returned_counts = []

    memory_samples = []

    correct = 0

    for _ in range(runs):

        records, latency = time_operation(
            operation
        )

        latencies.append(latency)

        returned_counts.append(
            len(records)
        )

        correct += int(
            validator(records)
        )

        memory_samples.append(
            get_memory_mib()
        )

    return {
        "operation": experiment["name"],

        "measured_runs": runs,

        "correct_runs": correct,

        "accuracy": correct / runs,

        "returned_record_counts": (
            returned_counts
        ),

        "latency": summarize_latencies(
            latencies
        ),

        "maximum_sampled_rss_mib": max(
            memory_samples
        ),

        "individual_latencies_ms": latencies
    }


# =========================================================
# SECTION 8: BENCHMARK EACH DATASET
# =========================================================

def benchmark_dataset(
    size,
    runs
):

    corpus = generate_temporal_corpus(
        size
    )

    entity_count = size // 5

    experiments = build_experiments(
        entity_count
    )

    results = []

    print(
        f"\n===== DATASET SIZE: {size} =====",
        flush=True
    )

    print("Entities:", entity_count)

    print("Experiments:", len(experiments))

    memory_before = get_memory_mib()

    # Use an isolated temporary database.

    with evaluation_database(corpus):

        for experiment in experiments:

            result = benchmark_experiment(
                experiment,
                runs
            )

            results.append(result)

            print(
                f"{result['operation']:<30}"
                f"{result['latency']['average_ms']:>12.4f} ms"
                f" | Accuracy: "
                f"{result['accuracy']:.2%}",
                flush=True
            )

    memory_after = get_memory_mib()

    correct_operations = sum(
        item["correct_runs"]
        for item in results
    )

    total_operations = sum(
        item["measured_runs"]
        for item in results
    )

    return {
        "dataset_size": size,

        "entity_count": entity_count,

        "experiment_count": len(results),

        "total_operations": total_operations,

        "correct_operations": correct_operations,

        "accuracy": (
            correct_operations
            / total_operations
        ),

        "memory_before_mib": memory_before,

        "memory_after_mib": memory_after,

        "experiments": results
    }


# =========================================================
# SECTION 9: REPORT GENERATION
# =========================================================

def save_report(report):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_file = (
        OUTPUT_FILE.with_suffix(".json.tmp")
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


def print_summary(results):

    print(
        "\n===== TEMPORAL SCALABILITY SUMMARY ====="
    )

    print(
        f"{'Records':>8}"
        f"{'Current ms':>14}"
        f"{'Historical ms':>16}"
        f"{'Entity ms':>12}"
        f"{'History ms':>13}"
        f"{'Accuracy':>12}"
    )

    for result in results:

        operations = {
            item["operation"]: item
            for item in result["experiments"]
        }

        current = operations[
            "current_production"
        ]["latency"]["average_ms"]

        historical = operations[
            "historical_production"
        ]["latency"]["average_ms"]

        entity = operations[
            "entity_specific_current"
        ]["latency"]["average_ms"]

        history = operations[
            "entity_history"
        ]["latency"]["average_ms"]

        print(
            f"{result['dataset_size']:>8}"
            f"{current:>14.4f}"
            f"{historical:>16.4f}"
            f"{entity:>12.4f}"
            f"{history:>13.4f}"
            f"{result['accuracy']:>12.2%}"
        )


# =========================================================
# SECTION 10: MAIN BENCHMARK
# =========================================================

def run_benchmark(
    sizes,
    runs
):

    system = get_system_information()

    print(
        "\n===== CHRONOMESH TEMPORAL BENCHMARK ====="
    )

    print("Processor:", system["processor"])

    print("Dataset sizes:", sizes)

    print("Runs per experiment:", runs)

    results = []

    errors = []

    for size in sizes:

        try:

            result = benchmark_dataset(
                size,
                runs
            )

            results.append(result)

        except Exception as error:

            errors.append({
                "dataset_size": size,

                "error": str(error)
            })

            print(
                "Benchmark failed:",
                error,
                flush=True
            )

            break

    total_operations = sum(
        item["total_operations"]
        for item in results
    )

    correct_operations = sum(
        item["correct_operations"]
        for item in results
    )

    report = {
        "benchmark": (
            "chronomesh_temporal_scalability"
        ),

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "system": system,

        "methodology": {
            "dataset_sizes": sizes,

            "runs_per_experiment": runs,

            "warmup_runs": WARMUP_RUNS,

            "temporary_database": True,

            "synthetic_dataset": True,

            "current_date": CURRENT_DATE,

            "historical_date": HISTORICAL_DATE,

            "neural_inference": False,

            "percentile_method": "nearest_rank"
        },

        "total_operations": total_operations,

        "correct_operations": correct_operations,

        "accuracy": (
            correct_operations / total_operations
            if total_operations else None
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
        "Completed dataset sizes:",
        len(results)
    )

    print(
        "Failed dataset sizes:",
        len(errors)
    )

    print(
        "Total measured operations:",
        total_operations
    )

    print(
        "Correct operations:",
        correct_operations
    )

    print(
        "Incorrect operations:",
        total_operations - correct_operations
    )

    if report["accuracy"] is not None:

        print(
            "Overall accuracy:",
            f"{report['accuracy']:.2%}"
        )

    print("Report:", output)

    return report


# =========================================================
# SECTION 11: ENTRY POINT
# =========================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "ChronoMesh temporal scalability benchmark"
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
            "--runs must be positive."
        )

    if any(
        size <= 0 or size % 5 != 0
        for size in args.sizes
    ):

        parser.error(
            "Dataset sizes must be "
            "positive multiples of five."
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
