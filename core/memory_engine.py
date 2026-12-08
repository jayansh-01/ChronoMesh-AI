
from datetime import date

from backend.database import get_connection
from core.decision_engine import (
    make_decision,
    SINGLE_VALUE_PREDICATES,
    normalize
)
from core.conflict_resolver import resolve_conflicts
from core.dependency_engine import analyze_impact
from core.provenance import record_evidence


def process_memory(
    subject,
    predicate,
    object_value,
    content,
    source,
    confidence=0.5,
    context="general",
    valid_from=None,
    is_update=False
):
    """Process incoming information against multiple active memories."""

    if valid_from is None:
        valid_from = date.today().isoformat()

    start_date = date.fromisoformat(valid_from)

    if not 0 <= confidence <= 1:
        raise ValueError(
            "Confidence must be between 0 and 1."
        )

    if start_date > date.today():
        raise ValueError(
            "Future-dated memories are not supported yet."
        )

    new_memory = {
        "subject": subject.strip(),
        "predicate": predicate.strip(),
        "object": object_value.strip(),
        "content": content.strip(),
        "source": source.strip(),
        "confidence": confidence,
        "context": context.strip(),
        "valid_from": start_date.isoformat(),
        "is_update": is_update
    }

    valid_from = new_memory["valid_from"]

    for field in (
        "subject", "predicate", "object",
        "content", "source", "context"
    ):
        if not new_memory[field]:
            raise ValueError(f"{field} cannot be empty.")

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        # Retrieve all matching active memories.
        rows = conn.execute("""
            SELECT * FROM memories
            WHERE subject = ? COLLATE NOCASE
            AND predicate = ? COLLATE NOCASE
            AND context = ? COLLATE NOCASE
            AND status = 'active'
            ORDER BY valid_from DESC, id DESC
        """, (
            new_memory["subject"],
            new_memory["predicate"],
            new_memory["context"]
        )).fetchall()

        existing_memories = [
            dict(row) for row in rows
        ]

        memory_lookup = {
            memory["id"]: memory
            for memory in existing_memories
        }

        # Preserve detailed pairwise decision metadata.
        individual_decisions = {}

        def evaluate_memory(existing, incoming):

            result = make_decision(
                existing,
                incoming
            )

            individual_decisions[
                existing["id"]
            ] = result

            return result

        # Evaluate all relevant memories.
        resolution = resolve_conflicts(
            existing_memories,
            new_memory,
            decision_function=evaluate_memory
        )

        action = resolution["action"]
        reason = resolution["reason"]

        status = "active"
        valid_to = None

        old_id = (
            existing_memories[0]["id"]
            if existing_memories
            else None
        )

        decision = (
            individual_decisions[old_id]
            if old_id is not None
            else {}
        )

        impact_reports = {}
        affected_memory_ids = []
        evidence_ids = []

        replacement_ids = resolution[
            "replacement_ids"
        ]

        supporting_ids = resolution[
            "supporting_ids"
        ]

        # Prevent invalid historical intervals.
        if action == "REPLACE" and any(
            valid_from < memory_lookup[mid]["valid_from"]
            for mid in replacement_ids
        ):
            action = "REJECT"
            reason = (
                "Replacement would create an invalid "
                "historical validity interval."
            )

            replacement_ids = []
            resolution["action"] = action
            resolution["reason"] = reason
            resolution["replacement_ids"] = []
            resolution["requires_review"] = True

        # REPLACE: Archive all eligible active memories.
        if action == "REPLACE":

            # Analyze dependencies before changing memories.
            for memory_id in replacement_ids:

                impact_reports[memory_id] = analyze_impact(
                    memory_id,
                    conn=conn
                )

            for memory_id in replacement_ids:

                conn.execute("""
                    UPDATE memories
                    SET status = 'historical',
                        valid_to = ?
                    WHERE id = ?
                """, (
                    valid_from,
                    memory_id
                ))

                affected_memory_ids.append(
                    memory_id
                )

        # MODIFY: Strengthen existing supported memories.
        elif action == "MODIFY":

            for memory_id in supporting_ids:

                existing = memory_lookup[memory_id]

                updated_confidence = max(
                    existing["confidence"],
                    confidence
                )

                conn.execute("""
                    UPDATE memories
                    SET confidence = ?
                    WHERE id = ?
                """, (
                    updated_confidence,
                    memory_id
                ))

                affected_memory_ids.append(
                    memory_id
                )

            status = "supporting"

        # REJECT: Preserve unresolved conflicting evidence.
        elif action == "REJECT":

            status = "conflicting"

        # COEXIST: Preserve information without overwriting.
        elif action == "COEXIST":

            if existing_memories and all(
                valid_from < memory["valid_from"]
                for memory in existing_memories
            ):

                status = "historical"

                valid_to = min(
                    memory["valid_from"]
                    for memory in existing_memories
                )

                # Bound single-valued historical backfills
                # by the earliest subsequent accepted fact.
                if normalize(new_memory["predicate"]) in SINGLE_VALUE_PREDICATES:

                    successor = conn.execute(
                        '''
                        SELECT MIN(valid_from)
                        FROM memories
                        WHERE subject = ? COLLATE NOCASE
                        AND predicate = ? COLLATE NOCASE
                        AND context = ? COLLATE NOCASE
                        AND status IN ('active', 'historical')
                        AND valid_from > ?
                        AND (
                            valid_to IS NULL
                            OR valid_to > valid_from
                        )
                        ''',
                        (
                            new_memory["subject"],
                            new_memory["predicate"],
                            new_memory["context"],
                            valid_from
                        )
                    ).fetchone()[0]

                    if successor is not None:

                        valid_to = min(
                            valid_to,
                            successor
                        )

        evidence_types = {
            "CREATE": "original",
            "MODIFY": "supporting",
            "REPLACE": "replacement",
            "REJECT": "conflicting",
            "COEXIST": "coexisting"
        }

        def record_event(
            previous_id,
            incoming_id,
            event_reason
        ):

            conn.execute("""
                INSERT INTO memory_events (
                    old_memory_id,
                    new_memory_id,
                    action,
                    reason
                )
                VALUES (?, ?, ?, ?)
            """, (
                previous_id,
                incoming_id,
                action,
                event_reason
            ))

        def save_evidence(target_id):

            return record_evidence(
                conn=conn,
                memory_id=target_id,
                source=new_memory["source"],
                evidence=new_memory["content"],
                confidence=confidence,
                evidence_type=evidence_types[action],
                valid_from=valid_from
            )

        # Supporting evidence does not create duplicate facts.
        if status == "supporting":

            memory_id = supporting_ids[0]

            for supported_id in supporting_ids:

                pairwise_reason = individual_decisions[
                    supported_id
                ]["reason"]

                record_event(
                    supported_id,
                    supported_id,
                    (
                        f"{pairwise_reason} "
                        f"Source: {source}. "
                        f"Evidence: {content}"
                    )
                )

                evidence_ids.append(
                    save_evidence(supported_id)
                )

        else:

            cursor = conn.execute("""
                INSERT INTO memories (
                    subject, predicate, object,
                    content, source, confidence,
                    context, valid_from, valid_to, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                new_memory["subject"],
                new_memory["predicate"],
                new_memory["object"],
                new_memory["content"],
                new_memory["source"],
                confidence,
                new_memory["context"],
                valid_from,
                valid_to,
                status
            ))

            memory_id = cursor.lastrowid

            # Record every evaluated relationship.
            if existing_memories:

                for existing in existing_memories:

                    previous_id = existing["id"]

                    pairwise = individual_decisions[
                        previous_id
                    ]

                    if len(existing_memories) == 1:

                        event_reason = reason

                    else:

                        event_reason = (
                            f"Final decision: {action}. "
                            f"{reason} "
                            f"Individual evaluation: "
                            f"{pairwise['action']}. "
                            f"{pairwise['reason']}"
                        )

                    record_event(
                        previous_id,
                        memory_id,
                        event_reason
                    )

            else:

                record_event(
                    None,
                    memory_id,
                    reason
                )

            evidence_ids.append(
                save_evidence(memory_id)
            )

        # Preserve previous dependency-impact return format.
        impact_report = (
            impact_reports.get(old_id)
            if old_id is not None
            else None
        )

        conn.commit()

        return {
            **decision,
            **resolution,
            "memory_id": memory_id,
            "old_memory_id": old_id,
            "action": action,
            "reason": reason,
            "status": (
                "active"
                if status == "supporting"
                else status
            ),
            "dependency_impact": impact_report,
            "dependency_impacts": impact_reports,
            "affected_memory_ids": affected_memory_ids,
            "evidence_id": evidence_ids[0],
            "evidence_ids": evidence_ids
        }

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


def get_memory_events():
    """Retrieve the memory decision history."""

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT * FROM memory_events
            ORDER BY id DESC
        """).fetchall()

        return [
            dict(row) for row in rows
        ]

    finally:

        conn.close()
