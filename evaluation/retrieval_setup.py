
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from backend import database


# =========================================================
# SECTION 1: CORPUS VALIDATION
# =========================================================

def validate_corpus_record(memory):

    required_fields = [
        "id",
        "subject",
        "predicate",
        "content",
        "confidence",
        "context",
        "valid_from",
        "status"
    ]

    for field in required_fields:

        if field not in memory:

            raise ValueError(
                f"Missing corpus field {field} "
                f"in {memory.get('id')}"
            )

    if (
        "object" not in memory
        and "object_value" not in memory
    ):

        raise ValueError(
            f"Missing object in {memory['id']}"
        )


# =========================================================
# SECTION 2: POPULATE TEMPORARY DATABASE
# =========================================================

def seed_retrieval_corpus(corpus):

    dataset_to_database = {}

    database_to_dataset = {}

    for memory in corpus:

        validate_corpus_record(memory)

        dataset_id = memory["id"]

        if dataset_id in dataset_to_database:

            raise ValueError(
                f"Duplicate corpus ID: {dataset_id}"
            )

        database_id = database.add_memory(

            subject=memory["subject"],

            predicate=memory["predicate"],

            object_value=memory.get(
                "object",
                memory.get("object_value")
            ),

            content=memory["content"],

            source=memory.get(
                "source",
                "Synthetic evaluation corpus"
            ),

            confidence=memory["confidence"],

            context=memory["context"],

            valid_from=memory["valid_from"],

            valid_to=memory.get("valid_to"),

            status=memory["status"]
        )

        dataset_to_database[dataset_id] = (
            database_id
        )

        database_to_dataset[database_id] = (
            dataset_id
        )

    return {
        "dataset_to_database": (
            dataset_to_database
        ),

        "database_to_dataset": (
            database_to_dataset
        )
    }


# =========================================================
# SECTION 3: ISOLATED DATABASE
# =========================================================

@contextmanager
def evaluation_database(corpus):

    original_path = database.DB_PATH

    with TemporaryDirectory(
        prefix="chronomesh_eval_"
    ) as directory:

        temporary_path = (
            Path(directory)
            / "retrieval_evaluation.db"
        )

        try:

            database.DB_PATH = temporary_path

            database.initialize_database()

            mapping = seed_retrieval_corpus(
                corpus
            )

            stored = database.get_all_memories()

            if len(stored) != len(corpus):

                raise RuntimeError(
                    "Evaluation corpus was not "
                    "completely inserted."
                )

            yield {
                "database_path": str(
                    temporary_path
                ),

                "corpus_size": len(corpus),

                **mapping
            }

        finally:

            # Always restore the original database,
            # even if evaluation fails.
            database.DB_PATH = original_path


# =========================================================
# SECTION 4: DATASET ID MAPPING
# =========================================================

def map_result_ids(results, mapping):

    reverse_mapping = mapping[
        "database_to_dataset"
    ]

    mapped_ids = []

    for result in results:

        database_id = result["id"]

        if database_id not in reverse_mapping:

            raise ValueError(
                f"Unknown database memory ID: "
                f"{database_id}"
            )

        mapped_ids.append(
            reverse_mapping[database_id]
        )

    return mapped_ids


def serialize_results(results, mapping):

    reverse_mapping = mapping[
        "database_to_dataset"
    ]

    serialized = []

    for result in results:

        item = dict(result)

        item["dataset_id"] = (
            reverse_mapping[result["id"]]
        )

        serialized.append(item)

    return serialized


# =========================================================
# SECTION 5: VERIFY DATABASE ISOLATION
# =========================================================

if __name__ == "__main__":

    from evaluation.dataset_loader import (
        load_dataset
    )

    dataset = load_dataset()

    original_path = database.DB_PATH

    print(
        "\n===== RETRIEVAL DATABASE SETUP ====="
    )

    print(
        "Original database:",
        original_path
    )

    with evaluation_database(
        dataset["retrieval_corpus"]
    ) as setup:

        print(
            "Evaluation database:",
            setup["database_path"]
        )

        print(
            "Corpus size:",
            setup["corpus_size"]
        )

        print("\nMemory ID mapping:")

        for dataset_id, database_id in (
            setup["dataset_to_database"].items()
        ):

            print(
                dataset_id,
                "->",
                database_id
            )

    assert database.DB_PATH == original_path

    assert not Path(
        setup["database_path"]
    ).exists()

    print(
        "\nOriginal database restored."
    )

    print(
        "Temporary database removed."
    )

    print(
        "Evaluation setup completed."
    )
