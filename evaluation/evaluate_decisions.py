
import json

from copy import deepcopy
from time import perf_counter

from core.decision_engine import make_decision
from core.conflict_resolver import resolve_conflicts

from evaluation.dataset_loader import (
    load_dataset,
    save_results
)

from evaluation.metrics import (
    classification_metrics,
    summarize_latency
)


ACTIONS = [
    "CREATE",
    "MODIFY",
    "REPLACE",
    "REJECT",
    "COEXIST"
]


# =========================================================
# SECTION 1: DATASET PREPARATION
# =========================================================

def prepare_memory(memory, memory_id):

    if not isinstance(memory, dict):

        raise ValueError(
            "Memory must be a dictionary."
        )

    result = deepcopy(memory)

    result.setdefault("id", memory_id)

    if "object" not in result:

        if "object_value" in result:

            result["object"] = result["object_value"]

    required_fields = [
        "subject",
        "predicate",
        "object",
        "content",
        "valid_from"
    ]

    for field in required_fields:

        if field not in result:

            raise ValueError(
                f"Missing memory field: {field}"
            )

    result.setdefault(
        "source",
        "Synthetic evaluation source"
    )

    result.setdefault("confidence", 0.90)

    result.setdefault("context", "general")

    result.setdefault("status", "active")

    result.setdefault("is_update", False)

    return result


def prepare_case(case):

    existing = case.get(
        "existing",
        case.get("existing_memories")
    )

    if existing is None:

        existing = []

    elif isinstance(existing, dict):

        existing = [existing] if existing else []

    if not isinstance(existing, list):

        raise ValueError(
            f"Invalid existing memories in {case['id']}"
        )

    existing_memories = [
        prepare_memory(memory, index)
        for index, memory in enumerate(
            existing,
            start=1
        )
    ]

    incoming = case.get(
        "new",
        case.get("new_memory")
    )

    new_memory = prepare_memory(
        incoming,
        len(existing_memories) + 1
    )

    expected = case["expected_action"]

    if expected not in ACTIONS:

        raise ValueError(
            f"Invalid expected action: {expected}"
        )

    return {
        "id": case["id"],
        "existing_memories": existing_memories,
        "new_memory": new_memory,
        "expected_action": expected
    }


# =========================================================
# SECTION 2: INDIVIDUAL DECISION EVALUATION
# =========================================================

def evaluate_case(case):

    start = perf_counter()

    predicted = "runtime_error"

    reason = None

    error = None

    decision_details = None

    nli_evaluations = []

    def actual_decision(existing, incoming):

        result = make_decision(
            existing,
            incoming
        )

        nli_evaluations.append({
            "memory_id": existing["id"],
            **result
        })

        return result

    try:

        decision = resolve_conflicts(
            existing_memories=case["existing_memories"],
            new_memory=case["new_memory"],
            decision_function=actual_decision
        )

        predicted = decision["action"]

        reason = decision["reason"]

        decision_details = decision

    except Exception as exception:

        error = str(exception)

    latency = (
        perf_counter() - start
    ) * 1000

    return {
        "id": case["id"],

        "existing_memories": (
            case["existing_memories"]
        ),

        "new_memory": case["new_memory"],

        "expected_action": (
            case["expected_action"]
        ),

        "predicted_action": predicted,

        "correct": (
            predicted == case["expected_action"]
        ),

        "reason": reason,

        "decision_details": decision_details,

        "nli_evaluations": nli_evaluations,

        "latency_ms": latency,

        "error": error
    }


# =========================================================
# SECTION 3: CONFUSION MATRIX
# =========================================================

def build_confusion_matrix(results):

    predicted_labels = ACTIONS.copy()

    for result in results:

        label = result["predicted_action"]

        if label not in predicted_labels:

            predicted_labels.append(label)

    matrix = {
        expected: {
            predicted: 0
            for predicted in predicted_labels
        }
        for expected in ACTIONS
    }

    for result in results:

        matrix[
            result["expected_action"]
        ][
            result["predicted_action"]
        ] += 1

    return matrix


# =========================================================
# SECTION 4: AGGREGATE METRICS
# =========================================================

def summarize_results(results):

    expected = [
        result["expected_action"]
        for result in results
    ]

    predicted = [
        result["predicted_action"]
        for result in results
    ]

    summary = classification_metrics(
        expected,
        predicted,
        labels=ACTIONS
    )

    correct = sum(
        result["correct"]
        for result in results
    )

    runtime_errors = sum(
        result["error"] is not None
        for result in results
    )

    summary.update({

        "correct_predictions": correct,

        "incorrect_predictions": (
            len(results) - correct
        ),

        "runtime_errors": runtime_errors,

        "confusion_matrix": (
            build_confusion_matrix(results)
        ),

        "latency": summarize_latency([
            result["latency_ms"]
            for result in results
        ])
    })

    return summary


