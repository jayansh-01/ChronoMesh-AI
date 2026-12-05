
import re

from datetime import date, timedelta


# Reusable value patterns.

PYTHON_VERSION = r"\d+(?:\.\d+)+"

RAM_CAPACITY = r"\d+(?:\.\d+)?\s*(?:GB|MB|TB)"

OPERATING_SYSTEM = (
    r"(?:Ubuntu|Windows|macOS|Debian|Fedora|CentOS)"
    r"(?:\s+[\w.]+)?"
)

DATABASE = (
    r"MySQL|PostgreSQL|MongoDB|SQLite|MariaDB|Redis"
)

PROJECT_STATUS = (
    r"completed|pending|in progress|cancelled|"
    r"paused|failed|active|on hold"
)


# Each pattern extracts a subject, predicate and value.
# More specific patterns are evaluated first.

PATTERNS = [
    (
        "python version",
        rf"(?:the\s+)?Python version of "
        rf"(?P<subject>.+?)\s+"
        rf"(?:is now|is|was)\s+"
        rf"(?P<value>{PYTHON_VERSION})"
    ),
    (
        "python version",
        rf"(?P<subject>.+?)(?:'s|’s)\s+"
        rf"Python version\s+(?:is now|is|was)\s+"
        rf"(?P<value>{PYTHON_VERSION})"
    ),
    (
        "python version",
        rf"(?P<subject>.+?)\s+"
        rf"(?:has been upgraded to|has migrated to|"
        rf"has switched to|is now running|now runs|"
        rf"now uses|is running|was running|"
        rf"uses|runs|used|ran|migrated to|"
        rf"upgraded to|switched to|was upgraded to)"
        rf"\s+Python\s+(?P<value>{PYTHON_VERSION})"
    ),
    (
        "ram capacity",
        rf"(?:the\s+)?RAM capacity of "
        rf"(?P<subject>.+?)\s+"
        rf"(?:is now|is|was)\s+"
        rf"(?P<value>{RAM_CAPACITY})"
    ),
    (
        "ram capacity",
        rf"(?P<subject>.+?)\s+"
        rf"(?:has been upgraded to|now has|"
        rf"has|had|upgraded to|is equipped with)"
        rf"\s+(?P<value>{RAM_CAPACITY})"
        rf"\s+(?:of\s+)?RAM"
    ),
    (
        "operating system",
        rf"(?P<subject>.+?)\s+"
        rf"(?:has migrated to|is now running|"
        rf"now runs|now uses|is running|runs|"
        rf"uses|migrated to|switched to)"
        rf"\s+(?P<value>{OPERATING_SYSTEM})"
    ),
    (
        "residence",
        r"(?P<subject>.+?)\s+"
        r"(?:has relocated to|has moved to|"
        r"currently lives in|now lives in|"
        r"currently resides in|resides in|"
        r"lives in|moved to|relocated to)"
        r"\s+(?P<value>[\w\s-]+)"
    ),
    (
        "preferred language",
        r"(?P<subject>.+?)\s+"
        r"(?:switched preference to|now prefers|"
        r"currently prefers|prefers)"
        r"\s+(?P<value>[\w+#.-]+)"
    ),
    (
        "preferred language",
        r"(?P<subject>.+?)(?:'s|’s)\s+"
        r"preferred (?:programming )?language"
        r"\s+(?:is now|is)\s+"
        r"(?P<value>[\w+#.-]+)"
    ),
    (
        "database",
        rf"(?P<subject>.+?)\s+"
        rf"(?:has migrated to|has switched to|"
        rf"now uses|is using|uses|migrated to|"
        rf"switched to)"
        rf"\s+(?P<value>{DATABASE})"
        rf"(?:\s+database)?"
    ),
    (
        "project status",
        rf"(?:the\s+)?status of "
        rf"(?P<subject>.+?)\s+"
        rf"(?:is now|is|was)\s+"
        rf"(?P<value>{PROJECT_STATUS})"
    ),
    (
        "project status",
        rf"(?P<subject>.+?)\s+"
        rf"(?:has been|is now|was|is|became)"
        rf"\s+(?P<value>{PROJECT_STATUS})"
    )
]


CONTEXTS = (
    "production",
    "testing",
    "development",
    "staging"
)


UPDATE_PATTERNS = [
    r"\bmigrated to\b",
    r"\bupgraded to\b",
    r"\bswitched to\b",
    r"\bmoved to\b",
    r"\brelocated to\b",
    r"\bnow\b",
    r"\bswitched preference to\b",
    r"\bbecame\b",
    r"\bhas been completed\b",
    r"\bhas been cancelled\b",
    r"\bhas been paused\b"
]


def normalize_text(text):
    """Normalize whitespace and quotation characters."""

    if not isinstance(text, str) or not text.strip():

        raise ValueError("Input cannot be empty.")

    cleaned = text.strip()

    cleaned = cleaned.replace("’", "'")
    cleaned = cleaned.replace("‘", "'")
    cleaned = cleaned.replace("“", '"')
    cleaned = cleaned.replace("”", '"')

    cleaned = cleaned.rstrip(".").strip()

    cleaned = re.sub(r"\s+", " ", cleaned)

    return cleaned


