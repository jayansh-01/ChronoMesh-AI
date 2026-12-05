
from core.hybrid_extractor import extract_hybrid


def run_demo():

    examples = [
        (
            "Server A uses Python 3.12.",
            True,
            "deterministic"
        ),
        (
            "Server B has 32 GB of RAM.",
            True,
            "deterministic"
        ),
        (
            "Python 3.11 is installed on Server B.",
            True,
            "ai"
        ),
        (
            "Application Delta relies on PostgreSQL "
            "for data storage.",
            True,
            "ai"
        ),
        (
            "Delhi is the city where Rahul resides.",
            True,
            "ai"
        ),
        (
            "The programming language preferred "
            "by Ananya is Java.",
            True,
            "ai"
        ),
        (
            "Server A migrated to Python 3.12 yesterday.",
            True,
            "deterministic"
        ),
        (
            "Server A might use Python 3.13.",
            False,
            None
        ),
        (
            "Server A does not use Python 3.12.",
            False,
            None
        ),
        (
            "Server A uses Python 3.12 tomorrow.",
            False,
            "deterministic"
        )
    ]

    passed = 0

    statistics = {
        "deterministic": 0,
        "ai": 0,
        "rejected": 0
    }

    for text, expected_success, expected_method in examples:

        print("\nInput:", text)

        result = extract_hybrid(text)

        print("Success:", result["success"])

        print("Method:", result["method"])

        print(
            "Validation level:",
            result["validation_level"]
        )

        print("Reason:", result["reason"])

        print(
            "Confirmation required:",
            result["requires_confirmation"]
        )

        if result["success"]:

            statistics[result["method"]] += 1

            print("\nExtracted fact:")

            for key, value in result["fact"].items():

                print(f"  {key}: {value}")

        else:

            statistics["rejected"] += 1

        for warning in result["warnings"]:

            print("Warning:", warning)

        correct = (
            result["success"] == expected_success
        )

        if expected_method is not None:

            correct = (
                correct
                and result["method"] == expected_method
            )

        if correct:

            passed += 1

            print("Result: PASS")

        else:

            print("Result: FAIL")

        print("-" * 60)

    print("\n===== HYBRID EXTRACTION EVALUATION =====")

    print("Total inputs:", len(examples))

    print(
        "Deterministic extractions:",
        statistics["deterministic"]
    )

    print(
        "AI-assisted extractions:",
        statistics["ai"]
    )

    print(
        "Rejected inputs:",
        statistics["rejected"]
    )

    print(f"Checks passed: {passed}/{len(examples)}")

    print(
        f"Routing accuracy: "
        f"{passed / len(examples) * 100:.2f}%"
    )


if __name__ == "__main__":

    run_demo()
