
from datetime import date

from backend.database import get_connection
from core.decision_engine import make_decision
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
    """Process and intelligently store incoming information."""

    if valid_from is None:
        valid_from = date.today().isoformat()

    start_date = date.fromisoformat(valid_from)

    if not 0 <= confidence <= 1:
        raise ValueError("Confidence must be between 0 and 1.")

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
        "valid_from": valid_from,
        "is_update": is_update
    }

    for field in (
        "subject", "predicate", "object",
        "content", "source", "context"
    ):
        if not new_memory[field]:
            raise ValueError(f"{field} cannot be empty.")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT * FROM memories
            WHERE subject = ? COLLATE NOCASE
            AND predicate = ? COLLATE NOCASE
            AND context = ? COLLATE NOCASE
            AND status = 'active'
            ORDER BY valid_from DESC, id DESC
            LIMIT 1
        """, (
            new_memory["subject"],
            new_memory["predicate"],
            new_memory["context"]
        )).fetchone()

        existing = dict(row) if row else None

        action = "CREATE"
        reason = "No existing active memory found."
        status = "active"
        valid_to = None
        old_id = None
        decision = {}

        impact_report = None

        if existing:

            old_id = existing["id"]

            decision = make_decision(
                existing,
                new_memory
            )

            action = decision["action"]
            reason = decision["reason"]

            if action == "REPLACE":

                impact_report = analyze_impact(
                  old_id,
                  conn=conn
                )

                conn.execute("""
                 UPDATE memories
                 SET status = 'historical',
                  valid_to = ?
                  WHERE id = ?
                """, (valid_from, old_id))    

            elif action == "MODIFY":

                updated_confidence = max(
                    existing["confidence"],
                    confidence
                )

                conn.execute("""
                    UPDATE memories
                    SET confidence = ?
                    WHERE id = ?
                """, (updated_confidence, old_id))

                # Preserve supporting evidence separately.
                status = "supporting"

            elif action == "REJECT":

                status = "conflicting"

            elif action == "COEXIST":

                if valid_from < existing["valid_from"]:
                    status = "historical"
                    valid_to = existing["valid_from"]

        # Supporting evidence is stored in the audit log
        # rather than creating another active fact.
        if status == "supporting":

            cursor = conn.execute("""
                INSERT INTO memory_events (
                    old_memory_id,
                    new_memory_id,
                    action,
                    reason
                )
                VALUES (?, ?, ?, ?)
            """, (
                old_id,
                old_id,
                action,
                f"{reason} Source: {source}. Evidence: {content}"
            ))

            memory_id = old_id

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

            conn.execute("""
                INSERT INTO memory_events (
                    old_memory_id,
                    new_memory_id,
                    action,
                    reason
                )
                VALUES (?, ?, ?, ?)
            """, (
                old_id,
                memory_id,
                action,
                reason
            ))
            
        evidence_types = {
            "CREATE": "original",
            "MODIFY": "supporting",
            "REPLACE": "replacement",
            "REJECT": "conflicting",
            "COEXIST": "coexisting"
        }

        evidence_id = record_evidence(
            conn=conn,
            memory_id=memory_id,
            source=new_memory["source"],
            evidence=new_memory["content"],
            confidence=confidence,
            evidence_type=evidence_types[action],
            valid_from=valid_from
        )

        conn.commit()

        return {
            **decision,
            "memory_id": memory_id,
            "old_memory_id": old_id,
            "action": action,
            "reason": reason,
            "status": (
                "active" if status == "supporting"
                else status
            ),
            "dependency_impact": impact_report,
            "evidence_id": evidence_id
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

        return [dict(row) for row in rows]

    finally:
        conn.close()
