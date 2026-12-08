
import json

from pathlib import Path
from collections import Counter


BASE_DIR = Path(
    __file__
).resolve().parents[1]

DATASET_PATH = (
    BASE_DIR
    / "datasets"
    / "chronomesh_evaluation_v0_1.json"
)

RESULTS_DIR = (
    BASE_DIR
    / "evaluation"
    / "results"
)


REQUIRED_CATEGORIES = [
    "fact_extraction",
    "contradiction_detection",
    "memory_decisions",
    "retrieval_corpus",
    "retrieval_queries"
]


def validate_dataset(data):
    """Validate the basic evaluation dataset structure."""

    if not isinstance(data, dict):

        raise ValueError(
            "Dataset must contain a JSON object."
        )

    for category in REQUIRED_CATEGORIES:

        if category not in data:

            raise ValueError(
                f"Missing dataset category: {category}"
            )

        if not isinstance(data[category], list):

            raise ValueError(
                f"{category} must contain a list."
            )

        if not data[category]:

            raise ValueError(
                f"{category} cannot be empty."
            )

        ids = []

        for item in data[category]:

            if not isinstance(item, dict):

                raise ValueError(
                    f"Invalid record in {category}."
                )

            if not isinstance(
                item.get("id"), str
            ) or not item["id"].strip():

                raise ValueError(
                    f"Missing or invalid ID in {category}."
                )

            ids.append(item["id"])

        duplicates = [
            item_id
            for item_id, count
            in Counter(ids).items()
            if count > 1
        ]

        if duplicates:

            raise ValueError(
                f"Duplicate IDs in {category}: "
                f"{duplicates}"
            )

    for case in data["fact_extraction"]:

        if not isinstance(case.get("text"), str):

            raise ValueError(
                f"Missing text in {case['id']}"
            )

        expected = case.get("expected")

        if not isinstance(expected, dict):

            raise ValueError(
                f"Invalid expected fact in {case['id']}"
            )

        for field in [
            "subject",
            "predicate",
            "object"
        ]:

            if field not in expected:

                raise ValueError(
                    f"Missing {field} in {case['id']}"
                )

    valid_relationships = {
        "entailment",
        "contradiction",
        "neutral"
    }

    for case in data["contradiction_detection"]:

        if case.get("expected") not in valid_relationships:

            raise ValueError(
                f"Invalid NLI label in {case['id']}"
            )

    valid_actions = {
        "CREATE",
        "MODIFY",
        "REPLACE",
        "REJECT",
        "COEXIST"
    }

    for case in data["memory_decisions"]:

        if case.get("expected_action") not in valid_actions:

            raise ValueError(
                f"Invalid decision label in {case['id']}"
            )

    corpus_ids = {
        memory["id"]
        for memory in data["retrieval_corpus"]
    }

    for query in data["retrieval_queries"]:

        expected_ids = query.get(
            "expected_memory_ids"
        )

        if not isinstance(expected_ids, list):

            raise ValueError(
                f"Invalid retrieval labels in {query['id']}"
            )

        unknown_ids = (
            set(expected_ids) - corpus_ids
        )

        if unknown_ids:

            raise ValueError(
                f"Unknown memory IDs in "
                f"{query['id']}: {unknown_ids}"
            )

    return True


def load_dataset(path=None):
    """Load and validate the evaluation dataset."""

    if path is None:

        path = DATASET_PATH

    path = Path(path)

    if not path.exists():

        raise FileNotFoundError(
            f"Dataset not found: {path}"
        )

    with path.open(
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    validate_dataset(data)

    return data


def get_dataset_statistics(data):
    """Return evaluation dataset statistics."""

    counts = {
        category: len(data[category])
        for category in REQUIRED_CATEGORIES
    }

    total = sum(
        count
        for category, count in counts.items()
        if category != "retrieval_corpus"
    )

    return {
        "dataset_version": data.get(
            "dataset_version", "unknown"
        ),
        "category_counts": counts,
        "total_cases": total,
        "contradiction_labels": dict(
            Counter(
                case["expected"]
                for case
                in data["contradiction_detection"]
            )
        ),
        "decision_labels": dict(
            Counter(
                case["expected_action"]
                for case
                in data["memory_decisions"]
            )
        ),
        "retrieval_groups": dict(
            Counter(
                case.get("group", "unknown")
                for case
                in data["retrieval_queries"]
            )
        )
    }


def save_results(filename, results):
    """Save evaluation results as JSON."""

    if Path(filename).name != filename:

        raise ValueError(
            "Provide a filename, not a directory path."
        )

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    path = RESULTS_DIR / filename

    with path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    return path


if __name__ == "__main__":

    dataset = load_dataset()

    statistics = get_dataset_statistics(
        dataset
    )

    print(
        "\n===== DATASET VALIDATION ====="
    )

    print(
        json.dumps(
            statistics,
            indent=4
        )
    )

    output = save_results(
        "dataset_statistics.json",
        statistics
    )

    print("\nDataset validation passed.")

    print("Statistics saved to:", output)
