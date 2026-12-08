# ChronoMesh AI

## Performance Benchmark Report

SpectoV National Hackathon 2026

SNH-AI-03 — MemoryMesh

Generated at: 2026-12-06T08:03:10.669995+00:00

## Executive Summary

| Metric | Result |
| --- | --- |
| Benchmark reports | 5 |
| Recorded runtime errors | 0 |
| Largest semantic retrieval dataset | 1000 |
| Semantic Hit@1 | 100.00% |
| Unknown-entity abstention accuracy | 100.00% |
| Largest temporal dataset | 10000 |
| Correct temporal operations | 1650/1650 |
| Largest dependency graph | 5000 |
| Correct dependency operations | 1800/1800 |
| Standalone LLM extraction accuracy | 80.00% |


## Hardware and Environment

| Property | Value |
| --- | --- |
| Processor | Apple M1 |
| Architecture | arm64 |
| Operating System | Darwin |
| Os Version | 25.6.0 |
| Platform | macOS-26.6.2-arm64-arm-64bit |
| Physical Cpu Cores | 8 |
| Logical Cpu Cores | 8 |
| Total Ram Gib | 8.0 |
| Python Version | 3.12.5 |

Hardware information is taken from the model benchmark report. Available RAM and background workload may differ between benchmark runs.
| Benchmark | Timestamp | Available RAM (GiB) |
| --- | --- | --- |
| models | 2026-12-06T07:33:23.791078+00:00 | 1.49 |
| retrieval | 2026-12-06T07:41:59.258817+00:00 | 1.46 |
| temporal | 2026-12-06T07:45:29.685501+00:00 | 1.2 |
| dependencies | 2026-12-06T07:48:52.110882+00:00 | 1.34 |
| ollama | 2026-12-06T07:53:48.647296+00:00 | 1.36 |


## AI Model Performance

| Model | Device | Load ms | First inference ms | Average ms | Median ms | P95 ms | Operations/sec |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sentence-transformers/all-MiniLM-L6-v2 | mps:0 | 2,595.69 | 683.00 | 38.55 | 9.18 | 12.95 | 25.94 |
| cross-encoder/nli-deberta-v3-small | mps:0 | 3,762.61 | 661.38 | 21.27 | 20.52 | 29.99 | 47.01 |

Each neural model was measured in an isolated Python process with three warm-up and thirty measured inference operations.
| Model | Before import MiB | After loading MiB | Maximum sampled inference RSS MiB |
| --- | --- | --- | --- |
| sentence-transformers/all-MiniLM-L6-v2 | 18.27 | 144.42 | 305.95 |
| cross-encoder/nli-deberta-v3-small | 18.72 | 190.36 | 368.23 |


## Semantic Retrieval Scalability

| Records | Average ms | P95 ms | Hit@1 | Embeddings/query | Database ms |
| --- | --- | --- | --- | --- | --- |
| 10 | 116.68 | 131.27 | 100.00% | 11 | 0.2587 |
| 50 | 645.94 | 674.44 | 100.00% | 51 | 0.4137 |
| 100 | 1,453.35 | 2,167.12 | 100.00% | 101 | 0.4685 |
| 250 | 2,890.28 | 3,064.61 | 100.00% | 251 | 1.0831 |
| 500 | 5,961.77 | 6,483.68 | 100.00% | 501 | 1.9965 |
| 1000 | 12,788.99 | 13,340.91 | 100.00% | 1,001 | 3.4693 |


## Unknown Entity Abstention

| Records | Average ms | P95 ms | Accuracy | Total embedding calls |
| --- | --- | --- | --- | --- |
| 10 | 0.3592 | 0.5387 | 100.00% | 0 |
| 50 | 0.5216 | 0.6985 | 100.00% | 0 |
| 100 | 0.9468 | 2.5907 | 100.00% | 0 |
| 250 | 1.8476 | 3.3637 | 100.00% | 0 |
| 500 | 3.0118 | 5.1820 | 100.00% | 0 |
| 1000 | 7.7479 | 10.2717 | 100.00% | 0 |


## Temporal and Database Performance

| Records | Current ms | Historical ms | Entity ms | History ms | Accuracy |
| --- | --- | --- | --- | --- | --- |
| 100 | 0.1899 | 0.1919 | 0.1229 | 0.1239 | 100.00% |
| 500 | 0.6499 | 0.5488 | 0.2048 | 0.1490 | 100.00% |
| 1000 | 0.8951 | 0.8853 | 0.2886 | 0.2783 | 100.00% |
| 5000 | 5.3381 | 9.0668 | 1.9382 | 0.4250 | 100.00% |
| 10000 | 9.2800 | 7.5414 | 1.6110 | 0.7601 | 100.00% |

Validated operations: 1650/1650.

## Dependency Graph Scalability

