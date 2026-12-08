
# ChronoMesh AI — Evaluation Methodology

## 1. Introduction

ChronoMesh AI was evaluated through a combination of
functional testing, AI model evaluation, baseline
comparison, failure analysis and performance benchmarking.

The objective is to evaluate both the correctness
of individual components and the effectiveness of
the hybrid memory management architecture.

All reported results originate from recorded
development experiments.

---

## 2. Evaluation Objectives

The evaluation investigates:

1. Accuracy of structured fact extraction.
2. Effectiveness of AI-assisted extraction.
3. Accuracy of natural language inference.
4. Reliability of memory decisions.
5. Effectiveness of structured reasoning safeguards.
6. Semantic retrieval quality.
7. Temporal and contextual retrieval correctness.
8. Unknown-entity abstention.
9. Comparison with alternative retrieval methods.
10. Computational performance and scalability.
11. Database and application reliability.

---

## 3. Experimental Environment

| Component | Configuration |
|---|---|
| Processor | Apple M1 |
| Architecture | ARM64 |
| RAM | 8 GB |
| Python | 3.12.5 |
| Database | SQLite |
| LLM runtime | Ollama |
| Deployment | Local |

### AI Models

| Model | Responsibility |
|---|---|
| Qwen2.5-1.5B | AI-assisted fact extraction |
| all-MiniLM-L6-v2 | Semantic embeddings |
| nli-deberta-v3-small | Natural language inference |

Performance results depend on hardware,
software versions and system workload.

---

## 4. Evaluation Datasets

The project uses synthetic datasets containing
expected outputs for controlled evaluation.

### 4.1 Original Evaluation Dataset

| Category | Cases |
|---|---:|
| Fact extraction | 20 |
| Natural language inference | 15 |
| Memory decisions | 15 |
| Semantic retrieval | 6 |
| Temporal retrieval | 6 |

The original retrieval corpus contains
12 memory records.

### 4.2 Challenge Retrieval Dataset

| Component | Count |
|---|---:|
| Memory records | 24 |
| Total queries | 25 |
| Answerable queries | 23 |
| Unanswerable queries | 2 |

The challenge dataset evaluates retrieval
under more demanding conditions.

### 4.3 Safeguard Evaluation

Three observed false contradictions from the
raw NLI model were selected to evaluate
structured reasoning safeguards.

These cases are diagnostic examples rather
than an independent evaluation dataset.

### 4.4 Dataset Limitations

The datasets are small and synthetic.

They were used during system development
and improvement.

Therefore, the results should not be
interpreted as independent held-out
validation or universal accuracy.

---

## 5. Evaluation Metrics

### 5.1 Accuracy

Accuracy measures the proportion of
correct predictions.

Accuracy = Correct predictions / Total predictions

### 5.2 Exact Match Accuracy

An extracted fact is considered correct
when its evaluated structured fields
match the expected values.

The primary evaluated fields are:

- Subject
- Predicate
- Object

Exact match is stricter than checking
individual fields independently.

### 5.3 Extraction Coverage

Extraction coverage measures the proportion
of inputs for which extraction succeeds.

Coverage = Successful extractions / Total inputs

Coverage does not independently establish
that extracted facts are correct.

### 5.4 Precision

Precision measures the proportion of
positive predictions that are correct.

Precision = TP / (TP + FP)

### 5.5 Recall

Recall measures the proportion of actual
positive cases that are correctly identified.

Recall = TP / (TP + FN)

### 5.6 F1-Score

F1-score combines precision and recall.

F1 = 2 * Precision * Recall / (Precision + Recall)

### 5.7 Macro-Averaged Metrics

Macro averaging calculates the metric
independently for each class and then
averages across classes.

This helps evaluate performance across
different relationship categories.

### 5.8 Hit@K

Hit@K measures whether at least one relevant
memory appears within the first K results.

The project reports:

- Hit@1
- Hit@3
- Hit@5

### 5.9 Mean Reciprocal Rank

Reciprocal rank is the inverse of the
position of the first relevant result.

RR = 1 / Rank

