
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from backend import database
from core.memory_engine import (
    process_memory,
    get_memory_events
)


def seed_memory(
    version,
    confidence,
    source,
    valid_from
):
    """Simulate an existing imported legacy memory."""

    conn = database.get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO memories (
                subject,
                predicate,
                object,
                content,
                source,
                confidence,
                context,
                valid_from,
                valid_to,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "Server A",
            "Python version",
            version,
            f"Server A uses Python {version}.",
            source,
            confidence,
            "production",
            valid_from,
            None,
            "active"
        ))

        conn.commit()

        return cursor.lastrowid

    finally:
        conn.close()


def display_memories():

    for memory in database.get_all_memories():

        print(
            f"ID: {memory['id']} | "
            f"Version: {memory['object']} | "
            f"Status: {memory['status']} | "
            f"Confidence: {memory['confidence']}"
        )

        print(
            f"Source: {memory['source']}"
        )

        print(
            f"Valid from: {memory['valid_from']} | "
            f"Valid to: {memory['valid_to']}"
        )

        print("-" * 60)


def run_demo():

    original_path = database.DB_PATH

    try:

        with TemporaryDirectory() as temp_dir:

            database.DB_PATH = (
                Path(temp_dir) / "multi_memory_demo.db"
            )

            database.initialize_database()

            first_id = seed_memory(
                version="3.9",
                confidence=0.65,
                source="Legacy configuration record",
                valid_from="2026-10-01"
            )

            second_id = seed_memory(
                version="3.10",
                confidence=0.75,
                source="Old server report",
                valid_from="2026-11-01"
            )

            print("\n===== BEFORE UPDATE =====\n")

            display_memories()

            print("\n===== INCOMING MEMORY =====\n")

            incoming = (
                "Server A migrated to Python 3.12."
            )

            print("Content:", incoming)

            print("Source: Verified deployment log")

            print("Confidence: 0.98")

            result = process_memory(
                subject="Server A",
                predicate="Python version",
                object_value="3.12",
                content=incoming,
                source="Verified deployment log",
                confidence=0.98,
                context="production",
                valid_from="2026-12-01",
                is_update=True
            )

            print("\n===== AI DECISION =====\n")

            print(json.dumps(
                result,
                indent=4,
                default=str
            ))

            print("\n===== AFTER UPDATE =====\n")

            display_memories()

            print("\n===== AUDIT HISTORY =====\n")

            for event in get_memory_events():

                print(
                    f"Action: {event['action']}"
                )

                print(
                    f"Old memory: {event['old_memory_id']}"
                )

                print(
                    f"New memory: {event['new_memory_id']}"
                )

                print(
                    f"Reason: {event['reason']}"
                )

                print("-" * 60)

            print("\n===== VERIFICATION =====\n")

            memories = database.get_all_memories()

            by_id = {
                memory["id"]: memory
                for memory in memories
            }

            old_memories_archived = all(
                by_id[memory_id]["status"] == "historical"
                for memory_id in [first_id, second_id]
            )

            active_memories = [
                memory for memory in memories
                if memory["status"] == "active"
            ]

            correct_active_memory = (
                len(active_memories) == 1
                and active_memories[0]["object"] == "3.12"
            )

            correct_intervals = all(
                by_id[memory_id]["valid_to"] == "2026-12-01"
                for memory_id in [first_id, second_id]
            )

            checks = {
                "Correct AI action":
                    result["action"] == "REPLACE",

                "Old memories archived":
                    old_memories_archived,

                "Correct active memory":
                    correct_active_memory,

                "Correct historical intervals":
                    correct_intervals
            }

            for name, passed in checks.items():

                status = "PASS" if passed else "FAIL"

                print(f"{name}: {status}")

            print(
                f"\nChecks passed: "
                f"{sum(checks.values())}/{len(checks)}"
            )

            if all(checks.values()):
                print(
                    "\nMulti-memory demonstration successful."
                )
            else:
                print(
                    "\nDemonstration requires investigation."
                )

    finally:

        database.DB_PATH = original_path


if __name__ == "__main__":
    run_demo()
