
import argparse
import json
import platform

from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from time import perf_counter, sleep
from urllib.request import Request, urlopen

import psutil

from benchmarks.benchmark_models import (
    summarize_latencies,
    get_system_information
)


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"

OUTPUT_FILE = (
    RESULTS_DIR / "ollama_benchmark_results.json"
)

BASE_URL = "http://localhost:11434"

MODEL_NAME = "qwen2.5:1.5b"

BENCHMARK_RUNS = 20

WARMUP_RUNS = 3

REQUEST_TIMEOUT = 180

PROCESS = psutil.Process()


# =========================================================
# SYNTHETIC FACT EXTRACTION CASES
# =========================================================

CASES = [

    {
        "id": "OL001",

        "text": (
            "Python 3.13 is installed on Server Grove."
        ),

        "expected": {
            "subject": "Server Grove",
            "predicate": "python version",
            "object": "3.13"
        }
    },

    {
        "id": "OL002",

        "text": (
            "The operating system on Server Hazel "
            "is Debian."
        ),

        "expected": {
            "subject": "Server Hazel",
            "predicate": "operating system",
            "object": "Debian"
        }
    },

    {
        "id": "OL003",

        "text": (
            "Arun prefers Python as his "
            "programming language."
        ),

        "expected": {
            "subject": "Arun",
            "predicate": "preferred language",
            "object": "Python"
        }
    },

    {
        "id": "OL004",

        "text": (
            "Server Neptune has 32 GB of RAM."
        ),

        "expected": {
            "subject": "Server Neptune",
            "predicate": "ram capacity",
            "object": "32 GB"
        }
    },

    {
        "id": "OL005",

        "text": (
            "Project Orion has been completed."
        ),

        "expected": {
            "subject": "Project Orion",
            "predicate": "project status",
            "object": "completed"
        }
    },

    {
        "id": "OL006",

        "text": (
            "Mira currently lives in Pune."
        ),

        "expected": {
            "subject": "Mira",
            "predicate": "residence",
            "object": "Pune"
        }
    },

    {
        "id": "OL007",

        "text": (
            "Database Mercury runs PostgreSQL 16."
        ),

        "expected": {
            "subject": "Database Mercury",
            "predicate": "database version",
            "object": "PostgreSQL 16"
        }
    },

    {
        "id": "OL008",

        "text": (
            "Server Titan migrated to Python 3.12."
        ),

        "expected": {
            "subject": "Server Titan",
            "predicate": "python version",
            "object": "3.12"
        }
    },

    {
        "id": "OL009",

        "text": (
            "Project Horizon is currently pending."
        ),

        "expected": {
            "subject": "Project Horizon",
            "predicate": "project status",
            "object": "pending"
        }
    },

    {
        "id": "OL010",

        "text": (
            "Ubuntu is the operating system "
            "used by Server Birch."
        ),

        "expected": {
            "subject": "Server Birch",
            "predicate": "operating system",
            "object": "Ubuntu"
        }
    }
]


# =========================================================
# STRUCTURED OUTPUT SCHEMA
# =========================================================

PREDICATES = [
    "python version",
    "operating system",
    "preferred language",
    "ram capacity",
    "project status",
    "residence",
    "database version"
]

OUTPUT_SCHEMA = {
    "type": "object",

    "properties": {
        "subject": {
            "type": "string"
        },

        "predicate": {
            "type": "string",
            "enum": PREDICATES
        },

        "object": {
            "type": "string"
        }
    },

    "required": [
        "subject",
        "predicate",
        "object"
    ],

    "additionalProperties": False
}


SYSTEM_PROMPT = """
Extract one factual statement as a JSON object.

Return exactly these fields:

subject
predicate
object

Allowed predicates:

python version
operating system
preferred language
ram capacity
project status
residence
database version

Preserve complete entity names.

For Python versions, return only the version number.

For RAM capacity, include the unit.

For database versions, include the database name
and version number.

For project status, use completed or pending
when appropriate.

Do not invent information.

Return only the JSON object.
""".strip()


