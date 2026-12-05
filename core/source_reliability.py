
SOURCE_PRIORS = {
    "official_record": 0.95,
    "system_log": 0.90,
    "administrator": 0.85,
    "verified_document": 0.85,
    "user_statement": 0.70,
    "external_website": 0.55,
    "unverified_report": 0.30,
    "unknown": 0.25
}

PRIOR_WEIGHT = 5


def calculate_source_confidence(
    source_type="unknown",
    verified=False,
    correct_claims=0,
    incorrect_claims=0
):
    """Estimate source reliability using reviewed outcomes."""

    if type(correct_claims) is not int:
        raise ValueError("Correct claims must be an integer.")

    if type(incorrect_claims) is not int:
        raise ValueError("Incorrect claims must be an integer.")

    if correct_claims < 0 or incorrect_claims < 0:
        raise ValueError("Claim counts cannot be negative.")

    if not isinstance(source_type, str):
        raise ValueError("Invalid source type.")

    if type(verified) is not bool:
        raise ValueError("Verified must be a boolean.")

    source_type = source_type.strip().lower()

    base = SOURCE_PRIORS.get(
        source_type,
        SOURCE_PRIORS["unknown"]
    )

    confidence = (
        PRIOR_WEIGHT * base + correct_claims
    ) / (
        PRIOR_WEIGHT
        + correct_claims
        + incorrect_claims
    )

    # An unverified source cannot receive high confidence.
    maximum = 0.99 if verified else 0.60

    confidence = max(
        0.05,
        min(maximum, confidence)
    )

    return {
        "source_type": source_type,
        "base_reliability": base,
        "verified": verified,
        "correct_claims": correct_claims,
        "incorrect_claims": incorrect_claims,
        "confidence": round(confidence, 4)
    }


if __name__ == "__main__":

    scenarios = [
        ("system_log", True, 0, 0),
        ("system_log", True, 10, 0),
        ("system_log", True, 0, 10),
        ("official_record", False, 0, 0),
        ("unverified_report", False, 0, 0),
        ("unknown", False, 0, 0)
    ]

    print("===== SOURCE RELIABILITY ENGINE =====")

    for source, verified, correct, incorrect in scenarios:

        result = calculate_source_confidence(
            source_type=source,
            verified=verified,
            correct_claims=correct,
            incorrect_claims=incorrect
        )

        print("\nSource:", source)

        for key, value in result.items():
            print(f"{key}: {value}")

        print("-" * 40)
