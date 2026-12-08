
from collections import Counter
from statistics import mean
from time import perf_counter

from core.retrieval import semantic_search
from core.embeddings import MODEL_NAME

from evaluation.dataset_loader import (
    load_dataset,
    save_results
)

from evaluation.retrieval_setup import (
    evaluation_database,
    map_result_ids,
    serialize_results
)

from evaluation.metrics import (
    hit_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    summarize_latency
)


REFERENCE_DATE = "2026-12-05"

TOP_K = 5

MIN_SIMILARITY = 0.30


# =========================================================
# SECTION 1: SELECT SEMANTIC QUERIES
# =========================================================

def get_semantic_cases(dataset):

    cases = [
        case
        for case in dataset["retrieval_queries"]
        if case.get("group") == "semantic"
    ]

    if not cases:

        raise ValueError(
            "No semantic retrieval cases found. "
            "Inspect dataset group labels."
        )

    return cases


# =========================================================
# SECTION 2: EVALUATE INDIVIDUAL QUERY
# =========================================================

def evaluate_case(case, mapping):

    expected_ids = case[
        "expected_memory_ids"
    ]

    retrieved_ids = []

    retrieved_memories = []

    error = None

    start = perf_counter()

    try:

        # Do not supply gold-standard subject
        # or predicate labels to semantic search.
        results = semantic_search(

            query=case["query"],

            top_k=TOP_K,

            as_of=(
                case.get("as_of")
                or REFERENCE_DATE
            ),

            context=case.get("context"),

            min_similarity=MIN_SIMILARITY
        )

        retrieved_ids = map_result_ids(
            results,
            mapping
        )

        retrieved_memories = serialize_results(
            results,
            mapping
        )

    except Exception as exception:

        error = str(exception)

    latency = (
        perf_counter() - start
    ) * 1000

    has_expected_answer = bool(
        expected_ids
    )

    metrics = {}

    for k in [1, 3, 5]:

        metrics[f"hit_at_{k}"] = (
            hit_at_k(
                expected_ids,
                retrieved_ids,
                k
            )
        )

        metrics[f"precision_at_{k}"] = (
            precision_at_k(
                expected_ids,
                retrieved_ids,
                k
            )
            if has_expected_answer
            else None
        )

        metrics[f"recall_at_{k}"] = (
            recall_at_k(
                expected_ids,
                retrieved_ids,
                k
            )
        )

    abstention_correct = (
        not retrieved_ids
        and error is None
        if not has_expected_answer
        else None
    )

    return {

        "id": case["id"],

        "query": case["query"],

        "context": case.get("context"),

        "as_of": (
            case.get("as_of")
            or REFERENCE_DATE
        ),

        "expected_memory_ids": expected_ids,

        "retrieved_memory_ids": retrieved_ids,

        "retrieved_memories": (
            retrieved_memories
        ),

        "reciprocal_rank": reciprocal_rank(
            expected_ids,
            retrieved_ids
        ),

        "has_expected_answer": (
            has_expected_answer
        ),

        "abstention_correct": (
            abstention_correct
        ),

        "latency_ms": latency,

        "error": error,

        **metrics
    }


# =========================================================
# SECTION 3: AGGREGATE METRICS
# =========================================================

def average_metric(results, name):

    values = [
        result[name]
        for result in results
        if result[name] is not None
    ]

    return mean(values) if values else None


def summarize_results(results):

    answerable = [
        result
        for result in results
        if result["has_expected_answer"]
    ]

    unanswerable = [
        result
        for result in results
        if not result["has_expected_answer"]
    ]

    ranking_modes = Counter(

        result["retrieved_memories"][0][
            "ranking_mode"
        ]

        if result["retrieved_memories"]

        else (
            "ERROR"
            if result["error"] is not None
            else "NO_RESULTS"
        )

        for result in results
    )

    summary = {

        "total_cases": len(results),

        "answerable_cases": len(answerable),

        "unanswerable_cases": len(
            unanswerable
        ),

        "runtime_errors": sum(
            result["error"] is not None
            for result in results
        ),

        "mrr_at_5": average_metric(
            answerable,
            "reciprocal_rank"
        ),

        "abstention_accuracy": (
            average_metric(
                unanswerable,
                "abstention_correct"
            )
        ),

        "ranking_mode_distribution": dict(
            ranking_modes
        ),

        "latency": summarize_latency([
            result["latency_ms"]
            for result in results
        ])
    }

    for k in [1, 3, 5]:

        for metric in [
            "hit",
            "precision",
            "recall"
        ]:

            name = f"{metric}_at_{k}"

            summary[name] = average_metric(
                answerable,
                name
            )

    return summary


