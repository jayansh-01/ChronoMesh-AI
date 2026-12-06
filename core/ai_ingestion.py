
from copy import deepcopy
from datetime import date
from math import isfinite
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from core.hybrid_extractor import extract_hybrid
from core.memory_engine import process_memory
from core.source_reliability import calculate_source_confidence


CONFIRMATION_TIMEOUT = 600

_pending_confirmations = {}

_pending_lock = Lock()

def validate_session_id(session_id):
    """Validate an optional confirmation owner."""

    if session_id is None:
        return

    if (
        not isinstance(session_id, str)
        or not session_id.strip()
        or len(session_id) > 256
    ):
        raise ValueError("Invalid session ID.")


def validate_source(source, confidence):
    """Validate source information before ingestion."""

    if not isinstance(source, str) or not source.strip():

        raise ValueError("Source cannot be empty.")

    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not isfinite(confidence)
        or not 0 <= confidence <= 1
    ):

        raise ValueError(
            "Confidence must be between 0 and 1."
        )


def remove_expired_confirmations():
    """Remove expired confirmation requests.

    Must be called while holding the pending lock.
    """

    current_time = monotonic()

    expired = [
        token
        for token, record in _pending_confirmations.items()
        if record["expires_at"] <= current_time
    ]

    for token in expired:

        del _pending_confirmations[token]


def create_confirmation(
    extraction,
    source,
    confidence,
    session_id=None
):
    """Store a reviewed fact with session ownership."""

    validate_session_id(session_id)

    token = token_urlsafe(32)

    record = {
        "extraction": deepcopy(extraction),
        "source": source,
        "confidence": confidence,
        "session_id": session_id,
        "expires_at": (
            monotonic() + CONFIRMATION_TIMEOUT
        )
    }

    with _pending_lock:

        remove_expired_confirmations()

        _pending_confirmations[token] = record

    return token


def store_extraction(extraction, source, confidence):
    """Send a validated fact to the memory engine."""

    fact = deepcopy(extraction["fact"])

    result = process_memory(
        **fact,
        source=source,
        confidence=confidence
    )

    return {
        **result,

        "extraction_success": True,

        "extraction_method": extraction["method"],

        "validation_level": extraction[
            "validation_level"
        ],

        "fact": fact,

        "original_text": extraction[
            "original_text"
        ],

        "normalized_text": extraction[
            "normalized_text"
        ],

        "semantic_confidence": extraction.get(
            "semantic_confidence"
        ),

        "support_confidence": extraction.get(
            "support_confidence"
        ),

        "source_confidence": confidence,

        "warnings": extraction.get(
            "warnings", []
        ),

        "requires_confirmation": False
    }


def ingest_hybrid_memory(
    text,
    source,
    confidence=0.5,
    reference_date=None,
    allow_ai=True,
    session_id=None
):
    """Extract information and enforce confirmation."""

    validate_session_id(session_id)

    validate_source(source, confidence)

    

    source = source.strip()

    reference_date = reference_date or date.today()

    extraction = extract_hybrid(
        text=text,
        reference_date=reference_date,
        allow_ai=allow_ai
    )

    # 1. Reject invalid extraction candidates.

    if not extraction["success"]:

        return {
            "action": "EXTRACTION_REJECTED",

            "extraction_success": False,

            "reason": extraction["reason"],

            "extraction_method": extraction["method"],

            "validation_level": "REJECTED",

            "memory_id": None,

            "fact": None,

            "requires_confirmation": False,

            "warnings": []
        }

    # 2. Check whether user confirmation is required.

    confirmation_required = (
        extraction["method"] == "ai"

        or extraction["requires_confirmation"]

        or extraction["fact"]["is_update"]
    )

    if confirmation_required:

        token = create_confirmation(
        extraction,
        source,
        confidence,
        session_id=session_id
        )

        return {
            "action": "CONFIRMATION_REQUIRED",

            "extraction_success": True,

            "reason": (
                "Review and confirm the extracted "
                "fact before it is stored."
            ),

            "confirmation_token": token,

            "expires_in_seconds": (
                CONFIRMATION_TIMEOUT
            ),

            "memory_id": None,

            "extraction_method": extraction[
                "method"
            ],

            "validation_level": extraction[
                "validation_level"
            ],

            "fact": deepcopy(extraction["fact"]),

            "original_text": extraction[
                "original_text"
            ],

            "normalized_text": extraction[
                "normalized_text"
            ],

            "semantic_confidence": extraction.get(
                "semantic_confidence"
            ),

            "support_confidence": extraction.get(
                "support_confidence"
            ),

            "source_confidence": confidence,

            "warnings": extraction.get(
                "warnings", []
            ),

            "requires_confirmation": True
        }

    # 3. Store ordinary deterministic information.

    return store_extraction(
        extraction,
        source,
        confidence

    )


def consume_confirmation(
    confirmation_token,
    session_id=None
):
    """Validate ownership and atomically consume a token."""

    validate_session_id(session_id)

    if (
        not isinstance(confirmation_token, str)
        or not confirmation_token.strip()
    ):

        raise ValueError(
            "Invalid confirmation token."
        )

    with _pending_lock:

        remove_expired_confirmations()

        record = _pending_confirmations.get(
            confirmation_token
        )

        if record is None:

            raise ValueError(
                "Confirmation token is invalid, expired "
                "or already used."
            )

        if record["session_id"] != session_id:

            raise ValueError(
                "Confirmation token is invalid for "
                "the current session."
            )

        # Consume only after successful ownership validation.
        return _pending_confirmations.pop(
            confirmation_token
        )




def confirm_hybrid_memory(
    confirmation_token,
    session_id=None
):
    """Process the exact reviewed candidate."""

    record = consume_confirmation(
        confirmation_token,
        session_id=session_id
    )

    # No second extraction or LLM generation.

    result = store_extraction(
        record["extraction"],
        record["source"],
        record["confidence"]
    )

    return {
        **result,
        "user_confirmed": True
    }




def cancel_hybrid_memory(
    confirmation_token,
    session_id=None
):
    """Discard a candidate owned by the current session."""

    consume_confirmation(
        confirmation_token,
        session_id=session_id
    )

    return {
        "action": "CANCELLED",

        "reason": (
            "The unconfirmed candidate was discarded."
        ),

        "memory_id": None,

        "requires_confirmation": False
    }




def ingest_hybrid_with_reliability(
    text,
    source,
    source_type="unknown",
    verified=False,
    correct_claims=0,
    incorrect_claims=0,
    reference_date=None,
    allow_ai=True,
    session_id=None
):
    """Combine hybrid extraction with source reliability."""

    validate_session_id(session_id)

    reliability = calculate_source_confidence(
        source_type=source_type,
        verified=verified,
        correct_claims=correct_claims,
        incorrect_claims=incorrect_claims
    )

    result = ingest_hybrid_memory(
        text=text,
        source=source,
        confidence=reliability["confidence"],
        reference_date=reference_date,
        allow_ai=allow_ai,
        session_id=session_id
    )

    return {
        **result,
        "source_reliability": reliability
    }

