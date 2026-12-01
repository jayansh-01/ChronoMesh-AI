
import numpy as np
import pytest

from core.embeddings import (
    generate_embedding,
    cosine_similarity
)


def test_embedding_dimensions():

    vector = generate_embedding(
        "Server A uses Python 3.10"
    )

    assert len(vector) == 384


def test_normalized_embedding():

    vector = generate_embedding(
        "Artificial Intelligence"
    )

    assert np.isclose(
        np.linalg.norm(vector),
        1.0,
        atol=1e-5
    )


def test_semantic_similarity():

    vector1 = generate_embedding(
        "Server A uses Python 3.10"
    )

    vector2 = generate_embedding(
        "Server A runs Python 3.10"
    )

    vector3 = generate_embedding(
        "The weather is pleasant today"
    )

    similar_score = cosine_similarity(
        vector1, vector2
    )

    unrelated_score = cosine_similarity(
        vector1, vector3
    )

    assert similar_score > unrelated_score


def test_empty_text():

    with pytest.raises(ValueError):
        generate_embedding("")


def test_identical_vectors():

    vector = np.array([1.0, 2.0, 3.0])

    score = cosine_similarity(vector, vector)

    assert np.isclose(score, 1.0)
