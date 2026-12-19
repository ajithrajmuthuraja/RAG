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

Copy `.env.example` to `.env` to customize ports and credentials.

```bash
docker compose up -d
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
