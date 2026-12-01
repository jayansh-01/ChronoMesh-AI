
import sqlite3
from pathlib import Path
from datetime import date

# Define database location
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "chronomesh.db"


def get_connection():
    """Create a connection to the SQLite database."""

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def initialize_database():
    """Create the memory table if it does not exist."""

    conn = get_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                predicate TEXT NOT NULL,
                object TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL,
                confidence REAL DEFAULT 0.5
                    CHECK(confidence BETWEEN 0 AND 1),
                context TEXT DEFAULT 'general',
                valid_from TEXT NOT NULL,
                valid_to TEXT,
                status TEXT DEFAULT 'active'
                    CHECK(status IN (
                        'active',
                        'historical',
                        'conflicting',
                        'rejected'
                    )),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_lookup
            ON memories(subject, predicate, status)
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS memory_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                old_memory_id INTEGER,
                new_memory_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(old_memory_id)
                    REFERENCES memories(id),
                FOREIGN KEY(new_memory_id)
                    REFERENCES memories(id)
            )
        """)

        conn.commit()

        print("ChronoMesh database initialized successfully.")

    finally:
        conn.close()



# Add memory

def add_memory(
    subject,
    predicate,
    object_value,
    content,
    source,
    confidence=0.5,
    context="general",
    valid_from=None,
    valid_to=None,
    status="active"
):
    """Store a new memory in the database."""

    if valid_from is None:
        valid_from = date.today().isoformat()

    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO memories (
                subject, predicate, object,
                content, source, confidence,
                context, valid_from, valid_to, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            subject,
            predicate,
            object_value,
            content,
            source,
            confidence,
            context,
            valid_from,
            valid_to,
            status
        ))

        conn.commit()

        return cursor.lastrowid

    finally:
        conn.close()

# Retrieve all memories

def get_all_memories():
    """Retrieve all memories from the database."""

    conn = get_connection()

    try:
        cursor = conn.execute("""
            SELECT * FROM memories
            ORDER BY id DESC
        """)

        return [dict(row) for row in cursor.fetchall()]

    finally:
        conn.close()


# Search memory        


def search_memories(subject, predicate=None):
    """Search memories by subject and optional predicate."""

    conn = get_connection()

    try:
        if predicate is None:
            cursor = conn.execute("""
                SELECT * FROM memories
                WHERE subject = ? COLLATE NOCASE
                ORDER BY id DESC
            """, (subject,))

        else:
            cursor = conn.execute("""
                SELECT * FROM memories
                WHERE subject = ? COLLATE NOCASE
                AND predicate = ? COLLATE NOCASE
                ORDER BY id DESC
            """, (subject, predicate))

        return [dict(row) for row in cursor.fetchall()]

    finally:
        conn.close()


if __name__ == "__main__":
    initialize_database()
