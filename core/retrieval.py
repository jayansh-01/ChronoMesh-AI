
import re

from core.temporal import get_valid_memories

from core.embeddings import (
    generate_embedding,
    cosine_similarity
)


# =========================================================
# SECTION 1: TEXT NORMALIZATION
# =========================================================

def normalize_text(text):
    """Normalize text for case-insensitive matching."""

    return " ".join(
        str(text).casefold().split()
    )


def contains_entity(query, entity):
    """Check whether a complete entity appears in a query."""

    query = normalize_text(query)
    entity = normalize_text(entity)

    if not entity:
        return False

    pattern = (
        r"(?<!\w)"
        + re.escape(entity)
        + r"(?!\w)"
    )

    return bool(re.search(pattern, query))


# =========================================================
# SECTION 2: ENTITY DISAMBIGUATION
# =========================================================

def identify_query_entities(query, memories):
    """Identify entities while avoiding nested name matches."""

    normalized_query = normalize_text(query)

    subjects = {
        normalize_text(memory["subject"])
        for memory in memories
        if memory.get("subject")
    }

    matches = []

    for subject in subjects:

        if not subject:
            continue

        pattern = (
            r"(?<!\w)"
            + re.escape(subject)
            + r"(?!\w)"
        )

        for match in re.finditer(
            pattern,
            normalized_query
        ):

            matches.append({
                "subject": subject,
                "start": match.start(),
                "end": match.end()
            })

    matches.sort(
        key=lambda item: (
            -(item["end"] - item["start"]),
            item["start"]
        )
    )

    selected = []

    for match in matches:

        overlaps = any(
            match["start"] < existing["end"]
            and match["end"] > existing["start"]
            for existing in selected
        )

        if not overlaps:

            selected.append(match)

    return {
        match["subject"]
        for match in selected
    }


# =========================================================
# SECTION 3: EXPLICIT ENTITY DETECTION
# =========================================================

ENTITY_QUERY_PATTERNS = (

    # Which Python version does Server Atlas use?
    # What database version does Database Mercury run?

    r"^(?:what|which|how much)\b.+?\bdoes\s+"
    r"(?P<entity>(?:server|project|database)\s+.+?)"
    r"\s+(?:use|run|have|support|require|need)"
    r"\s*[?.!]*$",

    # What is the current status of Project Orion?
    # What is the RAM capacity of Server Atlas?

    r"^(?:what|which)\s+is\b.+?\bof\s+"
    r"(?P<entity>(?:server|project|database)\s+.+?)"
    r"\s*[?.!]*$",

    # Which Python version is running on Server Atlas?
    # What operating system is installed on Server Atlas?

    r"^(?:what|which)\b.+?\b"
    r"(?:running|installed|available)\s+on\s+"
    r"(?P<entity>(?:server|project|database)\s+.+?)"
    r"\s*[?.!]*$"

)


def extract_explicit_query_entity(query):
    """Recognize a single named entity in supported questions.

    Unsupported or ambiguous queries return None and retain
    ordinary semantic retrieval.
    """

    normalized_query = normalize_text(query)

    for pattern in ENTITY_QUERY_PATTERNS:

        match = re.fullmatch(
            pattern,
            normalized_query
        )

        if match is None:

            continue

        entity = match.group("entity").strip()

        # Avoid treating comparison questions as
        # single-entity requests.

        if re.search(
            r"\b(?:and|or|versus|vs|with)\b",
            entity
        ):

            return None

        if "," in entity:

            return None

        # Avoid broad category requests.

        words = entity.split()

        if len(words) < 2:

            return None

        name = " ".join(words[1:])

        if name in {
            "information",
            "details",
            "systems",
            "software",
            "hardware",
            "configuration",
            "versions",
            "status"
        }:

            return None

        return entity

    return None


def has_unknown_explicit_entity(
    query,
    memories
):
    """Check if a recognized entity has no valid candidates."""

    requested_entity = (
        extract_explicit_query_entity(query)
    )

    if requested_entity is None:

        return False

    known_entities = {

        normalize_text(memory["subject"])

        for memory in memories

        if memory.get("subject")
    }

    return (
        requested_entity not in known_entities
    )


# =========================================================
# SECTION 4: HYBRID RANKING
# =========================================================

def calculate_ranking_score(
    similarity,
    confidence,
    entity_match=0,
    entity_aware=False
):
    """Calculate adaptive hybrid retrieval score."""

    if entity_aware:

        return (
            0.60 * similarity
            + 0.20 * confidence
            + 0.20 * entity_match
        )

    return (
        0.80 * similarity
        + 0.20 * confidence
    )


# =========================================================
# SECTION 5: SEMANTIC RETRIEVAL
# =========================================================

def semantic_search(
    query,
    top_k=5,
    as_of=None,
    context=None,
    subject=None,
    predicate=None,
    min_similarity=0.30
):
    """Retrieve relevant, entity-aware and temporally valid memories."""

    if not query.strip():

        raise ValueError(
            "Query cannot be empty."
        )

    if top_k <= 0:

        raise ValueError(
            "top_k must be positive."
        )

    if not -1 <= min_similarity <= 1:

        raise ValueError(
            "Invalid similarity threshold."
        )

    # Step 1: Retrieve temporally valid memories.

    memories = get_valid_memories(
        as_of=as_of,
        context=context,
        subject=subject,
        predicate=predicate
    )

    if not memories:

        return []

    # Step 2: Reject unsupported explicit entity requests.
    # An explicit subject filter supplied by the caller
    # takes precedence over heuristic query extraction.

    if subject is None:

        if has_unknown_explicit_entity(
            query,
            memories
        ):

            return []

    # Step 3: Identify known entities.

    matched_entities = identify_query_entities(
        query,
        memories
    )

    entity_aware = bool(matched_entities)

    # Step 4: Generate the query embedding.

    query_vector = generate_embedding(query)

    results = []

    # Step 5: Evaluate candidate memories.

    for memory in memories:

        memory_vector = generate_embedding(
            memory["content"]
        )

        similarity = cosine_similarity(
            query_vector,
            memory_vector
        )

        if similarity < min_similarity:

            continue

        entity_match = int(
            normalize_text(memory["subject"])
            in matched_entities
        )

        ranking_score = calculate_ranking_score(
            similarity=similarity,
            confidence=memory["confidence"],
            entity_match=entity_match,
            entity_aware=entity_aware
        )

        result = dict(memory)

        result["similarity"] = similarity

        result["entity_match"] = entity_match

        result["matched_entities"] = sorted(
            matched_entities
        )

        result["ranking_mode"] = (
            "ENTITY_AWARE"
            if entity_aware
            else "SEMANTIC"
        )

        result["ranking_score"] = ranking_score

        results.append(result)

    # Step 6: Sort memories by relevance.

    results.sort(
        key=lambda item: item["ranking_score"],
        reverse=True
    )

    return results[:top_k]