# =========================================================
# API COMMUNICATION
# =========================================================

def api_request(endpoint, payload=None):

    url = BASE_URL + endpoint

    if payload is None:

        request = Request(
            url,
            method="GET"
        )

    else:

        request = Request(
            url,

            data=json.dumps(
                payload
            ).encode("utf-8"),

            headers={
                "Content-Type": "application/json"
            },

            method="POST"
        )

    with urlopen(
        request,
        timeout=REQUEST_TIMEOUT
    ) as response:

        return json.loads(
            response.read().decode("utf-8")
        )


def verify_model():

    response = api_request("/api/tags")

    models = response.get("models", [])

    names = {
        item.get("name")
        or item.get("model")

        for item in models
    }

    if MODEL_NAME not in names:

        raise RuntimeError(
            f"Model {MODEL_NAME} is not installed."
        )

    for model in models:

        if (
            model.get("name") == MODEL_NAME

            or model.get("model") == MODEL_NAME
        ):

            return model

    return {}


def get_running_models():

    return api_request(
        "/api/ps"
    ).get("models", [])


def is_model_loaded():

    return any(

        item.get("name") == MODEL_NAME

        or item.get("model") == MODEL_NAME

        for item in get_running_models()
    )


def unload_model():

    api_request(
        "/api/generate",

        {
            "model": MODEL_NAME,

            "stream": False,

            "keep_alive": 0
        }
    )

    for _ in range(20):

        if not is_model_loaded():

            return

        sleep(0.5)

    raise RuntimeError(
        "Could not verify model unloading."
    )


# =========================================================
# RESOURCE MONITORING
# =========================================================

def bytes_to_mib(value):

    return value / (1024 ** 2)


def get_resource_snapshot():

    ollama_processes = []

    for process in psutil.process_iter(
        ["pid", "name", "cmdline"]
    ):

        try:

            name = (
                process.info.get("name")
                or ""
            )

            command = (
                process.info.get("cmdline")
                or []
            )

            executable = (
                Path(command[0]).name
                if command else ""
            )

            if not (
                "ollama" in name.casefold()

                or "ollama" in executable.casefold()
            ):

                continue

            ollama_processes.append({
                "pid": process.pid,

                "name": name,

                "rss_mib": bytes_to_mib(
                    process.memory_info().rss
                )
            })

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess
        ):

            continue

    system_memory = psutil.virtual_memory()

    return {
        "python_rss_mib": bytes_to_mib(
            PROCESS.memory_info().rss
        ),

        "ollama_process_count": len(
            ollama_processes
        ),

        "ollama_total_sampled_rss_mib": sum(
            item["rss_mib"]

            for item in ollama_processes
        ),

        "available_system_ram_mib": (
            bytes_to_mib(
                system_memory.available
            )
        ),

        "ollama_processes": ollama_processes
    }


# =========================================================
# EXTRACTION VALIDATION
# =========================================================

def normalize(value):

    return " ".join(
        str(value).casefold().split()
    )


def validate_extraction(predicted, expected):

    if not isinstance(predicted, dict):

        return False

    if set(predicted) != set(expected):

        return False

    return all(

        isinstance(predicted[key], str)

        and normalize(predicted[key])
        == normalize(expected[key])

        for key in expected
    )


# =========================================================
# INFERENCE BENCHMARK
# =========================================================

def duration_ms(response, key):

    value = response.get(key)

    if value is None:

        return None

    return value / 1_000_000


def token_speed(response, count_key, duration_key):

    count = response.get(count_key)

    duration = response.get(duration_key)

    if (
        count is None

        or duration is None

        or duration <= 0
    ):

        return None

    return count * 1_000_000_000 / duration


