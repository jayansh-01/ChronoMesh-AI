
import re

from statistics import mean
from time import perf_counter

from core.embeddings import (
    generate_embedding,
    cosine_similarity,
    MODEL_NAME
)

from core.temporal import get_valid_memories

from core.retrieval import semantic_search

from evaluation.dataset_loader import (
    load_dataset,
    save_results
)

from evaluation.retrieval_setup import (
    evaluation_database,
    map_result_ids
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

METHODS = [
    "keyword",
    "semantic",
    "confidence",
    "chronomesh"
]


# =========================================================
# SECTION 1: KEYWORD BASELINE
# =========================================================

def tokenize(text):
    """Convert text into normalized word tokens."""

    return set(
        re.findall(
            r"\w+",
            text.casefold()
        )
    )


def keyword_similarity(query, content):
    """Calculate Jaccard token similarity."""

    query_tokens = tokenize(query)

    content_tokens = tokenize(content)

    intersection = (
        query_tokens & content_tokens
    )

    union = (
        query_tokens | content_tokens
    )

    if not union:

        return 0.0

    return len(intersection) / len(union)


# =========================================================
# SECTION 2: SHARED RETRIEVAL PARAMETERS
# =========================================================

def get_query_parameters(case):

    return {
        "as_of": (
            case.get("as_of")
            or REFERENCE_DATE
        ),

        "context": case.get("context")
    }


def get_candidates(case):
    """Use identical temporal and context filters."""

    return get_valid_memories(
        **get_query_parameters(case)
    )


def sort_results(results):

    return sorted(
        results,

        key=lambda memory: (
            memory["baseline_score"]
        ),

        reverse=True

    )[:TOP_K]


# =========================================================
# SECTION 3: KEYWORD RETRIEVAL
# =========================================================

def keyword_search(case):

    memories = get_candidates(case)

    results = []

    for memory in memories:

        score = keyword_similarity(
            case["query"],
            memory["content"]
        )

        if score <= 0:

            continue

        results.append({
            **memory,

            "baseline_score": score
        })

    return sort_results(results)


# =========================================================
# SECTION 4: PURE SEMANTIC RETRIEVAL
# =========================================================

def pure_semantic_search(case):

    memories = get_candidates(case)

    if not memories:

        return []

    query_vector = generate_embedding(
        case["query"]
    )

    results = []

    for memory in memories:

        memory_vector = generate_embedding(
            memory["content"]
        )

        similarity = cosine_similarity(
            query_vector,
            memory_vector
        )

        if similarity < MIN_SIMILARITY:

            continue

        results.append({
            **memory,

            "similarity": similarity,

            "baseline_score": similarity
        })

    return sort_results(results)


# =========================================================
# SECTION 5: CONFIDENCE BASELINE
# =========================================================

def confidence_search(case):

    memories = get_candidates(case)

    results = []

    for memory in memories:

        results.append({
            **memory,

            "baseline_score": memory[
                "confidence"
            ]
        })

    return sort_results(results)


# =========================================================
# SECTION 6: ACTUAL CHRONOMESH RETRIEVAL
# =========================================================

def chronomesh_search(case):

    return semantic_search(

        query=case["query"],

        top_k=TOP_K,

        min_similarity=MIN_SIMILARITY,

        **get_query_parameters(case)
    )


SEARCH_FUNCTIONS = {
    "keyword": keyword_search,

    "semantic": pure_semantic_search,

    "confidence": confidence_search,

    "chronomesh": chronomesh_search
}


# =========================================================
# SECTION 7: EVALUATE INDIVIDUAL QUERY
# =========================================================

def evaluate_case(
    case,
    method,
    mapping
):

    expected_ids = case[
        "expected_memory_ids"
    ]

    retrieved_ids = []

    ranked_memories = []

    error = None

    start = perf_counter()

    try:

        results = SEARCH_FUNCTIONS[method](
            case
        )

        retrieved_ids = map_result_ids(
            results,
            mapping
        )

        for dataset_id, memory in zip(
            retrieved_ids,
            results
        ):

            ranked_memories.append({

                "dataset_id": dataset_id,

                "content": memory["content"],

                "subject": memory["subject"],

                "confidence": memory[
                    "confidence"
                ],

                "similarity": memory.get(
                    "similarity"
                ),

                "entity_match": memory.get(
                    "entity_match"
                ),

                "score": memory.get(
                    "ranking_score",

                    memory.get(
                        "baseline_score"
                    )
                )
            })

    except Exception as exception:

        error = str(exception)

    latency = (
        perf_counter() - start
    ) * 1000

    answerable = bool(expected_ids)

    metrics = {}

    for k in [1, 3, 5]:

        metrics[f"hit_at_{k}"] = (

            hit_at_k(
                expected_ids,
                retrieved_ids,
                k
            )

            if answerable else None
        )

        metrics[f"precision_at_{k}"] = (

            precision_at_k(
                expected_ids,
                retrieved_ids,
                k
            )

            if answerable else None
        )

        metrics[f"recall_at_{k}"] = (

            recall_at_k(
                expected_ids,
                retrieved_ids,
                k
            )

            if answerable else None
        )

    return {

        "id": case["id"],

        "method": method,

        "query": case["query"],

        "expected_memory_ids": expected_ids,

        "retrieved_memory_ids": retrieved_ids,

        "ranked_memories": ranked_memories,

        "answerable": answerable,

        "reciprocal_rank": (

            reciprocal_rank(
                expected_ids,
                retrieved_ids
            )

            if answerable else None
        ),

        "abstention_correct": (

            not retrieved_ids
            and error is None

            if not answerable else None
        ),

        "latency_ms": latency,

        "error": error,

        **metrics
    }


# =========================================================
# SECTION 8: AGGREGATE METRICS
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

        if result["answerable"]
    ]

    unanswerable = [

        result

        for result in results

        if not result["answerable"]
    ]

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

        "abstention_accuracy": average_metric(

            unanswerable,

            "abstention_correct"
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
# SECTION 9: BASELINE COMPARISON
# =========================================================

def calculate_improvements(summaries):

    hybrid = summaries["chronomesh"]

    comparison = {}

    for method in METHODS:

        if method == "chronomesh":

            continue

        baseline = summaries[method]

        improvements = {}

        for metric in [

            "hit_at_1",

            "hit_at_3",

            "hit_at_5",

            "precision_at_1",

            "precision_at_3",

            "precision_at_5",

            "recall_at_5",

            "mrr_at_5"
        ]:

            old = baseline[metric]

            new = hybrid[metric]

            improvements[metric] = (

                round(
                    (new - old) * 100,
                    6
                )

                if old is not None
                and new is not None

                else None
            )

        comparison[method] = improvements

    return comparison


# =========================================================
# SECTION 10: QUERY-LEVEL COMPARISON
# =========================================================

def compare_individual_queries(
    method_results
):

    by_method = {

        method: {

            result["id"]: result

            for result in results
        }

        for method, results
        in method_results.items()
    }

    comparisons = {}

    for method in METHODS:

        if method == "chronomesh":

            continue

        improved = []

        regressed = []

        unchanged = []

        skipped = []

        for case_id, hybrid in (
            by_method["chronomesh"].items()
        ):

            baseline = by_method[method][
                case_id
            ]

            if (
                hybrid["error"] is not None

                or baseline["error"] is not None

                or not hybrid["answerable"]
            ):

                skipped.append(case_id)

                continue

            old_rank = baseline[
                "reciprocal_rank"
            ]

            new_rank = hybrid[
                "reciprocal_rank"
            ]

            if new_rank > old_rank:

                improved.append(case_id)

            elif new_rank < old_rank:

                regressed.append(case_id)

            else:

                unchanged.append(case_id)

        comparisons[method] = {

            "improved_cases": improved,

            "regressed_cases": regressed,

            "unchanged_cases": unchanged,

            "skipped_cases": skipped,

            "improved_count": len(improved),

            "regressed_count": len(regressed),

            "unchanged_count": len(unchanged)
        }

    return comparisons


# =========================================================
# SECTION 11: TERMINAL REPORT
# =========================================================

def percentage(value):

    return (

        f"{value:.2%}"

        if value is not None

        else "N/A"
    )


def decimal(value):

    return (

        f"{value:.4f}"

        if value is not None

        else "N/A"
    )


def print_comparison(summaries):

    print(
        "\n===== RETRIEVAL BASELINE COMPARISON ====="
    )

    print(
        f"{'Method':<16}"
        f"{'Hit@1':>12}"
        f"{'Hit@3':>12}"
        f"{'Hit@5':>12}"
        f"{'MRR@5':>12}"
    )

    for method in METHODS:

        result = summaries[method]

        print(

            f"{method:<16}"

            f"{percentage(result['hit_at_1']):>12}"

            f"{percentage(result['hit_at_3']):>12}"

            f"{percentage(result['hit_at_5']):>12}"

            f"{decimal(result['mrr_at_5']):>12}"
        )

    print(
        "\n===== PRECISION AND RECALL ====="
    )

    print(
        f"{'Method':<16}"
        f"{'P@1':>12}"
        f"{'P@3':>12}"
        f"{'P@5':>12}"
        f"{'R@5':>12}"
    )

    for method in METHODS:

        result = summaries[method]

        print(

            f"{method:<16}"

            f"{percentage(result['precision_at_1']):>12}"

            f"{percentage(result['precision_at_3']):>12}"

            f"{percentage(result['precision_at_5']):>12}"

            f"{percentage(result['recall_at_5']):>12}"
        )

    print(
        "\n===== EXECUTION STATUS ====="
    )

    for method in METHODS:

        print(

            method,

            "| Runtime errors:",

            summaries[method]["runtime_errors"]
        )


# =========================================================
# SECTION 12: MAIN EVALUATION
# =========================================================

def run_evaluation():

    dataset = load_dataset()

    corpus = dataset["retrieval_corpus"]

    cases = [

        case

        for case in dataset["retrieval_queries"]

        if case.get("group") == "semantic"
    ]

    if not cases:

        raise ValueError(
            "No semantic evaluation queries found."
        )

    method_results = {

        method: []

        for method in METHODS
    }

    print(
        "\n===== CHRONOMESH BASELINE EVALUATION ====="
    )

    print(
        "Embedding model:",
        MODEL_NAME
    )

    print(
        "Corpus records:",
        len(corpus)
    )

    print(
        "Evaluation queries:",
        len(cases)
    )

    print(
        "Retrieval methods:",
        len(METHODS)
    )

    with evaluation_database(
        corpus
    ) as mapping:

        for index, case in enumerate(
            cases,
            start=1
        ):

            print(
                f"\n[{index}/{len(cases)}]",
                case["id"]
            )

            print(
                "Query:",
                case["query"]
            )

            print(
                "Expected:",
                case["expected_memory_ids"]
            )

            for method in METHODS:

                result = evaluate_case(

                    case,

                    method,

                    mapping
                )

                method_results[method].append(
                    result
                )

                print(

                    f"{method:>12}:",

                    result["retrieved_memory_ids"],

                    "| Hit@1:",

                    result["hit_at_1"],

                    flush=True
                )

                if result["error"]:

                    print(
                        "Error:",
                        result["error"]
                    )

    summaries = {

        method: summarize_results(results)

        for method, results

        in method_results.items()
    }

    print_comparison(summaries)

    improvements = calculate_improvements(
        summaries
    )

    query_comparisons = (
        compare_individual_queries(
            method_results
        )
    )

    print(
        "\n===== CHRONOMESH IMPROVEMENTS ====="
    )

    for method, metrics in (
        improvements.items()
    ):

        print(f"\nCompared with {method}:")

        for metric in [
            "hit_at_1",
            "hit_at_3",
            "hit_at_5",
            "mrr_at_5"
        ]:

            value = metrics[metric]

            print(

                metric,

                f"{value:+.2f} pp"

                if value is not None

                else "N/A"
            )

        comparison = query_comparisons[
            method
        ]

        print(
            "Improved queries:",
            comparison["improved_cases"]
        )

        print(
            "Regressed queries:",
            comparison["regressed_cases"]
        )

        print(
            "Unchanged queries:",
            comparison["unchanged_cases"]
        )

    report = {

        "evaluation": "retrieval_baselines",

        "dataset_version": dataset.get(
            "dataset_version",
            "unknown"
        ),

        "embedding_model": MODEL_NAME,

        "reference_date": REFERENCE_DATE,

        "top_k": TOP_K,

        "min_semantic_similarity": (
            MIN_SIMILARITY
        ),

        "corpus_size": len(corpus),

        "total_queries": len(cases),

        "methodology": {

            "shared_temporal_filters": True,

            "shared_context_filters": True,

            "gold_subject_filter_used": False,

            "gold_predicate_filter_used": False,

            "keyword_threshold": (
                "Positive Jaccard overlap"
            ),

            "confidence_threshold": None,

            "semantic_threshold": (
                MIN_SIMILARITY
            ),

            "chronomesh_threshold": (
                MIN_SIMILARITY
            ),

            "latency_comparison_controlled": False
        },

        "summaries": summaries,

        "improvements_percentage_points": (
            improvements
        ),

        "query_comparisons": (
            query_comparisons
        ),

        "results": method_results
    }

    output = save_results(

        "baseline_comparison_results.json",

        report
    )

    failures = {

        method: [

            result

            for result in results

            if (

                result["error"] is not None

                or (

                    result["answerable"]

                    and result["hit_at_1"] != 1.0
                )

                or (

                    not result["answerable"]

                    and not result[
                        "abstention_correct"
                    ]
                )
            )
        ]

        for method, results

        in method_results.items()
    }

    failure_output = save_results(

        "baseline_comparison_failures.json",

        failures
    )

    print("\n===== EVALUATION REPORTS =====")

    print(
        "Full comparison:",
        output
    )

    print(
        "Failure analysis:",
        failure_output
    )

    print(
        "Original database restored."
    )

    if any(

        summary["runtime_errors"]

        for summary in summaries.values()
    ):

        print(
            "WARNING: Runtime errors occurred. "
            "Inspect reports before interpreting "
            "the comparison."
        )

    return report


if __name__ == "__main__":

    run_evaluation()
