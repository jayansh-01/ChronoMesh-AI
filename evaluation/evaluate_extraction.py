
import json

from collections import Counter
from datetime import date
from time import perf_counter

from core.fact_extractor import extract_fact
from core.hybrid_extractor import extract_hybrid

from evaluation.dataset_loader import (
    load_dataset,
    save_results
)

from evaluation.metrics import (
    evaluate_fact,
    summarize_fact_results,
    summarize_latency
)


# Fixed date ensures reproducible evaluation.
REFERENCE_DATE = date(2026, 12, 5)


def normalize_fact(fact):
    """Convert extraction output to evaluation format."""

    if not isinstance(fact, dict):
        return {}

    return {
        "subject": fact.get("subject"),
        "predicate": fact.get("predicate"),
        "object": fact.get(
            "object_value",
            fact.get("object")
        )
    }


# =========================================================
# SECTION 1: RULE-BASED EXTRACTION
# =========================================================

def evaluate_rule_based(case):

    start = perf_counter()

    predicted = {}

    success = False

    reason = None

    error_type = None

    try:

        fact = extract_fact(
            text=case["text"],
            reference_date=REFERENCE_DATE
        )

        predicted = normalize_fact(fact)

        success = True

    except ValueError as error:

        reason = str(error)

        error_type = "rejected"

    except Exception as error:

        reason = str(error)

        error_type = "runtime_error"

    latency = (
        perf_counter() - start
    ) * 1000

    comparison = evaluate_fact(
        case["expected"],
        predicted
    )

    return {
        "id": case["id"],
        "text": case["text"],
        "expected": case["expected"],
        "predicted": predicted,
        "success": success,
        "method": "rule_based",
        "reason": reason,
        "error_type": error_type,
        "requires_confirmation": False,
        "latency_ms": latency,
        **comparison
    }


# =========================================================
# SECTION 2: HYBRID AI EXTRACTION
# =========================================================

def evaluate_hybrid(case):

    start = perf_counter()

    predicted = {}

    success = False

    method = "unknown"

    reason = None

    error_type = None

    validation_level = None

    requires_confirmation = False

    semantic_confidence = None

    support_confidence = None

    warnings = []

    try:

        result = extract_hybrid(
            text=case["text"],
            reference_date=REFERENCE_DATE,
            allow_ai=True
        )

        success = bool(
            result["success"]
        )

        method = result.get(
            "method",
            "unknown"
        )

        reason = result.get("reason")

        validation_level = result.get(
            "validation_level"
        )

        semantic_confidence = result.get(
            "semantic_confidence"
        )

        support_confidence = result.get(
            "support_confidence"
        )

        warnings = result.get(
            "warnings",
            []
        )

        if success:

            fact = result["fact"]

            predicted = normalize_fact(fact)

            # Match the confirmation policy used
            # by the actual AI ingestion module.
            requires_confirmation = (
                method == "ai"
                or bool(
                    result.get(
                        "requires_confirmation",
                        False
                    )
                )
                or bool(
                    fact.get("is_update", False)
                )
            )

        else:

            error_type = "rejected"

    except Exception as error:

        success = False

        predicted = {}

        reason = str(error)

        error_type = "runtime_error"

    latency = (
        perf_counter() - start
    ) * 1000

    comparison = evaluate_fact(
        case["expected"],
        predicted
    )

    return {
        "id": case["id"],
        "text": case["text"],
        "expected": case["expected"],
        "predicted": predicted,
        "success": success,
        "method": method,
        "reason": reason,
        "error_type": error_type,
        "validation_level": validation_level,
        "semantic_confidence": semantic_confidence,
        "support_confidence": support_confidence,
        "requires_confirmation": (
            requires_confirmation
        ),
        "warnings": warnings,
        "latency_ms": latency,
        **comparison
    }


# =========================================================
# SECTION 3: RESULT SUMMARIZATION
# =========================================================