def benchmark_case(case):

    payload = {
        "model": MODEL_NAME,

        "system": SYSTEM_PROMPT,

        "prompt": case["text"],

        "format": OUTPUT_SCHEMA,

        "stream": False,

        "keep_alive": "10m",

        "options": {
            "temperature": 0,

            "seed": 42,

            "num_predict": 128,

            "num_ctx": 2048
        }
    }

    start = perf_counter()

    response = api_request(
        "/api/generate",
        payload
    )

    elapsed = (
        perf_counter() - start
    ) * 1000

    if not response.get("done"):

        raise RuntimeError(
            "Ollama returned an incomplete response."
        )

    raw_output = response.get(
        "response", ""
    )

    parsing_error = None

    try:

        predicted = json.loads(
            raw_output
        )

    except json.JSONDecodeError as error:

        predicted = None

        parsing_error = str(error)

    correct = validate_extraction(
        predicted,
        case["expected"]
    )

    return {
        "case_id": case["id"],

        "input": case["text"],

        "expected": case["expected"],

        "predicted": predicted,

        "raw_output": raw_output,

        "valid_json": parsing_error is None,

        "parsing_error": parsing_error,

        "exact_match": correct,

        "wall_latency_ms": elapsed,

        "api_total_duration_ms": duration_ms(
            response,
            "total_duration"
        ),

        "model_loading_ms": duration_ms(
            response,
            "load_duration"
        ),

        "prompt_evaluation_ms": duration_ms(
            response,
            "prompt_eval_duration"
        ),

        "generation_ms": duration_ms(
            response,
            "eval_duration"
        ),

        "prompt_tokens": response.get(
            "prompt_eval_count"
        ),

        "generated_tokens": response.get(
            "eval_count"
        ),

        "prompt_tokens_per_second": token_speed(
            response,
            "prompt_eval_count",
            "prompt_eval_duration"
        ),

        "generation_tokens_per_second": token_speed(
            response,
            "eval_count",
            "eval_duration"
        ),

        "done_reason": response.get(
            "done_reason"
        )
    }


# =========================================================
# METRIC AGGREGATION
# =========================================================

def average_metric(results, key):

    values = [

        result[key]

        for result in results

        if result.get(key) is not None
    ]

    return mean(values) if values else None


def summarize_results(results):

    total = len(results)

    correct = sum(
        item["exact_match"]

        for item in results
    )

    valid_json = sum(
        item["valid_json"]

        for item in results
    )

    return {
        "total_runs": total,

        "unique_cases": len({
            item["case_id"]

            for item in results
        }),

        "correct_extractions": correct,

        "incorrect_extractions": (
            total - correct
        ),

        "exact_match_accuracy": (
            correct / total
        ),

        "valid_json_rate": (
            valid_json / total
        ),

        "latency": summarize_latencies([
            item["wall_latency_ms"]

            for item in results
        ]),

        "average_api_duration_ms": (
            average_metric(
                results,
                "api_total_duration_ms"
            )
        ),

        "average_loading_ms": (
            average_metric(
                results,
                "model_loading_ms"
            )
        ),

        "average_prompt_evaluation_ms": (
            average_metric(
                results,
                "prompt_evaluation_ms"
            )
        ),

        "average_generation_ms": (
            average_metric(
                results,
                "generation_ms"
            )
        ),

        "average_generated_tokens": (
            average_metric(
                results,
                "generated_tokens"
            )
        ),

        "average_prompt_tokens_per_second": (
            average_metric(
                results,
                "prompt_tokens_per_second"
            )
        ),

        "average_generation_tokens_per_second": (
            average_metric(
                results,
                "generation_tokens_per_second"
            )
        )
    }


# =========================================================
# REPORT GENERATION
# =========================================================

def save_report(report):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_file = OUTPUT_FILE.with_suffix(
        ".json.tmp"
    )

    temporary_file.write_text(
        json.dumps(
            report,
            indent=4,
            allow_nan=False
        ),

        encoding="utf-8"
    )

    temporary_file.replace(
        OUTPUT_FILE
    )

    return OUTPUT_FILE


