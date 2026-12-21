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

## Database schema

See [the database schema and ER diagram](docs/database-schema.md) and
[`storage/schema.sql`](storage/schema.sql). Apply the schema to a running
database with:

```bash
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < storage/schema.sql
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