def summarize_results(results):

    total = len(results)

    successful = [
        result
        for result in results
        if result["success"]
    ]

    correct = [
        result
        for result in results
        if result["success"]
        and result["exact_match"]
    ]

    failed = [
        result
        for result in results
        if not result["exact_match"]
        or not result["success"]
    ]

    confirmation_count = sum(
        result["requires_confirmation"]
        for result in successful
    )

    runtime_errors = [
        result
        for result in results
        if result["error_type"] == "runtime_error"
    ]

    rejected = [
        result
        for result in results
        if result["error_type"] == "rejected"
    ]

    summary = summarize_fact_results(
        results
    )

    summary.update({
        "successful_extractions": len(successful),

        "correct_extractions": len(correct),

        "failed_cases": len(failed),

        "rejected_extractions": len(rejected),

        "runtime_errors": len(runtime_errors),

        "extraction_coverage": (
            len(successful) / total
            if total else 0.0
        ),

        "conditional_exact_match_accuracy": (
            len(correct) / len(successful)
            if successful else None
        ),

        "confirmation_required_count": (
            confirmation_count
        ),

        "confirmation_rate": (
            confirmation_count / total
            if total else 0.0
        ),

        "method_distribution": dict(
            Counter(
                result["method"]
                for result in results
            )
        ),

        "successful_method_distribution": dict(
            Counter(
                result["method"]
                for result in successful
            )
        ),

        "latency": summarize_latency([
            result["latency_ms"]
            for result in results
        ])
    })

    return summary


# =========================================================
# SECTION 4: BASELINE COMPARISON
# =========================================================

def compare_results(
    baseline_results,
    hybrid_results
):

    baseline = {
        result["id"]: result
        for result in baseline_results
    }

    hybrid = {
        result["id"]: result
        for result in hybrid_results
    }

    if baseline.keys() != hybrid.keys():

        raise ValueError(
            "Evaluation case IDs must match."
        )

    improved = []

    regressed = []

    both_correct = []

    both_incorrect = []

    for case_id in baseline:

        old = baseline[case_id]

        new = hybrid[case_id]

        old_correct = (
            old["success"]
            and old["exact_match"]
        )

        new_correct = (
            new["success"]
            and new["exact_match"]
        )

        if not old_correct and new_correct:

            improved.append(case_id)

        elif old_correct and not new_correct:

            regressed.append(case_id)

        elif old_correct and new_correct:

            both_correct.append(case_id)

        else:

            both_incorrect.append(case_id)

    return {
        "improved_cases": improved,
        "regressed_cases": regressed,
        "both_correct": both_correct,
        "both_incorrect": both_incorrect,
        "improved_count": len(improved),
        "regressed_count": len(regressed),
        "both_correct_count": len(both_correct),
        "both_incorrect_count": len(both_incorrect)
    }


# =========================================================
# SECTION 5: TERMINAL REPORT
# =========================================================

def print_summary(name, summary):

    print(f"\n===== {name} =====")

    print(
        "Total cases:",
        summary["total_cases"]
    )

    print(
        "Successful extractions:",
        summary["successful_extractions"]
    )

    print(
        "Correct extractions:",
        summary["correct_extractions"]
    )

    print(
        "Subject accuracy:",
        f"{summary['subject_accuracy']:.2%}"
    )

    print(
        "Predicate accuracy:",
        f"{summary['predicate_accuracy']:.2%}"
    )

    print(
        "Object accuracy:",
        f"{summary['object_accuracy']:.2%}"
    )

    print(
        "Exact match accuracy:",
        f"{summary['exact_match_accuracy']:.2%}"
    )

    print(
        "Extraction coverage:",
        f"{summary['extraction_coverage']:.2%}"
    )

    conditional = summary[
        "conditional_exact_match_accuracy"
    ]

    print(
        "Accuracy on extracted cases:",
        f"{conditional:.2%}"
        if conditional is not None
        else "N/A"
    )

    print(
        "Rejected extractions:",
        summary["rejected_extractions"]
    )

    print(
        "Runtime errors:",
        summary["runtime_errors"]
    )

    print(
        "Confirmation required:",
        summary["confirmation_required_count"]
    )

    print(
        "Average latency:",
        f"{summary['latency']['average_ms']:.2f} ms"
    )

    print(
        "P95 latency:",
        f"{summary['latency']['p95_ms']:.2f} ms"
    )

    print(
        "Extraction methods:",
        summary["method_distribution"]
    )


