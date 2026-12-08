
import json

from datetime import datetime, timezone
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"

JSON_OUTPUT = (
    RESULTS_DIR / "combined_performance_results.json"
)

MARKDOWN_OUTPUT = (
    RESULTS_DIR / "performance_report.md"
)

REPORT_FILES = {
    "models": "model_benchmark_results.json",

    "retrieval": "retrieval_benchmark_results.json",

    "temporal": "temporal_benchmark_results.json",

    "dependencies": "dependency_benchmark_results.json",

    "ollama": "ollama_benchmark_results.json"
}


# =========================================================
# REPORT LOADING
# =========================================================

def load_report(filename):

    path = RESULTS_DIR / filename

    if not path.is_file():

        raise FileNotFoundError(
            f"Missing benchmark report: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    if not isinstance(data, dict):

        raise ValueError(
            f"Invalid report format: {filename}"
        )

    if not data.get("benchmark"):

        raise ValueError(
            f"Missing benchmark identifier: {filename}"
        )

    if data.get("errors"):

        raise RuntimeError(
            f"Benchmark contains runtime errors: "
            f"{filename}"
        )

    return data


def load_all_reports():

    reports = {}

    for name, filename in REPORT_FILES.items():

        reports[name] = load_report(filename)

        print(
            f"Loaded: {filename}"
        )

    return reports


# =========================================================
# VALIDATE COMPLETE BENCHMARKS
# =========================================================

def require(condition, message):

    if not condition:

        raise ValueError(message)


def validate_reports(reports):

    models = reports["models"]

    require(
        set(models["results"]) == {
            "embeddings",
            "contradictions"
        },
        "Both model benchmarks are required."
    )

    for result in models["results"].values():

        require(
            result["latency"]["total_runs"] == 30,
            "Incomplete model benchmark."
        )

    retrieval = reports["retrieval"]

    require(
        sorted(
            item["dataset_size"]
            for item in retrieval["results"]
        ) == [10, 50, 100, 250, 500, 1000],
        "Full retrieval benchmark is required."
    )

    for result in retrieval["results"]:

        require(
            result["measured_queries"] == 5,
            "Incomplete retrieval measurements."
        )

    temporal = reports["temporal"]

    require(
        sorted(
            item["dataset_size"]
            for item in temporal["results"]
        ) == [100, 500, 1000, 5000, 10000],
        "Full temporal benchmark is required."
    )

    require(
        temporal["total_operations"] == 1650,
        "Incomplete temporal benchmark."
    )

    dependencies = reports["dependencies"]

    require(
        {
            (
                item["dataset_size"],
                item["topology"]
            )
            for item in dependencies["results"]
        } == {
            (size, topology)

            for size in [10, 100, 500, 1000, 5000]

            for topology in ["chain", "star"]
        },
        "Full dependency benchmark is required."
    )

    require(
        dependencies["total_operations"] == 1800,
        "Incomplete dependency measurements."
    )

    ollama = reports["ollama"]

    require(
        ollama["summary"]["total_runs"] == 20,
        "Full Ollama benchmark is required."
    )

    require(
        ollama["summary"]["unique_cases"] == 10,
        "Expected ten unique Ollama cases."
    )

    print(
        "All five benchmark reports validated."
    )


# =========================================================
# FORMAT UTILITIES
# =========================================================

def number(value, digits=2):

    if value is None:

        return "Unavailable"

    return f"{value:,.{digits}f}"


def percentage(value):

    if value is None:

        return "Unavailable"

    return f"{value:.2%}"


def escape_cell(value):

    return (
        str(value)
        .replace("|", "\\|")
        .replace("\n", " ")
    )


def add_table(lines, headers, rows):

    lines.append(
        "| "
        + " | ".join(
            escape_cell(header)
            for header in headers
        )
        + " |"
    )

    lines.append(
        "| "
        + " | ".join(
            "---" for _ in headers
        )
        + " |"
    )

    for row in rows:

        lines.append(
            "| "
            + " | ".join(
                escape_cell(value)
                for value in row
            )
            + " |"
        )

    lines.append("")


def add_section(lines, title):

    lines.extend([
        "",
        f"## {title}",
        ""
    ])


# =========================================================
# COMBINED SUMMARY
# =========================================================

def build_summary(reports):

    retrieval = reports["retrieval"]["results"]

    temporal = reports["temporal"]

    dependencies = reports["dependencies"]

    ollama = reports["ollama"]["summary"]

    largest_retrieval = max(
        retrieval,
        key=lambda item: item["dataset_size"]
    )

    largest_temporal = max(
        temporal["results"],
        key=lambda item: item["dataset_size"]
    )

    largest_dependency = max(
        item["dataset_size"]
        for item in dependencies["results"]
    )

    retrieval_queries = sum(
        item["measured_queries"]
        for item in retrieval
    )

    retrieval_correct = sum(
        item["correct_queries"]
        for item in retrieval
    )

    abstention_correct = sum(
        item["abstention"]["correct_queries"]
        for item in retrieval
    )

    return {
        "benchmark_reports": len(reports),

        "runtime_errors": sum(
            len(report.get("errors", []))
            for report in reports.values()
        ),

        "semantic_retrieval": {
            "maximum_records": (
                largest_retrieval["dataset_size"]
            ),

            "measured_queries": retrieval_queries,

            "correct_queries": retrieval_correct,

            "hit_at_1": (
                retrieval_correct
                / retrieval_queries
            ),

            "largest_dataset_average_ms": (
                largest_retrieval[
                    "retrieval_latency"
                ]["average_ms"]
            ),

            "largest_dataset_p95_ms": (
                largest_retrieval[
                    "retrieval_latency"
                ]["p95_ms"]
            ),

            "largest_dataset_embedding_calls": (
                largest_retrieval[
                    "average_embedding_calls"
                ]
            )
        },

        "unknown_entity_abstention": {
            "measured_queries": retrieval_queries,

            "correct_queries": abstention_correct,

            "accuracy": (
                abstention_correct
                / retrieval_queries
            ),

            "largest_dataset_average_ms": (
                largest_retrieval[
                    "abstention"
                ]["latency"]["average_ms"]
            )
        },

        "temporal": {
            "maximum_records": (
                largest_temporal["dataset_size"]
            ),

            "total_operations": (
                temporal["total_operations"]
            ),

            "correct_operations": (
                temporal["correct_operations"]
            ),

            "accuracy": temporal["accuracy"]
        },

        "dependencies": {
            "maximum_nodes": largest_dependency,

            "total_operations": (
                dependencies["total_operations"]
            ),

            "correct_operations": (
                dependencies["correct_operations"]
            ),

            "accuracy": dependencies["accuracy"]
        },

        "ollama": {
            "model": reports["ollama"]["model"],

            "measured_requests": (
                ollama["total_runs"]
            ),

            "unique_cases": (
                ollama["unique_cases"]
            ),

            "correct_extractions": (
                ollama["correct_extractions"]
            ),

            "accuracy": (
                ollama["exact_match_accuracy"]
            ),

            "valid_json_rate": (
                ollama["valid_json_rate"]
            ),

            "average_latency_ms": (
                ollama["latency"]["average_ms"]
            ),

            "p95_latency_ms": (
                ollama["latency"]["p95_ms"]
            ),

            "generation_tokens_per_second": (
                ollama[
                    "average_generation_tokens_per_second"
                ]
            )
        }
    }


# =========================================================
# HARDWARE SECTION
# =========================================================

def append_hardware(lines, reports):

    add_section(
        lines,
        "Hardware and Environment"
    )

    system = reports["models"]["system"]

    fields = [
        "processor",
        "architecture",
        "operating_system",
        "os_version",
        "platform",
        "physical_cpu_cores",
        "logical_cpu_cores",
        "total_ram_gib",
        "python_version"
    ]

    add_table(
        lines,

        ["Property", "Value"],

        [
            (
                key.replace("_", " ").title(),
                system.get(key, "Unavailable")
            )

            for key in fields
        ]
    )

    lines.append(
        "Hardware information is taken from the "
        "model benchmark report. Available RAM "
        "and background workload may differ "
        "between benchmark runs."
    )

    add_table(
        lines,

        ["Benchmark", "Timestamp", "Available RAM (GiB)"],

        [
            (
                name,

                report.get("timestamp", "Unavailable"),

                report.get("system", {}).get(
                    "available_ram_gib",
                    "Unavailable"
                )
            )

            for name, report in reports.items()
        ]
    )


# =========================================================
# MODEL PERFORMANCE SECTION
# =========================================================

def append_models(lines, reports):

    add_section(
        lines,
        "AI Model Performance"
    )

    rows = []

    for result in reports[
        "models"
    ]["results"].values():

        latency = result["latency"]

        rows.append([
            result["model"],

            result["device"],

            number(
                result["model_loading_ms"]
            ),

            number(
                result["first_inference_ms"]
            ),

            number(
                latency["average_ms"]
            ),

            number(
                latency["median_ms"]
            ),

            number(
                latency["p95_ms"]
            ),

            number(
                latency["throughput_per_second"]
            )
        ])

    add_table(
        lines,

        [
            "Model",
            "Device",
            "Load ms",
            "First inference ms",
            "Average ms",
            "Median ms",
            "P95 ms",
            "Operations/sec"
        ],

        rows
    )

    lines.append(
        "Each neural model was measured in "
        "an isolated Python process with "
        "three warm-up and thirty measured "
        "inference operations."
    )

    add_table(
        lines,

        [
            "Model",
            "Before import MiB",
            "After loading MiB",
            "Maximum sampled inference RSS MiB"
        ],

        [
            (
                result["model"],

                number(
                    result["memory"][
                        "before_import_mib"
                    ]
                ),

                number(
                    result["memory"][
                        "after_loading_mib"
                    ]
                ),

                number(
                    result["memory"][
                        "maximum_sampled_rss_mib"
                    ]
                )
            )

            for result in reports[
                "models"
            ]["results"].values()
        ]
    )


# =========================================================
# RETRIEVAL SECTION
# =========================================================

def append_retrieval(lines, reports):

    add_section(
        lines,
        "Semantic Retrieval Scalability"
    )

    rows = []

    for result in reports["retrieval"]["results"]:

        latency = result["retrieval_latency"]

        rows.append([
            result["dataset_size"],

            number(
                latency["average_ms"]
            ),

            number(
                latency["p95_ms"]
            ),

            percentage(
                result["hit_at_1"]
            ),

            number(
                result["average_embedding_calls"],
                0
            ),

            number(
                result["database_latency"][
                    "average_ms"
                ],
                4
            )
        ])

    add_table(
        lines,

        [
            "Records",
            "Average ms",
            "P95 ms",
            "Hit@1",
            "Embeddings/query",
            "Database ms"
        ],

        rows
    )

    add_section(
        lines,
        "Unknown Entity Abstention"
    )

    add_table(
        lines,

        [
            "Records",
            "Average ms",
            "P95 ms",
            "Accuracy",
            "Total embedding calls"
        ],

        [
            (
                result["dataset_size"],

                number(
                    result["abstention"]["latency"][
                        "average_ms"
                    ],
                    4
                ),

                number(
                    result["abstention"]["latency"][
                        "p95_ms"
                    ],
                    4
                ),

                percentage(
                    result["abstention"]["accuracy"]
                ),

                sum(
                    result["abstention"][
                        "embedding_calls"
                    ]
                )
            )

            for result in reports[
                "retrieval"
            ]["results"]
        ]
    )


# =========================================================
# TEMPORAL SECTION
# =========================================================

def append_temporal(lines, reports):

    add_section(
        lines,
        "Temporal and Database Performance"
    )

    rows = []

    for result in reports["temporal"]["results"]:

        operations = {
            item["operation"]: item

            for item in result["experiments"]
        }

        def average(name):

            return number(
                operations[name]["latency"][
                    "average_ms"
                ],
                4
            )

        rows.append([
            result["dataset_size"],

            average("current_production"),

            average("historical_production"),

            average("entity_specific_current"),

            average("entity_history"),

            percentage(result["accuracy"])
        ])

    add_table(
        lines,

        [
            "Records",
            "Current ms",
            "Historical ms",
            "Entity ms",
            "History ms",
            "Accuracy"
        ],

        rows
    )

    temporal = reports["temporal"]

    lines.append(
        f"Validated operations: "
        f"{temporal['correct_operations']}/"
        f"{temporal['total_operations']}."
    )


# =========================================================
# DEPENDENCY SECTION
# =========================================================

def append_dependencies(lines, reports):

    add_section(
        lines,
        "Dependency Graph Scalability"
    )

    rows = []

    for result in reports[
        "dependencies"
    ]["results"]:

        operations = {
            item["operation"]: item

            for item in result["experiments"]
        }

        def average(name):

            return number(
                operations[name]["latency"][
                    "average_ms"
                ],
                3
            )

        rows.append([
            result["dataset_size"],

            result["topology"],

            result["dependency_count"],

            average("graph_construction"),

            average("root_impact_analysis"),

            average("cycle_rejection"),

            average("dependency_registration"),

            percentage(result["accuracy"])
        ])

    add_table(
        lines,

        [
            "Nodes",
            "Topology",
            "Edges",
            "Build ms",
            "Impact ms",
            "Cycle ms",
            "Register ms",
            "Accuracy"
        ],

        rows
    )

    dependencies = reports["dependencies"]

    lines.append(
        f"Validated operations: "
        f"{dependencies['correct_operations']}/"
        f"{dependencies['total_operations']}."
    )


# =========================================================
# OLLAMA SECTION
# =========================================================

def append_ollama(lines, reports):

    add_section(
        lines,
        "Local LLM Performance"
    )

    report = reports["ollama"]

    summary = report["summary"]

    rows = [
        (
            "Model",
            report["model"]
        ),

        (
            "Ollama version",
            report.get("ollama_version")
        ),

        (
            "Cold request latency (ms)",
            number(
                report["cold_start"][
                    "wall_latency_ms"
                ]
            )
        ),

        (
            "Cold model loading (ms)",
            number(
                report["cold_start"][
                    "model_loading_ms"
                ]
            )
        ),

        (
            "Warm average latency (ms)",
            number(
                summary["latency"]["average_ms"]
            )
        ),

        (
            "Warm P95 latency (ms)",
            number(
                summary["latency"]["p95_ms"]
            )
        ),

        (
            "Generation tokens/sec",
            number(
                summary[
                    "average_generation_tokens_per_second"
                ]
            )
        ),

        (
            "Prompt tokens/sec",
            number(
                summary[
                    "average_prompt_tokens_per_second"
                ]
            )
        ),

        (
            "Exact match accuracy",
            percentage(
                summary["exact_match_accuracy"]
            )
        ),

        (
            "Valid JSON rate",
            percentage(
                summary["valid_json_rate"]
            )
        ),

        (
            "Measured requests",
            summary["total_runs"]
        ),

        (
            "Unique cases",
            summary["unique_cases"]
        ),

        (
            "Maximum sampled Python RSS (MiB)",
            number(
                report["resources"][
                    "maximum_python_rss_mib"
                ]
            )
        ),

        (
            "Maximum summed Ollama RSS (MiB)",
            number(
                report["resources"][
                    "maximum_ollama_rss_mib"
                ]
            )
        )
    ]

    for model in report["running_models"]:

        if (
            model.get("name") == report["model"]

            or model.get("model") == report["model"]
        ):

            if model.get("size") is not None:

                rows.append((
                    "Reported model allocation (MiB)",

                    number(
                        model["size"] / (1024 ** 2)
                    )
                ))

            if model.get("size_vram") is not None:

                rows.append((
                    "Reported accelerator allocation (MiB)",

                    number(
                        model["size_vram"]
                        / (1024 ** 2)
                    )
                ))

    add_table(
        lines,
        ["Metric", "Result"],
        rows
    )

    add_section(
        lines,
        "Standalone LLM Failure Analysis"
    )

    failures = report.get("failures", [])

    if not failures:

        lines.append(
            "No incorrect extractions were recorded."
        )

    else:

        add_table(
            lines,

            [
                "Case",
                "Input",
                "Expected",
                "Predicted"
            ],

            [
                (
                    item["case_id"],

                    item["input"],

                    json.dumps(
                        item["expected"],
                        ensure_ascii=False
                    ),

                    json.dumps(
                        item["predicted"],
                        ensure_ascii=False
                    )
                )

                for item in failures
            ]
        )

    lines.append(
        "This benchmark uses a dedicated "
        "structured-output prompt and is not "
        "a measurement of the complete "
        "hybrid ingestion pipeline."
    )


# =========================================================
# PERFORMANCE FINDINGS
# =========================================================

def append_findings(lines, reports):

    add_section(
        lines,
        "Performance Findings"
    )

    largest = max(
        reports["retrieval"]["results"],

        key=lambda item: item["dataset_size"]
    )

    semantic_ms = largest[
        "retrieval_latency"
    ]["average_ms"]

    database_ms = largest[
        "database_latency"
    ]["average_ms"]

    abstention_ms = largest[
        "abstention"
    ]["latency"]["average_ms"]

    size = largest["dataset_size"]

    lines.extend([
        f"- At {size:,} memory records, semantic "
        f"retrieval averaged {semantic_ms:.2f} ms.",

        f"- Database retrieval at the same size "
        f"averaged {database_ms:.4f} ms.",

        f"- Unknown-entity abstention averaged "
        f"{abstention_ms:.4f} ms.",

        f"- The measured semantic search generated "
        f"an average of "
        f"{largest['average_embedding_calls']:.0f} "
        f"embedding vectors per query.",

        "- Repeated embedding generation is a "
        "likely primary retrieval bottleneck.",

        "- Embedding caching and persistent vector "
        "storage are potential future optimizations.",

        "- Structured JSON generation does not "
        "guarantee correct factual extraction."
    ])

    if abstention_ms > 0:

        ratio = semantic_ms / abstention_ms

        lines.append(
            f"- Unknown-entity abstention was "
            f"{ratio:,.2f} times faster than "
            f"normal retrieval in this workload."
        )

    lines.extend([
        "",
        "No retrieval caching improvement is claimed "
        "because it has not yet been benchmarked."
    ])


# =========================================================
# LIMITATIONS
# =========================================================

def append_limitations(lines):

    add_section(
        lines,
        "Experimental Limitations"
    )

    lines.extend([
        "- All performance results are specific "
        "to the tested hardware and software.",

        "- Synthetic datasets do not represent "
        "all possible real-world workloads.",

        "- Retrieval performance uses five measured "
        "queries per dataset size.",

        "- P95 estimates from five measurements "
        "should be interpreted cautiously.",

        "- Repeated operations are not independent "
        "accuracy evaluation cases.",

        "- The Ollama benchmark contains ten unique "
        "cases repeated twice.",

        "- Standalone LLM and hybrid extraction "
        "accuracy are not directly comparable "
        "without identical evaluation conditions.",

        "- Sampled RSS is not total system or "
        "accelerator memory consumption.",

        "- Summed process RSS may double-count "
        "shared memory.",

        "- Negative RSS changes do not establish "
        "negative model memory requirements.",

        "- Cold model loading measurements do not "
        "clear the operating system filesystem cache.",

        "- Dependency tests use synthetic chain "
        "and star topologies.",

        "- These experiments do not establish "
        "production-scale concurrency guarantees.",

        "- Perfect benchmark correctness does not "
        "establish universal AI accuracy."
    ])


# =========================================================
# MARKDOWN GENERATION
# =========================================================

def generate_markdown(reports, summary):

    lines = [
        "# ChronoMesh AI",
        "",
        "## Performance Benchmark Report",
        "",
        "SpectoV National Hackathon 2026",
        "",
        "SNH-AI-03 — MemoryMesh",
        "",
        "Generated at: "
        + datetime.now(timezone.utc).isoformat(),
        "",
        "## Executive Summary",
        ""
    ]

    retrieval = summary["semantic_retrieval"]

    temporal = summary["temporal"]

    dependencies = summary["dependencies"]

    ollama = summary["ollama"]

    add_table(
        lines,

        ["Metric", "Result"],

        [
            (
                "Benchmark reports",
                summary["benchmark_reports"]
            ),

            (
                "Recorded runtime errors",
                summary["runtime_errors"]
            ),

            (
                "Largest semantic retrieval dataset",
                retrieval["maximum_records"]
            ),

            (
                "Semantic Hit@1",
                percentage(retrieval["hit_at_1"])
            ),

            (
                "Unknown-entity abstention accuracy",

                percentage(
                    summary[
                        "unknown_entity_abstention"
                    ]["accuracy"]
                )
            ),

            (
                "Largest temporal dataset",
                temporal["maximum_records"]
            ),

            (
                "Correct temporal operations",

                f"{temporal['correct_operations']}/"
                f"{temporal['total_operations']}"
            ),

            (
                "Largest dependency graph",
                dependencies["maximum_nodes"]
            ),

            (
                "Correct dependency operations",

                f"{dependencies['correct_operations']}/"
                f"{dependencies['total_operations']}"
            ),

            (
                "Standalone LLM extraction accuracy",
                percentage(ollama["accuracy"])
            )
        ]
    )

    append_hardware(lines, reports)

    append_models(lines, reports)

    append_retrieval(lines, reports)

    append_temporal(lines, reports)

    append_dependencies(lines, reports)

    append_ollama(lines, reports)

    append_findings(lines, reports)

    append_limitations(lines)

    add_section(
        lines,
        "Reproducibility"
    )

    lines.extend([
        "```bash",

        "python -m benchmarks.benchmark_models",

        "python -m benchmarks.benchmark_retrieval",

        "python -m benchmarks.benchmark_temporal",

        "python -m benchmarks.benchmark_dependencies",

        "python -m benchmarks.benchmark_ollama",

        "python -m benchmarks.generate_report",

        "```"
    ])

    add_section(
        lines,
        "Source Reports"
    )

    for filename in REPORT_FILES.values():

        lines.append(
            f"- `{filename}`"
        )

    return "\n".join(lines) + "\n"


# =========================================================
# SAVE REPORTS
# =========================================================

def atomic_write(path, content):

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        content,
        encoding="utf-8"
    )

    temporary.replace(path)