# =========================================================
# SECTION 5: STRUCTURED REASONING SAFEGUARDS
# =========================================================

def create_fact(
    subject,
    predicate,
    value,
    content
):

    return {
        "subject": subject,

        "predicate": predicate,

        "object": value,

        "content": content,

        "source": "Synthetic safeguard evaluation",

        "confidence": 0.90,

        "context": "general",

        "valid_from": "2026-10-01",

        "valid_to": None,

        "status": "active",

        "is_update": False
    }


def get_safeguard_cases():

    return [

        # NL011: Different entities.

        {
            "id": "SAFE-NL011",

            "existing": create_fact(
                "Server Atlas",
                "python version",
                "3.11",
                "Server Atlas uses Python 3.11."
            ),

            "new": create_fact(
                "Server Birch",
                "python version",
                "3.12",
                "Server Birch uses Python 3.12."
            ),

            "expected_action": "COEXIST"
        },

        # NL013: Different properties.

        {
            "id": "SAFE-NL013",

            "existing": create_fact(
                "Mira",
                "residence",
                "Pune",
                "Mira lives in Pune."
            ),

            "new": create_fact(
                "Mira",
                "preferred language",
                "Java",
                "Mira prefers Java."
            ),

            "expected_action": "COEXIST"
        },

        # NL014: Different projects.

        {
            "id": "SAFE-NL014",

            "existing": create_fact(
                "Project Aurora",
                "project status",
                "completed",
                "Project Aurora is completed."
            ),

            "new": create_fact(
                "Project Beacon",
                "project status",
                "pending",
                "Project Beacon is pending."
            ),

            "expected_action": "COEXIST"
        }
    ]


def evaluate_safeguards():

    cases = get_safeguard_cases()

    results = []

    print(
        "\n===== STRUCTURED REASONING SAFEGUARDS ====="
    )

    for raw_case in cases:

        case = prepare_case(raw_case)

        result = evaluate_case(case)

        evaluations = result["nli_evaluations"]

        nli_relationship = (
            evaluations[0]["nli_relationship"]
            if evaluations else None
        )

        nli_confidence = (
            evaluations[0]["nli_confidence"]
            if evaluations else None
        )

        false_contradiction = (
            nli_relationship == "contradiction"
        )

        corrected = (
            false_contradiction
            and result["correct"]
        )

        result["nli_relationship"] = (
            nli_relationship
        )

        result["nli_confidence"] = (
            nli_confidence
        )

        result["false_contradiction"] = (
            false_contradiction
        )

        result["corrected_by_safeguard"] = (
            corrected
        )

        results.append(result)

        print("\nCase:", result["id"])

        print(
            "Neural prediction:",
            nli_relationship
        )

        print(
            "Neural confidence:",
            f"{nli_confidence:.2%}"
            if nli_confidence is not None
            else "N/A"
        )

        print(
            "Expected action:",
            result["expected_action"]
        )

        print(
            "Hybrid decision:",
            result["predicted_action"]
        )

        print(
            "Reason:",
            result["reason"]
        )

        print(
            "Result:",
            "CORRECT"
            if result["correct"]
            else "INCORRECT"
        )

        if result["error"]:

            print(
                "Runtime error:",
                result["error"]
            )

    total = len(results)

    correct = sum(
        result["correct"]
        for result in results
    )

    false_contradictions = sum(
        result["false_contradiction"]
        for result in results
    )

    corrected = sum(
        result["corrected_by_safeguard"]
        for result in results
    )

    summary = {
        "total_cases": total,

        "correct_decisions": correct,

        "decision_accuracy": (
            correct / total
            if total else 0.0
        ),

        "nli_false_contradictions": (
            false_contradictions
        ),

        "false_contradictions_corrected": (
            corrected
        ),

        "correction_rate": (
            corrected / false_contradictions
            if false_contradictions
            else None
        ),

        "runtime_errors": sum(
            result["error"] is not None
            for result in results
        )
    }

    print("\n===== SAFEGUARD SUMMARY =====")

    print(
        "Correct decisions:",
        f"{correct}/{total}"
    )

    print(
        "Safeguard decision accuracy:",
        f"{summary['decision_accuracy']:.2%}"
    )

    print(
        "NLI false contradictions:",
        false_contradictions
    )

    print(
        "False contradictions corrected:",
        corrected
    )

    rate = summary["correction_rate"]

    print(
        "Correction rate:",
        f"{rate:.2%}"
        if rate is not None else "N/A"
    )

    return {
        "summary": summary,
        "results": results
    }