# =========================================================
# SECTION 6: MAIN EVALUATION
# =========================================================

def run_evaluation():

    dataset = load_dataset()

    cases = dataset["fact_extraction"]

    baseline_results = []

    hybrid_results = []

    total = len(cases)

    print(
        "\n===== CHRONOMESH FACT EXTRACTION EVALUATION ====="
    )

    print("Total evaluation cases:", total)

    print("Reference date:", REFERENCE_DATE)

    print("\nEvaluating deterministic baseline...")

    for index, case in enumerate(
        cases,
        start=1
    ):

        result = evaluate_rule_based(case)

        baseline_results.append(result)

        status = (
            "CORRECT"
            if result["success"]
            and result["exact_match"]
            else "INCORRECT"
        )

        print(
            f"[{index}/{total}]",
            case["id"],
            status,
            flush=True
        )

    print("\nEvaluating hybrid AI extraction...")

    for index, case in enumerate(
        cases,
        start=1
    ):

        result = evaluate_hybrid(case)

        hybrid_results.append(result)

        status = (
            "CORRECT"
            if result["success"]
            and result["exact_match"]
            else "INCORRECT"
        )

        print(
            f"[{index}/{total}]",
            case["id"],
            status,
            f"({result['method']})",
            flush=True
        )

    baseline_summary = summarize_results(
        baseline_results
    )

    hybrid_summary = summarize_results(
        hybrid_results
    )

    comparison = compare_results(
        baseline_results,
        hybrid_results
    )

    accuracy_improvement = (
        hybrid_summary["exact_match_accuracy"]
        - baseline_summary["exact_match_accuracy"]
    ) * 100

    comparison[
        "accuracy_improvement_percentage_points"
    ] = accuracy_improvement

    print_summary(
        "RULE-BASED BASELINE",
        baseline_summary
    )

    print_summary(
        "HYBRID AI EXTRACTION",
        hybrid_summary
    )

    print("\n===== BASELINE COMPARISON =====")

    print(
        "Accuracy improvement:",
        f"{accuracy_improvement:+.2f} percentage points"
    )

    print(
        "Improved cases:",
        comparison["improved_count"]
    )

    print(
        "Regressed cases:",
        comparison["regressed_count"]
    )

    print(
        "Both correct:",
        comparison["both_correct_count"]
    )

    print(
        "Both incorrect:",
        comparison["both_incorrect_count"]
    )

    report = {
        "evaluation": "fact_extraction",

        "dataset_version": dataset.get(
            "dataset_version",
            "unknown"
        ),

        "reference_date": (
            REFERENCE_DATE.isoformat()
        ),

        "total_cases": total,

        "baseline": {
            "summary": baseline_summary,
            "results": baseline_results
        },

        "hybrid": {
            "summary": hybrid_summary,
            "results": hybrid_results
        },

        "comparison": comparison
    }

    output = save_results(
        "fact_extraction_results.json",
        report
    )

    failures = {
        "baseline_failures": [
            result
            for result in baseline_results
            if not result["success"]
            or not result["exact_match"]
        ],

        "hybrid_failures": [
            result
            for result in hybrid_results
            if not result["success"]
            or not result["exact_match"]
        ]
    }

    failure_output = save_results(
        "fact_extraction_failures.json",
        failures
    )

    print("\n===== EVALUATION REPORTS =====")

    print("Full report:", output)

    print("Failure analysis:", failure_output)

    if hybrid_summary["runtime_errors"]:

        print(
            "\nWARNING: Runtime errors occurred. "
            "Inspect the failure report before "
            "interpreting accuracy."
        )

    return report


if __name__ == "__main__":

    run_evaluation()
