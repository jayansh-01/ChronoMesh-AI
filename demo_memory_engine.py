
from pathlib import Path
from tempfile import TemporaryDirectory

from backend import database

from core.memory_engine import (
    process_memory,
    get_memory_events
)


def run_demo():

    original_path = database.DB_PATH

    with TemporaryDirectory() as temp_dir:

        database.DB_PATH = (
            Path(temp_dir) / "demo.db"
        )

        try:

            database.initialize_database()

            scenarios = [
                {
                    "object_value": "3.10",
                    "content": "Server A uses Python 3.10.",
                    "source": "Deployment log",
                    "confidence": 0.95,
                    "valid_from": "2026-11-01"
                },
                {
                    "object_value": "3.10",
                    "content": "Server A runs Python 3.10.",
                    "source": "System administrator",
                    "confidence": 0.97,
                    "valid_from": "2026-11-10"
                },
                {
                    "object_value": "3.12",
                    "content": "Server A migrated to Python 3.12.",
                    "source": "Verified migration log",
                    "confidence": 0.98,
                    "valid_from": "2026-12-01",
                    "is_update": True
                },
                {
                    "object_value": "3.13",
                    "content": "Server A uses Python 3.13.",
                    "source": "Unverified message",
                    "confidence": 0.30,
                    "valid_from": "2026-12-01"
                }
            ]

            for scenario in scenarios:

                result = process_memory(
                    subject="Server A",
                    predicate="Python version",
                    context="production",
                    **scenario
                )

                print("\nInput:", scenario["content"])
                print("Action:", result["action"])
                print("Reason:", result["reason"])
                print("Status:", result["status"])
                print("-" * 50)

            print("\n===== STORED MEMORIES =====")

            for memory in database.get_all_memories():

                print(
                    memory["object"],
                    "|", memory["status"],
                    "| Confidence:", memory["confidence"],
                    "| Valid from:", memory["valid_from"],
                    "| Valid to:", memory["valid_to"]
                )

            print("\n===== AUDIT HISTORY =====")

            for event in get_memory_events():

                print(
                    event["action"],
                    "|", event["reason"]
                )

        finally:

            database.DB_PATH = original_path


if __name__ == "__main__":
    run_demo()