# =========================================================
# SECTION 6: TERMINAL REPORT
# =========================================================

def print_summary(summary):

    print(
        "\n===== MEMORY DECISION RESULTS ====="
    )

    print(
        "Total cases:",
        summary["total_cases"]
    )

    print(
        "Correct decisions:",
        summary["correct_predictions"]
    )

    print(
        "Incorrect decisions:",
        summary["incorrect_predictions"]
    )

    print(
        "Runtime errors:",
        summary["runtime_errors"]
    )

    print(
        "Decision accuracy:",
        f"{summary['accuracy']:.2%}"
    )

    print(
        "Macro precision:",
        f"{summary['macro_precision']:.2%}"
    )

    print(
        "Macro recall:",
        f"{summary['macro_recall']:.2%}"
    )

    print(
        "Macro F1-score:",
        f"{summary['macro_f1']:.2%}"
    )

    print("\n===== PER-ACTION PERFORMANCE =====")

    for action in ACTIONS:

        metrics = summary["per_class"][action]

        print(f"\nAction: {action}")

        print(
            "Support:",
            metrics["support"]
        )

        print(
            "Precision:",
            f"{metrics['precision']:.2%}"
        )

        print(
            "Recall:",
            f"{metrics['recall']:.2%}"
        )

        print(
            "F1-score:",
            f"{metrics['f1']:.2%}"
        )

    print("\n===== CONFUSION MATRIX =====")

    matrix = summary["confusion_matrix"]

    columns = list(
        matrix[ACTIONS[0]].keys()
    )

    print(
        f"{'Expected':<15}"
        + "".join(
            f"{label:>15}"
            for label in columns
        )
    )

    for action in ACTIONS:

        print(
            f"{action:<15}"
            + "".join(
                f"{matrix[action][label]:>15}"
                for label in columns
            )
        )

    print("\n===== LATENCY =====")

    latency = summary["latency"]

    print(
        "Average latency:",
        f"{latency['average_ms']:.2f} ms"
    )

    print(
        "Median latency:",
        f"{latency['median_ms']:.2f} ms"
    )

    print(
        "P95 latency:",
        f"{latency['p95_ms']:.2f} ms"
    )


# =========================================================
# SECTION 7: MAIN EVALUATION
# =========================================================

def run_evaluation():

    dataset = load_dataset()

    cases = [
        prepare_case(case)
        for case in dataset["memory_decisions"]
    ]

    results = []

    total = len(cases)

    print(
        "\n===== CHRONOMESH MEMORY DECISION EVALUATION ====="
    )

    print("Total cases:", total)

    for index, case in enumerate(
        cases,
        start=1
    ):

        result = evaluate_case(case)

        results.append(result)

        if result["error"]:

            status = "ERROR"

        elif result["correct"]:

            status = "CORRECT"

        else:

            status = "INCORRECT"

        print(
            f"[{index}/{total}]",
            result["id"],
            status,
            f"Expected={result['expected_action']}",
            f"Predicted={result['predicted_action']}",
            flush=True
        )

        if result["error"]:

            print("Error:", result["error"])

    summary = summarize_results(results)

    print_summary(summary)

    safeguard_report = evaluate_safeguards()

    failures = [
        result
        for result in results
        if not result["correct"]
    ]

    report = {
        "evaluation": "memory_decisions",

        "dataset_version": dataset.get(
            "dataset_version",
            "unknown"
        ),

        "summary": summary,

        "results": results,

        "structured_reasoning_safeguards": (
            safeguard_report
        )
    }

    output = save_results(
        "decision_results.json",
        report
    )

    failure_output = save_results(
        "decision_failures.json",
        {
            "total_failures": len(failures),
            "failures": failures
        }
    )

    safeguard_output = save_results(
        "safeguard_results.json",
        safeguard_report
    )

    print("\n===== EVALUATION REPORTS =====")

    print("Decision report:", output)

    print("Failure analysis:", failure_output)

    print("Safeguard report:", safeguard_output)

    if (
        summary["runtime_errors"]
        or safeguard_report["summary"]["runtime_errors"]
    ):

        print(
            "\nWARNING: Runtime errors occurred. "
            "Inspect the reports before interpreting "
            "evaluation accuracy."
        )

    return report


if __name__ == "__main__":

    run_evaluation()