Mean Reciprocal Rank averages reciprocal
rank across evaluated queries.

A result of 1.0 indicates that the first
relevant memory appears at rank one for
every evaluated answerable query.

### 5.10 Precision@5

Precision@5 measures the proportion of
the five retrieval positions associated
with relevant memories.

The reported implementation uses five
as the denominator.

When a query has only one relevant memory,
the maximum achievable Precision@5 is 20%.

### 5.11 Abstention Accuracy

Abstention accuracy measures the proportion
of unanswerable queries for which the system
correctly returns no relevant memories.

This metric evaluates unsupported retrieval
rather than answerable-query ranking.

### 5.12 Latency

Latency measures the time required to
complete an operation.

The benchmarks report measurements
including:

- Average latency
- Median latency
- Minimum latency
- Maximum latency
- P95 latency

P95 represents the upper latency threshold
for approximately 95% of measured operations,
according to the benchmark's percentile method.

---

## 6. Fact Extraction Evaluation

The extraction experiment compares:

1. Deterministic extraction.
2. Hybrid extraction.

Both approaches are evaluated against
the same 20-case dataset.

### Results

| Method | Correct | Total | Exact match |
|---|---:|---:|---:|
| Deterministic | 17 | 20 | 85% |
| Hybrid | 20 | 20 | 100% |

Absolute improvement:

100% - 85% = 15 percentage points

The hybrid approach improved three cases
without introducing regressions in this dataset.

### AI-Assisted Cases

| Case | Input |
|---|---|
| EX011 | Python 3.13 is installed on Server Grove. |
| EX012 | The operating system on Server Hazel is Debian. |
| EX016 | Arun prefers Python as his programming language. |

All three cases were correctly extracted
by the hybrid approach.

The hybrid architecture uses deterministic
processing when appropriate and AI assistance
for selected inputs.

![Extraction Accuracy](../evaluation/figures/01_extraction_accuracy.png)

### Interpretation

AI assistance expanded extraction coverage
on the evaluated sentence patterns.

This result does not establish perfect
extraction across unrestricted natural language.

---

## 7. Natural Language Inference Evaluation

The raw NLI model was evaluated using
15 statement pairs.

The relationship classes were:

- Entailment
- Contradiction
- Neutral

Each class contained five expected examples.

### Confusion Matrix

Rows represent expected relationships.

Columns represent predicted relationships.

| Expected / Predicted | Entailment | Contradiction | Neutral |
|---|---:|---:|---:|
| Entailment | 5 | 0 | 0 |
| Contradiction | 0 | 5 | 0 |
| Neutral | 0 | 3 | 2 |

### Classification Results

| Relationship | Precision | Recall | F1-score |
|---|---:|---:|---:|
| Entailment | 100% | 100% | 100% |
| Contradiction | 62.50% | 100% | 76.92% |
| Neutral | 100% | 40% | 57.14% |

Overall accuracy:

12 / 15 = 80%

![NLI Confusion Matrix](../evaluation/figures/03_nli_confusion.png)

![NLI Metrics](../evaluation/figures/04_nli_metrics.png)

### Interpretation

The model correctly detected all five
expected contradictions.

However, it incorrectly classified
three neutral examples as contradictions.

This demonstrates that neural confidence
alone is insufficient for controlling
persistent memory decisions.

---

## 8. NLI Failure Analysis

### Case NL011

Existing:

Server Atlas uses Python 3.11.

Incoming:

Server Birch uses Python 3.12.

Expected relationship: Neutral

Predicted relationship: Contradiction

Prediction confidence: 98.52%

The statements describe different entities.

### Case NL013

Existing:

Mira lives in Pune.

Incoming:

Mira prefers Java.

Expected relationship: Neutral

Predicted relationship: Contradiction

Prediction confidence: 87.05%

The statements describe different properties.

### Case NL014

Existing:

Project Aurora is completed.

Incoming:

Project Beacon is pending.

Expected relationship: Neutral

Predicted relationship: Contradiction

Prediction confidence: 99.67%

