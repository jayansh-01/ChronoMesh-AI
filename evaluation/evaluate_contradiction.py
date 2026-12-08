
import json

from time import perf_counter

from core.contradiction import (
    detect_relationship,
    MODEL_NAME
)

from evaluation.dataset_loader import (
    load_dataset,
    save_results
)

from evaluation.metrics import (
    classification_metrics,
    summarize_latency
)


LABELS = [
    "entailment",
    "contradiction",
    "neutral"
]


# =========================================================
# SECTION 1: DATASET FIELD RESOLUTION
# =========================================================

def get_statement(case, possible_keys):

    for key in possible_keys:

        value = case.get(key)

        if isinstance(value, str) and value.strip():

            return value

        if isinstance(value, dict):

            content = value.get("content")

            if isinstance(content, str) and content.strip():

                return content

    raise ValueError(
        f"Missing statement in case {case.get('id')}. "
        f"Available fields: {list(case.keys())}"
    )


def prepare_case(case):
    """Resolve and validate NLI input fields."""

    existing = get_statement(
        case,
        [
            "existing",
            "existing_memory",
            "existing_statement",
            "premise",
            "statement1",
            "statement_1",
            "sentence1",
            "sentence_a",
            "text_a"
        ]
    )

    incoming = get_statement(
        case,
        [
            "new",
            "new_memory",
            "new_statement",
            "incoming",
            "incoming_statement",
            "hypothesis",
            "statement2",
            "statement_2",
            "sentence2",
            "sentence_b",
            "text_b"
        ]
    )

    expected = case["expected"].strip().lower()

    if expected not in LABELS:

        raise ValueError(
            f"Invalid expected label: {expected}"
        )

    return {
        "id": case["id"],
        "existing": existing,
        "incoming": incoming,
        "expected": expected
    }


# =========================================================
# SECTION 2: EVALUATE INDIVIDUAL CASE
# =========================================================

def evaluate_case(case):

    start = perf_counter()

    predicted = "runtime_error"

    confidence = None

    probabilities = {}

    error_message = None

    try:

        result = detect_relationship(
            case["existing"],
            case["incoming"]
        )

        predicted = result[
            "relationship"
        ].strip().lower()

        if predicted not in LABELS:

            raise ValueError(
                f"Unexpected model label: {predicted}"
            )

        confidence = float(
            result["confidence"]
        )

        probabilities = {
            label: float(score)
            for label, score
            in result["probabilities"].items()
        }

    except Exception as error:

        predicted = "runtime_error"

        error_message = str(error)

    latency = (
        perf_counter() - start
    ) * 1000

    return {
        "id": case["id"],

        "existing": case["existing"],

        "incoming": case["incoming"],

        "expected": case["expected"],

        "predicted": predicted,

        "confidence": confidence,

        "probabilities": probabilities,

        "correct": (
            predicted == case["expected"]
        ),

        "latency_ms": latency,

        "error": error_message
    }


# =========================================================
# SECTION 3: CONFUSION MATRIX
# =========================================================

def build_confusion_matrix(results):

    predicted_labels = LABELS.copy()

    if any(
        result["predicted"] == "runtime_error"
        for result in results
    ):

        predicted_labels.append(
            "runtime_error"
        )

    matrix = {
        expected: {
            predicted: 0
            for predicted in predicted_labels
        }
        for expected in LABELS
    }

    for result in results:

        expected = result["expected"]

        predicted = result["predicted"]

        matrix[expected][predicted] += 1

    return matrix


# =========================================================
# SECTION 4: AGGREGATE METRICS
# =========================================================

def summarize_results(results):

    expected = [
        result["expected"]
        for result in results
    ]

    predicted = [
        result["predicted"]
        for result in results
    ]

    summary = classification_metrics(
        expected,
        predicted,
        labels=LABELS
    )

    correct = [
        result
        for result in results
        if result["correct"]
    ]

    incorrect = [
        result
        for result in results
        if not result["correct"]
    ]

    successful = [
        result
        for result in results
        if result["error"] is None
    ]

    runtime_errors = [
        result
        for result in results
        if result["error"] is not None
    ]

    high_confidence_errors = [
        result
        for result in incorrect
        if result["confidence"] is not None
        and result["confidence"] >= 0.80
    ]

    confidences = [
        result["confidence"]
        for result in successful
    ]

    summary.update({

        "correct_predictions": len(correct),

        "incorrect_predictions": len(incorrect),

        "successful_predictions": len(successful),

        "runtime_errors": len(runtime_errors),

        "prediction_coverage": (
            len(successful) / len(results)
            if results else 0.0
        ),

        "average_model_confidence": (
            sum(confidences) / len(confidences)
            if confidences else None
        ),

        "high_confidence_error_count": (
            len(high_confidence_errors)
        ),

        "high_confidence_error_ids": [
            result["id"]
            for result in high_confidence_errors
        ],

        "latency": summarize_latency([
            result["latency_ms"]
            for result in results
        ]),

        "latency_excluding_first_case": (
            summarize_latency([
                result["latency_ms"]
                for result in results[1:]
            ])
        ),

        "confusion_matrix": (
            build_confusion_matrix(results)
        )
    })

    return summary


