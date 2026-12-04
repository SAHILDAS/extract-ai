# Architecture

ExtractAI is a local modular monolith. The frontend talks to versioned FastAPI routes. HTTP payload validation happens in Pydantic, extraction and validation in Python modules, and persistence in SQLAlchemy transactions. Alembic owns schema changes.

```mermaid
erDiagram
    SCHEMA ||--|{ SCHEMA_VERSION : versions
    SCHEMA_VERSION ||--o{ EXTRACTION_JOB : configures
    DOCUMENT ||--o{ EXTRACTION_JOB : provides_source
    EXTRACTION_JOB o|--o{ EXTRACTION_JOB : precedes_rerun
    EXTRACTION_JOB ||--o{ REVIEW_ACTION : records
    EVALUATION_RUN ||--o{ EVALUATION_RESULT : measures
```

Schema versions are immutable and unique per schema and version number. Evaluation runs snapshot the built-in schema configurations for their dataset. Documents preserve parsed text, page offsets, and metadata. Jobs preserve engine output and the current reviewed snapshot. UTC timestamps, version IDs, and review statuses are queryable columns. Structured candidates, schemas, issues, and results use JSON because their properties vary across versions.

Job deletion cascades to review events and clears the parent reference on surviving reruns. A document referenced by a job is protected by a foreign key. Custom schemas are archived so historic schema versions stay resolvable. A record correction writes a new snapshot and an audit event in one transaction. An optimistic revision update protects against two edits using the same prior revision.

The extractor methods act as strategies. The document readers and Ollama client adapt file and provider details. Independent stages call plain functions so the call order remains visible. The API can be injected with a test engine. SQLite provides a one-file local installation, while PostgreSQL would require driver, transaction, migration, and workload verification.

## API lifecycle

The API ingests and persists text, validates a schema definition, and executes against an explicit version. Computation happens outside the write transaction. The resulting job is persisted atomically and can be listed, reopened, rerun, reviewed, and exported. HTTP 422 covers invalid input, 409 covers version conflicts or protected deletes, and 429 covers occupied computation slots. Provider errors produce failed or partial job results with warnings. Database errors return a generic application error.

Key modules are [API](backend/extractai/api.py), [persistence](backend/extractai/db.py), [domain validation](backend/extractai/domain.py), [engines](backend/extractai/engines.py), and [evaluation](backend/extractai/evaluation.py).

## Higher volume

A production evolution would assign idempotency keys, separate ingestion from queued extraction, lease work, impose provider-specific quotas, and store documents and audit events under tenant-scoped retention and access controls. Benchmark quality, resource usage, and recovery behavior before choosing worker concurrency or splitting services.
