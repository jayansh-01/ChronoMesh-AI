
# ChronoMesh AI — Technical Architecture

## 1. System Overview

ChronoMesh AI is a locally deployed intelligent
long-term memory management system that combines
neural AI with deterministic reasoning.

The architecture is designed around the following
principles:

- Knowledge evolves over time.
- New information should not blindly overwrite
  existing knowledge.
- Contradictory information requires verification.
- Information sources and evidence must be preserved.
- Memory decisions should be explainable.
- Related knowledge may be affected by changes.
- Neural model predictions require structured safeguards.

The application separates presentation, reasoning,
AI inference, persistence and experimental evaluation.

---

## 2. High-Level Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit Frontend]
    B --> C[Application Services]

    C --> D[Hybrid Extraction]
    C --> E[Memory Retrieval]
    C --> F[Knowledge Analysis]

    D --> G[Deterministic Extraction]
    D --> H[Local Qwen LLM]

    G --> I[Validation and Confirmation]
    H --> I

    I --> J[Memory Engine]

    K[NLI Model] --> J
    L[Source Reliability] --> J

    J --> M[Conflict Resolver]
    M --> N[Decision Engine]

    N --> O[(SQLite Database)]

    O --> E
    O --> F

    E --> P[Semantic Embeddings]
    E --> Q[Temporal Filtering]

    F --> R[Knowledge Graph]
    F --> S[Dependency Analysis]
    F --> T[Provenance]

    E --> B
    F --> B
```

---

## 3. Architectural Layers

### 3.1 Presentation Layer

Location: frontend/

Technology: Streamlit

Responsibilities:

- Accept user input.
- Display extracted facts.
- Request confirmation when required.
- Present memory search results.
- Visualize knowledge relationships.
- Display historical knowledge.
- Investigate conflicts.
- Display dependency impact.
- Present provenance and decision explanations.

Principal modules:

| File | Responsibility |
|---|---|
| dashboard.py | System statistics |
| memory_input.py | Memory ingestion |
| memory_search.py | Search interface |
| knowledge_graph.py | Graph visualization |
| memory_timeline.py | Historical knowledge |
| provenance.py | Evidence and audit history |
| conflict_center.py | Conflict investigation |
| dependency_analysis.py | Dependency management |

The frontend delegates core memory operations
to the underlying application modules.

### 3.2 Intelligence Layer

Location: core/

Responsibilities:

- Fact extraction.
- Semantic validation.
- Natural language inference.
- Memory decisions.
- Conflict resolution.
- Source reliability.
- Semantic retrieval.
- Temporal reasoning.
- Dependency analysis.

### 3.3 Persistence Layer

Location: backend/

Technology: SQLite

Responsibilities:

- Persistent memory storage.
- Evidence records.
- Decision events.
- Dependency relationships.
- Database integrity.
- Transaction management.

### 3.4 Evaluation Layer

Locations:

- datasets/
- evaluation/
- benchmarks/
- tests/

Responsibilities:

- Accuracy measurement.
- Baseline comparison.
- Failure analysis.
- Regression testing.
- Performance benchmarking.
- Scalability measurement.
- Report and chart generation.

---

## 4. Structured Memory Representation

Natural language information is represented using
structured facts.

Example:

Server A uses Python 3.12.

Conceptual representation:

```json
{
    "subject": "Server A",
    "predicate": "python version",
    "object": "3.12",
    "context": "general",
    "source": "Deployment log",
    "confidence": 0.95,
    "valid_from": "2026-12-05",
    "valid_to": null,
    "status": "active"
}
```

### Components

| Component | Meaning |
|---|---|
| Subject | Entity being described |
| Predicate | Property or relationship |
| Object | Associated value |
| Context | Environment or knowledge scope |
| Source | Origin of information |
| Confidence | Recorded confidence score |
| Valid from | Beginning of validity |
| Valid to | End of validity |
| Status | Current recorded memory state |

Memory records also preserve identifiers,
natural language content and creation information.

The structured representation allows the system
to compare facts beyond surface-level text similarity.

---

## 5. Hybrid Fact Extraction

Principal modules:

- core/fact_extractor.py
- core/ai_fact_extractor.py
- core/ollama_extractor.py
- core/hybrid_extractor.py
- core/semantic_validator.py

### 5.1 Deterministic Extraction

Deterministic extraction handles supported sentence
patterns using programmed rules.

Advantages:

- Predictable behavior.
- Low processing overhead.
- No language model generation required.
- Easier validation.

Limitations:

- Restricted language pattern coverage.
- Difficulty handling unfamiliar sentence structures.

### 5.2 AI-Assisted Extraction

Model:

Qwen2.5-1.5B

Runtime:

Ollama

The local language model assists with extracting
structured facts from natural language.

Expected information includes:

- Subject.
- Predicate.
- Object.

The generated output must be interpreted and validated
before becoming accepted memory.

### 5.3 Semantic Validation

Semantic validation evaluates whether an extracted
candidate is supported by the original input.

The architecture does not assume that valid JSON
necessarily contains a correct factual representation.

### 5.4 Human Confirmation

Selected candidates require explicit user confirmation.

Examples include:

- AI-assisted extractions.
- Candidates requiring additional validation.
- Explicit knowledge updates.

Unconfirmed candidates are not immediately stored
as accepted knowledge.

### Extraction Workflow

```mermaid
flowchart TD
    A[Natural Language Input] --> B[Hybrid Extractor]
    B --> C[Deterministic Extraction]

    C --> D{Supported Extraction?}

    D -->|Yes| E[Candidate Fact]
    D -->|AI Assistance Required| F[Local Qwen Model]

    F --> G[AI Candidate Validation]
    G --> E

    E --> H{Extraction Successful?}

    H -->|No| I[Reject Extraction]
    H -->|Yes| J{Confirmation Required?}

    J -->|Yes| K[User Review]
    J -->|No| L[Memory Engine]

    K -->|Confirmed| L
    K -->|Cancelled| M[Discard Candidate]
