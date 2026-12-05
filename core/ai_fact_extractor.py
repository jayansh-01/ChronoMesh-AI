
import torch

from functools import lru_cache

from transformers import (
    AutoTokenizer,
    AutoModelForSeq2SeqLM
)

from core.fact_extractor import (
    normalize_text,
    validate_statement,
    extract_fact
)


MODEL_NAME = "google/flan-t5-base"


@lru_cache(maxsize=1)
def load_extraction_model():
    """Load and cache the pretrained extraction model."""

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME
    )

    model = AutoModelForSeq2SeqLM.from_pretrained(
        MODEL_NAME
    )

    model.to("cpu")

    model.eval()

    return tokenizer, model



def build_extraction_prompt(text):
    """Generate a format-constrained extraction prompt."""

    return (
        "Convert the input into exactly one of the "
        "following factual sentence formats.\n"

        "Allowed formats:\n"
        "SUBJECT uses Python VERSION.\n"
        "SUBJECT has CAPACITY of RAM.\n"
        "SUBJECT runs OPERATING_SYSTEM.\n"
        "SUBJECT lives in CITY.\n"
        "SUBJECT prefers LANGUAGE.\n"
        "SUBJECT uses DATABASE.\n"
        "SUBJECT is STATUS.\n\n"

        "Preserve the original subject and value. "
        "Preserve dates, contexts and update expressions. "
        "Do not invent facts. "
        "Do not reverse the subject and value. "
        "Return UNSUPPORTED for unsupported information.\n\n"

        "Input: Python 3.10 is installed on Server X.\n"
        "Output: Server X uses Python 3.10.\n\n"

        "Input: Application Beta relies on MySQL "
        "for data storage.\n"
        "Output: Application Beta uses MySQL.\n\n"

        "Input: A total of 16 GB of RAM is installed "
        "on Server Y.\n"
        "Output: Server Y has 16 GB of RAM.\n\n"

        "Input: Mumbai is the city where Rohan resides.\n"
        "Output: Rohan lives in Mumbai.\n\n"

        "Input: The programming language preferred "
        "by Priya is C++.\n"
        "Output: Priya prefers C++.\n\n"

        "Input: Server Z has been upgraded to "
        "Python 3.12.\n"
        "Output: Server Z upgraded to Python 3.12.\n\n"

        f"Input: {text}\n"
        "Output:"
    )



def normalize_with_ai(text):
    """Generate a candidate normalized factual sentence."""

    cleaned = normalize_text(text)

    validate_statement(cleaned)

    tokenizer, model = load_extraction_model()

    prompt = build_extraction_prompt(cleaned)

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        truncation=False
    )

    if inputs["input_ids"].shape[1] > 512:

        raise ValueError(
            "Input exceeds the supported model length."
        )

    with torch.inference_mode():

        outputs = model.generate(
            **inputs,
            max_new_tokens=96,
            num_beams=4,
            do_sample=False
        )

    result = tokenizer.decode(
        outputs[0],
        skip_special_tokens=True
    ).strip()

    if not result or result.upper() == "UNSUPPORTED":

        raise ValueError(
            "AI could not normalize this statement."
        )

    result = normalize_text(result)

    validate_statement(result)

    return result



if __name__ == "__main__":

    examples = [
        (
            "Python 3.11 is installed on Server B.",
            ("Server B", "python version", "3.11")
        ),
        (
            "Application Delta relies on PostgreSQL "
            "for data storage.",
            ("Application Delta", "database", "PostgreSQL")
        ),
        (
            "A total of 64 GB of RAM is installed "
            "on Server C.",
            ("Server C", "ram capacity", "64 GB")
        ),
        (
            "Delhi is the city where Rahul resides.",
            ("Rahul", "residence", "Delhi")
        ),
        (
            "The programming language preferred "
            "by Ananya is Java.",
            ("Ananya", "preferred language", "Java")
        ),
        (
            "Fedora is the operating system "
            "installed on Server D.",
            ("Server D", "operating system", "Fedora")
        ),
        (
            "Server A might use Python 3.13.",
            None
        ),
        (
            "Server A does not use Python 3.12.",
            None
        )
    ]

    successful = 0
    factual_total = 0

    rejected_correctly = 0
    rejection_total = 0

    for text, expected in examples:

        print("\nInput:", text)

        if expected is None:
            rejection_total += 1
        else:
            factual_total += 1

        try:

            candidate = normalize_with_ai(text)

            print("AI candidate:", candidate)

            fact = extract_fact(candidate)

            actual = (
                fact["subject"],
                fact["predicate"],
                fact["object_value"]
            )

            print("Extracted:", actual)
            print("Expected:", expected)

            if actual == expected:

                successful += 1

                print("Result: PASS")

            else:

                print("Result: FAIL")

        except ValueError as error:

            print("Rejected:", error)

            if expected is None:

                rejected_correctly += 1

                print("Result: PASS")

            else:

                print("Result: FAIL")

        print("-" * 60)

    accuracy = (
        successful / factual_total * 100
    )

    print("\n===== AI EXTRACTION EVALUATION =====")

    print(
        f"Correct fact extraction: "
        f"{successful}/{factual_total}"
    )

    print(
        f"Correct rejection: "
        f"{rejected_correctly}/{rejection_total}"
    )

    print(f"Extraction accuracy: {accuracy:.2f}%")

