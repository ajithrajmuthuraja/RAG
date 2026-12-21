"""Index document hashes and ingestion jobs for deduplication.

Revision ID: 0002_upload_hash_deduplication
Revises: 0001_initial_schema
Create Date: 2026-12-21
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0002_upload_hash_deduplication"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "document_versions_content_hash_idx",
        "document_versions",
        ["content_hash"],
    )
    op.create_index(
        "ingestion_jobs_document_version_created_at_idx",
        "ingestion_jobs",
        ["document_version_id", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_index(
        "ingestion_jobs_document_version_created_at_idx",
        table_name="ingestion_jobs",
    )
    op.drop_index(
        "document_versions_content_hash_idx",
        table_name="document_versions",
    )
