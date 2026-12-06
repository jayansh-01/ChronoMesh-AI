
from datetime import date

from core.contradiction import detect_relationship


# Properties that should have one current value
# within the same context.
SINGLE_VALUE_PREDICATES = {
    "python version",
    "ram capacity",
    "operating system",
    "residence",
    "database version",
    "preferred language",
    "project status"
}


def normalize(value):
    """Normalize structured text for comparison."""

    return str(value).strip().casefold()


def make_decision(existing, new, nli_result=None):
    """Determine how new information should be handled."""

    if nli_result is None:

        nli_result = detect_relationship(
            existing["content"],
            new["content"]
        )

    relationship = nli_result["relationship"]

    nli_confidence = nli_result["confidence"]

    same_subject = (
        normalize(existing["subject"])
        == normalize(new["subject"])
    )

    same_predicate = (
        normalize(existing["predicate"])
        == normalize(new["predicate"])
    )

    same_object = (
        normalize(existing["object"])
        == normalize(new["object"])
    )

    same_context = (
        normalize(existing.get("context", "general"))
        == normalize(new.get("context", "general"))
    )

    old_date = date.fromisoformat(
        existing["valid_from"]
    )

    new_date = date.fromisoformat(
        new["valid_from"]
    )

    old_confidence = existing.get("confidence", 0.5)
    new_confidence = new.get("confidence", 0.5)

    single_value = (
        normalize(new["predicate"])
        in SINGLE_VALUE_PREDICATES
    )

    structured_conflict = (
        same_subject
        and same_predicate
        and same_context
        and not same_object
        and single_value
    )

    def result(action, reason):

        return {
            "action": action,
            "reason": reason,
            "nli_relationship": relationship,
            "nli_confidence": nli_confidence,
            "structured_conflict": structured_conflict
        }

    # Different entities, properties or contexts
    # can have independent memories.
    if not (
        same_subject
        and same_predicate
        and same_context
    ):

        return result(
            "COEXIST",
            "Different entity, property or context."
        )

    # Older information must not overwrite newer facts.
    if new_date < old_date:

        return result(
            "COEXIST",
            "Older information should be preserved "
            "as historical evidence."
        )

    # A conflict may be identified using either
    # structured facts or the NLI model.
    conflict = structured_conflict or (
        relationship == "contradiction"
        and nli_confidence >= 0.80
    )

    
    if conflict:

        trusted_update = (
            new_confidence >= 0.80
            and new_confidence >= old_confidence
            and new.get("is_update", False)
        )

        if trusted_update:

            if new_date > old_date:

                return result(
                    "REPLACE",
                    "A newer, trusted update supersedes "
                    "the existing memory."
                )

            if (
                new_date == old_date
                and new_confidence > old_confidence
                and structured_conflict
            ):

                return result(
                    "REPLACE",
                    "A trusted same-day explicit update "
                    "with higher source confidence "
                    "supersedes the existing memory."
                )

        return result(
            "REJECT",
            "Conflicting information requires "
            "additional verification."
        )


    # Supporting information or duplicate fact.
    if same_object:

        return result(
            "MODIFY",
            "Information supports an existing fact."
        )

    # No established contradiction.
    return result(
        "COEXIST",
        "No confirmed conflict was identified."
    )