# =========================================================
# SECTION 5: TERMINAL REPORT
# =========================================================

def print_summary(summary):

    print(
        "\n===== CONTRADICTION DETECTION RESULTS ====="
    )

    print(
        "Total cases:",
        summary["total_cases"]
    )

    print(
        "Correct predictions:",
        summary["correct_predictions"]
    )

    print(
        "Incorrect predictions:",
        summary["incorrect_predictions"]
    )

    print(
        "Runtime errors:",
        summary["runtime_errors"]
    )

    print(
        "Accuracy:",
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

    print(
        "Prediction coverage:",
        f"{summary['prediction_coverage']:.2%}"
    )

    confidence = summary[
        "average_model_confidence"
    ]

    print(
        "Average model confidence:",
        f"{confidence:.2%}"
        if confidence is not None
        else "N/A"
    )

    print(
        "High-confidence incorrect predictions:",
        summary["high_confidence_error_count"]
    )

    print("\n===== PER-CLASS PERFORMANCE =====")

    for label in LABELS:

        metrics = summary["per_class"][label]

        print(f"\nRelationship: {label}")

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

    print(
        "Rows: expected labels"
    )

    print(
        "Columns: predicted labels"
    )

    matrix = summary["confusion_matrix"]

    columns = list(
        matrix[LABELS[0]].keys()
    )

    print(
        f"{'Expected':<18}"
        + "".join(
            f"{label:>18}"
            for label in columns
        )
    )

    for label in LABELS:

        print(
            f"{label:<18}"
            + "".join(
                f"{matrix[label][prediction]:>18}"
                for prediction in columns
            )
        )

    print("\n===== LATENCY =====")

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

    print(
        "Average excluding first case:",
        f"{summary['latency_excluding_first_case']['average_ms']:.2f} ms"
    )


# =========================================================
# SECTION 6: MAIN EVALUATION
# =========================================================

def run_evaluation():

    dataset = load_dataset()

    cases = [
        prepare_case(case)
        for case
        in dataset["contradiction_detection"]
    ]

    results = []

    total = len(cases)

    print(
        "\n===== CHRONOMESH NLI EVALUATION ====="
    )

    print("Model:", MODEL_NAME)

    print("Evaluation cases:", total)

    for index, case in enumerate(
        cases,
        start=1
    ):

        result = evaluate_case(case)

        results.append(result)

        if result["error"] is not None:

            status = "ERROR"

        elif result["correct"]:

            status = "CORRECT"

        else:

            status = "INCORRECT"

        confidence = result["confidence"]

        confidence_text = (
            f"{confidence:.2%}"
            if confidence is not None
            else "N/A"
        )

        print(
            f"[{index}/{total}]",
            result["id"],
            status,
            f"Expected={result['expected']}",
            f"Predicted={result['predicted']}",
            f"Confidence={confidence_text}",
            flush=True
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
    ]

    report = {

        "evaluation": "contradiction_detection",

        "model": MODEL_NAME,

        "dataset_version": dataset.get(
            "dataset_version",
            "unknown"
        ),

        "summary": summary,

        "results": results
    }

    output = save_results(
        "contradiction_results.json",
        report
    )

    failure_output = save_results(
        "contradiction_failures.json",
        {
            "total_failures": len(failures),
            "failures": failures
        }
    )

    print("\n===== EVALUATION REPORTS =====")

    print("Full report:", output)

    print("Failure analysis:", failure_output)

    if summary["runtime_errors"]:

        print(
            "\nWARNING: Runtime errors occurred. "
            "Resolve execution errors before "
            "interpreting model accuracy."
        )

    return report


if __name__ == "__main__":

    run_evaluation()
