
from backend.database import initialize_database

from core.ingestion import (
    preview_memory,
    ingest_memory
)

from core.retrieval import semantic_search
from core.temporal import get_conflicting_memories


def run_app():

    initialize_database()

    print("\n===== ChronoMesh AI =====")
    print("Conflict-Aware Long-Term Memory")


    while True:

        print("\n1. Add natural-language memory")
        print("2. Search memories")
        print("3. View conflicting memories")
        print("4. Exit")

        choice = input("\nEnter choice: ").strip()

        try:

            if choice == "1":

                text = input("\nEnter information: ")

                fact = preview_memory(text)

                print("\nExtracted information:")

                for key, value in fact.items():

                    print(f"{key}: {value}")

                approved = input(
                    "\nConfirm extracted fact? (y/n): "
                ).strip().lower()

                if approved != "y":

                    print("Memory not stored.")
                    continue

                source = input("Enter source: ")

                confidence = float(
                    input("Source confidence (0-1): ")
                )

                result = ingest_memory(
                    text=text,
                    source=source,
                    confidence=confidence,
                    confirm_update=True
                )

                print("\nAction:", result["action"])
                print("Reason:", result["reason"])
                print("Status:", result.get("status"))


            elif choice == "2":

                query = input("\nEnter your query: ")

                as_of = input(
                    "Date (YYYY-MM-DD or blank for today): "
                ).strip()

                context = input(
                    "Context (blank for all): "
                ).strip()

                results = semantic_search(
                    query,
                    as_of=as_of or None,
                    context=context or None
                )

                if not results:

                    print("No relevant valid memories found.")

                for memory in results:

                    print("\nMemory:", memory["content"])
                    print("Source:", memory["source"])
                    print("Context:", memory["context"])
                    print("Status:", memory["status"])
                    print("Confidence:", memory["confidence"])
                    print("Valid from:", memory["valid_from"])
                    print("Valid to:", memory["valid_to"])
                    print(
                        "Similarity:",
                        round(memory["similarity"], 4)
                    )
                    print("-" * 40)


            elif choice == "3":

                conflicts = get_conflicting_memories()

                if not conflicts:

                    print("No conflicting memories found.")

                for memory in conflicts:

                    print("\nClaim:", memory["content"])
                    print("Source:", memory["source"])
                    print("Confidence:", memory["confidence"])
                    print("-" * 40)


            elif choice == "4":

                print("Exiting ChronoMesh AI.")
                break


            else:

                print("Invalid choice.")


        except ValueError as error:

            print("Error:", error)


if __name__ == "__main__":

    run_app()
