
# ChronoMesh AI — Database Architecture

## 1. Introduction

ChronoMesh AI uses SQLite as its persistent
storage engine.

The database is designed to preserve structured
knowledge, historical information, evidence,
decision history and dependency relationships.

Unlike a conventional storage system that simply
overwrites information, ChronoMesh AI maintains
the lifecycle and traceability of knowledge.

---

## 2. Database Technology

| Component | Configuration |
|---|---|
| Database engine | SQLite |
| Verified SQLite version | 3.45.3 |
| Principal tables | 4 |
| Total table columns | 31 |
| Foreign key relationships | 5 |
| Explicit indexes | 2 |
| Automatic unique indexes | 1 |
| Storage model | Relational |
| Deployment | Local |

The database schema was extracted directly from
the development database.

---

## 3. Database Design Objectives

The database supports:

- Persistent structured knowledge.
- Temporal validity.
- Historical memory preservation.
- Context-aware information storage.
- Source confidence.
- Supporting evidence.
- Contradictory information.
- Explainable memory decisions.
- Dependency relationships.
- Referential integrity.

---

## 4. Entity-Relationship Diagram

```mermaid
erDiagram

    memories ||--o{ memory_evidence : "has evidence"

    memories o|--o{ memory_events : "previous memory"

    memories ||--o{ memory_events : "resulting memory"

    memories ||--o{ memory_dependencies : "dependent memory"

    memories ||--o{ memory_dependencies : "required memory"

    memories {
        INTEGER id PK
        TEXT subject
        TEXT predicate
        TEXT object
        TEXT content
        TEXT source
        REAL confidence
        TEXT context
        TEXT valid_from
        TEXT valid_to
        TEXT status
        TEXT created_at
    }

    memory_evidence {
        INTEGER id PK
        INTEGER memory_id FK
        TEXT source
        TEXT evidence
        REAL confidence
        TEXT evidence_type
        TEXT valid_from
        TEXT created_at
    }

    memory_events {
        INTEGER id PK
        INTEGER old_memory_id FK
        INTEGER new_memory_id FK
        TEXT action
        TEXT reason
        TEXT created_at
    }

    memory_dependencies {
        INTEGER id PK
        INTEGER dependent_memory_id FK
        INTEGER required_memory_id FK
        TEXT reason
        TEXT created_at
    }
```

---

## 5. Table: memories

The memories table is the central knowledge
storage table.

It stores structured facts together with their
natural language representation, source,
confidence, context and temporal validity.

### 5.1 Column Definitions

| Column | Type | Constraint / Default | Purpose |
|---|---|---|---|
| id | INTEGER | Primary key, AUTOINCREMENT | Unique memory identifier |
| subject | TEXT | NOT NULL | Entity being described |
| predicate | TEXT | NOT NULL | Property or relationship |
| object | TEXT | NOT NULL | Associated value |
| content | TEXT | NOT NULL | Natural language statement |
| source | TEXT | NOT NULL | Information source |
| confidence | REAL | DEFAULT 0.5, CHECK 0–1 | Stored confidence |
| context | TEXT | DEFAULT 'general' | Knowledge scope |
| valid_from | TEXT | NOT NULL | Beginning of validity |
| valid_to | TEXT | Nullable | End of validity |
| status | TEXT | DEFAULT 'active', CHECK | Memory state |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | Record creation time |

### 5.2 Actual SQL Definition

