
import re

from collections import Counter
from datetime import date

from core.contradiction import detect_relationship

from core.fact_extractor import (
    extract_fact,
    normalize_text,
    validate_statement,
    extract_date,
    extract_context,
    detect_update
)


# Initial experimental threshold.
ENTAILMENT_THRESHOLD = 0.70


def canonicalize(text):
    """Normalize text for case-insensitive comparisons."""

    text = normalize_text(text).casefold()

    # Normalize numerical units such as 32GB and 32 GB.
    text = re.sub(
        r"(?<=\d)\s+(?=(?:gb|mb|tb)\b)",
        "",
        text
    )

    return text


def contains_value(text, value):
    """Check whether a complete value occurs in the input."""

    text = canonicalize(text)
    value = canonicalize(value)

    pattern = (
        r"(?<![\w.])"
        + re.escape(value)
        + r"(?![\w.])"
    )

    return bool(re.search(pattern, text))


def extract_numbers(text):
    """Extract numbers without changing version identifiers."""

    numbers = re.findall(
        r"\d+(?:\.\d+)*",
        text
    )

    return Counter(numbers)


def extract_metadata(text, reference_date):
    """Extract dates and contexts independently of AI."""

    cleaned = normalize_text(text)

    dates = []
    contexts = []

    # Handle different date and context positions.
    for _ in range(5):

        previous = cleaned

        remaining, extracted_date = extract_date(
            cleaned,
            reference_date
        )

        if remaining != cleaned:

            dates.append(extracted_date)
            cleaned = remaining

        remaining, extracted_context = extract_context(
            cleaned
        )

        if remaining != cleaned:

            contexts.append(extracted_context)
            cleaned = remaining

        if cleaned == previous:
            break

    if len(set(dates)) > 1:

        raise ValueError(
            "Conflicting temporal information."
        )

    if len(set(contexts)) > 1:

        raise ValueError(
            "Conflicting environment contexts."
        )

    return {
        "valid_from": (
            dates[0]
            if dates
            else reference_date.isoformat()
        ),

        "explicit_date": bool(dates),

        "context": (
            contexts[0]
            if contexts
            else "general"
        ),

        "is_update": detect_update(cleaned),

        "cleaned": cleaned
    }


def reject(reason, checks, **details):
    """Return a structured validation failure."""

    return {
        "valid": False,
        "validation_level": "REJECTED",
        "reason": reason,
        "checks": checks,
        **details
    }


def validate_semantic_consistency(
    original_text,
    candidate_text,
    reference_date=None,
    entailment_threshold=ENTAILMENT_THRESHOLD
):
    """Validate AI-generated facts before memory ingestion."""

    reference_date = reference_date or date.today()

    if not 0 <= entailment_threshold <= 1:

        raise ValueError(
            "Entailment threshold must be between 0 and 1."
        )

    checks = {}

    # 1. Input and output validation.

    try:

        original = normalize_text(original_text)

        candidate = normalize_text(candidate_text)

        validate_statement(original)

        validate_statement(candidate)

        fact = extract_fact(
            candidate,
            reference_date
        )

        original_metadata = extract_metadata(
            original,
            reference_date
        )

        candidate_metadata = extract_metadata(
            candidate,
            reference_date
        )

        checks["structure"] = True

    except ValueError as error:

        checks["structure"] = False

        return reject(
            str(error),
            checks
        )

    # 2. Subject preservation.

    checks["subject"] = contains_value(
        original_metadata["cleaned"],
        fact["subject"]
    )

    if not checks["subject"]:

        return reject(
            "AI changed or invented the subject.",
            checks
        )

    # 3. Object value preservation.

    checks["object_value"] = contains_value(
        original_metadata["cleaned"],
        fact["object_value"]
    )

    if not checks["object_value"]:

        return reject(
            "AI changed or invented the object value.",
            checks
        )

    # 4. Numerical consistency.

    original_numbers = extract_numbers(
        original_metadata["cleaned"]
    )

    candidate_numbers = extract_numbers(
        candidate_metadata["cleaned"]
    )

    checks["numbers"] = (
        original_numbers == candidate_numbers
    )

    if not checks["numbers"]:

        return reject(
            "AI changed, removed or introduced numbers.",
            checks
        )

    # 5. Temporal consistency.

    checks["temporal"] = (
        original_metadata["valid_from"]
        == candidate_metadata["valid_from"]

        and original_metadata["explicit_date"]
        == candidate_metadata["explicit_date"]

        and fact["valid_from"]
        == original_metadata["valid_from"]
    )

    if not checks["temporal"]:

        return reject(
            "AI changed or removed temporal information.",
            checks
        )

    if date.fromisoformat(
        fact["valid_from"]
    ) > date.today():

        checks["temporal"] = False

        return reject(
            "Future-dated memories are not supported.",
            checks
        )

    # 6. Context consistency.

    checks["context"] = (
        original_metadata["context"]
        == candidate_metadata["context"]
        == fact["context"]
    )

    if not checks["context"]:

        return reject(
            "AI changed, removed or invented context.",
            checks
        )

    # 7. Update preservation.

    checks["update"] = (
        original_metadata["is_update"]
        == candidate_metadata["is_update"]
        == fact["is_update"]
    )

    if not checks["update"]:

        return reject(
            "AI changed or removed update information.",
            checks
        )

    # 8. Forward natural language inference.

    forward = detect_relationship(
        original,
        candidate
    )

    forward_entailment = forward[
        "probabilities"
    ].get("entailment", 0.0)

    checks["forward_entailment"] = (
        forward["relationship"] == "entailment"
        and forward_entailment >= entailment_threshold
    )

    if not checks["forward_entailment"]:

        return reject(
            "Original information does not sufficiently "
            "support the AI-generated statement.",
            checks,
            forward_nli=forward
        )

    # 9. Reverse natural language inference.

    reverse = detect_relationship(
        candidate,
        original
    )

    reverse_entailment = reverse[
        "probabilities"
    ].get("entailment", 0.0)

    checks["reverse_entailment"] = (
        reverse["relationship"] == "entailment"
        and reverse_entailment >= entailment_threshold
    )

    
    # 10. Classify the semantic validation level.

    reverse_contradiction = reverse[
        "probabilities"
    ].get("contradiction", 0.0)

    validation_level = "STRICT"

    warnings = []

    if not checks["reverse_entailment"]:

        if (
            reverse["relationship"] == "neutral"
            and reverse_contradiction <= 0.05
        ):

            validation_level = "SUPPORTED"

            warnings.append(
                "The original statement supports the "
                "extracted fact, but normalization may "
                "have removed additional information."
            )

        else:

            return reject(
                "AI normalization failed reverse "
                "semantic consistency validation.",
                checks,
                validation_level="REJECTED",
                forward_nli=forward,
                reverse_nli=reverse
            )

    # Preserve bidirectional entailment score.
    semantic_confidence = min(
        forward_entailment,
        reverse_entailment
    )

    # Forward support is reported separately.
    support_confidence = forward_entailment

    # Preserve original user evidence.
    fact["content"] = original_text.strip()

    if validation_level == "STRICT":

        reason = (
            "Candidate passed strict bidirectional "
            "semantic validation."
        )

    else:

        reason = (
            "Candidate is supported by the original "
            "statement but requires careful review."
        )

    return {
        "valid": True,
        "validation_level": validation_level,
        "reason": reason,
        "checks": checks,
        "fact": fact,
        "original_text": original_text.strip(),
        "normalized_text": candidate,
        "semantic_confidence": semantic_confidence,
        "support_confidence": support_confidence,
        "forward_nli": forward,
        "reverse_nli": reverse,
        "warnings": warnings,
        "requires_confirmation": True
    }



