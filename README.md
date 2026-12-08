
# 🧠 ChronoMesh AI

### Intelligent, Temporal and Explainable Long-Term Memory System

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Streamlit](https://img.shields.io/badge/Frontend-Streamlit-red)
![Database](https://img.shields.io/badge/Database-SQLite-blue)
![Tests](https://img.shields.io/badge/Tests-1074%20Passed-brightgreen)
![AI](https://img.shields.io/badge/Architecture-Hybrid%20AI-purple)
![Deployment](https://img.shields.io/badge/Deployment-Local-orange)

**SpectoV National Hackathon 2026**

**Problem Statement: SNH-AI-03 — MemoryMesh**

---

## Overview

ChronoMesh AI is an intelligent long-term memory management
system designed to store, retrieve, validate, update and
reason over evolving knowledge.

Unlike conventional memory systems that simply store
information or retrieve semantically similar documents,
ChronoMesh AI manages the lifecycle of knowledge.

It determines whether incoming information should create,
reinforce, replace, coexist with or challenge existing
memories while preserving historical information,
supporting evidence and decision history.

The system combines local language models, deterministic
reasoning, natural language inference, semantic embeddings,
temporal databases and directed knowledge graphs.

---

## Problem Statement

Traditional AI memory systems face several challenges:

- Outdated information remains accessible as current knowledge.
- Contradictory facts may coexist without proper validation.
- Information sources and supporting evidence are often lost.
- Historical knowledge is overwritten during updates.
- Semantic similarity alone cannot establish factual correctness.
- Changes to one fact may affect other dependent facts.
- AI-generated information can contain extraction errors.
- Retrieval systems may return irrelevant information when
  the requested entity does not exist.

ChronoMesh AI addresses these challenges through a structured,
temporally aware and explainable memory architecture.

---

## Key Features

| Feature | Description |
|---|---|
| Hybrid fact extraction | Combines deterministic extraction with local LLM assistance |
| Contradiction detection | Uses natural language inference and structured comparisons |
| Intelligent memory decisions | CREATE, MODIFY, REPLACE, COEXIST and REJECT |
| Temporal memory | Preserves historical and currently valid information |
| Source reliability | Calculates confidence using source-related information |
| Provenance tracking | Maintains original and supporting evidence |
| Explainable decisions | Records reasons behind memory changes |
| Semantic retrieval | Uses sentence embeddings and hybrid ranking |
| Entity-aware retrieval | Distinguishes explicitly mentioned entities |
| Unknown-entity abstention | Avoids unsupported results for recognized unknown entities |
| Context awareness | Separates information belonging to different contexts |
| Knowledge graphs | Visualizes structured memory relationships |
| Dependency analysis | Identifies directly and indirectly affected memories |
| Human verification | Requires confirmation for selected extraction and update operations |
| Local deployment | Runs AI inference locally without requiring a paid cloud LLM API |
| Persistent storage | Uses SQLite for durable memory storage |

---

## System Architecture

```mermaid
flowchart TD
    A[Incoming Information] --> B[Hybrid Extraction]

    B --> C[Deterministic Extractor]
    B --> D[Local Qwen LLM]

    C --> E[Semantic and Structured Validation]
    D --> E

    E --> F{Confirmation Required?}

    F -->|Yes| G[User Review]
    F -->|No| H[Memory Decision Engine]

    G -->|Confirmed| H
    G -->|Cancelled| X[Discard Candidate]

    I[Existing Memories] --> H
    J[NLI Contradiction Detection] --> H
    K[Source Confidence] --> H

    H --> L[CREATE]
    H --> M[MODIFY]
    H --> N[REPLACE]
    H --> O[COEXIST]
    H --> P[REJECT]

    L --> Q[(SQLite Memory Storage)]
    M --> Q
    N --> Q
    O --> Q
    P --> Q

    Q --> R[Semantic Retrieval]
    Q --> S[Temporal Retrieval]
    Q --> T[Provenance]
    Q --> U[Knowledge Graph]
    Q --> V[Dependency Analysis]

    R --> W[Streamlit Interface]
    S --> W
    T --> W
    U --> W
    V --> W
```

---

## AI Models

ChronoMesh AI uses three specialized neural models.

| Model | Responsibility |
|---|---|
| Qwen2.5-1.5B | AI-assisted structured fact extraction |
| all-MiniLM-L6-v2 | Semantic sentence embeddings |
| nli-deberta-v3-small | Natural language inference and contradiction detection |

### Why Hybrid AI?

A standalone language model can produce syntactically valid
JSON while extracting incorrect facts.

ChronoMesh AI combines neural models with deterministic
rules, structured validation and human confirmation.

The language model assists with understanding information.
The structured decision engine controls how that information
affects persistent knowledge.

This architecture reduces dependence on unrestricted
language model decisions.

---

## Memory Lifecycle

ChronoMesh AI evaluates incoming information against
relevant existing memories.

| Action | Meaning |
|---|---|
| CREATE | Store a new independent memory |
| MODIFY | Reinforce an existing fact with supporting information |
| REPLACE | Supersede an outdated fact with a trusted update |
| COEXIST | Preserve independently valid information |
| REJECT | Prevent disputed information from becoming active knowledge |

Rejected or conflicting information can remain available
for investigation without being accepted as current truth.

### Example

Initial information:

> Server A uses Python 3.12.

Later trusted update:

> Server A migrated to Python 3.13.

When the update satisfies the replacement policy,
ChronoMesh AI:

1. Preserves Python 3.12 as historical knowledge.
2. Stores Python 3.13 as currently valid knowledge.
3. Records the decision and its explanation.
4. Maintains supporting evidence.
5. Identifies registered dependent memories that may
   require review.

Historical queries can retrieve the appropriate memory
according to its recorded validity interval.

---

## Application Modules

### 1. Dashboard

Displays the system overview, memory statistics,
status distribution and available knowledge.

### 2. Add Memory

Supports structured information ingestion, source
confidence and AI-assisted extraction.

### 3. Memory Search

Retrieves relevant memories using semantic similarity,
confidence, entity matching and temporal filters.

### 4. Knowledge Graph

Visualizes entities, properties and structured
knowledge relationships.

### 5. Memory Timeline

Displays the historical evolution of stored knowledge.

### 6. Provenance

Provides access to original evidence, supporting sources,
confidence information and recorded decisions.

### 7. Conflict Center

Enables investigation of disputed information and
comparison with previously recorded and currently
accepted knowledge.

### 8. Dependency Analysis

Supports dependency registration, network visualization,
cycle prevention and change-impact analysis.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Streamlit | Interactive frontend |
| SQLite | Persistent memory storage |
| Ollama | Local language model inference |
| Qwen2.5 | AI-assisted fact extraction |
| Sentence Transformers | Semantic embeddings and NLI |
| PyTorch | Neural model execution |
| NumPy | Numerical computation |
| NetworkX | Knowledge and dependency graphs |
| Matplotlib | Evaluation visualizations |
| psutil | Resource benchmarking |
| pytest | Automated testing |

---

## Installation

### Prerequisites

- Python 3.12
- Git
- Ollama
- Internet access for initial dependency and model downloads
- Sufficient memory and disk space for local AI models

The project has been evaluated on an Apple M1 MacBook
with 8 GB of RAM.

### 1. Open the project directory

After cloning or downloading this repository:

```bash
cd ChronoMesh-AI
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
```

Activate on macOS or Linux:

```bash
source .venv/bin/activate
```

Activate on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Install Ollama

Download Ollama from:

https://ollama.com/download

### 5. Download the local language model

```bash
ollama pull qwen2.5:1.5b
```

Verify the installed model:

```bash
ollama list
```

Ensure the Ollama service is running before using
AI-assisted extraction.

The sentence embedding and NLI models are loaded
when required. Their first use may require downloading
model files.

---

## Running the Application

```bash
python -m streamlit run app.py
```

Open the local address displayed in the terminal,
normally:

http://localhost:8501

Database initialization is handled by the application.

---

## Experimental Evaluation

ChronoMesh AI was evaluated using synthetic datasets
covering fact extraction, contradiction detection,
memory decisions, semantic retrieval, temporal retrieval
and structured safeguards.

| Evaluation | Result | Sample size |
|---|---:|---:|
| Deterministic extraction | 85% | 20 cases |
| Hybrid extraction | 100% | 20 cases |
| Raw NLI classification | 80% | 15 cases |
| Memory decision accuracy | 100% | 15 cases |
| Structural safeguard correction | 100% | 3 selected failures |
| Original semantic retrieval Hit@1 | 100% | 6 queries |
| Challenge retrieval Hit@1 | 100% | 23 answerable queries |
| Temporal retrieval accuracy | 100% | 6 cases |
| Challenge abstention accuracy | 100% | 2 unanswerable queries |

These results describe the supplied experimental datasets
and do not establish universal AI accuracy.

### Fact Extraction Improvement

Hybrid extraction improved exact-match accuracy from
85% to 100% on the same 20-case development dataset.

![Extraction Accuracy](evaluation/figures/01_extraction_accuracy.png)

### Contradiction Detection

The raw NLI model incorrectly classified three neutral
statements as contradictions.

The structured decision engine correctly handled all
three selected failure cases using entity, property
and context checks.

![NLI Confusion Matrix](evaluation/figures/03_nli_confusion.png)

### Retrieval Improvement

Unknown-entity abstention accuracy improved from
50% to 100% on the two unanswerable challenge queries.

The answerable-query Hit@1 remained unchanged at 100%.

![Abstention Improvement](evaluation/figures/09_abstention_improvement.png)

### Retrieval Baseline Comparison

The challenge benchmark compares keyword retrieval,
semantic retrieval, confidence-based ranking and
ChronoMesh retrieval.

![Challenge Comparison](evaluation/figures/08_challenge_comparison.png)

ChronoMesh matched semantic retrieval on answerable
query ranking while improving abstention after
retrieval hardening.

---

## Performance Benchmarks

### Experimental Environment

| Component | Specification |
|---|---|
| Processor | Apple M1 |
| Architecture | ARM64 |
| RAM | 8 GB |
| Python | 3.12.5 |
| Deployment | Local |

### Measured Performance

| Operation | Average latency |
|---|---:|
| Warm embedding inference | 38.55 ms |
| Warm NLI inference | 21.27 ms |
| Warm local LLM extraction | 819.80 ms |
| Current temporal retrieval — 10,000 records | 9.28 ms |
| Historical retrieval — 10,000 records | 7.54 ms |
| Entity-specific temporal retrieval — 10,000 records | 1.61 ms |
| Dependency impact — 5,000-node chain | 27.03 ms |
| Dependency impact — 5,000-node star | 17.47 ms |
| Unknown-entity abstention — 1,000 records | 7.75 ms |
| Uncached semantic retrieval — 1,000 records | 12.79 seconds |

These are different workloads and should not be
interpreted as direct speed comparisons.

### Dependency Scalability

The dependency engine successfully completed 1,800
measured operations across synthetic chain and star
graphs containing up to 5,000 nodes.

![Dependency Scalability](benchmarks/figures/15_dependency_scalability.png)

### Temporal Scalability

The temporal benchmark completed 1,650 validated
operations across datasets containing up to
10,000 memory records.

![Temporal Scalability](benchmarks/figures/14_temporal_scalability.png)

### Semantic Retrieval Scalability

Uncached semantic retrieval generates embeddings
for candidate memories during each search.

This is a documented performance limitation and
a target for future optimization.

![Retrieval Scalability](benchmarks/figures/11_retrieval_scalability.png)

### Local LLM Performance

| Metric | Result |
|---|---:|
| Model | Qwen2.5-1.5B |
| Average warm latency | 819.80 ms |
| Cold request latency | 2,966.73 ms |
| Token generation speed | 39.43 tokens/sec |
| Valid JSON rate | 100% |
| Exact-match extraction accuracy | 80% |
| Completed requests | 20/20 |
| Unique extraction cases | 10 |
| Runtime errors | 0 |

Standalone LLM extraction produced four incorrect
responses across two unique cases.

This benchmark uses a different prompt and dataset
from the hybrid extraction evaluation. The results
are not a controlled head-to-head comparison.

---

## Automated Testing

The latest verified regression checkpoint contains
**1,074 passing tests**.

The test suite covers:

- Database operations
- Memory ingestion
- Fact extraction
- Hybrid extraction
- Contradiction detection
- Memory decisions
- Multiple-memory conflict resolution
- Source reliability
- Provenance
- Temporal queries
- Semantic retrieval
- Entity disambiguation
- Unknown-entity abstention
- Session isolation
- Dependency registration
- Circular dependency prevention
- Concurrent dependency writes
- System reliability
- Database backup and recovery
- Streamlit frontend behavior

Run the complete test suite:

```bash
python -m pytest tests/ -q
```

---

## Project Structure

```text
ChronoMesh-AI/
├── app.py
├── README.md
├── requirements.txt
├── .streamlit/
├── backend/
│   └── database.py
├── core/
│   ├── ai_fact_extractor.py
│   ├── ai_ingestion.py
│   ├── conflict_resolver.py
│   ├── contradiction.py
│   ├── decision_engine.py
│   ├── dependency_engine.py
│   ├── embeddings.py
│   ├── fact_extractor.py
│   ├── hybrid_extractor.py
│   ├── ingestion.py
│   ├── knowledge_graph.py
│   ├── memory_engine.py
│   ├── ollama_extractor.py
│   ├── provenance.py
│   ├── retrieval.py
│   ├── semantic_validator.py
│   ├── source_reliability.py
│   └── temporal.py
├── frontend/
│   ├── dashboard.py
│   ├── memory_input.py
│   ├── memory_search.py
│   ├── knowledge_graph.py
│   ├── memory_timeline.py
│   ├── provenance.py
│   ├── conflict_center.py
│   └── dependency_analysis.py
├── datasets/
├── evaluation/
│   ├── results/
│   ├── figures/
│   ├── generate_charts.py
│   └── generate_report.py
├── benchmarks/
│   ├── results/
│   ├── figures/
│   ├── benchmark_models.py
│   ├── benchmark_retrieval.py
│   ├── benchmark_temporal.py
│   ├── benchmark_dependencies.py
│   ├── benchmark_ollama.py
│   └── generate_report.py
├── docs/
└── tests/
```

The tree presents the principal project modules.
Generated caches and local environment files are omitted.

---

## Reproducing the Evaluation

```bash
python -m evaluation.evaluate_extraction
python -m evaluation.evaluate_contradiction
python -m evaluation.evaluate_decisions
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_temporal
python -m evaluation.evaluate_baselines
python -m evaluation.evaluate_challenge
```

Generate evaluation visualizations and reports:

```bash
python -m evaluation.generate_charts
python -m evaluation.generate_report
```

Preserve the archived pre-improvement results when
reproducing the before-and-after comparison.

---

## Reproducing the Performance Benchmarks

```bash
python -m benchmarks.benchmark_models
python -m benchmarks.benchmark_retrieval
python -m benchmarks.benchmark_temporal
python -m benchmarks.benchmark_dependencies
python -m benchmarks.benchmark_ollama
python -m benchmarks.generate_report
```

Performance measurements may vary depending on
hardware, model availability and system workload.

The Ollama benchmark temporarily unloads the target
model to measure the cold request.

---

## Reports and Documentation

- [Experimental Evaluation Report](evaluation/results/evaluation_report.md)
- [Performance Benchmark Report](benchmarks/results/performance_report.md)
- [Evaluation Figures](evaluation/figures/)
- [Performance Figures](benchmarks/figures/)
- [Evaluation Datasets](datasets/)
- [Automated Tests](tests/)

---

## Current Limitations

- Evaluation datasets are relatively small and synthetic.
- Standalone neural models can produce incorrect predictions.
- Confidence scores are not calibrated probabilities of truth.
- Uncached embedding generation limits retrieval scalability.
- Entity recognition does not cover every possible entity format.
- Dependency relationships require explicit registration.
- Human confirmation may be necessary for selected updates.
- Temporal validity is represented at date-level granularity.
- Local inference performance depends on available hardware.
- Production-scale security and concurrency guarantees have
  not been established.

---

## Future Scope

- Persistent embedding caching
- Vector indexing and approximate nearest-neighbor search
- Larger independent evaluation datasets
- More general entity recognition
- Improved confidence calibration
- Fine-grained temporal reasoning
- Automated dependency discovery
- Enhanced multilingual knowledge extraction
- API-based integration
- Production-oriented authentication and access control

---

## Applications

ChronoMesh AI can support use cases involving
continuously evolving knowledge:

- Enterprise knowledge management
- AI assistant memory
- Infrastructure configuration tracking
- Project knowledge management
- Research knowledge organization
- Software dependency analysis
- Context-aware information retrieval

---

## Hackathon

**Project:** ChronoMesh AI

**Event:** SpectoV National Hackathon 2026

**Problem Statement:** SNH-AI-03 — MemoryMesh

**Category:** AI Development

---

## Conclusion

ChronoMesh AI demonstrates an approach to intelligent
long-term memory that goes beyond storing and retrieving
text.

By integrating hybrid extraction, temporal reasoning,
contradiction detection, evidence tracking and dependency
analysis, the system manages evolving knowledge while
maintaining traceability and explainability.

The project provides a tested foundation for building
more reliable AI memory systems.

---

## Technical Documentation

| Document | Description |
|---|---|
| [Installation Guide](docs/INSTALLATION.md) | Environment setup and application execution |
| [Technical Architecture](docs/ARCHITECTURE.md) | AI models, reasoning engines and system design |
| [Database Architecture](docs/DATABASE.md) | Database schema, relationships and constraints |
| [Evaluation Methodology](docs/EVALUATION.md) | Experimental methodology, metrics and limitations |
| [Reproducibility Guide](docs/REPRODUCIBILITY.md) | Reproducing tests, evaluations and benchmarks |
| [Database Schema](docs/database_schema.txt) | Exported SQLite schema |



---

## Architecture and Workflow Visualizations

### System Architecture

![System Architecture](docs/diagrams/01_system_architecture.svg)

### Intelligent Memory Decisions

![Memory Decisions](docs/diagrams/03_memory_decisions.svg)

### Temporal Memory Lifecycle

![Temporal Lifecycle](docs/diagrams/05_temporal_lifecycle.svg)

### Additional Diagrams

| Diagram | Link |
|---|---|
| Hybrid Fact Extraction | [View Diagram](docs/diagrams/02_hybrid_extraction.svg) |
| Semantic Retrieval | [View Diagram](docs/diagrams/04_semantic_retrieval.svg) |
| Database Schema | [View Diagram](docs/diagrams/06_database_schema.svg) |
| Dependency Impact | [View Diagram](docs/diagrams/07_dependency_impact.svg) |

For the complete collection, see the
[Architecture and Workflow Diagrams](docs/DIAGRAMS.md).

All diagrams can be reproduced using:

```bash
python scripts/generate_diagrams.py
```

No Graphviz installation is required.
