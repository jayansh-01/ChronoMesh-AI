
"""Load the synthetic ChronoMesh AI demonstration dataset."""

import json
import sqlite3
import sys

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from backend import database
from core.memory_engine import process_memory
from core.dependency_engine import add_dependency


DEMO_DIR = ROOT / "demo"

DATASET_PATH = DEMO_DIR / "demo_dataset.json"

DEMO_DB = DEMO_DIR / "chronomesh_demo.db"

MAPPING_PATH = DEMO_DIR / "memory_mapping.json"


def load_dataset():

    with DATASET_PATH.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)


def configure_database():

    original_path = Path(
        database.DB_PATH
    ).resolve()

    demo_path = DEMO_DB.resolve()

    if original_path == demo_path:

        raise RuntimeError(
            "Unsafe database configuration."
        )

    if DEMO_DB.exists():

        raise FileExistsError(
            "Demonstration database already exists. "
            "Preserve or rename it before loading "
            "a new demonstration."
        )

    database.DB_PATH = demo_path

    print("Application database:", original_path)

    print("Demonstration database:", demo_path)

    database.initialize_database()

    if not DEMO_DB.is_file():

        raise RuntimeError(
            "Demonstration database was not created."
        )


def find_memory_id(memory):

    with sqlite3.connect(DEMO_DB) as conn:

        rows = conn.execute(
            """
            SELECT id
            FROM memories

            WHERE subject = ? COLLATE NOCASE

            AND predicate = ? COLLATE NOCASE

            AND object = ? COLLATE NOCASE

            AND context = ? COLLATE NOCASE

            AND status = 'active'

            ORDER BY id DESC
            """,

            (
                memory["subject"],
                memory["predicate"],
                memory["object"],
                memory["context"]
            )

        ).fetchall()

    if len(rows) != 1:

        raise RuntimeError(
            f"Unexpected memory matches for "
            f"{memory['key']}: {rows}"
        )

    return rows[0][0]


def load_memories(dataset):

    mapping = {}

    print("\n===== LOADING INITIAL MEMORIES =====")

    for memory in dataset["initial_memories"]:

        result = process_memory(

            subject=memory["subject"],

            predicate=memory["predicate"],

            object_value=memory["object"],

            content=memory["content"],

            source=memory["source"],

            confidence=memory["confidence"],

            context=memory["context"],

            valid_from=memory["valid_from"]

        )

        memory_id = find_memory_id(memory)

        mapping[memory["key"]] = memory_id

        print(
            f"[PASS] ID {memory_id}: "
            f"{memory['content']} "
            f"[{memory['context']}]"
        )

        print("Decision result:", result)

    return mapping


def load_dependencies(dataset, mapping):

    print("\n===== LOADING DEPENDENCIES =====")

    for dependency in dataset["dependencies"]:

        dependent_id = mapping[
            dependency["dependent"]
        ]

        required_id = mapping[
            dependency["required"]
        ]

        result = add_dependency(

            dependent_memory_id=dependent_id,

            required_memory_id=required_id,

            reason=dependency["reason"]

        )

        print(
            f"{dependency['dependent']} "
            f"DEPENDS_ON "
            f"{dependency['required']}"
        )

        print("Dependency result:", result)


def verify_database(dataset):

    print("\n===== DEMONSTRATION VERIFICATION =====")

    with sqlite3.connect(DEMO_DB) as conn:

        memory_count = conn.execute(
            "SELECT COUNT(*) FROM memories"
        ).fetchone()[0]

        active_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM memories
            WHERE status = 'active'
            """
        ).fetchone()[0]

        dependency_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM memory_dependencies
            """
        ).fetchone()[0]

        event_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM memory_events
            """
        ).fetchone()[0]

        evidence_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM memory_evidence
            """
        ).fetchone()[0]

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

    print("Total memories:", memory_count)

    print("Active memories:", active_count)

    print("Dependencies:", dependency_count)

    print("Decision events:", event_count)

    print("Evidence records:", evidence_count)

    print("Database integrity:", integrity)

    print("Foreign key violations:", len(violations))

    expected_memories = len(
        dataset["initial_memories"]
    )

    expected_dependencies = len(
        dataset["dependencies"]
    )

    assert memory_count == expected_memories

    assert active_count == expected_memories

    assert dependency_count == expected_dependencies

    assert event_count >= expected_memories

    assert evidence_count >= expected_memories

    assert integrity == [("ok",)]

    assert len(violations) == 0


def save_mapping(mapping):

    MAPPING_PATH.write_text(

        json.dumps(mapping, indent=2) + "\n",

        encoding="utf-8"

    )

    print("\nMemory mapping saved:", MAPPING_PATH)


def main():

    print("=" * 60)

    print("CHRONOMESH AI DEMONSTRATION LOADER")

    print("=" * 60)

    dataset = load_dataset()

    original_path = database.DB_PATH

    try:

        configure_database()

        mapping = load_memories(dataset)

        load_dependencies(dataset, mapping)

        verify_database(dataset)

        save_mapping(mapping)

    finally:

        database.DB_PATH = original_path

    print("\n===== DEMONSTRATION LOADER COMPLETED =====")

    print("Demo database:", DEMO_DB)

    print("Original database configuration restored.")

    print("ALL DEMONSTRATION CHECKS PASSED")


if __name__ == "__main__":

    main()