def save_reports(reports, summary):

    combined = {
        "report": (
            "chronomesh_combined_performance"
        ),

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source_files": REPORT_FILES,

        "summary": summary,

        "reports": reports
    }

    atomic_write(
        JSON_OUTPUT,

        json.dumps(
            combined,
            indent=4,
            allow_nan=False,
            ensure_ascii=False
        )
    )

    atomic_write(
        MARKDOWN_OUTPUT,

        generate_markdown(
            reports,
            summary
        )
    )


# =========================================================
# TERMINAL SUMMARY
# =========================================================

def print_summary(summary):

    print(
        "\n===== COMBINED PERFORMANCE SUMMARY ====="
    )

    print(
        "Benchmark reports:",
        summary["benchmark_reports"]
    )

    print(
        "Runtime errors:",
        summary["runtime_errors"]
    )

    retrieval = summary["semantic_retrieval"]

    print(
        "\nSemantic retrieval maximum records:",
        retrieval["maximum_records"]
    )

    print(
        "Hit@1:",
        percentage(retrieval["hit_at_1"])
    )

    print(
        "Largest dataset average:",
        number(
            retrieval["largest_dataset_average_ms"]
        ),
        "ms"
    )

    print(
        "Unknown-entity accuracy:",
        percentage(
            summary[
                "unknown_entity_abstention"
            ]["accuracy"]
        )
    )

    temporal = summary["temporal"]

    print(
        "\nTemporal maximum records:",
        temporal["maximum_records"]
    )

    print(
        "Temporal correctness:",
        f"{temporal['correct_operations']}/"
        f"{temporal['total_operations']}"
    )

    dependency = summary["dependencies"]

    print(
        "\nDependency maximum nodes:",
        dependency["maximum_nodes"]
    )

    print(
        "Dependency correctness:",
        f"{dependency['correct_operations']}/"
        f"{dependency['total_operations']}"
    )

    ollama = summary["ollama"]

    print(
        "\nOllama extraction accuracy:",
        percentage(ollama["accuracy"])
    )

    print(
        "Ollama average latency:",
        number(ollama["average_latency_ms"]),
        "ms"
    )

    print(
        "Ollama generation speed:",
        number(
            ollama["generation_tokens_per_second"]
        ),
        "tokens/sec"
    )

    print(
        "\n===== GENERATED REPORTS ====="
    )

    print("JSON:", JSON_OUTPUT)

    print("Markdown:", MARKDOWN_OUTPUT)

    print(
        "\nREPORT GENERATION COMPLETED"
    )


# =========================================================
# MAIN ENTRY POINT
# =========================================================

def main():

    reports = load_all_reports()

    validate_reports(reports)

    summary = build_summary(reports)

    save_reports(
        reports,
        summary
    )

    print_summary(summary)


if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print(
            "Report generation failed:",
            error
        )

        raise SystemExit(1)