def format_number(value):

    if value is None:

        return "Unavailable"

    return f"{value:.2f}"


def print_summary(report):

    summary = report["summary"]

    latency = summary["latency"]

    cold = report["cold_start"]

    print(
        "\n===== OLLAMA PERFORMANCE SUMMARY ====="
    )

    print("Model:", MODEL_NAME)

    print(
        "Cold request latency:",
        format_number(
            cold["wall_latency_ms"]
        ),
        "ms"
    )

    print(
        "Cold model loading:",
        format_number(
            cold["model_loading_ms"]
        ),
        "ms"
    )

    print(
        "Warm average latency:",
        format_number(
            latency["average_ms"]
        ),
        "ms"
    )

    print(
        "Warm median latency:",
        format_number(
            latency["median_ms"]
        ),
        "ms"
    )

    print(
        "Warm P95 latency:",
        format_number(
            latency["p95_ms"]
        ),
        "ms"
    )

    print(
        "Average prompt speed:",
        format_number(
            summary[
                "average_prompt_tokens_per_second"
            ]
        ),
        "tokens/sec"
    )

    print(
        "Average generation speed:",
        format_number(
            summary[
                "average_generation_tokens_per_second"
            ]
        ),
        "tokens/sec"
    )

    print(
        "\n===== STRUCTURED EXTRACTION ====="
    )

    print(
        "Measured runs:",
        summary["total_runs"]
    )

    print(
        "Unique cases:",
        summary["unique_cases"]
    )

    print(
        "Correct extractions:",
        summary["correct_extractions"]
    )

    print(
        "Exact match accuracy:",
        f"{summary['exact_match_accuracy']:.2%}"
    )

    print(
        "Valid JSON rate:",
        f"{summary['valid_json_rate']:.2%}"
    )

    print(
        "\n===== RESOURCE USAGE ====="
    )

    print(
        "Maximum sampled Python RSS:",
        format_number(
            report["resources"][
                "maximum_python_rss_mib"
            ]
        ),
        "MiB"
    )

    print(
        "Maximum summed Ollama RSS:",
        format_number(
            report["resources"][
                "maximum_ollama_rss_mib"
            ]
        ),
        "MiB"
    )

    for model in report["running_models"]:

        if (
            model.get("name") == MODEL_NAME

            or model.get("model") == MODEL_NAME
        ):

            if model.get("size") is not None:

                print(
                    "Reported model allocation:",
                    format_number(
                        bytes_to_mib(
                            model["size"]
                        )
                    ),
                    "MiB"
                )

            if model.get("size_vram") is not None:

                print(
                    "Reported accelerator allocation:",
                    format_number(
                        bytes_to_mib(
                            model["size_vram"]
                        )
                    ),
                    "MiB"
                )

    print(
        "Runtime errors:",
        len(report["errors"])
    )


# =========================================================
# MAIN BENCHMARK
# =========================================================

