
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import Mock

import pytest

from backend import database
import core.ai_ingestion as ingestion


SESSION_A = "browser-session-a"
SESSION_B = "browser-session-b"

REFERENCE_DATE = date(2026, 12, 5)


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "test_session.db")
    )

    database.initialize_database()

    with ingestion._pending_lock:
        ingestion._pending_confirmations.clear()

    yield

    with ingestion._pending_lock:
        ingestion._pending_confirmations.clear()


def create_preview(session_id=SESSION_A):

    return ingestion.ingest_hybrid_memory(
        text="Server A migrated to Python 3.13.",
        source="Deployment log",
        confidence=0.95,
        reference_date=REFERENCE_DATE,
        allow_ai=False,
        session_id=session_id
    )


# 1. Correct session can confirm.

def test_correct_session_confirmation():

    preview = create_preview()

    assert preview["action"] == "CONFIRMATION_REQUIRED"

    result = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"],
        session_id=SESSION_A
    )

    assert result["action"] == "CREATE"

    assert result["user_confirmed"] is True

    assert len(database.get_all_memories()) == 1


# 2. Different session cannot confirm.

def test_cross_session_confirmation():

    preview = create_preview()

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_B
        )

    assert database.get_all_memories() == []

    assert token in ingestion._pending_confirmations


# 3. Different session cannot cancel.

def test_cross_session_cancellation():

    preview = create_preview()

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.cancel_hybrid_memory(
            token,
            session_id=SESSION_B
        )

    assert token in ingestion._pending_confirmations

    assert database.get_all_memories() == []


# 4. Unauthorized attempts do not consume tokens.

def test_owner_can_confirm_after_unauthorized_attempt():

    preview = create_preview()

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_B
        )

    result = ingestion.confirm_hybrid_memory(
        token,
        session_id=SESSION_A
    )

    assert result["user_confirmed"] is True

    assert len(database.get_all_memories()) == 1


# 5. Correct session can cancel.

def test_correct_session_cancellation():

    preview = create_preview()

    token = preview["confirmation_token"]

    result = ingestion.cancel_hybrid_memory(
        token,
        session_id=SESSION_A
    )

    assert result["action"] == "CANCELLED"

    assert token not in ingestion._pending_confirmations

    assert database.get_all_memories() == []


# 6. Missing session ID cannot bypass ownership.

def test_missing_session_cannot_confirm():

    preview = create_preview()

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(token)

    assert token in ingestion._pending_confirmations

    assert database.get_all_memories() == []


# 7. Missing session ID cannot cancel owned token.

def test_missing_session_cannot_cancel():

    preview = create_preview()

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.cancel_hybrid_memory(token)

    assert token in ingestion._pending_confirmations


# 8. Expired session-owned token.

def test_expired_session_token(monkeypatch):

    clock = Mock(return_value=1000.0)

    monkeypatch.setattr(
        ingestion,
        "monotonic",
        clock
    )

    preview = create_preview()

    token = preview["confirmation_token"]

    clock.return_value = (
        1000.0 + ingestion.CONFIRMATION_TIMEOUT + 1
    )

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_A
        )

    assert token not in ingestion._pending_confirmations

    assert database.get_all_memories() == []


# 9. Confirmed token cannot be reused.

def test_owned_token_reuse():

    preview = create_preview()

    token = preview["confirmation_token"]

    ingestion.confirm_hybrid_memory(
        token,
        session_id=SESSION_A
    )

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_A
        )

    assert len(database.get_all_memories()) == 1


# 10. Cancelled token cannot be confirmed.

def test_cancelled_owned_token():

    preview = create_preview()

    token = preview["confirmation_token"]

    ingestion.cancel_hybrid_memory(
        token,
        session_id=SESSION_A
    )

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_A
        )

    assert database.get_all_memories() == []


# 11. Invalid session identifiers.

@pytest.mark.parametrize("session_id", [
    "",
    "   ",
    123,
    True,
    "x" * 257
])
def test_invalid_session_identifier(session_id):

    with pytest.raises(ValueError):

        create_preview(session_id)

    assert database.get_all_memories() == []

    assert ingestion._pending_confirmations == {}


