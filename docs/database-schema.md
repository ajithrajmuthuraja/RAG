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
  `source_id`); its source URI and title can change.
- A document has numbered immutable versions. Each version points to its
  original object in MinIO by `storage_key`, and its SHA-256 digest prevents
  duplicate content versions for the same document.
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

Apply the schema after the Compose database is up:

```bash
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < storage/schema.sql
```

Compose loads the database credentials into the PostgreSQL container, so this
command does not need the shell to load `.env`. The SQL can be applied
repeatedly.
