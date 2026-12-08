
import json

from pathlib import Path
from collections import defaultdict

from evaluation.evaluate_baselines import (
    METHODS,
    evaluate_case,
    summarize_results,
    calculate_improvements,
    compare_individual_queries,
    print_comparison
)

from evaluation.retrieval_setup import (
    evaluation_database
)

from evaluation.dataset_loader import (
    save_results
)


DATASET_PATH = Path(
    "datasets/retrieval_challenge_v0_1.json"
)


def load_challenge_dataset():

    with DATASET_PATH.open(
        encoding="utf-8"
    ) as file:

        dataset = json.load(file)

    corpus_ids = {
        memory["id"]
        for memory in dataset["retrieval_corpus"]
    }

    if len(corpus_ids) != len(
        dataset["retrieval_corpus"]
    ):

        raise ValueError("Duplicate memory IDs.")

    query_ids = set()

    for case in dataset["retrieval_queries"]:

        if case["id"] in query_ids:

            raise ValueError("Duplicate query IDs.")

        query_ids.add(case["id"])

        unknown = (
            set(case["expected_memory_ids"])
            - corpus_ids
        )

        if unknown:

            raise ValueError(
                f"Unknown expected IDs: {unknown}"
            )

    return dataset


def summarize_categories(results):

    categories = defaultdict(list)

    for result in results:

        categories[
            result["category"]
        ].append(result)

    summaries = {}

    for category, records in categories.items():

        answerable = [
            record
            for record in records
            if record["answerable"]
        ]

        unanswerable = [
            record
            for record in records
            if not record["answerable"]
        ]

        summaries[category] = {
            "total_cases": len(records),

            "answerable_cases": len(answerable),

            "hit_at_1": (
                sum(
                    record["hit_at_1"]
                    for record in answerable
                ) / len(answerable)
                if answerable else None
            ),

            "abstention_accuracy": (
                sum(
                    record["abstention_correct"]
                    for record in unanswerable
                ) / len(unanswerable)
                if unanswerable else None
            ),

            "runtime_errors": sum(
                record["error"] is not None
                for record in records
            )
        }

    return summaries


def is_failure(result):

    if result["error"] is not None:
        return True

    if result["answerable"]:
        return result["hit_at_1"] != 1.0

    return not result["abstention_correct"]


def run_evaluation():

    dataset = load_challenge_dataset()

    corpus = dataset["retrieval_corpus"]
    cases = dataset["retrieval_queries"]

    results = {
        method: []
        for method in METHODS
    }

    print("\n===== CHALLENGING RETRIEVAL BENCHMARK =====")

    print("Corpus records:", len(corpus))
    print("Queries:", len(cases))
    print("Methods:", len(METHODS))

    with evaluation_database(corpus) as mapping:

        for index, case in enumerate(
            cases, start=1
        ):

            print(
                f"\n[{index}/{len(cases)}]",
                case["id"]
            )

            print("Category:", case["category"])
            print("Query:", case["query"])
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

                result["category"] = case["category"]

                results[method].append(result)

                print(
                    f"{method:>12}:",
                    result["retrieved_memory_ids"],
                    "|",
                    "FAIL" if is_failure(result)
                    else "PASS",
                    flush=True
                )

                if result["error"]:

                    print("Error:", result["error"])

    summaries = {
        method: summarize_results(records)
        for method, records in results.items()
    }

    category_summaries = {
        method: summarize_categories(records)
        for method, records in results.items()
    }

    improvements = calculate_improvements(
        summaries
    )

    query_comparisons = (
        compare_individual_queries(results)
    )

    failures = {
        method: [
            record
            for record in records
            if is_failure(record)
        ]
        for method, records in results.items()
    }

    print_comparison(summaries)

    print("\n===== ABSTENTION PERFORMANCE =====")

    for method, summary in summaries.items():

        accuracy = summary["abstention_accuracy"]

        formatted = (
            f"{accuracy:.2%}"
            if accuracy is not None else "N/A"
        )

        print(
            method,
            "| Abstention accuracy:",
            formatted,
            "| Errors:",
            summary["runtime_errors"]
        )

    print("\n===== CATEGORY PERFORMANCE =====")

    for method, categories in category_summaries.items():

        print("\nMethod:", method)

        for category, metrics in categories.items():

            accuracy = metrics["hit_at_1"]

            formatted = (
                f"{accuracy:.2%}"
                if accuracy is not None else "N/A"
            )

            print(
                category,
                "| Hit@1:",
                formatted
            )

    print("\n===== CHRONOMESH COMPARISON =====")

    for method, comparison in query_comparisons.items():

        print("\nCompared with:", method)

        print(
            "Improved:",
            comparison["improved_cases"]
        )

        print(
            "Regressed:",
            comparison["regressed_cases"]
        )

        print(
            "Unchanged:",
            comparison["unchanged_cases"]
        )

    report = {
        "evaluation": "challenging_retrieval",

        "dataset_version": dataset["dataset_version"],

        "corpus_size": len(corpus),

        "total_queries": len(cases),

        "summaries": summaries,

        "category_summaries": category_summaries,

        "improvements_percentage_points": (
            improvements
        ),

        "query_comparisons": query_comparisons,

        "results": results
    }

    output = save_results(
        "challenge_comparison_results.json",
        report
    )

    failure_output = save_results(
        "challenge_comparison_failures.json",
        failures
    )

    print("\n===== EVALUATION REPORTS =====")

    print("Full report:", output)

    print("Failure analysis:", failure_output)

    print("Original database restored.")

    if any(
        summary["runtime_errors"]
        for summary in summaries.values()
    ):

        print(
            "WARNING: Runtime errors occurred."
        )

    return report


if __name__ == "__main__":

    run_evaluation()
