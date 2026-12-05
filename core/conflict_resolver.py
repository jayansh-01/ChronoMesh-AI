
from core.decision_engine import make_decision


VALID_ACTIONS = {
    "REPLACE",
    "MODIFY",
    "COEXIST",
    "REJECT"
}


def resolve_conflicts(
    existing_memories,
    new_memory,
    decision_function=None
):
    """Evaluate incoming information against multiple memories."""

    if decision_function is None:
        decision_function = make_decision

    evaluations = []

    for memory in existing_memories:

        decision = decision_function(
            memory,
            new_memory
        )

        action = decision["action"]

        if action not in VALID_ACTIONS:
            raise ValueError(
                f"Unsupported decision action: {action}"
            )

        evaluations.append({
            "memory_id": memory["id"],
            "content": memory["content"],
            "source": memory["source"],
            "confidence": memory["confidence"],
            "action": action,
            "reason": decision["reason"]
        })

    grouped = {
        action: []
        for action in sorted(VALID_ACTIONS)
    }

    for evaluation in evaluations:

        grouped[evaluation["action"]].append(
            evaluation["memory_id"]
        )

    if not evaluations:

        final_action = "CREATE"
        reason = "No relevant active memories found."

    elif grouped["REJECT"]:

        final_action = "REJECT"
        reason = (
            "At least one existing memory conflicts "
            "with the incoming information and "
            "requires additional verification."
        )

    else:

        actions = {
            item["action"]
            for item in evaluations
        }

        if len(actions) == 1:

            final_action = evaluations[0]["action"]

            if len(evaluations) == 1:
                reason = evaluations[0]["reason"]
            else:
                reason = (
                    f"All {len(evaluations)} memory "
                    f"evaluations support {final_action}."
                )

        else:

            final_action = "REJECT"

            reason = (
                "Mixed memory decisions require "
                "additional verification before "
                "changing existing information."
            )

    return {
        "action": final_action,
        "reason": reason,
        "evaluated_count": len(evaluations),
        "evaluations": evaluations,
        "replacement_ids": (
            grouped["REPLACE"]
            if final_action == "REPLACE"
            else []
        ),
        "supporting_ids": (
            grouped["MODIFY"]
            if final_action == "MODIFY"
            else []
        ),
        "conflicting_ids": grouped["REJECT"],
        "coexisting_ids": grouped["COEXIST"],
        "requires_review": final_action == "REJECT"
    }
