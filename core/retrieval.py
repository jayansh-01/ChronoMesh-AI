
from core.temporal import get_valid_memories

from core.embeddings import (
    generate_embedding,
    cosine_similarity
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
    """Retrieve relevant and temporally valid memories."""

    if not query.strip():
        raise ValueError("Query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    if not -1 <= min_similarity <= 1:
        raise ValueError("Invalid similarity threshold.")

    memories = get_valid_memories(
        as_of=as_of,
        context=context,
        subject=subject,
        predicate=predicate
    )

    if not memories:
        return []

    query_vector = generate_embedding(query)

    results = []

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

        result = dict(memory)

        result["similarity"] = similarity

        # Combine semantic relevance and stored confidence.
        result["ranking_score"] = (
            0.8 * similarity
            + 0.2 * memory["confidence"]
        )

        results.append(result)

    results.sort(
        key=lambda item: item["ranking_score"],
        reverse=True
    )

    return results[:top_k]