```sql
CREATE TABLE memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    subject TEXT NOT NULL,

    predicate TEXT NOT NULL,

    object TEXT NOT NULL,

    content TEXT NOT NULL,

    source TEXT NOT NULL,

    confidence REAL DEFAULT 0.5
        CHECK(confidence BETWEEN 0 AND 1),

    context TEXT DEFAULT 'general',

    valid_from TEXT NOT NULL,

    valid_to TEXT,

    status TEXT DEFAULT 'active'
        CHECK(status IN (
            'active',
            'historical',
            'conflicting',
            'rejected'
        )),

    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

### 5.3 Memory Status

| Status | Meaning |
|---|---|
| active | Accepted memory, subject to temporal validity |
| historical | Previously accepted knowledge |
| conflicting | Recorded information requiring verification |
| rejected | Information not accepted as valid knowledge |

Memory status and temporal validity are distinct.

An active record may have a future validity date.
Therefore, current retrieval must also evaluate
the validity interval.

### 5.4 Confidence

Confidence is represented using a numerical
value between zero and one.

The default confidence is 0.5.

Confidence represents an application-defined
score rather than a calibrated probability
that a statement is objectively true.

The database CHECK constraint rejects values
outside the permitted range.

However, the confidence column does not have
a NOT NULL constraint.

Application-level validation is therefore
important for preventing invalid or missing
confidence values.

---

## 6. Table: memory_evidence

The memory_evidence table maintains information
that supports, challenges or explains a memory.

A single memory may have multiple evidence
records.

Evidence preservation allows the application
to investigate how knowledge was established
and subsequently reinforced or disputed.

### 6.1 Column Definitions

| Column | Type | Constraint / Default | Purpose |
|---|---|---|---|
| id | INTEGER | Primary key, AUTOINCREMENT | Evidence identifier |
| memory_id | INTEGER | NOT NULL, Foreign key | Associated memory |
| source | TEXT | NOT NULL | Evidence source |
| evidence | TEXT | NOT NULL | Evidence statement |
| confidence | REAL | NOT NULL, CHECK 0–1 | Evidence confidence |
| evidence_type | TEXT | NOT NULL, CHECK | Evidence classification |
| valid_from | TEXT | NOT NULL | Evidence validity date |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | Evidence creation time |

### 6.2 Actual SQL Definition

```sql
CREATE TABLE memory_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    memory_id INTEGER NOT NULL,

    source TEXT NOT NULL,

    evidence TEXT NOT NULL,

    confidence REAL NOT NULL
        CHECK(confidence BETWEEN 0 AND 1),

    evidence_type TEXT NOT NULL
        CHECK(evidence_type IN (
            'original',
            'supporting',
            'conflicting',
            'replacement',
            'coexisting'
        )),

    valid_from TEXT NOT NULL,

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(memory_id)
        REFERENCES memories(id)
);
```

### 6.3 Evidence Classification

| Evidence type | Purpose |
|---|---|
| original | Initial evidence associated with a memory |
| supporting | Information reinforcing existing knowledge |
| conflicting | Evidence associated with disputed information |
| replacement | Evidence supporting replacement knowledge |
| coexisting | Evidence supporting independently valid knowledge |

Evidence confidence and stored memory confidence
are separate fields.

They must not automatically be interpreted
as identical values.

### 6.4 Relationship

One memory can have zero or multiple evidence
records.

Every evidence record must reference an
existing memory when foreign key enforcement
is enabled.

---

## 7. Table: memory_events

The memory_events table records decisions
made during the memory lifecycle.

It provides an audit history of how incoming
information affected stored knowledge.

### 7.1 Column Definitions

| Column | Type | Constraint / Default | Purpose |
|---|---|---|---|
| id | INTEGER | Primary key, AUTOINCREMENT | Decision event identifier |
| old_memory_id | INTEGER | Nullable, Foreign key | Previous memory |
| new_memory_id | INTEGER | NOT NULL, Foreign key | Resulting memory |
| action | TEXT | NOT NULL | Recorded memory decision |
| reason | TEXT | NOT NULL | Decision explanation |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | Decision timestamp |

### 7.2 Actual SQL Definition

```sql
CREATE TABLE memory_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    old_memory_id INTEGER,

    new_memory_id INTEGER NOT NULL,

    action TEXT NOT NULL,

    reason TEXT NOT NULL,

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(old_memory_id)
        REFERENCES memories(id),

    FOREIGN KEY(new_memory_id)
        REFERENCES memories(id)
);
```

### 7.3 Supported Application Actions

| Action | Meaning |
|---|---|
| CREATE | Create new knowledge |
| MODIFY | Reinforce existing knowledge |
| REPLACE | Supersede existing knowledge |
| COEXIST | Preserve independent knowledge |
| REJECT | Record a disputed incoming claim |

The action field is required but does not have
a database-level CHECK constraint restricting
its permitted values.

Supported actions are controlled by the
application's decision and conflict-resolution
logic.

### 7.4 Previous and Resulting Memories

The previous memory identifier is nullable.

This allows CREATE events to exist without
a previous memory.

The resulting memory identifier is mandatory.

A MODIFY event may reference the same memory
as both the previous and resulting memory.

A REJECT event can reference a recorded disputed
claim without accepting that claim as current
knowledge.

### 7.5 Explainability

Each event contains a textual reason.

This allows the system to explain why a
decision was made rather than exposing
only the final memory state.

---

## 8. Table: memory_dependencies

The memory_dependencies table stores explicit
relationships between memory records.

It supports change-impact analysis and
dependency graph construction.

### 8.1 Column Definitions

| Column | Type | Constraint / Default | Purpose |
|---|---|---|---|
| id | INTEGER | Primary key, AUTOINCREMENT | Dependency identifier |
| dependent_memory_id | INTEGER | NOT NULL, Foreign key | Memory requiring another memory |
| required_memory_id | INTEGER | NOT NULL, Foreign key | Required memory |
| reason | TEXT | NOT NULL | Dependency explanation |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | Registration timestamp |

### 8.2 Actual SQL Definition

```sql
CREATE TABLE memory_dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    dependent_memory_id INTEGER NOT NULL,

    required_memory_id INTEGER NOT NULL,

    reason TEXT NOT NULL,

    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(dependent_memory_id)
        REFERENCES memories(id),

    FOREIGN KEY(required_memory_id)
        REFERENCES memories(id),

    UNIQUE(
        dependent_memory_id,
        required_memory_id
    ),

    CHECK(
        dependent_memory_id != required_memory_id
    )
);
```

### 8.3 Dependency Direction

The dependency relationship follows:

Dependent memory -> Required memory

For example:

```mermaid
graph TD
    A[Reporting Service] -->|DEPENDS_ON| B[Application Backend]
    B -->|DEPENDS_ON| C[Python Environment]
