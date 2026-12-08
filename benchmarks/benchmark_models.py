
import json
import math
import platform
import subprocess
import sys

from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, stdev
from time import perf_counter

import psutil


# =========================================================
# SECTION 1: CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"

OUTPUT_FILE = RESULTS_DIR / "model_benchmark_results.json"

WARMUP_RUNS = 3

BENCHMARK_RUNS = 30

PROCESS = psutil.Process()


EMBEDDING_INPUTS = [
    "Server Atlas uses Python 3.11.",
    "Server Birch has 32 GB of RAM.",
    "Project Orion has been completed.",
    "Database Mercury runs PostgreSQL 16.",
    "Server Hazel uses Debian.",
    "Arun prefers Python.",
    "Server Atlas migrated to Python 3.13.",
    "Project Horizon is currently pending.",
    "Which Python version does Server Atlas use?",
    "What operating system runs on Server Birch?"
]


NLI_INPUTS = [
    (
        "Server Atlas uses Python 3.11.",
        "Server Atlas runs Python 3.11."
    ),
    (
        "Server Atlas uses Python 3.11.",
        "Server Atlas uses Python 3.13."
    ),
    (
        "Server Atlas uses Python 3.11.",
        "Server Birch has 32 GB of RAM."
    ),
    (
        "Project Orion is completed.",
        "Project Orion has been completed."
    ),
    (
        "Project Orion is completed.",
        "Project Orion is pending."
    ),
    (
        "Arun lives in Pune.",
        "Arun prefers Python."
    )
]


# =========================================================
# SECTION 2: HARDWARE INFORMATION
# =========================================================

def bytes_to_mib(value):

    return value / (1024 ** 2)


def get_cpu_name():

    if platform.system() == "Darwin":

        try:

            result = subprocess.run(
                [
                    "sysctl",
                    "-n",
                    "machdep.cpu.brand_string"
                ],
                capture_output=True,
                text=True,
                check=True
            )

            return result.stdout.strip()

        except (OSError, subprocess.SubprocessError):

            pass

    return (
        platform.processor()
        or platform.machine()
    )


def get_system_information():

    memory = psutil.virtual_memory()

    return {
        "operating_system": platform.system(),

        "os_version": platform.release(),

        "platform": platform.platform(),

        "architecture": platform.machine(),

        "processor": get_cpu_name(),

        "physical_cpu_cores": psutil.cpu_count(
            logical=False
        ),

        "logical_cpu_cores": psutil.cpu_count(
            logical=True
        ),

        "total_ram_gib": round(
            memory.total / (1024 ** 3),
            2
        ),

        "available_ram_gib": round(
            memory.available / (1024 ** 3),
            2
        ),

        "python_version": platform.python_version()
    }


def get_process_memory():

    return bytes_to_mib(
        PROCESS.memory_info().rss
    )


# =========================================================
# SECTION 3: PERFORMANCE METRICS
# =========================================================

def percentile(values, percentage):

    if not values:

        return None

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(
            len(ordered) * percentage / 100
        ) - 1
    )

    return ordered[index]


def summarize_latencies(values):

    if not values:

        raise ValueError(
            "Latency values cannot be empty."
        )

    average = mean(values)

    return {
        "total_runs": len(values),

        "average_ms": average,

        "median_ms": median(values),

        "minimum_ms": min(values),

        "maximum_ms": max(values),

        "p95_ms": percentile(
            values,
            95
        ),

        "standard_deviation_ms": (
            stdev(values)
            if len(values) > 1
            else 0.0
        ),

        "throughput_per_second": (
            1000 / average
            if average > 0
            else None
        )
    }


def time_operation(function, *args):

    start = perf_counter()

    result = function(*args)

    latency = (
        perf_counter() - start
    ) * 1000

    return result, latency


# =========================================================
# SECTION 4: DEVICE INFORMATION
# =========================================================

def describe_device(model):

    device = getattr(
        model,
        "device",
        None
    )

    if device is None:

        internal_model = getattr(
            model,
            "model",
            None
        )

        if internal_model is not None:

            device = getattr(
                internal_model,
                "device",
                None
            )

    return (
        str(device)
        if device is not None
        else "unknown"
    )


# =========================================================
# SECTION 5: EMBEDDING BENCHMARK
# =========================================================

