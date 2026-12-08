
import json
import argparse

from pathlib import Path
from datetime import datetime, timezone
from time import perf_counter

import psutil

from core import retrieval

from core.embeddings import (
    get_model,
    generate_embedding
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
# SECTION 1: CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"

OUTPUT_FILE = (
    RESULTS_DIR / "retrieval_benchmark_results.json"
)

DATASET_SIZES = [
    10,
    50,
    100,
    250,
    500,
    1000
]

BENCHMARK_RUNS = 5

WARMUP_RUNS = 1

AS_OF = "2026-12-05"

CONTEXT = "production"

PROCESS = psutil.Process()


# =========================================================
# SECTION 2: RESOURCE MONITORING
# =========================================================

def get_memory_mib():

    return (
        PROCESS.memory_info().rss
        / (1024 ** 2)
    )


# =========================================================
# SECTION 3: SYNTHETIC DATASET GENERATION
# =========================================================

def generate_corpus(size):

    if size <= 0:

        raise ValueError(
            "Dataset size must be positive."
        )

    corpus = []

    python_versions = [
        "3.9",
        "3.10",
        "3.11",
        "3.12",
        "3.13"
    ]

    for index in range(1, size + 1):

        subject = f"Server Node{index:04d}"

        version = python_versions[
            (index - 1) % len(python_versions)
        ]

        memory = {
            "id": f"B{index:04d}",

            "subject": subject,

            "predicate": "python version",

            "object": version,

            "content": (
                f"{subject} uses Python {version}."
            ),

            "confidence": (
                0.85 + (index % 10) / 100
            ),

            "context": CONTEXT,

            "status": "active",

            "valid_from": "2026-10-01",

            "valid_to": None,

            "source": (
                "Synthetic performance benchmark"
            )
        }

        corpus.append(memory)

    return corpus


def generate_queries(corpus, runs):

    queries = []

    size = len(corpus)

    for index in range(runs):

        position = (
            index * (size - 1)
            // max(1, runs - 1)
        )

        memory = corpus[position]

        queries.append({
            "query": (
                "Which Python version does "
                f"{memory['subject']} use?"
            ),

            "expected_subject": memory["subject"],

            "expected_object": memory["object"]
        })

    return queries


# =========================================================
# SECTION 4: TIMING HELPERS
# =========================================================

def time_operation(function, *args, **kwargs):

    start = perf_counter()

    result = function(*args, **kwargs)

    elapsed = (
        perf_counter() - start
    ) * 1000

    return result, elapsed


def run_search(query):

    return retrieval.semantic_search(
        query=query,

        top_k=5,

        as_of=AS_OF,

        context=CONTEXT,

        min_similarity=0.30
    )


# =========================================================
# SECTION 5: DATASET BENCHMARK
# =========================================================

def benchmark_dataset(size, runs):

    corpus = generate_corpus(size)

    queries = generate_queries(
        corpus,
        runs
    )

    latencies = []

    abstention_latencies = []

    database_latencies = []

    individual_results = []

    memory_samples = []

    correct = 0

    abstention_correct = 0

    embedding_calls = 0

    original_embedding = (
        retrieval.generate_embedding
    )

    def counted_embedding(text):

        nonlocal embedding_calls

        embedding_calls += 1

        return original_embedding(text)

    print(
        f"\n===== DATASET SIZE: {size} =====",
        flush=True
    )

    with evaluation_database(corpus):

        valid_memories = get_valid_memories(
            as_of=AS_OF,
            context=CONTEXT
        )

        if len(valid_memories) != size:

            raise RuntimeError(
                f"Expected {size} memories, "
                f"found {len(valid_memories)}."
            )

        print(
            "Verified candidate records:",
            len(valid_memories)
        )

        memory_before = get_memory_mib()

        memory_samples.append(
            memory_before
        )

        # Warm-up search, excluded from measured latency.

        for _ in range(WARMUP_RUNS):

            run_search(
                queries[0]["query"]
            )

        retrieval.generate_embedding = (
            counted_embedding
        )

        try:

            # Measure actual end-to-end retrieval.

            for index, case in enumerate(
                queries,
                start=1
            ):

                embedding_calls = 0

                results, latency = time_operation(
                    run_search,
                    case["query"]
                )

                latencies.append(latency)

                hit = bool(results) and (
                    results[0]["subject"]
                    == case["expected_subject"]

                    and str(results[0]["object"])
                    == str(case["expected_object"])
                )

                correct += int(hit)

                sampled_memory = get_memory_mib()

                memory_samples.append(
                    sampled_memory
                )

                individual_results.append({
                    "query": case["query"],

                    "expected_subject": (
                        case["expected_subject"]
                    ),

                    "expected_object": (
                        case["expected_object"]
                    ),

                    "retrieved_subject": (
                        results[0]["subject"]
                        if results else None
                    ),

                    "retrieved_object": (
                        results[0]["object"]
                        if results else None
                    ),

                    "hit_at_1": hit,

                    "latency_ms": latency,

                    "embedding_calls": (
                        embedding_calls
                    ),

                    "process_rss_mib": (
                        sampled_memory
                    )
                })

                print(
                    f"[{index}/{runs}] "
                    f"{latency:.2f} ms | "
                    f"Embeddings: {embedding_calls} | "
                    f"Correct: {hit}",
                    flush=True
                )

            # Measure early abstention for unknown entities.

            abstention_embedding_calls = []

            for index in range(runs):

                embedding_calls = 0

                query = (
                    "Which Python version does "
                    f"Server Unregistered{index} use?"
                )

                results, latency = time_operation(
                    run_search,
                    query
                )

                abstention_latencies.append(
                    latency
                )

                abstention_correct += int(
                    results == []
                )

                abstention_embedding_calls.append(
                    embedding_calls
                )

                memory_samples.append(
                    get_memory_mib()
                )

            # Measure database retrieval separately.

            for _ in range(runs):

                records, latency = time_operation(
                    get_valid_memories,

                    as_of=AS_OF,

                    context=CONTEXT
                )

                if len(records) != size:

                    raise RuntimeError(
                        "Unexpected candidate count."
                    )

                database_latencies.append(
                    latency
                )

        finally:

            retrieval.generate_embedding = (
                original_embedding
            )

        memory_after = get_memory_mib()

        memory_samples.append(
            memory_after
        )

    result = {
        "dataset_size": size,

        "measured_queries": runs,

        "warmup_queries": WARMUP_RUNS,

        "hit_at_1": correct / runs,

        "correct_queries": correct,

        "retrieval_latency": (
            summarize_latencies(latencies)
        ),

        "database_latency": (
            summarize_latencies(
                database_latencies
            )
        ),

        "abstention": {
            "accuracy": (
                abstention_correct / runs
            ),

            "correct_queries": (
                abstention_correct
            ),

            "latency": summarize_latencies(
                abstention_latencies
            ),

            "embedding_calls": (
                abstention_embedding_calls
            )
        },

        "memory": {
            "before_warmup_mib": (
                memory_before
            ),

            "after_benchmark_mib": (
                memory_after
            ),

            "maximum_sampled_rss_mib": max(
                memory_samples
            )
        },

        "average_embedding_calls": (
            sum(
                case["embedding_calls"]
                for case in individual_results
            ) / runs
        ),

        "individual_results": (
            individual_results
        )
    }

    print(
        "Average retrieval:",
        f"{result['retrieval_latency']['average_ms']:.2f} ms"
    )

    print(
        "Hit@1:",
        f"{result['hit_at_1']:.2%}"
    )

    print(
        "Abstention accuracy:",
        f"{result['abstention']['accuracy']:.2%}"
    )

    return result


# =========================================================
# SECTION 6: REPORT GENERATION
# =========================================================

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


def print_summary(results):

    print(
        "\n===== RETRIEVAL SCALABILITY SUMMARY ====="
    )

    print(
        f"{'Records':>8}"
        f"{'Avg ms':>12}"
        f"{'P95 ms':>12}"
        f"{'Hit@1':>10}"
        f"{'Embeds':>10}"
        f"{'RSS MiB':>12}"
    )

    for result in results:

        latency = result["retrieval_latency"]

        print(
            f"{result['dataset_size']:>8}"
            f"{latency['average_ms']:>12.2f}"
            f"{latency['p95_ms']:>12.2f}"
            f"{result['hit_at_1']:>10.2%}"
            f"{result['average_embedding_calls']:>10.0f}"
            f"{result['memory']['maximum_sampled_rss_mib']:>12.2f}"
        )

    print(
        "\n===== UNKNOWN ENTITY ABSTENTION ====="
    )

    print(
        f"{'Records':>8}"
        f"{'Avg ms':>12}"
        f"{'Accuracy':>12}"
        f"{'Embeddings':>14}"
    )

    for result in results:

        abstention = result["abstention"]

        print(
            f"{result['dataset_size']:>8}"
            f"{abstention['latency']['average_ms']:>12.4f}"
            f"{abstention['accuracy']:>12.2%}"
            f"{sum(abstention['embedding_calls']):>14}"
        )

    print(
        "\n===== DATABASE RETRIEVAL ====="
    )

    for result in results:

        latency = result["database_latency"]

        print(
            f"{result['dataset_size']:>5} records | "
            f"Average: "
            f"{latency['average_ms']:.4f} ms"
        )


# =========================================================
# SECTION 7: MAIN BENCHMARK
# =========================================================

def run_benchmark(sizes, runs):

    system = get_system_information()

    print(
        "\n===== CHRONOMESH RETRIEVAL BENCHMARK ====="
    )

    print("Processor:", system["processor"])

    print("RAM:", system["total_ram_gib"], "GiB")

    print("Dataset sizes:", sizes)

    print("Measured queries per size:", runs)

    print(
        "\nLoading embedding model...",
        flush=True
    )

    _, model_loading_ms = time_operation(
        get_model
    )

    generate_embedding(
        "ChronoMesh benchmark initialization."
    )

    print(
        "Model initialization:",
        f"{model_loading_ms:.2f} ms"
    )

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

    report = {
        "benchmark": (
            "chronomesh_retrieval_scalability"
        ),

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "system": system,

        "model_loading_ms": model_loading_ms,

        "methodology": {
            "dataset_sizes": sizes,

            "measured_queries_per_size": runs,

            "warmup_queries_per_size": (
                WARMUP_RUNS
            ),

            "temporary_database": True,

            "top_k": 5,

            "min_similarity": 0.30,

            "as_of": AS_OF,

            "context": CONTEXT,

            "synthetic_dataset": True,

            "memory_measurement": (
                "Sampled process RSS in MiB"
            ),

            "percentile_method": (
                "nearest_rank"
            )
        },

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
        "Report:",
        output
    )

    return report


# =========================================================
# SECTION 8: ENTRY POINT
# =========================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "ChronoMesh retrieval scalability benchmark"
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

    if any(size <= 0 for size in args.sizes):

        parser.error(
            "Dataset sizes must be positive."
        )

    report = run_benchmark(
        args.sizes,
        args.runs
    )

    if report["errors"]:

        raise SystemExit(1)
