
from tempfile import TemporaryDirectory
from pathlib import Path

from backend import database
from core.retrieval import semantic_search


def run_demo():

    original_path = database.DB_PATH

    with TemporaryDirectory() as temp_dir:

        database.DB_PATH = (
            Path(temp_dir) / "demo.db"
        )

        try:

            database.initialize_database()

            database.add_memory(
                subject="Server A",
                predicate="Python version",
                object_value="3.10",
                content="Server A uses Python 3.10.",
                source="Deployment log",
                confidence=0.95
            )

            database.add_memory(
                subject="Server B",
                predicate="Database",
                object_value="MySQL",
                content="Server B uses MySQL database.",
                source="Configuration file",
                confidence=0.90
            )

            database.add_memory(
                subject="Company",
                predicate="Location",
                object_value="Patna",
                content="The company office is in Patna.",
                source="Company records",
                confidence=0.85
            )

            query = (
                "Which Python version is running "
                "on Server A?"
            )

            print("\nQuery:", query)
            print("\nRelevant memories:\n")

            results = semantic_search(
                query,
                top_k=3
            )

            for memory in results:

                print("Memory:", memory["content"])

                print(
                    "Similarity:",
                    round(memory["similarity"], 4)
                )

                print("Source:", memory["source"])

                print("-" * 40)

        finally:

            database.DB_PATH = original_path


if __name__ == "__main__":
    run_demo()
