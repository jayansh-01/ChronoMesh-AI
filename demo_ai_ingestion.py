
from pathlib import Path
from tempfile import TemporaryDirectory

from backend import database

from core.ai_ingestion import (
    ingest_hybrid_memory,
    confirm_hybrid_memory,
    cancel_hybrid_memory
)


def run_demo():

    original_path = database.DB_PATH

    with TemporaryDirectory() as directory:

        try:

            # Use an isolated database for demonstration.

            database.DB_PATH = str(
                Path(directory) / "demo_ai.db"
            )

            database.initialize_database()

            checks = {}

            # 1. Direct deterministic ingestion.

            print("\n===== DETERMINISTIC INGESTION =====")

            direct = ingest_hybrid_memory(
                text="Server A uses Python 3.12.",
                source="Deployment log",
                confidence=0.95
            )

            print("Action:", direct["action"])

            print(
                "Method:",
                direct["extraction_method"]
            )

            checks["Deterministic ingestion"] = (
                direct["action"] == "CREATE"
                and len(database.get_all_memories()) == 1
            )

            # 2. AI-assisted extraction.

            print("\n===== AI EXTRACTION PREVIEW =====")

            before = len(database.get_all_memories())

            preview = ingest_hybrid_memory(
                text="Python 3.11 is installed on Server B.",
                source="Verified server report",
                confidence=0.95
            )

            print("Action:", preview["action"])

            print(
                "Validation:",
                preview["validation_level"]
            )

            print("Extracted fact:", preview["fact"])

            print(
                "Confirmation required:",
                preview["requires_confirmation"]
            )

            checks["Confirmation required"] = (
                preview["action"]
                == "CONFIRMATION_REQUIRED"
            )

            checks["No premature insertion"] = (
                len(database.get_all_memories()) == before
            )

            # 3. Confirm the AI-generated fact.

            print("\n===== CONFIRMED AI INGESTION =====")

            if preview["action"] == "CONFIRMATION_REQUIRED":

                token = preview["confirmation_token"]

                confirmed = confirm_hybrid_memory(
                    token
                )

                print("Action:", confirmed["action"])

                print(
                    "Memory ID:",
                    confirmed["memory_id"]
                )

                print(
                    "User confirmed:",
                    confirmed["user_confirmed"]
                )

                checks["Confirmed insertion"] = (
                    confirmed["action"] == "CREATE"
                    and confirmed["user_confirmed"] is True
                    and len(database.get_all_memories())
                    == before + 1
                )

                # 4. Prevent token reuse.

                try:

                    confirm_hybrid_memory(token)

                    checks["Token reuse prevented"] = False

                except ValueError:

                    checks["Token reuse prevented"] = True

                checks["Original evidence preserved"] = (
                    confirmed["fact"]["content"]
                    == "Python 3.11 is installed on Server B."
                )

            else:

                checks["Confirmed insertion"] = False

                checks["Token reuse prevented"] = False

                checks["Original evidence preserved"] = False

            # 5. Cancel a pending update.

            print("\n===== CANCELLED UPDATE =====")

            before = len(database.get_all_memories())

            pending = ingest_hybrid_memory(
                text="Server A migrated to Python 3.13.",
                source="Deployment log",
                confidence=0.98
            )

            if pending["action"] == "CONFIRMATION_REQUIRED":

                cancelled = cancel_hybrid_memory(
                    pending["confirmation_token"]
                )

                print("Action:", cancelled["action"])

                checks["Cancellation prevented insertion"] = (
                    cancelled["action"] == "CANCELLED"
                    and len(database.get_all_memories())
                    == before
                )

            else:

                checks["Cancellation prevented insertion"] = False

            # 6. Reject uncertain information.

            print("\n===== INVALID INFORMATION =====")

            before = len(database.get_all_memories())

            rejected = ingest_hybrid_memory(
                text="Server A might use Python 3.14.",
                source="Unverified report",
                confidence=0.30
            )

            print("Action:", rejected["action"])

            print("Reason:", rejected["reason"])

            checks["Invalid information rejected"] = (
                rejected["action"] == "EXTRACTION_REJECTED"
                and len(database.get_all_memories()) == before
            )

            # 7. Display stored memories.

            print("\n===== STORED MEMORIES =====")

            for memory in database.get_all_memories():

                print(
                    memory["content"],
                    "| Status:", memory["status"],
                    "| Confidence:", memory["confidence"]
                )

            # 8. Verification summary.

            print("\n===== VERIFICATION =====")

            for name, passed in checks.items():

                print(
                    name,
                    ":",
                    "PASS" if passed else "FAIL"
                )

            total_passed = sum(checks.values())

            print(
                f"\nChecks passed: "
                f"{total_passed}/{len(checks)}"
            )

            if all(checks.values()):

                print(
                    "AI-assisted ingestion demonstration "
                    "successful."
                )

        finally:

            database.DB_PATH = original_path


if __name__ == "__main__":

    run_demo()