| Nodes | Topology | Edges | Build ms | Impact ms | Cycle ms | Register ms | Accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | chain | 9 | 0.412 | 0.305 | 0.363 | 0.881 | 100.00% |
| 10 | star | 9 | 0.304 | 0.264 | 0.246 | 0.718 | 100.00% |
| 100 | chain | 99 | 0.428 | 0.422 | 0.384 | 0.661 | 100.00% |
| 100 | star | 99 | 0.385 | 0.410 | 0.350 | 0.696 | 100.00% |
| 500 | chain | 499 | 1.128 | 1.404 | 1.072 | 1.214 | 100.00% |
| 500 | star | 499 | 1.093 | 1.215 | 0.886 | 1.208 | 100.00% |
| 1000 | chain | 999 | 2.308 | 2.493 | 2.186 | 2.119 | 100.00% |
| 1000 | star | 999 | 2.262 | 2.392 | 1.708 | 2.381 | 100.00% |
| 5000 | chain | 4999 | 20.520 | 27.031 | 11.181 | 9.102 | 100.00% |
| 5000 | star | 4999 | 14.948 | 17.466 | 12.151 | 11.896 | 100.00% |

Validated operations: 1800/1800.

## Local LLM Performance

| Metric | Result |
| --- | --- |
| Model | qwen2.5:1.5b |
| Ollama version | 0.40.21 |
| Cold request latency (ms) | 2,966.73 |
| Cold model loading (ms) | 1,904.15 |
| Warm average latency (ms) | 819.80 |
| Warm P95 latency (ms) | 963.90 |
| Generation tokens/sec | 39.43 |
| Prompt tokens/sec | 1,896.97 |
| Exact match accuracy | 80.00% |
| Valid JSON rate | 100.00% |
| Measured requests | 20 |
| Unique cases | 10 |
| Maximum sampled Python RSS (MiB) | 28.23 |
| Maximum summed Ollama RSS (MiB) | 34.78 |
| Reported model allocation (MiB) | 1,057.20 |
| Reported accelerator allocation (MiB) | 1,057.20 |


## Standalone LLM Failure Analysis

| Case | Input | Expected | Predicted |
| --- | --- | --- | --- |
| OL001 | Python 3.13 is installed on Server Grove. | {"subject": "Server Grove", "predicate": "python version", "object": "3.13"} | {"subject": "Python 3.13", "predicate": "operating system", "object": "Server Grove"} |
| OL010 | Ubuntu is the operating system used by Server Birch. | {"subject": "Server Birch", "predicate": "operating system", "object": "Ubuntu"} | {"subject": "Ubuntu", "predicate": "operating system", "object": "Server Birch"} |
| OL001 | Python 3.13 is installed on Server Grove. | {"subject": "Server Grove", "predicate": "python version", "object": "3.13"} | {"subject": "Python 3.13", "predicate": "operating system", "object": "Server Grove"} |
| OL010 | Ubuntu is the operating system used by Server Birch. | {"subject": "Server Birch", "predicate": "operating system", "object": "Ubuntu"} | {"subject": "Ubuntu", "predicate": "operating system", "object": "Server Birch"} |

This benchmark uses a dedicated structured-output prompt and is not a measurement of the complete hybrid ingestion pipeline.

## Performance Findings

- At 1,000 memory records, semantic retrieval averaged 12788.99 ms.
- Database retrieval at the same size averaged 3.4693 ms.
- Unknown-entity abstention averaged 7.7479 ms.
- The measured semantic search generated an average of 1001 embedding vectors per query.
- Repeated embedding generation is a likely primary retrieval bottleneck.
- Embedding caching and persistent vector storage are potential future optimizations.
- Structured JSON generation does not guarantee correct factual extraction.
- Unknown-entity abstention was 1,650.64 times faster than normal retrieval in this workload.

No retrieval caching improvement is claimed because it has not yet been benchmarked.

## Experimental Limitations

- All performance results are specific to the tested hardware and software.
- Synthetic datasets do not represent all possible real-world workloads.
- Retrieval performance uses five measured queries per dataset size.
- P95 estimates from five measurements should be interpreted cautiously.
- Repeated operations are not independent accuracy evaluation cases.
- The Ollama benchmark contains ten unique cases repeated twice.
- Standalone LLM and hybrid extraction accuracy are not directly comparable without identical evaluation conditions.
- Sampled RSS is not total system or accelerator memory consumption.
- Summed process RSS may double-count shared memory.
- Negative RSS changes do not establish negative model memory requirements.
- Cold model loading measurements do not clear the operating system filesystem cache.
- Dependency tests use synthetic chain and star topologies.
- These experiments do not establish production-scale concurrency guarantees.
- Perfect benchmark correctness does not establish universal AI accuracy.

## Reproducibility

```bash
python -m benchmarks.benchmark_models
python -m benchmarks.benchmark_retrieval
python -m benchmarks.benchmark_temporal
python -m benchmarks.benchmark_dependencies
python -m benchmarks.benchmark_ollama
python -m benchmarks.generate_report
```

## Source Reports

- `model_benchmark_results.json`
- `retrieval_benchmark_results.json`
- `temporal_benchmark_results.json`
- `dependency_benchmark_results.json`
- `ollama_benchmark_results.json`
