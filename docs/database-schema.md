# Database schema

The diagram is rendered by GitHub as an ER diagram and can also be used as a
paper sketch. Solid relationships are enforced by foreign keys.

```mermaid
erDiagram
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : has
    DOCUMENT_VERSIONS ||--o{ CHUNKS : contains
    DOCUMENTS ||--o{ INGESTION_JOBS : schedules
    DOCUMENT_VERSIONS o|--o{ INGESTION_JOBS : produces

    DOCUMENTS {
        uuid id PK
        text source_type
        text source_id
        text source_uri
        text title
        text status
        jsonb metadata
        timestamptz created_at
        timestamptz updated_at
    }

    DOCUMENT_VERSIONS {
        uuid id PK
        uuid document_id FK
        integer version_number
        text content_hash
        text storage_key
        text media_type
        bigint size_bytes
        jsonb metadata
        timestamptz created_at
    }

    CHUNKS {
        uuid id PK
        uuid document_version_id FK
        integer chunk_index
        text content
        integer token_count
        vector embedding
        jsonb metadata
        timestamptz created_at
    }

    INGESTION_JOBS {
        uuid id PK
        uuid document_id FK
        uuid document_version_id FK "optional output version"
        text status
        integer attempt_count
        text error_message
        timestamptz created_at
        timestamptz started_at
        timestamptz completed_at
    }
```

## Relationship and storage notes

- A document is identified by its connector/source pair (`source_type`,
  `source_id`); its source URI and title can change. New uploads receive a
  stable UUID and start in the `received` status.
- A document has numbered immutable versions. Each version points to its
  original object in MinIO by `storage_key` and records its SHA-256 digest.
- Uploads are deduplicated against stored versions by content hash. The first
  upload creates one queued ingestion job; an identical upload returns the
  existing document/job without adding another object or job.
- Chunks belong to one version, not directly to the document, so re-ingestion
  preserves the previous version's chunks.
- A job belongs to a document and may point to the version it produced.
  `status` is constrained to queued, running, succeeded, failed, or cancelled.
- The job's composite foreign key ensures its optional version belongs to the
  same document.
- Deleting a document cascades to its versions, chunks, and jobs. Deleting a
  version cascades to its chunks and clears the optional job version reference.
- Embeddings use pgvector's unbounded `vector` type because the embedding model
  and dimensions have not been selected. Choose and pin a model/dimension before
  adding a vector index.

The initial Alembic migration is the source of truth for this schema. Apply it
after the Compose database is up:

```bash
docker compose exec api alembic upgrade head
```

The migration creates the schema on a fresh database and records its revision
in `alembic_version`. Re-running the command is safe; Alembic applies only
revisions that have not yet been run.
