
# ChronoMesh AI — Architecture and Workflow Diagrams

## 1. System Architecture

The complete architecture integrates local AI models,
structured reasoning, persistent storage and an
interactive Streamlit frontend.

![System Architecture](diagrams/01_system_architecture.svg)

## 2. Hybrid Fact Extraction

Deterministic extraction is combined with local
language model assistance, validation and
human confirmation when required.

![Hybrid Extraction](diagrams/02_hybrid_extraction.svg)

## 3. Memory Decision Workflow

The decision engine evaluates incoming knowledge
using structured comparisons, temporal validity,
source confidence and contradiction detection.

Supported actions:

- CREATE
- MODIFY
- REPLACE
- COEXIST
- REJECT

![Memory Decisions](diagrams/03_memory_decisions.svg)

## 4. Semantic Retrieval Pipeline

The retrieval engine combines temporal filtering,
entity identification, sentence embeddings,
cosine similarity and adaptive hybrid ranking.

![Semantic Retrieval](diagrams/04_semantic_retrieval.svg)

## 5. Temporal Memory Lifecycle

Trusted updates can replace currently accepted
knowledge while preserving historical information.

![Temporal Lifecycle](diagrams/05_temporal_lifecycle.svg)

## 6. Database Architecture

SQLite provides persistent storage through four
principal tables and five foreign key relationships.

![Database Schema](diagrams/06_database_schema.svg)

## 7. Dependency Impact Analysis

Directed dependency relationships enable the
identification of directly and indirectly
affected memory records.

![Dependency Impact](diagrams/07_dependency_impact.svg)

## 8. Reproducing the Diagrams

All diagrams are generated programmatically
using Matplotlib.

Graphviz is not required.

Execute from the project root:

```bash
python scripts/generate_diagrams.py
```

The script generates seven diagrams in both
high-resolution PNG and SVG formats.

Output directory:

docs/diagrams/

The SVG files are suitable for documentation,
while PNG files can be used in presentations.

## 9. Related Documentation

- [Project README](../README.md)
- [Technical Architecture](ARCHITECTURE.md)
- [Database Architecture](DATABASE.md)
- [Evaluation Methodology](EVALUATION.md)
- [Reproducibility Guide](REPRODUCIBILITY.md)
