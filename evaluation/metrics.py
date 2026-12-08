
from statistics import mean


def normalize(value):
    """Normalize text before comparison."""

    if value is None:
        return ""

    return " ".join(
        str(value).strip().casefold().split()
    )


def accuracy(expected, predicted):
    """Calculate classification accuracy."""

    if len(expected) != len(predicted):

        raise ValueError(
            "Expected and predicted lengths must match."
        )

    if not expected:

        return 0.0

    correct = sum(
        actual == prediction
        for actual, prediction
        in zip(expected, predicted)
    )

    return correct / len(expected)


def classification_metrics(
    expected,
    predicted,
    labels=None
):
    """Calculate per-class and macro metrics."""

    if len(expected) != len(predicted):

        raise ValueError(
            "Expected and predicted lengths must match."
        )

    if labels is None:

        labels = sorted(
            set(expected) | set(predicted)
        )

    per_class = {}

    for label in labels:

        tp = sum(
            actual == label and prediction == label
            for actual, prediction
            in zip(expected, predicted)
        )

        fp = sum(
            actual != label and prediction == label
            for actual, prediction
            in zip(expected, predicted)
        )

        fn = sum(
            actual == label and prediction != label
            for actual, prediction
            in zip(expected, predicted)
        )

        precision = (
            tp / (tp + fp)
            if tp + fp else 0.0
        )

        recall = (
            tp / (tp + fn)
            if tp + fn else 0.0
        )

        f1 = (
            2 * precision * recall
            / (precision + recall)
            if precision + recall else 0.0
        )

        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn
        }

    return {
        "total_cases": len(expected),
        "accuracy": accuracy(expected, predicted),
        "macro_precision": mean(
            item["precision"]
            for item in per_class.values()
        ) if per_class else 0.0,
        "macro_recall": mean(
            item["recall"]
            for item in per_class.values()
        ) if per_class else 0.0,
        "macro_f1": mean(
            item["f1"]
            for item in per_class.values()
        ) if per_class else 0.0,
        "per_class": per_class
    }


def evaluate_fact(expected, predicted):
    """Compare structured fact extraction results."""

    if not isinstance(predicted, dict):

        predicted = {}

    fields = [
        "subject",
        "predicate",
        "object"
    ]

    matches = {}

    for field in fields:

        matches[field] = (
            field in predicted
            and normalize(expected.get(field))
            == normalize(predicted.get(field))
        )

    return {
        "subject_correct": matches["subject"],
        "predicate_correct": matches["predicate"],
        "object_correct": matches["object"],
        "exact_match": all(matches.values()),
        "field_accuracy": (
            sum(matches.values()) / len(fields)
        )
    }


def summarize_fact_results(results):
    """Calculate aggregate fact extraction metrics."""

    total = len(results)

    if not total:

        return {
            "total_cases": 0,
            "subject_accuracy": 0.0,
            "predicate_accuracy": 0.0,
            "object_accuracy": 0.0,
            "exact_match_accuracy": 0.0,
            "field_accuracy": 0.0
        }

    return {
        "total_cases": total,
        "subject_accuracy": mean(
            result["subject_correct"]
            for result in results
        ),
        "predicate_accuracy": mean(
            result["predicate_correct"]
            for result in results
        ),
        "object_accuracy": mean(
            result["object_correct"]
            for result in results
        ),
        "exact_match_accuracy": mean(
            result["exact_match"]
            for result in results
        ),
        "field_accuracy": mean(
            result["field_accuracy"]
            for result in results
        )
    }


def hit_at_k(expected_ids, retrieved_ids, k=5):
    """Check whether a relevant result appears in top K."""

    if k <= 0:

        raise ValueError("K must be positive.")

    relevant = set(expected_ids)

    if not relevant:

        return None

    return float(
        bool(
            relevant.intersection(
                retrieved_ids[:k]
            )
        )
    )


def precision_at_k(
    expected_ids,
    retrieved_ids,
    k=5
):
    """Calculate precision among the top K results."""

    if k <= 0:

        raise ValueError("K must be positive.")

    relevant = set(expected_ids)

    retrieved = set(retrieved_ids[:k])

    return len(
        relevant.intersection(retrieved)
    ) / k


def recall_at_k(
    expected_ids,
    retrieved_ids,
    k=5
):
    """Calculate recall among the top K results."""

    if k <= 0:

        raise ValueError("K must be positive.")

    relevant = set(expected_ids)

    if not relevant:

        return None

    retrieved = set(retrieved_ids[:k])

    return (
        len(relevant.intersection(retrieved))
        / len(relevant)
    )


def reciprocal_rank(expected_ids, retrieved_ids):
    """Calculate reciprocal rank of the first relevant result."""

    relevant = set(expected_ids)

    if not relevant:

        return None

    for rank, memory_id in enumerate(
        retrieved_ids,
        start=1
    ):

        if memory_id in relevant:

            return 1.0 / rank

    return 0.0


def exact_retrieval_match(
    expected_ids,
    retrieved_ids
):
    """Compare complete retrieved and expected ID sets."""

    return float(
        set(expected_ids) == set(retrieved_ids)
    )


def summarize_latency(latencies):
    """Summarize execution times in milliseconds."""

    if not latencies:

        return {
            "count": 0,
            "average_ms": 0.0,
            "minimum_ms": 0.0,
            "maximum_ms": 0.0,
            "median_ms": 0.0,
            "p95_ms": 0.0
        }

    from statistics import median
    from math import ceil

    ordered = sorted(latencies)

    index = ceil(0.95 * len(ordered)) - 1

    return {
        "count": len(ordered),
        "average_ms": mean(ordered),
        "minimum_ms": ordered[0],
        "maximum_ms": ordered[-1],
        "median_ms": median(ordered),
        "p95_ms": ordered[index]
    }