The statements describe different projects.

### Key Observation

All three incorrect predictions had
high reported neural confidence.

Prediction confidence is not equivalent
to factual correctness.

---

## 9. Structured Reasoning Safeguards

ChronoMesh AI compares structured fields
before allowing a neural contradiction
prediction to control a memory decision.

The comparison considers:

- Subject
- Predicate
- Context

Independent entities or properties can coexist.

### Safeguard Results

| Metric | Result |
|---|---:|
| Selected false contradictions | 3 |
| Correctly handled cases | 3 |
| Correction rate | 100% |

![Structural Safeguards](../evaluation/figures/06_structural_safeguards.png)

The raw NLI predictions remain unchanged.

The structured decision engine prevents
those selected predictions from causing
incorrect conflict decisions.

This evaluation measures downstream
decision safeguards, not improvement
to the neural model itself.

---

## 10. Memory Decision Evaluation

The decision engine was evaluated
using 15 structured memory pairs.

### Results

| Action | Correct | Total |
|---|---:|---:|
| MODIFY | 3 | 3 |
| REPLACE | 3 | 3 |
| REJECT | 4 | 4 |
| COEXIST | 5 | 5 |

Overall decision accuracy:

15 / 15 = 100%

![Decision Confusion Matrix](../evaluation/figures/05_decision_confusion.png)

CREATE is handled when no relevant existing
memory requires comparison.

CREATE behavior is not included as a
pairwise action in this 15-case evaluation.

The automated test suite separately
covers additional memory lifecycle behavior.

### Interpretation

The evaluated decisions demonstrate
the integration of structured comparisons,
confidence thresholds and temporal rules.

The small dataset does not establish
correctness for every possible conflict.

---

## 11. Semantic Retrieval Evaluation

The retrieval system combines:

- Sentence embeddings.
- Cosine similarity.
- Stored memory confidence.
- Entity-aware ranking.
- Temporal validity filtering.
- Context filtering.
- Unknown-entity safeguards.

The original semantic retrieval evaluation
contains six answerable queries.

### Original Retrieval Results

| Metric | Result |
|---|---:|
| Hit@1 | 100% |
| Hit@5 | 100% |
| MRR@5 | 1.0 |
| Runtime errors | 0 |

The relevant memory appeared at rank one
for every evaluated query.

Additional lower-ranked memories may
still be irrelevant.

---

## 12. Retrieval Baselines

The project compares four retrieval methods.

### 12.1 Keyword Retrieval

Ranks memories using lexical matching.

### 12.2 Semantic Retrieval

Ranks memories using embedding similarity.

### 12.3 Confidence-Based Retrieval

Ranks memories according to stored
confidence scores.

### 12.4 ChronoMesh Retrieval

Uses the project's hybrid ranking and
entity-aware retrieval mechanisms.

### Original Baseline Results

| Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
|---|---:|---:|---:|---:|
| Keyword | 100% | 100% | 100% | 1.0000 |
| Semantic | 100% | 100% | 100% | 1.0000 |
| Confidence | 0% | 16.67% | 50% | 0.1583 |
| ChronoMesh | 100% | 100% | 100% | 1.0000 |

![Baseline Comparison](../evaluation/figures/07_baseline_comparison.png)

### Interpretation

Keyword, semantic and ChronoMesh retrieval
achieved identical ranking results on
the original six-query dataset.

The experiment does not demonstrate
ChronoMesh superiority over keyword
or semantic retrieval on this dataset.

Confidence alone was insufficient to
identify relevant information.

---

## 13. Challenge Retrieval Evaluation

The challenge benchmark contains 24
memory records and 25 queries.

Of these queries:

- 23 are answerable.
- 2 are unanswerable.

### Pre-Improvement Results

| Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 | Abstention |
|---|---:|---:|---:|---:|---:|
| Keyword | 86.96% | 95.65% | 100% | 0.9217 | 0% |
| Semantic | 100% | 100% | 100% | 1.0000 | 50% |
| Confidence | 13.04% | 30.43% | 43.48% | 0.2333 | 0% |
| ChronoMesh | 100% | 100% | 100% | 1.0000 | 50% |