```

When the Python environment changes,
both the application backend and reporting
service may require review.

### 8.4 Duplicate Prevention

The UNIQUE constraint prevents registration
of the same directed dependency pair
more than once.

### 8.5 Self-Dependency Prevention

The CHECK constraint prevents a memory
from depending on itself.

### 8.6 Circular Dependency Prevention

The database constraint prevents direct
self-dependencies but does not prevent
multi-node dependency cycles.

For example:

A depends on B.

B depends on C.

C depends on A.

Such circular relationships are prevented
by the application-level dependency engine
using graph reachability checks.

---

## 9. Foreign Key Relationships

The schema contains five foreign key
references.

| Referencing table | Foreign key | Referenced column |
|---|---|---|
| memory_evidence | memory_id | memories.id |
| memory_events | old_memory_id | memories.id |
| memory_events | new_memory_id | memories.id |
| memory_dependencies | dependent_memory_id | memories.id |
| memory_dependencies | required_memory_id | memories.id |

All five references use NO ACTION for
ON UPDATE and ON DELETE.

The schema does not define automatic
cascading deletion.

Consequently, deletion of referenced
memory records may fail when foreign
key enforcement is enabled.

This behavior helps protect evidence,
decision history and dependency relationships.

SQLite foreign key enforcement must be
enabled on individual database connections.

```sql
PRAGMA foreign_keys = ON;
```

The existence of foreign key definitions
does not independently prove that every
application connection enables enforcement.

---

## 10. Database Indexes

The verified database contains two explicitly
created indexes and one automatically created
unique index.

### 10.1 Memory Lookup Index

```sql
CREATE INDEX idx_memory_lookup
ON memories(subject, predicate, status);
```

Indexed columns, in order:

1. subject
2. predicate
3. status

Purpose:

- Improve structured memory lookup.
- Support relevant-memory identification.
- Assist queries filtering by indexed fields.

The effectiveness of this index depends
on the query structure and collation.

### 10.2 Evidence Lookup Index

```sql
CREATE INDEX idx_evidence_memory
ON memory_evidence(memory_id);
```

Purpose:

- Retrieve evidence associated with a memory.
- Support provenance investigation.
- Improve memory-to-evidence lookups.

### 10.3 Automatic Dependency Index

Index name:

sqlite_autoindex_memory_dependencies_1

Indexed columns:

- dependent_memory_id
- required_memory_id

SQLite creates this index automatically
to enforce the composite UNIQUE constraint.

### 10.4 Index Summary

| Index | Table | Unique |
|---|---|---|
| idx_memory_lookup | memories | No |
| idx_evidence_memory | memory_evidence | No |
| sqlite_autoindex_memory_dependencies_1 | memory_dependencies | Yes |

The memory_events table does not have
an additional explicitly defined index
in the exported schema.

---

## 11. Temporal Memory Representation

The memories table stores:

- valid_from
- valid_to
- status

The application uses these fields to
represent knowledge validity intervals.

The interval is interpreted as:

valid_from <= target_date < valid_to

An open-ended interval has a NULL
valid_to value.

### 11.1 Illustrative Historical Transition

Initial fact:

Server A uses Python 3.12.

Updated fact:

Server A migrated to Python 3.13.

Example stored records:

| ID | Subject | Predicate | Object | Valid from | Valid to | Status |
|---|---|---|---|---|---|---|
| 101 | Server A | python version | 3.12 | 2026-10-01 | 2026-11-01 | historical |
| 102 | Server A | python version | 3.13 | 2026-11-01 | NULL | active |

A query for October 15 retrieves
Python 3.12.

A query for November 1 retrieves
Python 3.13.

These records are illustrative and are
not extracted production database rows.

### 11.2 Temporal Constraints

The validity fields use TEXT storage.

The application validates and normalizes
dates to ISO-style date representations.

The exported SQL schema does not directly
enforce date formatting or require valid_to
to be later than valid_from.

Temporal consistency therefore depends
partly on application-level validation.

---

## 12. Example SQL Queries

These examples demonstrate read-only
database operations.

### 12.1 Retrieve Valid Knowledge

```sql
SELECT *
FROM memories
WHERE status IN ('active', 'historical')
AND valid_from <= date('now')
AND (
    valid_to IS NULL
    OR valid_to > date('now')
);
```

SQLite date('now') uses UTC.

The application may instead supply its
normalized target date.

### 12.2 Retrieve Historical Knowledge

```sql
SELECT *
FROM memories
WHERE subject = 'Server A' COLLATE NOCASE
AND predicate = 'python version' COLLATE NOCASE
AND status IN ('active', 'historical')
AND valid_from <= '2026-10-15'
AND (
    valid_to IS NULL
    OR valid_to > '2026-10-15'
);
```

### 12.3 Retrieve Memory Evidence

```sql
SELECT
    m.content,
    e.source,
    e.evidence,
    e.confidence,
    e.evidence_type
