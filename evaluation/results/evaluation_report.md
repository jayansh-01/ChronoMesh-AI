# ChronoMesh AI

## Experimental Evaluation Report

SpectoV National Hackathon 2026

SNH-AI-03 — MemoryMesh

Generated: 2026-12-06T08:23:46.353834+00:00

## Executive Summary

ChronoMesh AI combines deterministic fact extraction, local language models, semantic retrieval, temporal reasoning and structured memory decisions.

This report summarizes measured results from the project's synthetic evaluation datasets.
| Evaluation | Result |
| --- | --- |
| Deterministic extraction | 85.00% |
| Hybrid extraction | 100.00% |
| Raw NLI accuracy | 80.00% |
| Memory decision accuracy | 100.00% |
| Structural safeguard correction rate | 100.00% |
| Semantic retrieval Hit@1 | 100.00% |
| Temporal exact match | 100.00% |
| Challenge retrieval Hit@1 | 100.00% |
| Challenge abstention accuracy | 100.00% |


## Evaluation Dataset

Dataset version: 0.1
| Category | Count |
| --- | --- |
| Fact Extraction | 20 |
| Contradiction Detection | 15 |
| Memory Decisions | 15 |
| Retrieval Corpus | 12 |
| Retrieval Queries | 12 |


## Fact Extraction Evaluation

| Metric | Deterministic | Hybrid |
| --- | --- | --- |
| Subject Accuracy | 85.00% | 100.00% |
| Predicate Accuracy | 85.00% | 100.00% |
| Object Accuracy | 85.00% | 100.00% |
| Exact Match Accuracy | 85.00% | 100.00% |
| Extraction Coverage | 85.00% | 100.00% |
| Conditional Exact Match Accuracy | 100.00% | 100.00% |

Exact match improvement: +15.00 percentage points.

Evaluation cases: 20.

Confirmation required: 4 cases.

![Figure 1](../figures/01_extraction_accuracy.png)

| Extraction method | Cases |
| --- | --- |
| deterministic | 17 |
| ai | 3 |


![Figure 2](../figures/02_extraction_methods.png)


## Contradiction Detection

| Metric | Result |
| --- | --- |
| Cases | 15 |
| Accuracy | 80.00% |
| Macro precision | 87.50% |
| Macro recall | 80.00% |
| Macro F1 | 78.02% |
| Runtime errors | 0 |

| Relationship | Precision | Recall | F1 | Support |
| --- | --- | --- | --- | --- |
| entailment | 100.00% | 100.00% | 100.00% | 5 |
| contradiction | 62.50% | 100.00% | 76.92% | 5 |
| neutral | 100.00% | 40.00% | 57.14% | 5 |


![Figure 3](../figures/03_nli_confusion.png)


![Figure 4](../figures/04_nli_metrics.png)


## NLI Failure Analysis

| Case | Existing fact | Incoming fact | Expected | Predicted | Confidence |
| --- | --- | --- | --- | --- | --- |
| NL011 | Server Atlas uses Python 3.11. | Server Birch uses Python 3.12. | neutral | contradiction | 98.52% |
| NL013 | Mira lives in Pune. | Mira prefers Java. | neutral | contradiction | 87.05% |
| NL014 | Project Aurora is completed. | Project Beacon is pending. | neutral | contradiction | 99.67% |

High neural confidence does not guarantee a correct classification.

## Memory Decision Engine

| Metric | Result |
| --- | --- |
| Cases | 15 |
| Correct decisions | 15 |
| Incorrect decisions | 0 |
| Accuracy | 100.00% |
| Runtime errors | 0 |

| Action | Support | Correct predictions | Recall |
| --- | --- | --- | --- |
| CREATE | 0 | 0 | Not evaluated |
| MODIFY | 3 | 3 | 100.00% |
| REPLACE | 3 | 3 | 100.00% |
| REJECT | 4 | 4 | 100.00% |
| COEXIST | 5 | 5 | 100.00% |


![Figure 5](../figures/05_decision_confusion.png)


## Structured Reasoning Safeguards

| Metric | Result |
| --- | --- |
| False neural contradictions | 3 |
| Corrected contradictions | 3 |
| Correction rate | 100.00% |

