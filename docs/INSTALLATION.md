
# ChronoMesh AI — Installation Guide

## 1. Introduction

ChronoMesh AI is a locally deployed intelligent
long-term memory management system.

This guide explains how to configure the Python
environment, install AI models, launch the application,
run automated tests and reproduce experiments.

## 2. System Requirements

Required software:

- Python 3.12
- Git
- Ollama
- pip
- A modern web browser

Recommended hardware:

- At least 8 GB RAM
- A modern multicore processor
- Sufficient storage for Python dependencies and AI models

Internet access is required for initial dependency
installation and model downloads.

The system has been tested on:

| Component | Configuration |
|---|---|
| Processor | Apple M1 |
| Architecture | ARM64 |
| RAM | 8 GB |
| Python | 3.12.5 |
| Deployment | Local |

Other hardware and operating systems may require
additional compatibility verification.

## 3. Obtain the Project

Clone or download the ChronoMesh AI repository.

Open a terminal inside the project directory.

```bash
cd ChronoMesh-AI
```

## 4. Create a Python Virtual Environment

```bash
python3 -m venv .venv
```

### macOS and Linux

```bash
source .venv/bin/activate
```

### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

Verify Python:

```bash
python --version
```

## 5. Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Verify dependency consistency:

```bash
python -m pip check
```

The requirements file records the development
environment's installed package versions.

Platform-specific dependencies may require
adjustment on other operating systems.

## 6. Install Ollama

Download Ollama from:

https://ollama.com/download

Install the application appropriate for your
operating system.

Verify installation:

```bash
ollama --version
```

## 7. Download the Language Model

```bash
ollama pull qwen2.5:1.5b
```

Verify model availability:

```bash
ollama list
```

Ensure Ollama is running.

If necessary, start the server:

```bash
ollama serve
```

Run the server in a separate terminal if it is
not already running.

Verify API connectivity:

```bash
curl http://localhost:11434/api/tags
```

The response should contain the installed model.

## 8. Neural Models

ChronoMesh AI uses three specialized AI models.

### Qwen2.5-1.5B

Purpose:

- AI-assisted fact extraction
- Structured interpretation of natural language

Runtime:

- Ollama

### all-MiniLM-L6-v2

Purpose:

- Sentence embeddings
- Semantic memory retrieval

### nli-deberta-v3-small

Purpose:

- Natural language inference
- Contradiction detection

The embedding and NLI models are loaded when needed.

Their first execution may download model files.

Subsequent execution can use locally cached models.

## 9. Launch the Application

From the project root:

```bash
python -m streamlit run app.py
```

Open the local URL displayed in the terminal.

The default Streamlit address is:

http://localhost:8501

The application initializes its SQLite database
automatically.

## 10. Application Navigation

The sidebar provides eight modules:

1. Dashboard
2. Add Memory
3. Memory Search
4. Knowledge Graph
5. Memory Timeline
6. Provenance
7. Conflict Center
8. Dependency Analysis

## 11. Initial Functional Verification

Open the Add Memory page.

Enter:

Server A uses Python 3.12.

Provide a suitable information source and confidence.

Submit the information.

If confirmation is required, review the extracted
fact before confirming.

Open Memory Search and search for:

Which Python version does Server A use?

Verify that the relevant stored memory appears.

Inspect the memory timeline and provenance records.

Use a fresh database or unique entity name if
the database already contains Server A records.

## 12. Run Automated Tests

```bash
python -m pytest tests/ -q
```

The latest recorded development checkpoint:

1074 passed

Test execution time may vary depending on hardware,
model availability and system workload.

## 13. Reproduce Experimental Evaluations

```bash
python -m evaluation.evaluate_extraction
python -m evaluation.evaluate_contradiction
python -m evaluation.evaluate_decisions
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_temporal
python -m evaluation.evaluate_baselines
python -m evaluation.evaluate_challenge
```

Generate evaluation charts:

```bash
python -m evaluation.generate_charts
```

Generate the evaluation report:

```bash
python -m evaluation.generate_report
```

Preserve the archived pre-improvement retrieval
results for historical comparison.

## 14. Reproduce Performance Benchmarks

```bash
python -m benchmarks.benchmark_models
python -m benchmarks.benchmark_retrieval
python -m benchmarks.benchmark_temporal
python -m benchmarks.benchmark_dependencies
python -m benchmarks.benchmark_ollama
python -m benchmarks.generate_report
```

The Ollama benchmark temporarily unloads
the target model.

Do not run it while another important inference
workload is using that model.

## 15. Troubleshooting

### ModuleNotFoundError

Verify that the virtual environment is active.

Reinstall dependencies:

```bash
python -m pip install -r requirements.txt
```

### Ollama Connection Error

Verify whether Ollama is running.

```bash
ollama list
```

If necessary, start the Ollama service.

### AI Model Not Found

Download the required model:

```bash
ollama pull qwen2.5:1.5b
```

### Streamlit Port Already in Use

Launch the application on another local port:

```bash
python -m streamlit run app.py --server.port 8502
```

### Slow First Inference

The first request may involve model downloads,
initialization or loading model parameters.

Warm inference generally has lower latency.

### Slow Semantic Retrieval

The current implementation generates candidate
memory embeddings during search.

Retrieval latency increases with the number
of candidate memories.

Persistent embedding caching is a planned improvement.

### SQLite Database Errors

Stop the application before attempting database
maintenance.

Preserve a backup of existing data.

Do not delete the database unless the stored
information is disposable.

## 16. Privacy and Deployment

The system uses locally executed AI models
and local SQLite storage.

Initial model downloads require internet access.

Local deployment does not automatically provide
production-grade authentication, encryption or
multi-user access control.

Do not expose the application publicly without
additional security measures.

## 17. Experimental Reports

See:

- [Evaluation Report](../evaluation/results/evaluation_report.md)
- [Performance Report](../benchmarks/results/performance_report.md)
- [Project README](../README.md)

## 18. Installation Verification Checklist

- Python environment created
- Dependencies installed
- Dependency consistency checked
- Ollama installed
- Qwen model downloaded
- Application launched
- Database initialized
- Memory ingestion verified
- Memory retrieval verified
- Automated tests executed

The documented installation procedure is based on
the development environment. Fresh-machine installation
should be independently verified before claiming
cross-platform compatibility.