```

---

## 6. Confirmation and Session Isolation

Principal module:

core/ai_ingestion.py

The confirmation mechanism uses temporary
in-memory records and session ownership.

Each pending candidate contains:

- Extracted fact.
- Information source.
- Source confidence.
- Session identifier.
- Expiration time.

Confirmation tokens are generated using Python's
secrets.token_urlsafe function.

The confirmation timeout is 600 seconds.

### Confirmation Properties

- Tokens are associated with their originating session.
- Expired confirmation requests are removed.
- Successfully consumed tokens cannot be reused.
- Confirmation processes the reviewed candidate
  without performing another AI extraction.
- Cancellation discards the pending candidate.
- Locking protects token consumption from concurrent access.

Pending confirmation requests are not durable
database records.

They may be lost when the application process restarts.

Session ownership protects the confirmation workflow.
It is not a complete authentication or authorization system.

---

## 7. Natural Language Inference

Principal module:

core/contradiction.py

Model:

cross-encoder/nli-deberta-v3-small

Natural Language Inference classifies the relationship
between two statements.

Supported relationship labels:

### Entailment

The incoming statement is consistent with or
supported by the existing statement.

Example:

Existing: Server A uses Python 3.12.

Incoming: Server A runs Python 3.12.

### Contradiction

The incoming statement conflicts with the
existing statement.

Example:

Existing: Server A uses Python 3.12.

Incoming: Server A does not use Python 3.12.

### Neutral

The statements do not establish entailment
or contradiction.

Example:

Existing: Server A uses Python 3.12.

Incoming: Server B has 32 GB RAM.

### NLI Output

The model returns:

- Predicted relationship.
- Prediction confidence.
- Class probabilities.

The output is used as evidence by the decision engine.
It is not independently authoritative.

### Observed Limitation

The raw NLI model achieved 80% accuracy on the
15-case synthetic evaluation dataset.

Three neutral examples were incorrectly classified
as contradictions.

Structured reasoning correctly handled those three
selected failure cases.

---

## 8. Memory Decision Engine

Principal module:

core/decision_engine.py

The decision engine evaluates incoming knowledge
against an existing structured memory.

It considers:

- Subject.
- Predicate.
- Object.
- Context.
- Validity date.
- Source confidence.
- Explicit update indication.
- NLI relationship.
- NLI confidence.

### 8.1 Structured Comparison

The engine compares normalized structured fields.

Different entities, properties or contexts can
represent independent knowledge.

Certain properties are treated as single-valued
within the same context.

Examples include:

- Python version.
- RAM capacity.
- Operating system.
- Residence.
- Database version.
- Preferred language.
- Project status.

These are application-specific modeling assumptions.

### 8.2 Decision Actions

| Action | Purpose |
|---|---|
| CREATE | Establish a new independent memory |
| MODIFY | Reinforce an existing fact |
| REPLACE | Supersede outdated knowledge |
| COEXIST | Preserve independent information |
| REJECT | Prevent disputed knowledge from becoming active |

CREATE is selected when no relevant existing
memory requires comparison.

### 8.3 Replacement Policy

For a conflicting update to replace existing
knowledge, the decision engine requires:

- Explicit update indication.
- New source confidence of at least 0.80.
- New source confidence not lower than the
  existing confidence.
- Appropriate temporal ordering.

A same-day replacement additionally requires
a structured conflict and strictly higher
new source confidence.

These thresholds are configured decision rules,
not calibrated probabilities of factual truth.

### Decision Workflow

```mermaid
flowchart TD
    A[Existing and Incoming Memory] --> B{Same Entity, Property and Context?}

    B -->|No| C[COEXIST]
    B -->|Yes| D{Incoming Information Older?}

    D -->|Yes| C
    D -->|No| E{Confirmed Conflict?}

    E -->|Yes| F{Trusted Update Policy Satisfied?}

    F -->|Yes| G[REPLACE]
    F -->|No| H[REJECT]

    E -->|No| I{Same Object?}

    I -->|Yes| J[MODIFY]
    I -->|No| C
