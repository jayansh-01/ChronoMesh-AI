
from core.source_reliability import calculate_source_confidence
from datetime import date

from core.fact_extractor import extract_fact
from core.memory_engine import process_memory


def preview_memory(text, reference_date=None):
    """Extract and validate a fact without storing it."""

    fact = extract_fact(
        text,
        reference_date=reference_date
    )

    effective_date = date.fromisoformat(
        fact["valid_from"]
    )

    if effective_date > date.today():

        raise ValueError(
            "Future-dated memories are not supported."
        )

    return fact


def ingest_memory(
    text,
    source,
    confidence,
    reference_date=None,
    confirm_update=False
):
    """Process natural-language information."""

    if not isinstance(source, str) or not source.strip():

        raise ValueError("Source cannot be empty.")

    if not 0 <= confidence <= 1:

        raise ValueError(
            "Confidence must be between 0 and 1."
        )

    fact = preview_memory(
        text,
        reference_date
    )

    # Explicit updates require user confirmation.
    if fact["is_update"] and not confirm_update:

        return {
            "action": "CONFIRMATION_REQUIRED",
            "reason": (
                "An update was detected. "
                "Confirm the extracted information "
                "before storing it."
            ),
            "fact": fact
        }

    result = process_memory(
        **fact,
        source=source.strip(),
        confidence=confidence
    )

    return {
        **result,
        "fact": fact
    }



def ingest_with_reliability(
    text,
    source,
    source_type="unknown",
    verified=False,
    correct_claims=0,
    incorrect_claims=0,
    reference_date=None,
    confirm_update=False
):
    """Ingest a memory using estimated source reliability."""

    reliability = calculate_source_confidence(
        source_type=source_type,
        verified=verified,
        correct_claims=correct_claims,
        incorrect_claims=incorrect_claims
    )

    result = ingest_memory(
        text=text,
        source=source,
        confidence=reliability["confidence"],
        reference_date=reference_date,
        confirm_update=confirm_update
    )

    return {
        **result,
        "source_reliability": reliability
    }
