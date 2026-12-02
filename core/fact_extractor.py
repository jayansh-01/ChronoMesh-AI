
import re

from datetime import date, timedelta


# Supported sentence patterns.
# Each pattern extracts an entity and its property value.

PATTERNS = [
    (
        "python version",
        r"(?P<subject>.+?)\s+"
        r"(?:uses|runs|migrated to|upgraded to|switched to)"
        r"\s+Python\s+(?P<value>\d+(?:\.\d+)+)"
    ),
    (
        "ram capacity",
        r"(?P<subject>.+?)\s+"
        r"(?:has|now has|upgraded to)"
        r"\s+(?P<value>\d+\s*(?:GB|MB|TB))\s+(?:of\s+)?RAM"
    ),
    (
        "operating system",
        r"(?P<subject>.+?)\s+"
        r"(?:runs|uses|migrated to|switched to)"
        r"\s+(?P<value>(?:Ubuntu|Windows|macOS|Debian)"
        r"(?:\s+[\w.]+)?)"
    ),
    (
        "residence",
        r"(?P<subject>.+?)\s+"
        r"(?:lives in|moved to|relocated to)"
        r"\s+(?P<value>[\w\s-]+)"
    ),
    (
        "preferred language",
        r"(?P<subject>.+?)\s+"
        r"(?:prefers|now prefers|switched preference to)"
        r"\s+(?P<value>[\w+#.-]+)"
    ),
    (
        "database",
        r"(?P<subject>.+?)\s+"
        r"(?:uses|migrated to|switched to)"
        r"\s+(?P<value>MySQL|PostgreSQL|MongoDB|SQLite)"
        r"(?:\s+database)?"
    ),
    (
        "project status",
        r"(?P<subject>.+?)\s+"
        r"(?:is|became|is now)"
        r"\s+(?P<value>completed|pending|in progress|cancelled)"
    )
]


def extract_date(text, reference_date=None):
    """Extract supported temporal expressions."""

    today = reference_date or date.today()

    # Explicit ISO date.
    match = re.search(
        r"\s+(?:on\s+)?(\d{4}-\d{2}-\d{2})$",
        text
    )

    if match:

        extracted_date = date.fromisoformat(
            match.group(1)
        )

        return (
            text[:match.start()].strip(),
            extracted_date.isoformat()
        )

    # Relative dates.
    relative_dates = {
        "yesterday": today - timedelta(days=1),
        "today": today,
        "tomorrow": today + timedelta(days=1)
    }

    for expression, value in relative_dates.items():

        match = re.search(
            rf"\s+{expression}$",
            text,
            re.IGNORECASE
        )

        if match:

            return (
                text[:match.start()].strip(),
                value.isoformat()
            )

    return text, today.isoformat()


def extract_context(text):
    """Extract a supported environment context."""

    match = re.search(
        r"\s+in\s+(production|testing|development|staging)$",
        text,
        re.IGNORECASE
    )

    if match:

        return (
            text[:match.start()].strip(),
            match.group(1).lower()
        )

    return text, "general"


def detect_update(text):
    """Detect explicit update expressions."""

    update_patterns = [
        r"\bmigrated to\b",
        r"\bupgraded to\b",
        r"\bswitched to\b",
        r"\bmoved to\b",
        r"\brelocated to\b",
        r"\bnow prefers\b",
        r"\bnow has\b",
        r"\bswitched preference to\b",
        r"\bis now\b",
        r"\bbecame\b"
    ]

    return any(
        re.search(
            pattern,
            text,
            re.IGNORECASE
        )
        for pattern in update_patterns
    )


def extract_fact(text, reference_date=None):
    """Convert a supported sentence into a structured fact."""

    if not isinstance(text, str) or not text.strip():

        raise ValueError("Input cannot be empty.")

    original_text = text.strip()

    cleaned = original_text.rstrip(".").strip()

    cleaned = re.sub(r"\s+", " ", cleaned)

    cleaned, valid_from = extract_date(
        cleaned,
        reference_date
    )

    cleaned, context = extract_context(cleaned)

    # Reject common ambiguous, uncertain or negated claims.
    if (
        "?" in cleaned
        or re.search(
            r"\b(not|never|maybe|might|possibly|probably|if|and|or)\b",
            cleaned,
            re.IGNORECASE
        )
    ):

        raise ValueError(
            "Ambiguous or unsupported statement. "
            "Please provide one clear factual statement."
        )

    for predicate, pattern in PATTERNS:

        match = re.fullmatch(
            pattern,
            cleaned,
            re.IGNORECASE
        )

        if match:

            return {
                "subject": match.group("subject").strip(),
                "predicate": predicate,
                "object_value": match.group("value").strip(),
                "content": original_text,
                "context": context,
                "valid_from": valid_from,
                "is_update": detect_update(cleaned)
            }

    raise ValueError(
        "Unsupported sentence format. "
        "Please provide a clearer factual statement."
    )


if __name__ == "__main__":

    examples = [
        "Server A migrated to Python 3.12 in production yesterday.",
        "Server B has 16 GB of RAM.",
        "Server C runs Ubuntu 24.04.",
        "Rahul moved to Delhi yesterday.",
        "Ananya now prefers Java.",
        "Application A uses PostgreSQL.",
        "Project Alpha is now completed."
    ]

    for text in examples:

        print("\nInput:", text)

        try:

            fact = extract_fact(text)

            for key, value in fact.items():

                print(f"{key}: {value}")

        except ValueError as error:

            print("Extraction failed:", error)

        print("-" * 50)
