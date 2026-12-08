
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
import networkx as nx

from backend import database

import core.dependency_engine as dependency_engine

from core.dependency_engine import (
    add_dependency,
    get_dependencies,
    build_dependency_graph,
    build_dependency_graph_from_connection,
    initialize_dependencies,
    analyze_impact,
    get_connection
)


# =========================================================
# SECTION 1: ISOLATED DATABASE FIXTURES
# =========================================================

@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        str(tmp_path / "dependency_concurrency.db")
    )

    database.initialize_database()

    initialize_dependencies()


@pytest.fixture
def memory_ids():

    subjects = [
        "Server A",
        "Server B",
        "Server C",
        "Server D",
        "Server E",
        "Server F"
    ]

    for subject in subjects:

        database.add_memory(
            subject=subject,
            predicate="python version",
            object_value="3.12",
            content=f"{subject} uses Python 3.12.",
            source="Concurrency test",
            confidence=0.95
        )

    return {
        memory["subject"]: memory["id"]
        for memory in database.get_all_memories()
    }


# =========================================================
# SECTION 2: CONCURRENT EXECUTION HELPER
# =========================================================

def register_concurrently(requests):
    """Submit dependency requests simultaneously."""

    barrier = Barrier(len(requests))

    def worker(request):

        dependent_id, required_id, reason = request

        barrier.wait(timeout=10)

        try:

            dependency_id = add_dependency(
                dependent_id,
                required_id,
                reason
            )

            return {
                "success": True,
                "dependency_id": dependency_id
            }

        except ValueError as error:

            return {
                "success": False,
                "error": str(error)
            }

    with ThreadPoolExecutor(
        max_workers=len(requests)
    ) as executor:

        futures = [
            executor.submit(worker, request)
            for request in requests
        ]

        return [
            future.result(timeout=40)
            for future in futures
        ]


# =========================================================
# SECTION 3: CONCURRENT CIRCULAR DEPENDENCIES
# =========================================================

