
import sqlite3
import networkx as nx

from backend import database


def get_connection():
    """Connect to the existing ChronoMesh database."""

    conn = sqlite3.connect(database.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def initialize_dependencies():
    """Create persistent dependency storage."""

    conn = get_connection()

    try:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS memory_dependencies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dependent_memory_id INTEGER NOT NULL,
                required_memory_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY(dependent_memory_id)
                    REFERENCES memories(id),

                FOREIGN KEY(required_memory_id)
                    REFERENCES memories(id),

                UNIQUE(
                    dependent_memory_id,
                    required_memory_id
                ),

                CHECK(
                    dependent_memory_id != required_memory_id
                )
            )
        """)

        conn.commit()

    finally:
        conn.close()


def get_dependencies():
    """Retrieve stored dependency relationships."""

    initialize_dependencies()

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM memory_dependencies
            ORDER BY id
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def build_dependency_graph():
    """Build a directed dependency graph."""

    graph = nx.DiGraph()

    for dependency in get_dependencies():

        graph.add_edge(
            dependency["dependent_memory_id"],
            dependency["required_memory_id"],
            reason=dependency["reason"]
        )

    return graph


def add_dependency(
    dependent_memory_id,
    required_memory_id,
    reason
):
    """Register a dependency between two memories."""

    if dependent_memory_id == required_memory_id:
        raise ValueError(
            "A memory cannot depend on itself."
        )

    if not isinstance(reason, str) or not reason.strip():
        raise ValueError(
            "Dependency reason is required."
        )

    graph = build_dependency_graph()

    # Prevent circular dependencies.
    if (
        required_memory_id in graph
        and dependent_memory_id in graph
        and nx.has_path(
            graph,
            required_memory_id,
            dependent_memory_id
        )
    ):
        raise ValueError(
            "Circular dependency detected."
        )

    conn = get_connection()

    try:

        cursor = conn.execute("""
            INSERT INTO memory_dependencies (
                dependent_memory_id,
                required_memory_id,
                reason
            )
            VALUES (?, ?, ?)
        """, (
            dependent_memory_id,
            required_memory_id,
            reason.strip()
        ))

        conn.commit()

        return cursor.lastrowid

    except sqlite3.IntegrityError as error:

        raise ValueError(
            "Invalid or duplicate dependency."
        ) from error

    finally:
        conn.close()



def analyze_impact(memory_id, conn=None):
    """Find memories potentially affected by a change."""

    if conn is None:

        graph = build_dependency_graph()

    else:

        graph = nx.DiGraph()

        table = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            AND name = 'memory_dependencies'
        """).fetchone()

        if table is not None:

            rows = conn.execute("""
                SELECT dependent_memory_id,
                       required_memory_id,
                       reason
                FROM memory_dependencies
            """).fetchall()

            for row in rows:

                graph.add_edge(
                    row["dependent_memory_id"],
                    row["required_memory_id"],
                    reason=row["reason"]
                )

    if memory_id not in graph:

        return {
            "changed_memory_id": memory_id,
            "direct_dependents": [],
            "indirect_dependents": [],
            "total_affected": 0,
            "review_required": False
        }

    direct = set(graph.predecessors(memory_id))

    all_affected = nx.ancestors(
        graph,
        memory_id
    )

    indirect = all_affected - direct

    return {
        "changed_memory_id": memory_id,
        "direct_dependents": sorted(direct),
        "indirect_dependents": sorted(indirect),
        "total_affected": len(all_affected),
        "review_required": bool(all_affected)
    }



if __name__ == "__main__":

    database.initialize_database()
    initialize_dependencies()

    print("\n===== DEPENDENCY ENGINE =====")
    print("Dependency storage initialized successfully.")

    dependencies = get_dependencies()

    print("Total dependencies:", len(dependencies))

    for dependency in dependencies:

        print(
            dependency["dependent_memory_id"],
            "-- DEPENDS_ON -->",
            dependency["required_memory_id"]
        )