```

---

## 9. Multiple-Memory Conflict Resolution

Principal module:

core/conflict_resolver.py

Incoming information may relate to multiple
existing memory records.

The conflict resolver evaluates each relevant
memory independently.

It records:

- Memory identifier.
- Existing content.
- Source.
- Confidence.
- Individual decision.
- Decision explanation.

### Aggregation Policy

| Individual evaluations | Final action |
|---|---|
| No relevant memories | CREATE |
| All REPLACE | REPLACE |
| All MODIFY | MODIFY |
| All COEXIST | COEXIST |
| Any REJECT | REJECT |
| Mixed incompatible decisions | REJECT |

Mixed decisions require additional verification.

This conservative policy prevents partial replacement
when the combined knowledge state remains uncertain.

---

## 10. Memory Lifecycle Management

Principal module:

core/memory_engine.py

The memory engine coordinates structured knowledge
processing and persistence.

Its responsibilities include:

- Finding relevant existing memories.
- Invoking conflict resolution.
- Applying the final memory decision.
- Preserving historical knowledge.
- Recording evidence.
- Recording decision events.
- Identifying dependency impact when relevant.

### Lifecycle Example

Initial accepted memory:

Server A uses Python 3.12.

A trusted update establishes:

Server A migrated to Python 3.13.

The previous memory becomes historical while
the new accepted memory becomes active.

The system preserves the decision history
and evidence associated with the change.

```mermaid
flowchart LR
    A[Incoming Fact] --> B[Decision Evaluation]

    B -->|CREATE| C[Active Memory]

    B -->|MODIFY| D[Reinforced Memory]

    B -->|REPLACE| E[Historical Memory]
    B -->|REPLACE| F[New Active Memory]

    B -->|COEXIST| G[Independent Knowledge]

    B -->|REJECT| H[Disputed Information]
```

---

## 11. Source Reliability

Principal module:

core/source_reliability.py

Source reliability provides a structured way
to calculate information confidence.

The calculation can consider:

- Source category.
- Verification status.
- Previously correct claims.
- Previously incorrect claims.

The resulting confidence is supplied to
the memory ingestion and decision process.

Confidence is an application-defined score.

It should not be interpreted as an independently
measured probability that a fact is true.

---

## 12. Provenance and Explainability

Principal module:

core/provenance.py

Provenance records the origin and supporting
history of stored information.

The architecture distinguishes evidence
from memory decision events.

### Evidence Categories

- Original.
- Supporting.
- Conflicting.
- Replacement.
- Coexisting.

### Decision History

Recorded decisions allow the system to explain:

- Which existing memory was evaluated.
- Which resulting memory was recorded.
- What action was selected.
- Why the action was selected.
- When the decision occurred.

Provenance improves transparency and permits
investigation of earlier knowledge decisions.

It does not automatically establish that
an information source is trustworthy.

---

## 13. Semantic Embeddings

Principal module:

core/embeddings.py

Model:

sentence-transformers/all-MiniLM-L6-v2

Text is converted into numerical embedding vectors.

The model generates 384-dimensional sentence
representations.

Semantically related statements generally produce
vectors with greater similarity.

### Cosine Similarity

The similarity between vectors A and B is:

similarity(A, B) = dot(A, B) / (norm(A) * norm(B))

Cosine similarity measures directional similarity
between embedding vectors.

It does not independently verify factual correctness.

---

## 14. Semantic Memory Retrieval

Principal module:

core/retrieval.py

The retrieval pipeline combines:

- Temporal validity filtering.
- Context filtering.
- Optional subject and predicate filtering.
- Entity identification.
- Unknown-entity handling.
- Semantic similarity.
- Stored confidence.
- Ranked retrieval.

### Entity-Aware Ranking

When known entities are explicitly identified,
the ranking score is:

score = 0.60 * similarity
      + 0.20 * confidence
      + 0.20 * entity_match

Entity match contributes either zero or one.

### Ordinary Semantic Ranking

When entity-aware ranking is not activated:

score = 0.80 * similarity
      + 0.20 * confidence

The ranking weights are application-defined.

### Similarity Threshold

The default minimum semantic similarity is 0.30.

Candidate memories below the threshold are excluded.

### Unknown-Entity Abstention

Recognized queries referring to unavailable entities
can return an empty result rather than unrelated
semantic matches.

This protection is limited to the entity patterns
supported by the current implementation.

### Retrieval Workflow

```mermaid
flowchart TD
    A[User Query] --> B[Retrieve Temporally Valid Candidates]

    B --> C[Entity Identification]
    C --> D{Recognized Entity Available?}

    D -->|Recognized but Unavailable| E[Empty Result]

    D -->|Continue Search| F[Query Embedding]

    F --> G[Candidate Embeddings]
    G --> H[Cosine Similarity]
    H --> I[Similarity Threshold]
    I --> J[Hybrid Ranking]
    J --> K[Top-K Memories]
