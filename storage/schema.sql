CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type text NOT NULL,
    source_id text NOT NULL,
    source_uri text,
    title text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT documents_source_identity_unique UNIQUE (source_type, source_id)
);

CREATE TABLE IF NOT EXISTS document_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    version_number integer NOT NULL CHECK (version_number > 0),
    content_hash text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    storage_key text NOT NULL,
    media_type text,
    size_bytes bigint CHECK (size_bytes IS NULL OR size_bytes >= 0),
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT document_versions_document_version_unique
        UNIQUE (document_id, version_number),
    CONSTRAINT document_versions_document_hash_unique
        UNIQUE (document_id, content_hash),
    CONSTRAINT document_versions_document_id_id_unique
        UNIQUE (document_id, id)
);

CREATE TABLE IF NOT EXISTS chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_version_id uuid NOT NULL
        REFERENCES document_versions (id) ON DELETE CASCADE,
    chunk_index integer NOT NULL CHECK (chunk_index >= 0),
    content text NOT NULL,
    token_count integer CHECK (token_count IS NULL OR token_count >= 0),
    embedding vector,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chunks_version_index_unique
        UNIQUE (document_version_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    document_version_id uuid,
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
    attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    error_message text,
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    completed_at timestamptz,
    CONSTRAINT ingestion_jobs_version_document_fk
        FOREIGN KEY (document_id, document_version_id)
        REFERENCES document_versions (document_id, id)
        ON DELETE SET NULL (document_version_id)
);

CREATE INDEX IF NOT EXISTS ingestion_jobs_document_id_created_at_idx
    ON ingestion_jobs (document_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ingestion_jobs_status_created_at_idx
    ON ingestion_jobs (status, created_at);
