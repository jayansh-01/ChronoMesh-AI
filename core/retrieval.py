
from backend.database import get_all_memories

from core.embeddings import (
    generate_embedding,
    cosine_similarity
)


def semantic_search(query, top_k=5):
    """Retrieve memories based on semantic similarity."""

    if not query.strip():
        raise ValueError("Query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    memories = get_all_memories()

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

        result = dict(memory)

        result["similarity"] = similarity

        results.append(result)

    results.sort(
        key=lambda item: item["similarity"],
        reverse=True
    )

    return results[:top_k]