```

### Computational Complexity

Let:

- N = number of candidate memories.
- D = embedding dimension.
- E = cost of generating one embedding.

Without cached candidate embeddings,
semantic retrieval requires approximately
N candidate embedding operations and
one query embedding operation.

Similarity calculation requires O(N * D).

Sorting candidates requires O(N log N).

The dominant measured bottleneck is repeated
neural embedding generation.

Persistent vector storage and embedding caching
are potential future optimizations.

---

## 15. Temporal Reasoning

Principal module:

core/temporal.py

Temporal reasoning allows retrieval according to
the date on which information was valid.

Each accepted memory has a validity interval.

The interval follows:

valid_from <= target_date < valid_to

An open-ended validity interval has no
valid_to date.

The retrieval query considers active and
historical records whose validity intervals
contain the requested date.

Conflicting or rejected records are excluded
from ordinary valid-memory retrieval.

### Example

Python 3.12:

Valid from: October 1, 2026

Valid to: November 1, 2026

Python 3.13:

Valid from: November 1, 2026

Valid to: Open-ended

A query for October 15 retrieves Python 3.12.

A query for November 1 retrieves Python 3.13.

These dates are illustrative.

### Current Limitation

Temporal validity uses date-level granularity.

Multiple transitions within a single day
are not represented as separate intraday
validity intervals.

---

## 16. Knowledge Graph

Principal modules:

- core/knowledge_graph.py
- frontend/knowledge_graph.py

Technology:

NetworkX and graph visualization components.

Knowledge graphs represent structured relationships
between entities and associated values.

Example:

```mermaid
graph LR
    A[Server A] -->|Python version| B[3.13]
    A -->|RAM capacity| C[32 GB]
    A -->|Operating system| D[Ubuntu]
```

The graph enables users to inspect stored
knowledge relationships visually.

The example is illustrative and does not
represent a specific database snapshot.

---

## 17. Dependency Analysis

Principal module:

core/dependency_engine.py

Technology:

NetworkX directed graphs.

Dependency relationships are explicitly registered
between memory records.

An edge follows the direction:

Dependent memory -> Required memory

Example:

```mermaid
graph TD
    A[Reporting Service] -->|DEPENDS_ON| B[Application Backend]
    B -->|DEPENDS_ON| C[Python Environment]