@pytest.mark.parametrize("attempt", range(5))
def test_concurrent_reverse_dependencies(
    memory_ids,
    attempt
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    results = register_concurrently([
        (a, b, "A requires B"),
        (b, a, "B requires A")
    ])

    successful = [
        result for result in results
        if result["success"]
    ]

    rejected = [
        result for result in results
        if not result["success"]
    ]

    assert len(successful) == 1

    assert len(rejected) == 1

    assert "Circular dependency detected" in (
        rejected[0]["error"]
    )

    assert len(get_dependencies()) == 1

    assert nx.is_directed_acyclic_graph(
        build_dependency_graph()
    )


@pytest.mark.parametrize("attempt", range(5))
def test_concurrent_three_node_cycle(
    memory_ids,
    attempt
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]

    results = register_concurrently([
        (a, b, "A requires B"),
        (b, c, "B requires C"),
        (c, a, "C requires A")
    ])

    successful = [
        result for result in results
        if result["success"]
    ]

    rejected = [
        result for result in results
        if not result["success"]
    ]

    assert len(successful) == 2

    assert len(rejected) == 1

    assert "Circular dependency detected" in (
        rejected[0]["error"]
    )

    assert len(get_dependencies()) == 2

    assert nx.is_directed_acyclic_graph(
        build_dependency_graph()
    )


def test_concurrent_cycle_with_existing_dependency(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]

    add_dependency(
        a,
        b,
        "Existing dependency"
    )

    results = register_concurrently([
        (b, c, "B requires C"),
        (c, a, "C requires A")
    ])

    assert sum(
        result["success"]
        for result in results
    ) == 1

    assert len(get_dependencies()) == 2

    assert nx.is_directed_acyclic_graph(
        build_dependency_graph()
    )


# =========================================================
# SECTION 4: CONCURRENT DUPLICATE PREVENTION
# =========================================================

@pytest.mark.parametrize("attempt", range(5))
def test_concurrent_duplicate_registration(
    memory_ids,
    attempt
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    results = register_concurrently([
        (a, b, "First request"),
        (a, b, "Second request")
    ])

    successful = [
        result for result in results
        if result["success"]
    ]

    rejected = [
        result for result in results
        if not result["success"]
    ]

    assert len(successful) == 1

    assert len(rejected) == 1

    assert "Invalid or duplicate dependency" in (
        rejected[0]["error"]
    )

    assert len(get_dependencies()) == 1


def test_multiple_concurrent_duplicates(memory_ids):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    results = register_concurrently([
        (a, b, f"Request {index}")
        for index in range(8)
    ])

    assert sum(
        result["success"]
        for result in results
    ) == 1

    assert len(get_dependencies()) == 1


# =========================================================
# SECTION 5: VALID CONCURRENT OPERATIONS
# =========================================================

def test_concurrent_independent_dependencies(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]
    d = memory_ids["Server D"]

    results = register_concurrently([
        (b, a, "B requires A"),
        (d, c, "D requires C")
    ])

    assert all(
        result["success"]
        for result in results
    )

    assert len(get_dependencies()) == 2


def test_concurrent_valid_dependency_chain(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]
    d = memory_ids["Server D"]

    results = register_concurrently([
        (b, a, "B requires A"),
        (c, b, "C requires B"),
        (d, c, "D requires C")
    ])

    assert all(
        result["success"]
        for result in results
    )

    graph = build_dependency_graph()

    assert graph.number_of_edges() == 3

    assert nx.is_directed_acyclic_graph(graph)

    assert nx.dag_longest_path_length(graph) == 3


def test_concurrent_shared_requirement(
    memory_ids
):

    required = memory_ids["Server A"]

    dependents = [
        memory_ids["Server B"],
        memory_ids["Server C"],
        memory_ids["Server D"],
        memory_ids["Server E"],
        memory_ids["Server F"]
    ]

    results = register_concurrently([
        (
            dependent,
            required,
            "Shared requirement"
        )
        for dependent in dependents
    ])

    assert all(
        result["success"]
        for result in results
    )

    impact = analyze_impact(required)

    assert impact["direct_dependents"] == (
        sorted(dependents)
    )

    assert impact["indirect_dependents"] == []

    assert impact["total_affected"] == 5

    assert impact["review_required"] is True


# =========================================================
# SECTION 6: TRANSACTION VERIFICATION
# =========================================================

def test_validation_runs_inside_transaction(
    memory_ids,
    monkeypatch
):

    original = (
        dependency_engine
        .build_dependency_graph_from_connection
    )

    validation_states = []

    def inspect_transaction(conn):

        validation_states.append(
            conn.in_transaction
        )

        return original(conn)

    monkeypatch.setattr(
        dependency_engine,
        "build_dependency_graph_from_connection",
        inspect_transaction
    )

    add_dependency(
        memory_ids["Server B"],
        memory_ids["Server A"],
        "Transaction verification"
    )

    assert validation_states == [True]


def test_uncommitted_dependency_visible_to_connection(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            INSERT INTO memory_dependencies (
                dependent_memory_id,
                required_memory_id,
                reason
            )
            VALUES (?, ?, ?)
        """, (
            b,
            a,
            "Uncommitted dependency"
        ))

        graph = build_dependency_graph_from_connection(
            conn
        )

        assert graph.has_edge(b, a)

        impact = analyze_impact(
            a,
            conn=conn
        )

        assert impact["direct_dependents"] == [b]

        conn.rollback()

    finally:

        conn.close()

    assert get_dependencies() == []


def test_transaction_prevents_competing_writer(
    memory_ids,
    monkeypatch
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    first_validated = Event()
    release_first = Event()
    second_started = Event()

    original = (
        dependency_engine
        .build_dependency_graph_from_connection
    )

    def delayed_validation(conn):

        graph = original(conn)

        if not first_validated.is_set():

            first_validated.set()

            if not release_first.wait(timeout=10):

                raise RuntimeError(
                    "Test synchronization timeout"
                )

        return graph

    monkeypatch.setattr(
        dependency_engine,
        "build_dependency_graph_from_connection",
        delayed_validation
    )

    def second_writer():

        second_started.set()

        return add_dependency(
            b,
            a,
            "Reverse dependency"
        )

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:

        first = executor.submit(
            add_dependency,
            a,
            b,
            "First dependency"
        )

        try:

            assert first_validated.wait(timeout=10)

            second = executor.submit(second_writer)

            assert second_started.wait(timeout=10)

            assert not second.done()

        finally:

            release_first.set()

        assert isinstance(
            first.result(timeout=40),
            int
        )

        with pytest.raises(
            ValueError,
            match="Circular dependency detected"
        ):

            second.result(timeout=40)

    assert len(get_dependencies()) == 1

    assert nx.is_directed_acyclic_graph(
        build_dependency_graph()
    )


# =========================================================
# SECTION 7: ROLLBACK AND RECOVERY
# =========================================================

def test_cycle_failure_releases_transaction(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]

    add_dependency(
        b,
        a,
        "Valid dependency"
    )

    with pytest.raises(
        ValueError,
        match="Circular dependency detected"
    ):

        add_dependency(
            a,
            b,
            "Invalid reverse dependency"
        )

    add_dependency(
        c,
        b,
        "Valid dependency after rejection"
    )

    assert len(get_dependencies()) == 2


def test_duplicate_failure_releases_transaction(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]

    add_dependency(
        b,
        a,
        "Original dependency"
    )

    with pytest.raises(
        ValueError,
        match="Invalid or duplicate dependency"
    ):

        add_dependency(
            b,
            a,
            "Duplicate dependency"
        )

    add_dependency(
        c,
        a,
        "Valid dependency after failure"
    )

    assert len(get_dependencies()) == 2


def test_invalid_reference_releases_transaction(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    with pytest.raises(
        ValueError,
        match="Invalid or duplicate dependency"
    ):

        add_dependency(
            999999,
            a,
            "Invalid memory reference"
        )

    add_dependency(
        b,
        a,
        "Valid dependency"
    )

    assert len(get_dependencies()) == 1


def test_unexpected_failure_releases_transaction(
    memory_ids,
    monkeypatch
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]

    original = (
        dependency_engine
        .build_dependency_graph_from_connection
    )

    def fail_validation(conn):

        raise RuntimeError(
            "Simulated validation failure"
        )

    monkeypatch.setattr(
        dependency_engine,
        "build_dependency_graph_from_connection",
        fail_validation
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated validation failure"
    ):

        add_dependency(
            b,
            a,
            "Failed dependency"
        )

    assert get_dependencies() == []

    monkeypatch.setattr(
        dependency_engine,
        "build_dependency_graph_from_connection",
        original
    )

    add_dependency(
        b,
        a,
        "Successful retry"
    )

    assert len(get_dependencies()) == 1


# =========================================================
# SECTION 8: DATA INTEGRITY
# =========================================================

def test_concurrent_operations_preserve_memories(
    memory_ids
):

    before = database.get_all_memories()

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]

    register_concurrently([
        (a, b, "A requires B"),
        (b, c, "B requires C"),
        (c, a, "C requires A")
    ])

    after = database.get_all_memories()

    assert before == after


def test_database_integrity_after_concurrency(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]

    register_concurrently([
        (a, b, "A requires B"),
        (b, c, "B requires C"),
        (c, a, "C requires A")
    ])

    conn = get_connection()

    try:

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        foreign_key_errors = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        assert integrity[0] == "ok"

        assert foreign_key_errors == []

    finally:

        conn.close()


def test_dependency_impact_after_concurrent_writes(
    memory_ids
):

    a = memory_ids["Server A"]
    b = memory_ids["Server B"]
    c = memory_ids["Server C"]
    d = memory_ids["Server D"]

    results = register_concurrently([
        (b, a, "B requires A"),
        (c, b, "C requires B"),
        (d, c, "D requires C")
    ])

    assert all(
        result["success"]
        for result in results
    )

    impact = analyze_impact(a)

    assert impact["direct_dependents"] == [b]

    assert impact["indirect_dependents"] == (
        sorted([c, d])
    )

    assert impact["total_affected"] == 3

    assert impact["review_required"] is True
