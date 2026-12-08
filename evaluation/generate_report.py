
import json

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

RESULTS = ROOT / "evaluation" / "results"

FIGURES = ROOT / "evaluation" / "figures"

OUTPUT = RESULTS / "evaluation_report.md"

SUMMARY_OUTPUT = RESULTS / "combined_evaluation_results.json"


def load_report(filename):

    path = RESULTS / filename

    with path.open("r", encoding="utf-8") as file:

        return json.load(file)


def percentage(value):

    if value is None:

        return "N/A"

    return f"{value:.2%}"


def table(lines, headers, rows):

    lines.append(
        "| " + " | ".join(headers) + " |"
    )

    lines.append(
        "| " + " | ".join(
            "---" for _ in headers
        ) + " |"
    )

    for row in rows:

        values = [
            str(value).replace("|", "\\|")
            for value in row
        ]

        lines.append(
            "| " + " | ".join(values) + " |"
        )

    lines.append("")


def section(lines, title):

    lines.extend([
        "",
        f"## {title}",
        ""
    ])


def add_chart(lines, number):

    matches = sorted(
        FIGURES.glob(f"{number:02d}_*.png")
    )

    if len(matches) != 1:

        raise ValueError(
            f"Expected exactly one chart "
            f"for figure {number:02d}"
        )

    path = matches[0]

    lines.extend([
        "",
        f"![Figure {number}](../figures/{path.name})",
        ""
    ])