def benchmark_embeddings():

    memory_before_import = get_process_memory()

    import_start = perf_counter()

    from core.embeddings import (
        MODEL_NAME,
        get_model,
        generate_embedding
    )

    import_latency = (
        perf_counter() - import_start
    ) * 1000

    memory_before_loading = get_process_memory()

    model, loading_latency = time_operation(
        get_model
    )

    memory_after_loading = get_process_memory()

    vector, first_inference_latency = (
        time_operation(
            generate_embedding,
            EMBEDDING_INPUTS[0]
        )
    )

    for index in range(WARMUP_RUNS):

        generate_embedding(
            EMBEDDING_INPUTS[
                index % len(EMBEDDING_INPUTS)
            ]
        )

    latencies = []

    memory_samples = [
        memory_after_loading,
        get_process_memory()
    ]

    for index in range(BENCHMARK_RUNS):

        text = EMBEDDING_INPUTS[
            index % len(EMBEDDING_INPUTS)
        ]

        result, latency = time_operation(
            generate_embedding,
            text
        )

        if len(result) != len(vector):

            raise ValueError(
                "Unexpected embedding dimension."
            )

        latencies.append(latency)

        memory_samples.append(
            get_process_memory()
        )

    memory_after_benchmark = (
        get_process_memory()
    )

    return {
        "component": "semantic_embeddings",

        "model": MODEL_NAME,

        "device": describe_device(model),

        "embedding_dimensions": len(vector),

        "import_latency_ms": import_latency,

        "model_loading_ms": loading_latency,

        "first_inference_ms": (
            first_inference_latency
        ),

        "warmup_runs": WARMUP_RUNS,

        "latency": summarize_latencies(
            latencies
        ),

        "memory": {
            "before_import_mib": (
                memory_before_import
            ),

            "before_loading_mib": (
                memory_before_loading
            ),

            "after_loading_mib": (
                memory_after_loading
            ),

            "model_loading_rss_delta_mib": (
                memory_after_loading
                - memory_before_loading
            ),

            "after_benchmark_mib": (
                memory_after_benchmark
            ),

            "maximum_sampled_rss_mib": max(
                memory_samples
            )
        },

        "individual_latencies_ms": latencies
    }


# =========================================================
# SECTION 6: CONTRADICTION BENCHMARK
# =========================================================

def benchmark_contradictions():

    memory_before_import = get_process_memory()

    import_start = perf_counter()

    from core.contradiction import (
        MODEL_NAME,
        get_nli_model,
        detect_relationship
    )

    import_latency = (
        perf_counter() - import_start
    ) * 1000

    memory_before_loading = get_process_memory()

    model, loading_latency = time_operation(
        get_nli_model
    )

    memory_after_loading = get_process_memory()

    first_result, first_inference_latency = (
        time_operation(
            detect_relationship,
            *NLI_INPUTS[0]
        )
    )

    for index in range(WARMUP_RUNS):

        detect_relationship(
            *NLI_INPUTS[
                index % len(NLI_INPUTS)
            ]
        )

    latencies = []

    predictions = []

    memory_samples = [
        memory_after_loading,
        get_process_memory()
    ]

    for index in range(BENCHMARK_RUNS):

        existing, incoming = NLI_INPUTS[
            index % len(NLI_INPUTS)
        ]

        result, latency = time_operation(
            detect_relationship,
            existing,
            incoming
        )

        if "relationship" not in result:

            raise ValueError(
                "Invalid NLI result."
            )

        latencies.append(latency)

        predictions.append(
            result["relationship"]
        )

        memory_samples.append(
            get_process_memory()
        )

    memory_after_benchmark = (
        get_process_memory()
    )

    return {
        "component": "contradiction_detection",

        "model": MODEL_NAME,

        "device": describe_device(model),

        "import_latency_ms": import_latency,

        "model_loading_ms": loading_latency,

        "first_inference_ms": (
            first_inference_latency
        ),

        "warmup_runs": WARMUP_RUNS,

        "latency": summarize_latencies(
            latencies
        ),

        "memory": {
            "before_import_mib": (
                memory_before_import
            ),

            "before_loading_mib": (
                memory_before_loading
            ),

            "after_loading_mib": (
                memory_after_loading
            ),

            "model_loading_rss_delta_mib": (
                memory_after_loading
                - memory_before_loading
            ),

            "after_benchmark_mib": (
                memory_after_benchmark
            ),

            "maximum_sampled_rss_mib": max(
                memory_samples
            )
        },

        "first_prediction": first_result[
            "relationship"
        ],

        "predictions": predictions,

        "individual_latencies_ms": latencies
    }


