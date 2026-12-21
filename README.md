# RAG

Retrieval-Augmented Generation project.

## Structure

- `api/` - API endpoints and application interfaces
- `workers/` - asynchronous and background jobs
- `parsers/` - document parsing
- `connectors/` - external data source integrations
- `chunking/` - text splitting strategies
- `embedding/` - embedding providers and utilities
- `storage/` - vector and metadata persistence
- `tests/` - automated tests

## Local infrastructure

Copy `.env.example` to `.env`, then set unique values for `POSTGRES_PASSWORD`,
`MINIO_ROOT_USER`, and `MINIO_ROOT_PASSWORD`. For example, generate them with
`python -c "import secrets; print(secrets.token_hex(32))"`. `.env` is ignored by Git.

```bash
cp .env.example .env
docker compose up --build -d
```

The API reads its configuration through `pydantic-settings` from environment
variables, including values loaded from `.env` during local development.
Compose passes the same environment file to the API container and requires
database and object-storage credentials rather than supplying defaults.

## Document uploads

`POST /documents` accepts a multipart `file` field. It allows PDF, TXT,
Markdown, DOCX, HTML, and CSV files up to 10 MiB by default. The allowed
extensions and size limit are configurable through
`UPLOAD_ALLOWED_EXTENSIONS` and `UPLOAD_MAX_SIZE_MIB` in `.env`.

Valid uploads are stored in the configured MinIO bucket and registered as a
document (status `received`) and first version in PostgreSQL, with one queued
ingestion job.
Uploads whose SHA-256 already exists return the existing document and job
without storing another object or creating another job. Unsupported types and
mismatched media types return `415`; files over the limit return `413`, with a
JSON `detail` explaining the reason.

```bash
curl -F "file=@report.pdf" http://localhost:8000/documents
```

## Database schema

See [the database schema and ER diagram](docs/database-schema.md) and
the initial [Alembic migration](migrations/versions/0001_initial_schema.py).
After starting the Compose services, create/update the schema with one command:

```bash
docker compose exec api alembic upgrade head
```

Services:

- PostgreSQL with pgvector: `localhost:5432`
- Redis: `localhost:6379`
- MinIO API: `http://localhost:9000`
- MinIO console: `http://localhost:9001`
- FastAPI: `http://localhost:8000`
- Health endpoint: `http://localhost:8000/health`

Check service health:

```bash
docker compose ps
docker compose exec postgres pg_isready -U rag -d rag
docker compose exec redis redis-cli ping
curl -f http://localhost:9000/minio/health/live
```