def main():

    extraction = load_report(
        "fact_extraction_results.json"
    )

    contradiction = load_report(
        "contradiction_results.json"
    )

    decisions = load_report(
        "decision_results.json"
    )

    safeguards = load_report(
        "safeguard_results.json"
    )

    retrieval = load_report(
        "semantic_retrieval_results.json"
    )

    temporal = load_report(
        "temporal_retrieval_results.json"
    )

    baseline = load_report(
        "baseline_comparison_results.json"
    )

    challenge = load_report(
        "challenge_comparison_results.json"
    )

    before = load_report(
        "before_retrieval_improvement/"
        "challenge_comparison_results.json"
    )

    dataset = load_report(
        "dataset_statistics.json"
    )

    rule = extraction["baseline"]["summary"]

    hybrid = extraction["hybrid"]["summary"]

    nli = contradiction["summary"]

    decision = decisions["summary"]

    safeguard = safeguards["summary"]

    semantic = retrieval["summary"]

    temporal_summary = temporal["summary"]

    old = before["summaries"]["chronomesh"]

    new = challenge["summaries"]["chronomesh"]

    generated_at = datetime.now(
        timezone.utc
    ).isoformat()

    lines = [
        "# ChronoMesh AI",
        "",
        "## Experimental Evaluation Report",
        "",
        "SpectoV National Hackathon 2026",
        "",
        "SNH-AI-03 — MemoryMesh",
        "",
        f"Generated: {generated_at}",
        "",
        "## Executive Summary",
        "",
        "ChronoMesh AI combines deterministic "
        "fact extraction, local language models, "
        "semantic retrieval, temporal reasoning "
        "and structured memory decisions.",
        "",
        "This report summarizes measured results "
        "from the project's synthetic evaluation "
        "datasets."
    ]

    table(
        lines,
        ["Evaluation", "Result"],
        [
            (
                "Deterministic extraction",
                percentage(rule["exact_match_accuracy"])
            ),
            (
                "Hybrid extraction",
                percentage(hybrid["exact_match_accuracy"])
            ),
            (
                "Raw NLI accuracy",
                percentage(nli["accuracy"])
            ),
            (
                "Memory decision accuracy",
                percentage(decision["accuracy"])
            ),
            (
                "Structural safeguard correction rate",
                percentage(safeguard["correction_rate"])
            ),
            (
                "Semantic retrieval Hit@1",
                percentage(semantic["hit_at_1"])
            ),
            (
                "Temporal exact match",
                percentage(
                    temporal_summary["exact_match_accuracy"]
                )
            ),
            (
                "Challenge retrieval Hit@1",
                percentage(new["hit_at_1"])
            ),
            (
                "Challenge abstention accuracy",
                percentage(new["abstention_accuracy"])
            )
        ]
    )

    # Dataset documentation

    section(lines, "Evaluation Dataset")

    lines.append(
        f"Dataset version: "
        f"{dataset['dataset_version']}"
    )

    table(
        lines,
        ["Category", "Count"],
        [
            (
                key.replace("_", " ").title(),
                value
            )
            for key, value
            in dataset["category_counts"].items()
        ]
    )

    # Fact extraction

    section(lines, "Fact Extraction Evaluation")

    metrics = [
        "subject_accuracy",
        "predicate_accuracy",
        "object_accuracy",
        "exact_match_accuracy",
        "extraction_coverage",
        "conditional_exact_match_accuracy"
    ]

    table(
        lines,
        ["Metric", "Deterministic", "Hybrid"],
        [
            (
                metric.replace("_", " ").title(),
                percentage(rule[metric]),
                percentage(hybrid[metric])
            )
            for metric in metrics
        ]
    )

    improvement = (
        hybrid["exact_match_accuracy"]
        - rule["exact_match_accuracy"]
    ) * 100

    lines.extend([
        f"Exact match improvement: "
        f"{improvement:+.2f} percentage points.",
        "",
        f"Evaluation cases: {hybrid['total_cases']}.",
        "",
        f"Confirmation required: "
        f"{hybrid['confirmation_required_count']} cases."
    ])

    add_chart(lines, 1)

    table(
        lines,
        ["Extraction method", "Cases"],
        list(
            hybrid["method_distribution"].items()
        )
    )

    add_chart(lines, 2)

    # NLI evaluation

    section(lines, "Contradiction Detection")

    table(
        lines,
        ["Metric", "Result"],
        [
            ("Cases", nli["total_cases"]),
            ("Accuracy", percentage(nli["accuracy"])),
            ("Macro precision", percentage(nli["macro_precision"])),
            ("Macro recall", percentage(nli["macro_recall"])),
            ("Macro F1", percentage(nli["macro_f1"])),
            ("Runtime errors", nli["runtime_errors"])
        ]
    )

    table(
        lines,
        ["Relationship", "Precision", "Recall", "F1", "Support"],
        [
            (
                label,
                percentage(values["precision"]),
                percentage(values["recall"]),
                percentage(values["f1"]),
                values["support"]
            )
            for label, values
            in nli["per_class"].items()
        ]
    )

    add_chart(lines, 3)
    add_chart(lines, 4)

    section(lines, "NLI Failure Analysis")

    failures = [
        case
        for case in contradiction["results"]
        if not case["correct"]
    ]

    table(
        lines,
        ["Case", "Existing fact", "Incoming fact",
         "Expected", "Predicted", "Confidence"],
        [
            (
                case["id"],
                case["existing"],
                case["incoming"],
                case["expected"],
                case["predicted"],
                percentage(case["confidence"])
            )
            for case in failures
        ]
    )

    lines.append(
        "High neural confidence does not "
        "guarantee a correct classification."
    )

    # Memory decisions

    section(lines, "Memory Decision Engine")

    table(
        lines,
        ["Metric", "Result"],
        [
            ("Cases", decision["total_cases"]),
            ("Correct decisions", decision["correct_predictions"]),
            ("Incorrect decisions", decision["incorrect_predictions"]),
            ("Accuracy", percentage(decision["accuracy"])),
            ("Runtime errors", decision["runtime_errors"])
        ]
    )

    table(
        lines,
        ["Action", "Support", "Correct predictions", "Recall"],
        [
            (
                label,
                values["support"],
                values["true_positive"],
                percentage(values["recall"])
                if values["support"] else "Not evaluated"
            )
            for label, values
            in decision["per_class"].items()
        ]
    )

    add_chart(lines, 5)

    # Structural safeguards

    section(lines, "Structured Reasoning Safeguards")

    table(
        lines,
        ["Metric", "Result"],
        [
            (
                "False neural contradictions",
                safeguard["nli_false_contradictions"]
            ),
            (
                "Corrected contradictions",
                safeguard["false_contradictions_corrected"]
            ),
            (
                "Correction rate",
                percentage(safeguard["correction_rate"])
            )
        ]
    )

    lines.append(
        "Structured entity, property and context "
        "checks prevent unrelated facts from being "
        "treated as conflicting knowledge."
    )

    add_chart(lines, 6)

    # Retrieval comparison

    for title, report, figure in [
        (
            "Original Retrieval Baseline",
            baseline,
            7
        ),
        (
            "Challenge Retrieval Benchmark",
            challenge,
            8
        )
    ]:

        section(lines, title)

        lines.extend([
            f"Corpus size: {report['corpus_size']}.",
            "",
            f"Queries: {report['total_queries']}.",
            ""
        ])

        table(
            lines,
            [
                "Method",
                "Hit@1",
                "Hit@3",
                "Hit@5",
                "Precision@5",
                "MRR@5",
                "Abstention"
            ],
            [
                (
                    method,
                    percentage(values["hit_at_1"]),
                    percentage(values["hit_at_3"]),
                    percentage(values["hit_at_5"]),
                    percentage(values["precision_at_5"]),
                    f"{values['mrr_at_5']:.4f}",
                    percentage(values["abstention_accuracy"])
                )
                for method, values
                in report["summaries"].items()
            ]
        )

        add_chart(lines, figure)

    # Retrieval improvement

    section(lines, "Unknown Entity Abstention")

    comparison_metrics = [
        "hit_at_1",
        "hit_at_3",
        "hit_at_5",
        "precision_at_5",
        "recall_at_5",
        "mrr_at_5",
        "abstention_accuracy"
    ]

    table(
        lines,
        ["Metric", "Before", "After", "Change (pp)"],
        [
            (
                metric,
                percentage(old[metric]),
                percentage(new[metric]),
                f"{(new[metric] - old[metric]) * 100:+.2f}"
            )
            for metric in comparison_metrics
        ]
    )

    lines.append(
        f"Unanswerable queries: "
        f"{new['unanswerable_cases']}."
    )

    add_chart(lines, 9)

    # Temporal evaluation

    section(lines, "Temporal and Contextual Retrieval")

    table(
        lines,
        ["Metric", "Result"],
        [
            (
                "Total cases",
                temporal_summary["total_cases"]
            ),
            (
                "Correct cases",
                temporal_summary["correct_cases"]
            ),
            (
                "Exact match",
                percentage(
                    temporal_summary["exact_match_accuracy"]
                )
            ),
            (
                "Contextual exact match",
                percentage(
                    temporal_summary[
                        "contextual_exact_match_accuracy"
                    ]
                )
            ),
            (
                "Context leakage",
                temporal_summary["context_leakage_cases"]
            ),
            (
                "Temporal leakage",
                temporal_summary["temporal_leakage_cases"]
            ),
            (
                "Invalid status retrieval",
                temporal_summary["invalid_status_cases"]
            ),
            (
                "Runtime errors",
                temporal_summary["runtime_errors"]
            )
        ]
    )

    add_chart(lines, 10)

    # Performance documentation

    section(lines, "Performance Benchmark")

    lines.extend([
        "Detailed latency and scalability measurements "
        "are available in the separate performance report.",
        "",
        "[Performance Benchmark Report]"
        "(../../benchmarks/results/performance_report.md)"
    ])

    # Limitations

    section(lines, "Experimental Limitations")

    lines.extend([
        "- Evaluation datasets are small and synthetic.",
        "- Perfect results do not establish universal accuracy.",
        "- Raw NLI predictions include false contradictions.",
        "- Structural safeguards were evaluated on selected cases.",
        "- Retrieval comparisons must preserve identical conditions.",
        "- The challenge benchmark contains few unanswerable queries.",
        "- Before-and-after results are development-set measurements, "
        "not independent held-out validation.",
        "- Model confidence is not a calibrated probability of truth.",
        "- Semantic retrieval may return additional irrelevant memories.",
        "- Local model performance depends on hardware and workload.",
        "- Generalization requires larger independent datasets."
    ])

    section(lines, "Future Improvements")

    lines.extend([
        "- Larger independent evaluation datasets.",
        "- Persistent embedding caching.",
        "- More general entity recognition.",
        "- Improved semantic abstention.",
        "- Additional real-world dependency networks.",
        "- Calibrated source reliability."
    ])

    section(lines, "Reproducibility")

    lines.extend([
        "```bash",
        "python -m evaluation.evaluate_extraction",
        "python -m evaluation.evaluate_contradiction",
        "python -m evaluation.evaluate_decisions",
        "python -m evaluation.evaluate_retrieval",
        "python -m evaluation.evaluate_temporal",
        "python -m evaluation.evaluate_baselines",
        "python -m evaluation.evaluate_challenge",
        "python -m evaluation.generate_charts",
        "python -m evaluation.generate_report",
        "```",
        "",
        "The archived pre-improvement report must "
        "be preserved for the before-and-after comparison."
    ])

    summary = {
        "generated_at": generated_at,
        "dataset": dataset,
        "deterministic_extraction": rule,
        "hybrid_extraction": hybrid,
        "extraction_improvement_pp": improvement,
        "contradiction": nli,
        "memory_decisions": decision,
        "safeguards": safeguard,
        "semantic_retrieval": semantic,
        "temporal_retrieval": temporal_summary,
        "baseline_comparison": baseline["summaries"],
        "challenge_comparison": challenge["summaries"],
        "retrieval_before": old,
        "retrieval_after": new
    }

    OUTPUT.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    SUMMARY_OUTPUT.write_text(
        json.dumps(
            summary,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    print("\n===== EVALUATION SUMMARY =====")

    print(
        "Deterministic extraction:",
        percentage(rule["exact_match_accuracy"])
    )

    print(
        "Hybrid extraction:",
        percentage(hybrid["exact_match_accuracy"])
    )

    print(
        "Extraction improvement:",
        f"{improvement:+.2f} percentage points"
    )

    print(
        "NLI accuracy:",
        percentage(nli["accuracy"])
    )

    print(
        "Decision accuracy:",
        percentage(decision["accuracy"])
    )

    print(
        "Safeguard correction:",
        percentage(safeguard["correction_rate"])
    )

    print(
        "Semantic Hit@1:",
        percentage(semantic["hit_at_1"])
    )

    print(
        "Temporal accuracy:",
        percentage(
            temporal_summary["exact_match_accuracy"]
        )
    )

    print(
        "Challenge Hit@1:",
        percentage(new["hit_at_1"])
    )

    print(
        "Abstention before:",
        percentage(old["abstention_accuracy"])
    )

    print(
        "Abstention after:",
        percentage(new["abstention_accuracy"])
    )

    print("\n===== GENERATED REPORTS =====")

    print("Markdown:", OUTPUT)

    print("JSON:", SUMMARY_OUTPUT)

    print("\nEVALUATION REPORT COMPLETED")


if __name__ == "__main__":

    main()