# =========================================================
# SECTION 7: ISOLATED WORKER PROCESSES
# =========================================================

def run_worker(component):

    command = [
        sys.executable,
        "-m",
        "benchmarks.benchmark_models",
        "--worker",
        component
    ]

    start = perf_counter()

    completed = subprocess.run(
        command,
        cwd=ROOT_DIR,
        capture_output=True,
        text=True
    )

    elapsed = (
        perf_counter() - start
    ) * 1000

    if completed.returncode != 0:

        raise RuntimeError(
            completed.stderr
            or completed.stdout
        )

    marker = "BENCHMARK_RESULT_JSON:"

    for line in reversed(
        completed.stdout.splitlines()
    ):

        if line.startswith(marker):

            result = json.loads(
                line[len(marker):]
            )

            result[
                "worker_wall_time_ms"
            ] = elapsed

            return result

    raise RuntimeError(
        "Worker did not return benchmark results."
    )


# =========================================================
# SECTION 8: TERMINAL REPORTING
# =========================================================

def print_system_information(system):

    print(
        "\n===== HARDWARE AND ENVIRONMENT ====="
    )

    for key, value in system.items():

        print(
            f"{key:<25}: {value}"
        )


def print_model_result(result):

    print(
        "\n===== MODEL BENCHMARK ====="
    )

    print(
        "Component:",
        result["component"]
    )

    print(
        "Model:",
        result["model"]
    )

    print(
        "Device:",
        result["device"]
    )

    if "embedding_dimensions" in result:

        print(
            "Embedding dimensions:",
            result["embedding_dimensions"]
        )

    print(
        "Import time:",
        f"{result['import_latency_ms']:.2f} ms"
    )

    print(
        "Model loading:",
        f"{result['model_loading_ms']:.2f} ms"
    )

    print(
        "First inference:",
        f"{result['first_inference_ms']:.2f} ms"
    )

    print(
        "\n----- WARM INFERENCE -----"
    )

    metrics = result["latency"]

    for key, value in metrics.items():

        if isinstance(value, float):

            print(
                f"{key:<28}: {value:.2f}"
            )

        else:

            print(
                f"{key:<28}: {value}"
            )

    print(
        "\n----- PROCESS MEMORY (MiB) -----"
    )

    for key, value in result[
        "memory"
    ].items():

        print(
            f"{key:<32}: {value:.2f}"
        )


# =========================================================
# SECTION 9: SAVE PERFORMANCE REPORT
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


# =========================================================
# SECTION 10: MAIN BENCHMARK
# =========================================================

def run_benchmark():

    system = get_system_information()

    print_system_information(system)

    results = {}

    errors = {}

    for component in [
        "embeddings",
        "contradictions"
    ]:

        print(
            "\nBenchmarking:",
            component,
            flush=True
        )

        try:

            result = run_worker(
                component
            )

            results[component] = result

            print_model_result(result)

        except Exception as error:

            errors[component] = str(error)

            print(
                "Benchmark failed:",
                error
            )

    report = {
        "benchmark": "chronomesh_model_performance",

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "system": system,

        "methodology": {
            "isolated_process_per_model": True,

            "warmup_runs": WARMUP_RUNS,

            "measured_runs": BENCHMARK_RUNS,

            "batch_size": 1,

            "percentile_method": "nearest_rank",

            "memory_measurement": (
                "Sampled process RSS in MiB"
            ),

            "model_cache_cleared": False,

            "database_modified": False
        },

        "results": results,

        "errors": errors
    }

    output = save_report(report)

    print(
        "\n===== FINAL BENCHMARK STATUS ====="
    )

    print(
        "Completed components:",
        len(results)
    )

    print(
        "Failed components:",
        len(errors)
    )

    print(
        "Report:",
        output
    )

    return report


# =========================================================
# SECTION 11: ENTRY POINT
# =========================================================

if __name__ == "__main__":

    if (
        len(sys.argv) == 3
        and sys.argv[1] == "--worker"
    ):

        component = sys.argv[2]

        if component == "embeddings":

            result = benchmark_embeddings()

        elif component == "contradictions":

            result = benchmark_contradictions()

        else:

            raise ValueError(
                "Unknown benchmark component."
            )

        print(
            "BENCHMARK_RESULT_JSON:"
            + json.dumps(
                result,
                allow_nan=False
            )
        )

    else:

        report = run_benchmark()

        if report["errors"]:

            sys.exit(1)
