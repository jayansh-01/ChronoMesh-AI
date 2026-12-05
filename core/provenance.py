
from backend.database import get_connection


def initialize_provenance(conn):
    """Create structured evidence storage."""

    conn.execute("""
        CREATE TABLE IF NOT EXISTS memory_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id INTEGER NOT NULL,
            source TEXT NOT NULL,
            evidence TEXT NOT NULL,
            confidence REAL NOT NULL
                CHECK(confidence BETWEEN 0 AND 1),
            evidence_type TEXT NOT NULL
                CHECK(evidence_type IN (
                    'original',
                    'supporting',
                    'conflicting',
                    'replacement',
                    'coexisting'
                )),
            valid_from TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(memory_id)
                REFERENCES memories(id)
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_evidence_memory
        ON memory_evidence(memory_id)
    """)


def record_evidence(
    conn,
    memory_id,
    source,
    evidence,
    confidence,
    evidence_type,
    valid_from
):
    """Record evidence inside an existing transaction."""

    initialize_provenance(conn)

    cursor = conn.execute("""
        INSERT INTO memory_evidence (
            memory_id,
            source,
            evidence,
            confidence,
            evidence_type,
            valid_from
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        memory_id,
        source,
        evidence,
        confidence,
        evidence_type,
        valid_from
    ))

    return cursor.lastrowid


def get_memory_evidence(memory_id):
    """Retrieve structured evidence for a memory."""

    conn = get_connection()

    try:

        initialize_provenance(conn)

        rows = conn.execute("""
            SELECT *
            FROM memory_evidence
            WHERE memory_id = ?
            ORDER BY id
        """, (memory_id,)).fetchall()

        conn.commit()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_provenance_summary(memory_id):
    """Summarize the evidence behind a memory."""

    evidence = get_memory_evidence(memory_id)

    sources = sorted({
        item["source"]
        for item in evidence
    })

    evidence_types = {}

    for item in evidence:

        kind = item["evidence_type"]

        evidence_types[kind] = (
            evidence_types.get(kind, 0) + 1
        )

    return {
        "memory_id": memory_id,
        "total_evidence": len(evidence),
        "unique_sources": len(sources),
        "sources": sources,
        "evidence_types": evidence_types,
        "evidence": evidence
    }


if __name__ == "__main__":

    from backend import database

    database.initialize_database()

    conn = get_connection()

    try:
        initialize_provenance(conn)
        conn.commit()

        print("Provenance engine initialized successfully.")

    finally:
        conn.close()