FROM memories AS m
JOIN memory_evidence AS e
    ON m.id = e.memory_id
WHERE m.id = 101;
```

### 12.4 Retrieve Decision History

```sql
SELECT
    ev.id,
    ev.action,
    previous.content AS previous_memory,
    resulting.content AS resulting_memory,
    ev.reason,
    ev.created_at
FROM memory_events AS ev
LEFT JOIN memories AS previous
    ON ev.old_memory_id = previous.id
JOIN memories AS resulting
    ON ev.new_memory_id = resulting.id
ORDER BY ev.id;
```

The LEFT JOIN preserves events that
have no previous memory.

### 12.5 Retrieve Direct Dependents

```sql
SELECT
    m.id,
    m.content,
    d.reason
FROM memory_dependencies AS d
JOIN memories AS m
    ON d.dependent_memory_id = m.id
WHERE d.required_memory_id = 101;
```

Indirect dependency traversal is handled
by the dependency analysis engine.

### 12.6 Retrieve Conflicting Claims

```sql
SELECT *
FROM memories
WHERE status = 'conflicting'
ORDER BY created_at DESC, id DESC;
```

---

## 13. Database Integrity

The database combines physical constraints
with application-level safeguards.

### Database-Level Protection

- Auto-incrementing primary keys.
- Required columns.
- Foreign key references.
- Confidence range constraints.
- Memory status constraints.
- Evidence type constraints.
- Duplicate dependency prevention.
- Self-dependency prevention.

### Application-Level Protection

- Fact validation.
- Source validation.
- Confidence validation.
- Date normalization.
- Memory decision validation.
- Conflict resolution.
- Multi-node cycle prevention.
- Confirmation ownership.
- Concurrency protection.
- Transaction management.

The database schema alone does not
guarantee every business rule.

Both layers are necessary.

---

## 14. Database Health Verification

The exported development database was
checked using:

```sql
PRAGMA integrity_check;
```

Observed result:

```text
ok
```

Foreign key consistency was checked using:

```sql
PRAGMA foreign_key_check;
```

Observed result:

```text
0 foreign key violations
```

These results confirm that no integrity
errors or foreign key violations were
reported during the recorded inspection.

They do not establish that future
operations cannot introduce defects.

---

## 15. Database Backup

SQLite supports database backup through
its native backup API.

Example:

```python
import sqlite3
from pathlib import Path