# 12. Independent session tokens.

def test_independent_session_tokens():

    preview_a = create_preview(SESSION_A)

    preview_b = create_preview(SESSION_B)

    token_a = preview_a["confirmation_token"]

    token_b = preview_b["confirmation_token"]

    assert token_a != token_b

    ingestion.cancel_hybrid_memory(
        token_a,
        session_id=SESSION_A
    )

    assert token_a not in ingestion._pending_confirmations

    assert token_b in ingestion._pending_confirmations

    result = ingestion.confirm_hybrid_memory(
        token_b,
        session_id=SESSION_B
    )

    assert result["user_confirmed"] is True

    assert len(database.get_all_memories()) == 1


# 13. Automatic reliability preserves ownership.

def test_reliability_session_ownership():

    preview = ingestion.ingest_hybrid_with_reliability(
        text="Server A migrated to Python 3.13.",
        source="Verified deployment log",
        source_type="system_log",
        verified=True,
        reference_date=REFERENCE_DATE,
        allow_ai=False,
        session_id=SESSION_A
    )

    assert preview["action"] == "CONFIRMATION_REQUIRED"

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_B
        )

    result = ingestion.confirm_hybrid_memory(
        token,
        session_id=SESSION_A
    )

    assert result["user_confirmed"] is True

    assert result["source_confidence"] == pytest.approx(
        preview["source_reliability"]["confidence"]
    )


# 14. Backward compatibility for local scripts.

def test_unowned_token_backward_compatibility():

    preview = create_preview(session_id=None)

    result = ingestion.confirm_hybrid_memory(
        preview["confirmation_token"]
    )

    assert result["user_confirmed"] is True


# 15. Owned session cannot consume unowned token.

def test_owned_session_cannot_consume_unowned_token():

    preview = create_preview(session_id=None)

    token = preview["confirmation_token"]

    with pytest.raises(ValueError):

        ingestion.confirm_hybrid_memory(
            token,
            session_id=SESSION_A
        )

    assert token in ingestion._pending_confirmations


# 16. Concurrent confirmation attempts.

def test_concurrent_confirmation():

    preview = create_preview()

    token = preview["confirmation_token"]

    barrier = Barrier(2)

    def confirm():

        barrier.wait(timeout=5)

        try:

            ingestion.confirm_hybrid_memory(
                token,
                session_id=SESSION_A
            )

            return "SUCCESS"

        except ValueError:

            return "DENIED"

    with ThreadPoolExecutor(max_workers=2) as executor:

        first = executor.submit(confirm)

        second = executor.submit(confirm)

        results = [
            first.result(timeout=30),
            second.result(timeout=30)
        ]

    assert results.count("SUCCESS") == 1

    assert results.count("DENIED") == 1

    assert len(database.get_all_memories()) == 1

    assert token not in ingestion._pending_confirmations


# 17. Concurrent confirmation and cancellation.

def test_concurrent_confirmation_and_cancellation():

    preview = create_preview()

    token = preview["confirmation_token"]

    barrier = Barrier(2)

    def confirm():

        barrier.wait(timeout=5)

        try:

            ingestion.confirm_hybrid_memory(
                token,
                session_id=SESSION_A
            )

            return "CONFIRMED"

        except ValueError:

            return "DENIED"

    def cancel():

        barrier.wait(timeout=5)

        try:

            ingestion.cancel_hybrid_memory(
                token,
                session_id=SESSION_A
            )

            return "CANCELLED"

        except ValueError:

            return "DENIED"

    with ThreadPoolExecutor(max_workers=2) as executor:

        first = executor.submit(confirm)

        second = executor.submit(cancel)

        results = [
            first.result(timeout=30),
            second.result(timeout=30)
        ]

    assert results.count("DENIED") == 1

    if "CONFIRMED" in results:

        assert len(database.get_all_memories()) == 1

    else:

        assert "CANCELLED" in results

        assert database.get_all_memories() == []

    assert token not in ingestion._pending_confirmations
