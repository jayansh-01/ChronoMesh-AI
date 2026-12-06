
import re

from core.temporal import get_valid_memories

from core.embeddings import (
    generate_embedding,
    cosine_similarity
)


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


def identify_query_entities(query, memories):
    """Identify known subjects explicitly mentioned in a query."""

    subjects = {
        normalize_text(memory["subject"])
        for memory in memories
        if memory.get("subject")
    }

    matched_entities = {
        subject
        for subject in subjects
        if contains_entity(query, subject)
    }

    return matched_entities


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
        raise ValueError("Query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    if not -1 <= min_similarity <= 1:
        raise ValueError("Invalid similarity threshold.")

    # Step 1: Retrieve temporally valid memories.

    memories = get_valid_memories(
        as_of=as_of,
        context=context,
        subject=subject,
        predicate=predicate
    )

    if not memories:
        return []

    # Step 2: Identify explicitly mentioned entities.

    matched_entities = identify_query_entities(
        query,
        memories
    )

    entity_aware = bool(matched_entities)

    # Step 3: Generate the query embedding.

    query_vector = generate_embedding(query)

    results = []

    # Step 4: Evaluate candidate memories.

    for memory in memories:

        memory_vector = generate_embedding(
            memory["content"]
        )

        similarity = cosine_similarity(
            query_vector,
            memory_vector
        )

        # Preserve the existing similarity threshold.

        if similarity < min_similarity:
            continue

        # Step 5: Calculate exact entity match.

        entity_match = int(
            normalize_text(memory["subject"])
            in matched_entities
        )

        # Step 6: Calculate the hybrid ranking score.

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

    # Step 7: Sort memories by relevance.

    results.sort(
        key=lambda item: item["ranking_score"],
        reverse=True
    )

    return results[:top_k]
