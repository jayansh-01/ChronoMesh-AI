
from datetime import date

from core.fact_extractor import (
    extract_fact,
    normalize_text,
    validate_statement
)

from core.ollama_extractor import (
    normalize_with_ollama
)

from core.semantic_validator import (
    validate_semantic_consistency
)


def rejected_result(reason, method=None):
    """Return a consistent extraction failure."""

    return {
        "success": False,
        "method": method,
        "validation_level": "REJECTED",
        "reason": reason,
        "fact": None,
        "requires_confirmation": False,
        "warnings": []
    }


def validate_effective_date(fact):
    """Prevent future-dated memories."""

    effective_date = date.fromisoformat(
        fact["valid_from"]
    )

    if effective_date > date.today():

        raise ValueError(
            "Future-dated memories are not supported."
        )


def extract_hybrid(
    text,
    reference_date=None,
    allow_ai=True
):
    """
    Extract structured facts using deterministic
    extraction first and validated AI as a fallback.

    This function does not write to the database.
    """

    reference_date = reference_date or date.today()

    # 1. Validate the original statement.

    try:

        cleaned = normalize_text(text)

        validate_statement(cleaned)

    except (ValueError, TypeError) as error:

        return rejected_result(str(error))

    # 2. Attempt deterministic extraction.

    try:

        fact = extract_fact(
            text,
            reference_date=reference_date
        )

    except ValueError as error:

        # Only unsupported sentence formats
        # are eligible for AI fallback.

        if not str(error).startswith(
            "Unsupported sentence format"
        ):

            return rejected_result(
                str(error),
                method="deterministic"
            )

        deterministic_error = str(error)

    else:

        try:

            validate_effective_date(fact)

        except ValueError as error:

            return rejected_result(
                str(error),
                method="deterministic"
            )

        return {
            "success": True,
            "method": "deterministic",
            "validation_level": "RULE_BASED",
            "reason": (
                "Fact extracted using supported "
                "deterministic rules."
            ),
            "fact": fact,
            "original_text": text.strip(),
            "normalized_text": cleaned,
            "semantic_confidence": None,
            "support_confidence": None,
            "requires_confirmation": fact["is_update"],
            "warnings": []
        }

    # 3. Check whether AI fallback is enabled.

    if not allow_ai:

        return rejected_result(
            deterministic_error,
            method="deterministic"
        )

    # 4. Generate a candidate using Qwen.

    try:

        candidate = normalize_with_ollama(
            text
        )

    except (ValueError, RuntimeError) as error:

        return rejected_result(
            str(error),
            method="ai"
        )

    # 5. Validate the AI-generated candidate.

    try:

        validation = validate_semantic_consistency(
            original_text=text,
            candidate_text=candidate,
            reference_date=reference_date
        )

    except (ValueError, RuntimeError) as error:

        return rejected_result(
            str(error),
            method="ai"
        )

    if not validation["valid"]:

        return {
            **rejected_result(
                validation["reason"],
                method="ai"
            ),
            "validation": validation,
            "original_text": text.strip(),
            "normalized_text": candidate
        }

    # 6. Preserve original evidence.

    fact = validation["fact"].copy()

    fact["content"] = text.strip()

    try:

        validate_effective_date(fact)

    except ValueError as error:

        return rejected_result(
            str(error),
            method="ai"
        )

    # 7. Return the validated AI extraction.
    # Every AI-generated fact requires confirmation.

    return {
        "success": True,
        "method": "ai",
        "validation_level": validation[
            "validation_level"
        ],
        "reason": validation["reason"],
        "fact": fact,
        "original_text": text.strip(),
        "normalized_text": candidate,
        "semantic_confidence": validation[
            "semantic_confidence"
        ],
        "support_confidence": validation[
            "support_confidence"
        ],
        "requires_confirmation": True,
        "warnings": validation["warnings"],
        "validation": validation
    }
