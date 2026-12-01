
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model = None


def get_model():
    """Load the embedding model only when required."""

    global _model

    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)

    return _model


def generate_embedding(text):
    """Convert a sentence into a numerical vector."""

    if not text.strip():
        raise ValueError("Text cannot be empty.")

    model = get_model()

    embedding = model.encode(
        text,
        normalize_embeddings=True
    )

    return embedding


def cosine_similarity(vector1, vector2):
    """Calculate similarity between two vectors."""

    norm = (
        np.linalg.norm(vector1)
        * np.linalg.norm(vector2)
    )

    if norm == 0:
        return 0.0

    return float(np.dot(vector1, vector2) / norm)


if __name__ == "__main__":

    sentence1 = "Server A uses Python 3.10."
    sentence2 = "Server A runs Python 3.10."
    sentence3 = "The weather is pleasant today."

    vector1 = generate_embedding(sentence1)
    vector2 = generate_embedding(sentence2)
    vector3 = generate_embedding(sentence3)

    print("Embedding dimensions:", len(vector1))

    print(
        "Similar sentences:",
        round(cosine_similarity(vector1, vector2), 4)
    )

    print(
        "Unrelated sentences:",
        round(cosine_similarity(vector1, vector3), 4)
    )