```

If the Python environment changes, both the
application backend and reporting service
may require review.

### Direct Dependents

Memories immediately dependent on the changed
memory.

### Indirect Dependents

Memories affected through one or more
intermediate dependency relationships.

### Impact Analysis

The engine identifies:

- Changed memory identifier.
- Direct dependent memories.
- Indirect dependent memories.
- Total potentially affected memories.
- Whether review is required.

Dependency impact identifies potentially affected
knowledge. It does not prove that those memories
have become false.

### Circular Dependency Prevention

Before adding a dependency, the engine checks
whether the new edge would create a directed cycle.

Self-dependencies and duplicate relationships
are also rejected.

Dependency registration includes concurrency
hardening to protect graph consistency.

### Computational Complexity

Let V represent the number of graph vertices
and E represent dependency edges.

Building the dependency graph requires O(V + E).

Reachability and impact traversal require
O(V + E) in the worst case, excluding database
access and output sorting.

### Measured Scalability

The dependency benchmark completed:

- 10 graph experiments.
- 1,800 measured operations.
- Graphs containing up to 5,000 nodes.
- Zero incorrect measured operations.

These experiments used synthetic chain
and star graph topologies.

---

## 18. Persistence Architecture

The application uses SQLite to store knowledge
and related audit information.

Principal logical tables:

| Table | Responsibility |
|---|---|
| memories | Structured and temporal knowledge |
| memory_evidence | Information sources and evidence |
| memory_events | Decision history |
| memory_dependencies | Explicit dependency relationships |

Database identifiers connect evidence,
decisions and dependencies to memory records.

The exact physical database schema is documented
separately.

---

## 19. Concurrency and Reliability

The reliability architecture includes:

- Database integrity verification.
- Foreign key validation.
- Transaction management.
- Dependency concurrency testing.
- Confirmation token locking.
- Session ownership validation.
- Backup and reopening tests.
- Regression testing.

The verified development checkpoint contains
1,074 passing automated tests.

This demonstrates successful execution of the
existing test suite, not proof that the system
is free from every possible defect.

Production-scale concurrency guarantees
have not been established.

---

## 20. AI Model Responsibilities

| Model | Responsibility |
|---|---|
| Qwen2.5-1.5B | Structured fact extraction assistance |
| all-MiniLM-L6-v2 | Semantic similarity |
| nli-deberta-v3-small | Natural language inference |

The models perform separate specialized tasks.

The decision engine combines model outputs
with structured rules instead of delegating
the complete memory lifecycle to one LLM.

---

## 21. Experimental Validation

Measured development evaluation results:

| Evaluation | Result |
|---|---:|
| Deterministic extraction | 85% |
| Hybrid extraction | 100% |
| Raw NLI classification | 80% |
| Memory decision accuracy | 100% |
| Selected safeguard correction | 100% |
| Challenge answerable-query Hit@1 | 100% |
| Temporal retrieval | 100% |
| Challenge abstention before improvement | 50% |
| Challenge abstention after improvement | 100% |

These results originate from small synthetic
development evaluation datasets.

They must not be interpreted as universal
accuracy or independent held-out validation.

Standalone Qwen extraction achieved 80%
exact-match accuracy on its separate benchmark.

The standalone and hybrid measurements use
different prompts and datasets.

---

## 22. Security and Privacy Boundaries

ChronoMesh AI runs locally and stores knowledge
in a local SQLite database.

Local deployment reduces dependence on
remote language model services.

However, the current architecture does not
establish production-grade:

- User authentication.
- Multi-user authorization.
- Database encryption.
- Tenant isolation.
- Network security.
- Comprehensive adversarial input protection.

The application should not be exposed publicly
without additional security measures.

---

## 23. Architectural Trade-offs

| Design choice | Benefit | Limitation |
|---|---|---|
| SQLite | Simple local persistence | Limited distributed scalability |
| Local LLM | Local inference | Hardware-dependent performance |
| Deterministic extraction | Predictability | Restricted language coverage |
| NLI model | Semantic relationship detection | False contradictions |
| Structured safeguards | Controlled memory decisions | Domain-specific rules |
| Human confirmation | Additional verification | User interaction required |
| Uncached embeddings | Simple implementation | Increased retrieval latency |
| Explicit dependencies | Explainable relationships | Manual registration |
| Date-based validity | Simple temporal reasoning | No intraday validity resolution |

---

## 24. Future Architecture Improvements

Potential extensions include:

- Persistent embedding caching.
- Vector indexing.
- Approximate nearest-neighbor retrieval.
- More general named entity recognition.
- Improved multilingual extraction.
- Confidence calibration.
- Fine-grained temporal validity.
- Automated dependency discovery.
- API-based integration.
- Authentication and access control.
- Larger independent evaluation datasets.

---

## 25. Related Documentation

- [Project README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [Evaluation Report](../evaluation/results/evaluation_report.md)
- [Performance Report](../benchmarks/results/performance_report.md)

---

## 26. Conclusion

ChronoMesh AI demonstrates a hybrid architecture
for managing evolving knowledge.

Neural models assist with understanding and
retrieving information, while deterministic
logic controls memory decisions.

Temporal reasoning preserves historical knowledge,
provenance enables investigation, and dependency
analysis identifies potentially affected information.

The architecture provides a tested foundation
for explainable long-term memory management.