def extract_date(text, reference_date=None):
    """Extract explicit and relative dates."""

    today = reference_date or date.today()

    # Explicit date at the end of a statement.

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

    # Explicit date at the beginning.

    match = re.match(
        r"^(?:on\s+)?(\d{4}-\d{2}-\d{2}),?\s+",
        text,
        re.IGNORECASE
    )

    if match:

        extracted_date = date.fromisoformat(
            match.group(1)
        )

        return (
            text[match.end():].strip(),
            extracted_date.isoformat()
        )

    relative_dates = {
        "yesterday": today - timedelta(days=1),
        "today": today,
        "tomorrow": today + timedelta(days=1),
        "last week": today - timedelta(days=7)
    }

    for expression, value in relative_dates.items():

        # Relative date at the end.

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

        # Relative date at the beginning.

        match = re.match(
            rf"^{expression},?\s+",
            text,
            re.IGNORECASE
        )

        if match:

            return (
                text[match.end():].strip(),
                value.isoformat()
            )

    # Expressions such as "3 days ago".

    match = re.search(
        r"\s+(\d+)\s+days?\s+ago$",
        text,
        re.IGNORECASE
    )

    if match:

        days = int(match.group(1))

        extracted_date = today - timedelta(
            days=days
        )

        return (
            text[:match.start()].strip(),
            extracted_date.isoformat()
        )

    return text, today.isoformat()


def extract_context(text):
    """Extract an environment context."""

    contexts = "|".join(CONTEXTS)

    # Context at the end.

    match = re.search(
        rf"\s+in\s+({contexts})$",
        text,
        re.IGNORECASE
    )

    if match:

        return (
            text[:match.start()].strip(),
            match.group(1).lower()
        )

    # Context at the beginning.

    match = re.match(
        rf"^in\s+({contexts}),?\s+",
        text,
        re.IGNORECASE
    )

    if match:

        return (
            text[match.end():].strip(),
            match.group(1).lower()
        )

    return text, "general"


def detect_update(text):
    """Detect explicit changes to existing facts."""

    return any(
        re.search(
            pattern,
            text,
            re.IGNORECASE
        )
        for pattern in UPDATE_PATTERNS
    )


def validate_statement(text):
    """Reject uncertain, negated or compound claims."""

    if "?" in text:

        raise ValueError(
            "Questions cannot be stored as facts."
        )

    if re.search(
        r"\b(not|never|no longer|cannot|"
        r"doesn't|don't|didn't|isn't|wasn't|"
        r"aren't|hasn't|haven't|won't|can't)\b",
        text,
        re.IGNORECASE
    ):

        raise ValueError(
            "Negated statements are not supported yet."
        )

    if re.search(
        r"\b(maybe|might|may|possibly|probably|"
        r"perhaps|could|would|if|apparently|"
        r"supposedly|reportedly|allegedly|"
        r"should|will|planned to|expected to)\b",
        text,
        re.IGNORECASE
    ):

        raise ValueError(
            "Uncertain or hypothetical statement."
        )

    if re.search(
        r"\b(and|or|but)\b|[;!?]",
        text,
        re.IGNORECASE
    ):

        raise ValueError(
            "Please provide one clear factual statement."
        )


def normalize_value(predicate, value):
    """Normalize equivalent property values."""

    value = value.strip()

    if predicate == "ram capacity":

        match = re.fullmatch(
            r"(\d+(?:\.\d+)?)\s*(GB|MB|TB)",
            value,
            re.IGNORECASE
        )

        if match:

            return (
                f"{match.group(1)} "
                f"{match.group(2).upper()}"
            )

    if predicate == "project status":

        return value.lower()

    database_names = {
        "mysql": "MySQL",
        "postgresql": "PostgreSQL",
        "mongodb": "MongoDB",
        "sqlite": "SQLite",
        "mariadb": "MariaDB",
        "redis": "Redis"
    }

    if predicate == "database":

        return database_names.get(
            value.lower(),
            value
        )

    return value


def extract_fact(text, reference_date=None):
    """Convert natural language into a structured fact."""

    cleaned = normalize_text(text)

    original_text = text.strip()

    cleaned, valid_from = extract_date(
        cleaned,
        reference_date
    )

    cleaned, context = extract_context(cleaned)

    # Handle context followed by a date, or vice versa.

    previous = cleaned

    cleaned, second_date = extract_date(
        cleaned,
        reference_date
    )

    if cleaned != previous:

        valid_from = second_date

    previous = cleaned

    cleaned, second_context = extract_context(
        cleaned
    )

    if cleaned != previous:

        if (
            context != "general"
            and context != second_context
        ):

            raise ValueError(
                "Conflicting environment contexts."
            )

        context = second_context

    validate_statement(cleaned)

    for predicate, pattern in PATTERNS:

        match = re.fullmatch(
            pattern,
            cleaned,
            re.IGNORECASE
        )

        if match:

            subject = match.group("subject").strip()

            value = normalize_value(
                predicate,
                match.group("value")
            )

            # Prevent certain malformed subjects from
            # being silently accepted by broad patterns.

            if re.search(
                r"\b(uses|runs|has|is|was|migrated|"
                r"upgraded|switched)\b",
                subject,
                re.IGNORECASE
            ):

                raise ValueError(
                    "Unable to identify a clear subject."
                )

            return {
                "subject": subject,
                "predicate": predicate,
                "object_value": value,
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
        "Server A uses Python 3.12.",
        "Server A is now running Python 3.12.",
        "The Python version of Server A is 3.12.",
        "Server A's Python version is 3.12.",
        "Server A has been upgraded to Python 3.12.",
        "Yesterday, Server A migrated to Python 3.12.",
        "In production, Server A runs Python 3.12.",
        "Server B has 32GB of RAM.",
        "Server C runs Fedora.",
        "Rahul currently resides in Delhi.",
        "Ananya's preferred language is Java.",
        "Application A now uses redis.",
        "The status of Project Alpha is completed.",
        "Server A might use Python 3.13.",
        "Server A does not use Python 3.12."
    ]

    for text in examples:

        print("\nInput:", text)

        try:

            fact = extract_fact(text)

            for key, value in fact.items():

                print(f"{key}: {value}")

        except ValueError as error:

            print("Extraction rejected:", error)

        print("-" * 50)