The archived pre-improvement benchmark
preserves these measurements.

### Interpretation

Semantic and ChronoMesh retrieval
achieved identical answerable-query
ranking before retrieval hardening.

ChronoMesh initially failed one
unanswerable query.

---

## 14. Unknown-Entity Retrieval Improvement

The initial challenge benchmark
identified a retrieval failure:

Case CH025.

The expected result was an empty
memory collection.

The system instead returned five
semantically related memories.

The retrieval implementation was
subsequently hardened to handle
supported unknown-entity patterns.

### Before and After

| Metric | Before | After |
|---|---:|---:|
| Hit@1 | 100% | 100% |
| Hit@3 | 100% | 100% |
| Hit@5 | 100% | 100% |
| Recall@5 | 100% | 100% |
| Precision@5 | 20% | 20% |
| MRR@5 | 1.0 | 1.0 |
| Abstention accuracy | 50% | 100% |

Abstention improvement:

100% - 50% = 50 percentage points

![Abstention Improvement](../evaluation/figures/09_abstention_improvement.png)

![Challenge Comparison](../evaluation/figures/08_challenge_comparison.png)

### Interpretation

The observed failure was corrected
without reducing answerable-query
ranking performance on the challenge dataset.

Because the same dataset informed
the improvement, the result represents
development-set validation.

Independent evaluation is required
to establish generalization.

---

## 15. Temporal and Contextual Evaluation

Temporal retrieval evaluates whether
the system returns memories that were
valid on a requested date.

The evaluation includes historical,
contextual and unanswerable queries.

### Results

| Metric | Result |
|---|---:|
| Total cases | 6 |
| Correct cases | 6 |
| Exact match accuracy | 100% |
| Contextual exact match | 100% |
| Abstention accuracy | 100% |
| Context leakage cases | 0 |
| Temporal leakage cases | 0 |
| Invalid status cases | 0 |
| Runtime errors | 0 |

![Temporal Correctness](../evaluation/figures/10_temporal_correctness.png)

### Interpretation

The evaluated temporal queries returned
the expected memory collections.

No temporal or contextual leakage was
observed in the six evaluated cases.

This does not establish correctness
for unrestricted historical workloads.

---

## 16. Standalone Local LLM Evaluation

The standalone Qwen benchmark evaluates
local model extraction independently
from the full hybrid workflow.

### Results

| Metric | Result |
|---|---:|
| Unique extraction cases | 10 |
| Measured requests | 20 |
| Correct extractions | 16 |
| Incorrect extractions | 4 |
| Exact match accuracy | 80% |
| Valid JSON rate | 100% |
| Runtime errors | 0 |

The four failures originate from
two unique cases.

### Observed Failure Types

- Incorrect subject identification.
- Incorrect predicate selection.
- Reversed subject and object.

![Ollama Correctness](../benchmarks/figures/18_ollama_correctness.png)

Valid JSON did not guarantee
correct factual extraction.

The standalone benchmark uses a different
prompt and dataset from the hybrid
extraction evaluation.

The reported 80% and 100% accuracy
figures are not a controlled
head-to-head comparison.

---

## 17. Performance Evaluation

Performance evaluation investigates:

- Neural model loading.
- Warm inference latency.
- Semantic retrieval scalability.
- Temporal retrieval scalability.
- Database access latency.
- Dependency graph operations.
- Local LLM response latency.
- Resource consumption.

Detailed measurements are documented in:

[Performance Report](../benchmarks/results/performance_report.md)

### Major Observations

- Temporal retrieval was evaluated with up
  to 10,000 synthetic memory records.
- Dependency operations were evaluated with
  graphs containing up to 5,000 nodes.
- Uncached semantic retrieval latency
  increased with candidate corpus size.
- Local LLM inference was successfully
  performed on the Apple M1 system.

The experiments are hardware-dependent.

They do not establish production-level
latency guarantees.

---

## 18. Automated Testing

The latest verified regression checkpoint
contains 1,074 passing tests.