# =========================================================
# SECTION 4: FAILURE ANALYSIS
# =========================================================

def is_failure(result):

    if result["error"] is not None:

        return True

    if result["has_expected_answer"]:

        return result["hit_at_1"] != 1.0

    return not result["abstention_correct"]


# =========================================================
# SECTION 5: TERMINAL REPORT
# =========================================================

def format_metric(value):

    if value is None:

        return "N/A"

    return f"{value:.2%}"


def print_summary(summary):

    print(
        "\n===== SEMANTIC RETRIEVAL RESULTS ====="
    )

    print(
        "Total cases:",
        summary["total_cases"]
    )

    print(
        "Answerable cases:",
        summary["answerable_cases"]
    )

    print(
        "Runtime errors:",
        summary["runtime_errors"]
    )

    for k in [1, 3, 5]:

        print(
            f"Hit@{k}:",
            format_metric(
                summary[f"hit_at_{k}"]
            )
        )

        print(
            f"Precision@{k}:",
            format_metric(
                summary[f"precision_at_{k}"]
            )
        )

        print(
            f"Recall@{k}:",
            format_metric(
                summary[f"recall_at_{k}"]
            )
        )

    mrr = summary["mrr_at_5"]

    print(
        "MRR@5:",
        f"{mrr:.4f}"
        if mrr is not None
        else "N/A"
    )

    print(
        "Abstention accuracy:",
        format_metric(
            summary["abstention_accuracy"]
        )
    )

    print(
        "Ranking modes:",
        summary["ranking_mode_distribution"]
    )

    print(
        "Average latency:",
        f"{summary['latency']['average_ms']:.2f} ms"
    )

    print(
        "Median latency:",
        f"{summary['latency']['median_ms']:.2f} ms"
    )

    print(
        "P95 latency:",
        f"{summary['latency']['p95_ms']:.2f} ms"
    )


# =========================================================
# SECTION 6: MAIN EVALUATION
# =========================================================

def run_evaluation():

    dataset = load_dataset()

    cases = get_semantic_cases(dataset)

    results = []

    print(
        "\n===== CHRONOMESH SEMANTIC EVALUATION ====="
    )

    print(
        "Embedding model:",
        MODEL_NAME
    )

    print(
        "Total cases:",
        len(cases)
    )

    print(
        "Reference date:",
        REFERENCE_DATE
    )

    print(
        "Minimum similarity:",
        MIN_SIMILARITY
    )

    with evaluation_database(
        dataset["retrieval_corpus"]
    ) as mapping:

        print(
            "Corpus records:",
            mapping["corpus_size"]
        )

        for index, case in enumerate(
            cases,
            start=1
        ):

            result = evaluate_case(
                case,
                mapping
            )

            results.append(result)

            print(
                f"\n[{index}/{len(cases)}]",
                case["id"],
                flush=True
            )

            print(
                "Query:",
                result["query"]
            )

            print(
                "Expected:",
                result["expected_memory_ids"]
            )

            print(
                "Retrieved:",
                result["retrieved_memory_ids"]
            )

            print(
                "Hit@1:",
                result["hit_at_1"]
            )

            print(
                "Hit@5:",
                result["hit_at_5"]
            )

            if result["error"] is not None:

                print(
                    "Error:",
                    result["error"]
                )

    summary = summarize_results(results)

    print_summary(summary)

    failures = [
        result
        for result in results
        if is_failure(result)
    ]

    report = {

        "evaluation": "semantic_retrieval",

        "dataset_version": dataset.get(
            "dataset_version",
            "unknown"
        ),

        "embedding_model": MODEL_NAME,

        "reference_date": REFERENCE_DATE,

        "top_k": TOP_K,

        "min_similarity": MIN_SIMILARITY,

        "corpus_size": len(
            dataset["retrieval_corpus"]
        ),

        "summary": summary,

        "results": results
    }

    output = save_results(
        "semantic_retrieval_results.json",
        report
    )

    failure_output = save_results(
        "semantic_retrieval_failures.json",
        {
            "failure_definition": (
                "Runtime error, relevant memory "
                "missing at rank one, or incorrect "
                "abstention."
            ),

            "total_failures": len(failures),

            "failures": failures
        }
    )

    print("\n===== EVALUATION REPORTS =====")

    print("Full report:", output)

    print(
        "Failure analysis:",
        failure_output
    )

    print(
        "Original database restored."
    )

    if summary["runtime_errors"]:

        print(
            "WARNING: Runtime errors occurred."
        )

    return report


if __name__ == "__main__":

    run_evaluation()
