
# ChronoMesh AI — Reproducibility Guide

## 1. Purpose

This document explains how to reproduce the
functional tests, AI evaluations, performance
benchmarks, experimental reports and visualizations
associated with ChronoMesh AI.

The project preserves measured experimental results
so that reviewers can inspect them without repeating
every experiment.

## 2. Reference Environment

| Component | Configuration |
|---|---|
| Processor | Apple M1 |
| Architecture | ARM64 |
| RAM | 8 GB |
| Python | 3.12.5 |
| SQLite | 3.45.3 |
| LLM runtime | Ollama |
| Deployment | Local |

The Python dependency versions are recorded
in requirements.txt.

Performance measurements may vary on other
machines and operating systems.

## 3. Required AI Models

| Model | Purpose |
|---|---|
| qwen2.5:1.5b | AI-assisted fact extraction |
| sentence-transformers/all-MiniLM-L6-v2 | Semantic embeddings |
| cross-encoder/nli-deberta-v3-small | Natural language inference |

The language model is executed using Ollama.

Sentence Transformer models are loaded
when required by the application.

Initial model downloads require internet access.

Model identifiers do not independently guarantee
identical model revisions across installations.

## 4. Environment Preparation

Run all commands from the project root.

Create a virtual environment:

```bash
python3 -m venv .venv
```

Activate the environment on macOS or Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Verify dependencies:

```bash
python -m pip check
```

Download the Ollama model:

```bash
ollama pull qwen2.5:1.5b
```

Ensure that the Ollama service is running.

For additional installation instructions, see
[INSTALLATION.md](INSTALLATION.md).

## 5. Application Execution

```bash
python -m streamlit run app.py
```

The application initializes its SQLite
database automatically.

The development database is intentionally
excluded from Git version control.

## 6. Automated Regression Tests

Run the complete test suite:

```bash
python -m pytest tests/ -q
```

Recorded development checkpoint:

1074 passed

Test execution time may differ depending
on hardware and system configuration.

Passing the regression suite demonstrates
successful execution of the existing tests.

It does not establish the absence of every
possible software defect.

## 7. Evaluation Datasets

Evaluation datasets are available in:

datasets/

The original dataset evaluates:

- Fact extraction.
- Natural language inference.
- Memory decisions.
- Semantic retrieval.
- Temporal retrieval.

The challenge dataset provides additional
retrieval evaluation cases.

The datasets are synthetic development
datasets rather than independent real-world
held-out benchmarks.

## 8. Preserve Existing Results

Before reproducing experiments, preserve
a copy of existing result directories.

Important directories:

- evaluation/results/
- benchmarks/results/

The archived directory:

evaluation/results/before_retrieval_improvement/

contains measurements obtained before the
unknown-entity retrieval improvement.

Do not overwrite these archived results.

They are required for the historical
before-and-after comparison.

## 9. Reproduce AI Evaluations

### Fact extraction

```bash
python -m evaluation.evaluate_extraction
```

### Contradiction detection

```bash
python -m evaluation.evaluate_contradiction
```

### Memory decisions and structural safeguards

```bash
python -m evaluation.evaluate_decisions
```

### Semantic retrieval

```bash
python -m evaluation.evaluate_retrieval
```

### Temporal retrieval

```bash
python -m evaluation.evaluate_temporal
```

### Baseline comparison

```bash
python -m evaluation.evaluate_baselines
```

### Challenge retrieval

```bash
python -m evaluation.evaluate_challenge
```

Evaluation scripts generate structured
JSON reports and failure analysis files.

Use isolated experimental databases.
Avoid concurrent execution with important
application workloads.

## 10. Reproduce Performance Benchmarks

### AI models

```bash
python -m benchmarks.benchmark_models
```

### Semantic retrieval scalability

```bash
python -m benchmarks.benchmark_retrieval
```

### Temporal retrieval

```bash
python -m benchmarks.benchmark_temporal
```

### Dependency analysis

```bash
python -m benchmarks.benchmark_dependencies
```

### Local language model

```bash
python -m benchmarks.benchmark_ollama
```

The Ollama benchmark temporarily unloads
the target model for cold-start measurement.

Do not execute it while another important
workload is using the same model.

## 11. Generate Reports and Charts

Generate the consolidated performance report:

```bash
python -m benchmarks.generate_report
```

Generate experimental visualizations:

```bash
python -m evaluation.generate_charts
```

Generate the consolidated evaluation report:

```bash
python -m evaluation.generate_report
```

The recorded visualization checkpoint
contains:

- 10 evaluation charts.
- 8 performance charts.
- 18 PNG files.
- 18 SVG files.
- A chart manifest.

## 12. Recorded Evaluation Results

| Experiment | Result |
|---|---:|
| Deterministic extraction | 85% |
| Hybrid extraction | 100% |
| Raw NLI classification | 80% |
| Memory decisions | 100% |
| Selected safeguard correction | 100% |
| Challenge answerable-query Hit@1 | 100% |
| Temporal retrieval | 100% |
| Abstention before improvement | 50% |
| Abstention after improvement | 100% |

These results describe specific synthetic
development datasets.

Exact neural outputs may vary when model
versions or inference configurations change.

## 13. Recorded Performance Results

The reference experiments include:

- Neural model loading and inference.
- Semantic retrieval up to 1,000 records.
- Temporal retrieval up to 10,000 records.
- Dependency graphs up to 5,000 nodes.
- Local language model inference.

The performance benchmarks are
hardware-dependent.

Repeated latency measurements are not
expected to be numerically identical.

## 14. Repository Artifact Policy

The repository intentionally preserves:

- Application source code.
- Automated tests.
- Synthetic evaluation datasets.
- Evaluation scripts.
- Benchmark scripts.
- Experimental JSON reports.
- Failure analysis reports.
- Generated PNG and SVG figures.
- Technical documentation.

The repository excludes:

- Python virtual environments.
- Local application databases.
- Database journal and WAL files.
- Environment credentials.
- Private configuration files.
- Python and testing caches.
- Downloaded model caches.
- Temporary inspection files.

Experimental reports should be reviewed
for private information and machine-specific
paths before public submission.

## 15. Reproducibility Limitations

The project records its development
environment and measured results.

However:

- Fresh-machine installation requires
  independent verification.
- Exact model revisions are not necessarily pinned.
- Cross-platform compatibility is not guaranteed.
- AI-generated outputs may vary.
- Performance depends on system workload.
- The evaluation datasets are small and synthetic.
- Development-set improvements require
  independent held-out evaluation.

## 16. Verification Checklist

- Python dependencies installed.
- Dependency consistency checked.
- Required models available.
- Application starts successfully.
- Regression tests pass.
- Evaluation reports generated.
- Benchmark reports generated.
- Archived baseline results preserved.
- All expected figures generated.
- Documentation links verified.
- Private local files excluded from Git.

## 17. Related Documentation

- [Project README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [Technical Architecture](ARCHITECTURE.md)
- [Database Architecture](DATABASE.md)
- [Evaluation Methodology](EVALUATION.md)
- [Experimental Evaluation Report](../evaluation/results/evaluation_report.md)
- [Performance Benchmark Report](../benchmarks/results/performance_report.md)