if __name__ == "__main__":

    examples = [
        (
            "Python 3.11 is installed on Server B.",
            "Server B uses Python 3.11.",
            True
        ),
        (
            "Python 3.11 is installed on Server B.",
            "Server B uses Python 3.12.",
            False
        ),
        (
            "Python 3.11 is installed on Server B.",
            "Server C uses Python 3.11.",
            False
        ),
        (
            "Delhi is the city where Rahul resides.",
            "Rahul lives in Delhi.",
            True
        ),
        (
            "A total of 64 GB of RAM is installed "
            "on Server C.",
            "Server C has 64 GB of RAM.",
            True
        ),
        (
            "Server A uses Python 3.12.",
            "Server A uses Python 3.12 in production.",
            False
        ),
        (
            "Server A uses Python 3.12 yesterday.",
            "Server A uses Python 3.12 today.",
            False
        ),
        (
            "Server A migrated to Python 3.12.",
            "Server A uses Python 3.12.",
            False
        ),
        (
            "Server A might use Python 3.12.",
            "Server A uses Python 3.12.",
            False
        ),
        (
            "Server A does not use Python 3.12.",
            "Server A uses Python 3.12.",
            False
        ),
        (
            "Application Delta relies on PostgreSQL "
            "for data storage.",
            "Application Delta uses PostgreSQL.",
            True
        ),
        (
            "The programming language preferred "
            "by Ananya is Java.",
            "Ananya prefers Java.",
            True
        )
    ]

    passed = 0

    for original, candidate, expected in examples:

        print("\nOriginal:", original)

        print("Candidate:", candidate)

        result = validate_semantic_consistency(
            original,
            candidate
        )

        print(
             "Validation level:",
             result["validation_level"]
          )

        for warning in result.get("warnings", []):

             print("Warning:", warning)

        print("Expected:", expected)

        print("Reason:", result["reason"])

        print("Checks:", result["checks"])

        if "forward_nli" in result:

            print(
                "Forward NLI:",
                result["forward_nli"]
            )

        if "reverse_nli" in result:

            print(
                "Reverse NLI:",
                result["reverse_nli"]
            )

        if result["valid"] == expected:

            passed += 1

            print("Result: PASS")

        else:

            print("Result: FAIL")

        print("-" * 60)

    print("\n===== SEMANTIC VALIDATION EVALUATION =====")

    print(f"Checks passed: {passed}/{len(examples)}")

    print(
        f"Validation accuracy: "
        f"{passed / len(examples) * 100:.2f}%"
    )