source_path = Path("chronomesh.db")

if not source_path.is_file():
    raise FileNotFoundError(source_path)

destination_path = Path("chronomesh_backup.db")

if destination_path.exists():
    raise FileExistsError(destination_path)

source = sqlite3.connect(
    source_path.resolve().as_uri() + "?mode=ro",
    uri=True
)

destination = sqlite3.connect(
    destination_path
)

try:
    source.backup(destination)

finally:
    destination.close()
    source.close()
```

Run backup operations with appropriate
access permissions and sufficient
disk space.

The backup should be stored securely
because it may contain private knowledge.

Backup and reopening behavior is covered
by the system reliability test suite.

---

## 16. Performance Characteristics

SQLite provides efficient structured
retrieval for the project's local
knowledge-management workload.

Measured temporal benchmark results:

| Operation | Records | Average latency |
|---|---:|---:|
| Current memory retrieval | 10,000 | 9.28 ms |
| Historical retrieval | 10,000 | 7.54 ms |
| Entity-specific retrieval | 10,000 | 1.61 ms |

The temporal benchmark completed
1,650 validated operations.

These measurements were obtained on
synthetic datasets using an Apple M1
MacBook with 8 GB RAM.

They are hardware-dependent results,
not guaranteed production latencies.

---

## 17. Design Limitations

The current database architecture has
several limitations.

- Temporal validity uses date-level granularity.
- Dates are stored as TEXT.
- Some defaulted columns remain nullable.
- No database-level restriction exists for event actions.
- No database-level prevention of multi-node cycles exists.
- No cascading foreign key deletion is configured.
- No persistent vector embedding storage is defined.
- No dedicated user or tenant table is present.
- Evidence and event records are not protected by
  database-level immutability triggers.
- No distributed database architecture is implemented.

These limitations reflect the current
verified physical schema.

---

## 18. Future Database Improvements

Potential improvements include:

- Persistent embedding storage.
- Model-version-aware embedding caching.
- Additional query-specific indexes.
- Stronger date constraints.
- Explicit NOT NULL constraints where appropriate.
- Event action constraints.
- More detailed source normalization.
- Fine-grained temporal timestamps.
- Database schema migration management.
- Authentication and tenant isolation.
- Tamper-evident audit records.

These are proposed improvements rather
than implemented capabilities.

---

## 19. Schema Reproducibility

The complete extracted database schema
is available in:

[database_schema.txt](database_schema.txt)

The application persistence implementation
is available in:

[backend/database.py](../backend/database.py)

The dependency storage implementation
is available in:

[core/dependency_engine.py](../core/dependency_engine.py)

---

## 20. Related Documentation

- [Project README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [Technical Architecture](ARCHITECTURE.md)
- [Evaluation Report](../evaluation/results/evaluation_report.md)
- [Performance Report](../benchmarks/results/performance_report.md)

---

## 21. Conclusion

ChronoMesh AI uses a relational database
architecture to preserve evolving knowledge,
evidence, decisions and dependency relationships.

The combination of temporal validity,
foreign key relationships, database constraints
and application-level reasoning provides
a structured foundation for explainable
long-term memory management.
