"""Add a status to documents.

Revision ID: 0003_document_received_status
Revises: 0002_upload_hash_deduplication
Create Date: 2026-12-21
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0003_document_received_status"
down_revision: str | None = "0002_upload_hash_deduplication"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'received'"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("documents", "status")