The test suite covers functional,
integration, reliability, concurrency
and frontend behavior.

Run:

```bash
python -m pytest tests/ -q
```

Automated software tests and AI evaluation
serve different purposes.

Passing software tests does not establish
perfect AI prediction accuracy.

---

## 19. Experimental Artifacts

### Evaluation Results

Location:

evaluation/results/

Important files:

- fact_extraction_results.json
- contradiction_results.json
- decision_results.json
- safeguard_results.json
- semantic_retrieval_results.json
- temporal_retrieval_results.json
- baseline_comparison_results.json
- challenge_comparison_results.json
- combined_evaluation_results.json
- evaluation_report.md

### Archived Results

Location:

evaluation/results/before_retrieval_improvement/

The archived files preserve the original
challenge measurements.

### Performance Results

Location:

benchmarks/results/

The directory contains model, retrieval,
temporal, dependency and Ollama
benchmark reports.

### Figures

Locations:

- evaluation/figures/
- benchmarks/figures/

The project generates 18 charts in
PNG and SVG formats.

---

## 20. Reproducing the Experiments

Activate the Python virtual environment
and ensure that the required dependencies
and AI models are available.

Run from the repository root.

### Evaluation

```bash
python -m evaluation.evaluate_extraction
python -m evaluation.evaluate_contradiction
python -m evaluation.evaluate_decisions
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_temporal
python -m evaluation.evaluate_baselines
python -m evaluation.evaluate_challenge
```

### Performance Benchmarking

```bash
python -m benchmarks.benchmark_models
python -m benchmarks.benchmark_retrieval
python -m benchmarks.benchmark_temporal
python -m benchmarks.benchmark_dependencies
python -m benchmarks.benchmark_ollama
```

### Report Generation

```bash
python -m benchmarks.generate_report
python -m evaluation.generate_charts
python -m evaluation.generate_report
```

Preserve the archived pre-improvement
results before reproducing experiments.

Avoid overwriting recorded submission
results without maintaining a backup.

Use isolated evaluation databases and
avoid running experiments concurrently
with important application workloads.

Repeated measurements may differ
because of system workload, model
behavior and software versions.

---

## 21. Threats to Experimental Validity

### Dataset Size

The datasets contain relatively few
evaluation examples.

### Synthetic Data

Synthetic examples may not represent
the full complexity of real-world input.

### Development-Set Evaluation

Some observed failures informed
subsequent implementation improvements.

### Model Generalization

The experiments do not establish
generalization to unseen domains,
languages or sentence structures.

### Confidence Calibration

Neural confidence and stored source
confidence are not independently
calibrated probabilities of truth.

### Benchmark Comparability

Different models and operations may
use different workloads and prompts.

### Hardware Dependence

Latency and resource measurements
depend on the experimental machine.

### Statistical Uncertainty

The experiments do not establish
statistical significance or population-level
performance estimates.

---

## 22. Future Evaluation

Potential extensions include:

- Larger independent datasets.
- Held-out evaluation cases.
- Real-world knowledge management datasets.
- Multilingual extraction evaluation.
- Adversarial contradiction examples.
- More unanswerable retrieval queries.
- Confidence calibration experiments.
- Controlled architecture ablation studies.
- Persistent embedding cache comparisons.
- Multi-user and production workload testing.

---

## 23. Conclusion

The evaluation demonstrates the feasibility
of combining neural AI and deterministic
reasoning for explainable long-term
memory management.

The recorded experiments show improvements
in extraction coverage and unknown-entity
abstention, alongside effective handling
of selected neural contradiction errors.

The results also expose limitations in
standalone neural extraction, semantic
retrieval scalability and dataset coverage.

These findings provide a foundation
for further independent evaluation
and architectural improvement.

---

## 24. Related Documentation

- [Project README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [Technical Architecture](ARCHITECTURE.md)
- [Database Architecture](DATABASE.md)
- [Evaluation Report](../evaluation/results/evaluation_report.md)
- [Performance Report](../benchmarks/results/performance_report.md)
