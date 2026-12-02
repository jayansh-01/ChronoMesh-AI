
from datetime import date

from backend.database import get_connection


def normalize_date(value=None):
    """Validate and normalize a date."""

    if value is None:
        return date.today().isoformat()

    return date.fromisoformat(value).isoformat()


def get_valid_memories(
    as_of=None,
    context=None,
    subject=None,
    predicate=None
):
    """Retrieve memories valid on a particular date."""

    target_date = normalize_date(as_of)

    query = """
        SELECT * FROM memories
        WHERE status IN ('active', 'historical')
        AND valid_from <= ?
        AND (
            valid_to IS NULL
            OR valid_to > ?
        )
    """

    params = [target_date, target_date]

    if context is not None:
        query += " AND context = ? COLLATE NOCASE"
        params.append(context.strip())

    if subject is not None:
        query += " AND subject = ? COLLATE NOCASE"
        params.append(subject.strip())

    if predicate is not None:
        query += " AND predicate = ? COLLATE NOCASE"
        params.append(predicate.strip())

    query += """
        ORDER BY confidence DESC,
                 valid_from DESC,
                 id DESC
    """

    conn = get_connection()

    try:
        rows = conn.execute(
            query, params
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_current_memories(
    context=None,
    subject=None,
    predicate=None
):
    """Retrieve currently valid memories."""

    return get_valid_memories(
        as_of=date.today().isoformat(),
        context=context,
        subject=subject,
        predicate=predicate
    )


def get_memory_history(
    subject,
    predicate=None,
    context=None
):
    """Retrieve the complete history of an entity."""

    query = """
        SELECT * FROM memories
        WHERE subject = ? COLLATE NOCASE
    """

    params = [subject.strip()]

    if predicate is not None:
        query += " AND predicate = ? COLLATE NOCASE"
        params.append(predicate.strip())

    if context is not None:
        query += " AND context = ? COLLATE NOCASE"
        params.append(context.strip())

    query += " ORDER BY valid_from ASC, id ASC"

    conn = get_connection()

    try:
        rows = conn.execute(
            query, params
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_conflicting_memories(context=None):
    """Retrieve claims that require verification."""

    query = """
        SELECT * FROM memories
        WHERE status = 'conflicting'
    """

    params = []

    if context is not None:
        query += " AND context = ? COLLATE NOCASE"
        params.append(context.strip())

    query += " ORDER BY created_at DESC, id DESC"

    conn = get_connection()

    try:
        rows = conn.execute(
            query, params
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()