def run_benchmark(runs):

    print(
        "\n===== CHRONOMESH OLLAMA BENCHMARK ====="
    )

    print("Model:", MODEL_NAME)

    print("Measured runs:", runs)

    model_info = verify_model()

    version = api_request(
        "/api/version"
    )

    print(
        "Ollama version:",
        version.get("version")
    )

    system = get_system_information()

    initially_loaded = is_model_loaded()

    results = []

    errors = []

    resource_samples = []

    try:

        # Establish an unloaded-model starting state.

        print(
            "\nUnloading target model...",
            flush=True
        )

        unload_model()

        resource_samples.append(
            get_resource_snapshot()
        )

        # Measure first request after unloading.

        print(
            "Measuring cold request...",
            flush=True
        )

        cold_start = benchmark_case(
            CASES[0]
        )

        resource_samples.append(
            get_resource_snapshot()
        )

        print(
            "Cold request:",
            f"{cold_start['wall_latency_ms']:.2f} ms"
        )

        # Warm-up operations.

        print(
            "\nRunning warm-up operations...",
            flush=True
        )

        for index in range(WARMUP_RUNS):

            benchmark_case(
                CASES[index % len(CASES)]
            )

        # Measured operations.

        for index in range(runs):

            case = CASES[
                index % len(CASES)
            ]

            try:

                result = benchmark_case(
                    case
                )

                results.append(result)

                resource_samples.append(
                    get_resource_snapshot()
                )

                print(
                    f"[{index + 1}/{runs}] "

                    f"{case['id']} | "

                    f"{result['wall_latency_ms']:.2f} ms | "

                    f"Correct: {result['exact_match']} | "

                    "Generation: "

                    f"{format_number(result['generation_tokens_per_second'])}"

                    " tokens/sec",

                    flush=True
                )

            except Exception as error:

                errors.append({
                    "run": index + 1,

                    "case_id": case["id"],

                    "error": str(error)
                })

                print(
                    "Benchmark request failed:",
                    error,

                    flush=True
                )

        if not results:

            raise RuntimeError(
                "No successful benchmark requests."
            )

        running_models = get_running_models()

        report = {
            "benchmark": (
                "chronomesh_ollama_performance"
            ),

            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "system": system,

            "model": MODEL_NAME,

            "model_information": model_info,

            "ollama_version": version.get(
                "version"
            ),

            "methodology": {
                "requested_runs": runs,

                "warmup_runs": WARMUP_RUNS,

                "unique_dataset_cases": len(CASES),

                "temperature": 0,

                "seed": 42,

                "context_length": 2048,

                "structured_output_schema": True,

                "cold_start": (
                    "First request after verified "
                    "model unload"
                ),

                "filesystem_cache_cleared": False,

                "initially_loaded": initially_loaded,

                "memory_measurement": (
                    "Sampled process RSS in MiB"
                ),

                "benchmark_scope": (
                    "Direct Ollama extraction API; "
                    "not complete hybrid ingestion"
                ),

                "database_modified": False
            },

            "cold_start": cold_start,

            "summary": summarize_results(
                results
            ),

            "resources": {
                "maximum_python_rss_mib": max(
                    sample["python_rss_mib"]

                    for sample in resource_samples
                ),

                "maximum_ollama_rss_mib": max(
                    sample[
                        "ollama_total_sampled_rss_mib"
                    ]

                    for sample in resource_samples
                ),

                "samples": resource_samples
            },

            "running_models": running_models,

            "results": results,

            "failures": [
                item

                for item in results

                if not item["exact_match"]
            ],

            "errors": errors
        }

        print_summary(report)

        output = save_report(report)

        print(
            "\n===== FINAL BENCHMARK STATUS ====="
        )

        print(
            "Completed requests:",
            len(results)
        )

        print(
            "Failed requests:",
            len(errors)
        )

        print("Report:", output)

        return report

    finally:

        # Leave the model unloaded if it was
        # originally unloaded.

        if not initially_loaded:

            try:

                unload_model()

                print(
                    "Target model unloaded."
                )

            except Exception as error:

                print(
                    "Model cleanup warning:",
                    error
                )


# =========================================================
# ENTRY POINT
# =========================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "ChronoMesh Ollama performance benchmark"
        )
    )

    parser.add_argument(
        "--runs",

        type=int,

        default=BENCHMARK_RUNS
    )

    args = parser.parse_args()

    if args.runs <= 0:

        parser.error(
            "Runs must be positive."
        )

    try:

        report = run_benchmark(
            args.runs
        )

        if report["errors"]:

            raise SystemExit(1)

    except Exception as error:

        print(
            "Benchmark failed:",
            error
        )

        raise SystemExit(1)
