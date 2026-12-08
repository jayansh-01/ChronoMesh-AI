
from statistics import mean
from time import perf_counter

from core.temporal import get_valid_memories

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
    exact_retrieval_match,
    summarize_latency
)


REFERENCE_DATE = "2026-12-05"


# =========================================================
# SECTION 1: SELECT TEMPORAL QUERIES
# =========================================================

def get_temporal_cases(dataset):

    cases = [
        case
        for case in dataset["retrieval_queries"]
        if case.get("group") == "temporal_context"
    ]

    if not cases:

        raise ValueError(
            "No temporal_context cases found."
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

    target_date = (
        case.get("as_of")
        or REFERENCE_DATE
    )

    start = perf_counter()

    try:

        memories = get_valid_memories(

            as_of=target_date,

            subject=case.get("subject"),

            predicate=case.get("predicate"),

            context=case.get("context")
        )

        retrieved_ids = map_result_ids(
            memories,
            mapping
        )

        retrieved_memories = serialize_results(
            memories,
            mapping
        )

    except Exception as exception:

        error = str(exception)

    latency = (
        perf_counter() - start
    ) * 1000

    correct = (

        error is None

        and bool(
            exact_retrieval_match(
                expected_ids,
                retrieved_ids
            )
        )
    )

    missing_ids = sorted(

        set(expected_ids)
        - set(retrieved_ids)
    )

    unexpected_ids = sorted(

        set(retrieved_ids)
        - set(expected_ids)
    )

    context = case.get("context")

    context_violations = [

        memory["dataset_id"]

        for memory in retrieved_memories

        if context is not None

        and memory["context"].strip().casefold()
        != context.strip().casefold()
    ]

    temporal_violations = [

        memory["dataset_id"]

        for memory in retrieved_memories

        if (

            memory["valid_from"] > target_date

            or (

                memory.get("valid_to")
                is not None

                and memory["valid_to"]
                <= target_date
            )
        )
    ]

    status_violations = [

        memory["dataset_id"]

        for memory in retrieved_memories

        if memory["status"] not in {
            "active",
            "historical"
        }
    ]

    return {

        "id": case["id"],

        "query": case["query"],

        "subject": case.get("subject"),

        "predicate": case.get("predicate"),

        "context": context,

        "as_of": target_date,

        "expected_memory_ids": expected_ids,

        "retrieved_memory_ids": retrieved_ids,

        "retrieved_memories": (
            retrieved_memories
        ),

        "missing_memory_ids": missing_ids,

        "unexpected_memory_ids": (
            unexpected_ids
        ),

        "context_violations": (
            context_violations
        ),

        "temporal_violations": (
            temporal_violations
        ),

        "status_violations": (
            status_violations
        ),

        "correct": correct,

        "has_expected_answer": bool(
            expected_ids
        ),

        "latency_ms": latency,

        "error": error
    }


# =========================================================
# SECTION 3: AGGREGATE METRICS
# =========================================================

def summarize_results(results):

    total = len(results)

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

    contextual = [

        result

        for result in results

        if result["context"] is not None
    ]

    return {

        "total_cases": total,

        "correct_cases": sum(
            result["correct"]
            for result in results
        ),

        "incorrect_cases": sum(
            not result["correct"]
            for result in results
        ),

        "exact_match_accuracy": (

            mean(
                result["correct"]
                for result in results
            )

            if results else None
        ),

        "answerable_cases": len(
            answerable
        ),

        "answerable_accuracy": (

            mean(
                result["correct"]
                for result in answerable
            )

            if answerable else None
        ),

        "abstention_cases": len(
            unanswerable
        ),

        "abstention_accuracy": (

            mean(
                result["correct"]
                for result in unanswerable
            )

            if unanswerable else None
        ),

        "contextual_cases": len(
            contextual
        ),

        "contextual_exact_match_accuracy": (

            mean(
                result["correct"]
                for result in contextual
            )

            if contextual else None
        ),

        "context_leakage_cases": sum(

            bool(
                result["context_violations"]
            )

            for result in results
        ),

        "temporal_leakage_cases": sum(

            bool(
                result["temporal_violations"]
            )

            for result in results
        ),

        "invalid_status_cases": sum(

            bool(
                result["status_violations"]
            )

            for result in results
        ),

        "runtime_errors": sum(

            result["error"] is not None

            for result in results
        ),

        "latency": summarize_latency([

            result["latency_ms"]

            for result in results
        ])
    }


# =========================================================
# SECTION 4: TERMINAL REPORT
# =========================================================

def format_metric(value):

    if value is None:

        return "N/A"

    return f"{value:.2%}"


def print_summary(summary):

    print(
        "\n===== TEMPORAL RETRIEVAL RESULTS ====="
    )

    print(
        "Total cases:",
        summary["total_cases"]
    )

    print(
        "Correct cases:",
        summary["correct_cases"]
    )

    print(
        "Incorrect cases:",
        summary["incorrect_cases"]
    )

    print(
        "Exact match accuracy:",
        format_metric(
            summary["exact_match_accuracy"]
        )
    )

    print(
        "Answerable accuracy:",
        format_metric(
            summary["answerable_accuracy"]
        )
    )

    print(
        "Abstention accuracy:",
        format_metric(
            summary["abstention_accuracy"]
        )
    )

    print(
        "Contextual exact match accuracy:",
        format_metric(
            summary[
                "contextual_exact_match_accuracy"
            ]
        )
    )

    print(
        "Context leakage cases:",
        summary["context_leakage_cases"]
    )

    print(
        "Temporal leakage cases:",
        summary["temporal_leakage_cases"]
    )

    print(
        "Invalid status cases:",
        summary["invalid_status_cases"]
    )

    print(
        "Runtime errors:",
        summary["runtime_errors"]
    )

    print(
        "Average latency:",
        f"{summary['latency']['average_ms']:.2f} ms"
    )

    print(
        "P95 latency:",
        f"{summary['latency']['p95_ms']:.2f} ms"
    )


# =========================================================
# SECTION 5: MAIN EVALUATION
# =========================================================

def run_evaluation():

    dataset = load_dataset()

    cases = get_temporal_cases(dataset)

    results = []

    print(
        "\n===== CHRONOMESH TEMPORAL EVALUATION ====="
    )

    print(
        "Total evaluation cases:",
        len(cases)
    )

    with evaluation_database(
        dataset["retrieval_corpus"]
    ) as mapping:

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
                result["id"]
            )

            print(
                "Query:",
                result["query"]
            )

            print(
                "Date:",
                result["as_of"]
            )

            print(
                "Context:",
                result["context"]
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
                "Result:",
                "CORRECT"
                if result["correct"]
                else "INCORRECT"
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

        if not result["correct"]

        or result["context_violations"]

        or result["temporal_violations"]

        or result["status_violations"]
    ]

    report = {

        "evaluation": "temporal_context_retrieval",

        "dataset_version": dataset.get(
            "dataset_version",
            "unknown"
        ),

        "reference_date": REFERENCE_DATE,

        "corpus_size": len(
            dataset["retrieval_corpus"]
        ),

        "summary": summary,

        "results": results
    }

    output = save_results(
        "temporal_retrieval_results.json",
        report
    )

    failure_output = save_results(
        "temporal_retrieval_failures.json",
        {
            "total_failures": len(failures),
            "failures": failures
        }
    )

    print(
        "\n===== EVALUATION REPORTS ====="
    )

    print(
        "Full report:",
        output
    )

    print(
        "Failure analysis:",
        failure_output
    )

    print(
        "Original database restored."
    )

    return report


if __name__ == "__main__":

    run_evaluation()
