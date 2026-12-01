
import numpy as np
from sentence_transformers import CrossEncoder


MODEL_NAME = "cross-encoder/nli-deberta-v3-small"

_model = None


def get_nli_model():
    """Load the NLI model only when required."""

    global _model

    if _model is None:
        _model = CrossEncoder(MODEL_NAME)

    return _model


def detect_relationship(existing_memory, new_memory):
    """Classify the relationship between two memories."""

    if not existing_memory.strip():
        raise ValueError("Existing memory cannot be empty.")

    if not new_memory.strip():
        raise ValueError("New memory cannot be empty.")

    model = get_nli_model()

    scores = model.predict(
        [(existing_memory, new_memory)],
        apply_softmax=True
    )[0]

    labels = model.model.config.id2label

    probabilities = {
        labels[i].lower(): float(score)
        for i, score in enumerate(scores)
    }

    predicted_index = int(np.argmax(scores))

    return {
        "relationship": labels[predicted_index].lower(),
        "confidence": float(scores[predicted_index]),
        "probabilities": probabilities
    }


if __name__ == "__main__":

    existing = "Server A uses Python 3.10."

    examples = [
        "Server A runs Python 3.10.",
        "Server A does not use Python 3.10.",
        "Server A has 16 GB of RAM.",
        "Server A migrated to Python 3.12."
    ]

    for new_memory in examples:

        result = detect_relationship(
            existing,
            new_memory
        )

        print("\nExisting memory:", existing)
        print("New memory:", new_memory)
        print("Relationship:", result["relationship"])
        print("Confidence:", round(result["confidence"], 4))
        print("Probabilities:", result["probabilities"])
        print("-" * 50)