Structured entity, property and context checks prevent unrelated facts from being treated as conflicting knowledge.

![Figure 6](../figures/06_structural_safeguards.png)


## Original Retrieval Baseline

Corpus size: 12.

Queries: 6.

| Method | Hit@1 | Hit@3 | Hit@5 | Precision@5 | MRR@5 | Abstention |
| --- | --- | --- | --- | --- | --- | --- |
| keyword | 100.00% | 100.00% | 100.00% | 20.00% | 1.0000 | N/A |
| semantic | 100.00% | 100.00% | 100.00% | 20.00% | 1.0000 | N/A |
| confidence | 0.00% | 16.67% | 50.00% | 10.00% | 0.1583 | N/A |
| chronomesh | 100.00% | 100.00% | 100.00% | 20.00% | 1.0000 | N/A |


![Figure 7](../figures/07_baseline_comparison.png)


## Challenge Retrieval Benchmark

Corpus size: 24.

Queries: 25.

| Method | Hit@1 | Hit@3 | Hit@5 | Precision@5 | MRR@5 | Abstention |
| --- | --- | --- | --- | --- | --- | --- |
| keyword | 86.96% | 95.65% | 100.00% | 20.00% | 0.9217 | 0.00% |
| semantic | 100.00% | 100.00% | 100.00% | 20.00% | 1.0000 | 50.00% |
| confidence | 13.04% | 30.43% | 43.48% | 8.70% | 0.2333 | 0.00% |
| chronomesh | 100.00% | 100.00% | 100.00% | 20.00% | 1.0000 | 100.00% |


![Figure 8](../figures/08_challenge_comparison.png)


## Unknown Entity Abstention

| Metric | Before | After | Change (pp) |
| --- | --- | --- | --- |
| hit_at_1 | 100.00% | 100.00% | +0.00 |
| hit_at_3 | 100.00% | 100.00% | +0.00 |
| hit_at_5 | 100.00% | 100.00% | +0.00 |
| precision_at_5 | 20.00% | 20.00% | +0.00 |
| recall_at_5 | 100.00% | 100.00% | +0.00 |
| mrr_at_5 | 100.00% | 100.00% | +0.00 |
| abstention_accuracy | 50.00% | 100.00% | +50.00 |

Unanswerable queries: 2.

![Figure 9](../figures/09_abstention_improvement.png)


## Temporal and Contextual Retrieval

| Metric | Result |
| --- | --- |
| Total cases | 6 |
| Correct cases | 6 |
| Exact match | 100.00% |
| Contextual exact match | 100.00% |
| Context leakage | 0 |
| Temporal leakage | 0 |
| Invalid status retrieval | 0 |
| Runtime errors | 0 |


![Figure 10](../figures/10_temporal_correctness.png)


## Performance Benchmark

Detailed latency and scalability measurements are available in the separate performance report.

[Performance Benchmark Report](../../benchmarks/results/performance_report.md)

## Experimental Limitations

- Evaluation datasets are small and synthetic.
- Perfect results do not establish universal accuracy.
- Raw NLI predictions include false contradictions.
- Structural safeguards were evaluated on selected cases.
- Retrieval comparisons must preserve identical conditions.
- The challenge benchmark contains few unanswerable queries.
- Before-and-after results are development-set measurements, not independent held-out validation.
- Model confidence is not a calibrated probability of truth.
- Semantic retrieval may return additional irrelevant memories.
- Local model performance depends on hardware and workload.
- Generalization requires larger independent datasets.

## Future Improvements

- Larger independent evaluation datasets.
- Persistent embedding caching.
- More general entity recognition.
- Improved semantic abstention.
- Additional real-world dependency networks.
- Calibrated source reliability.

## Reproducibility

```bash
python -m evaluation.evaluate_extraction
python -m evaluation.evaluate_contradiction
python -m evaluation.evaluate_decisions
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_temporal
python -m evaluation.evaluate_baselines
python -m evaluation.evaluate_challenge
python -m evaluation.generate_charts
python -m evaluation.generate_report
```

The archived pre-improvement report must be preserved for the before-and-after comparison.
