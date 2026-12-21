import hashlib
import json
import logging
import uuid
from io import BytesIO
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from minio import Minio
from minio.error import MinioException, S3Error
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from urllib3.exceptions import HTTPError

from api.database import get_engine
from api.object_storage import get_minio_client
from api.settings import get_settings
from api.upload_validation import validate_upload


logger = logging.getLogger(__name__)
router = APIRouter()


class DocumentUploadResponse(BaseModel):
    id: uuid.UUID
    filename: str
    size_bytes: int
    media_type: str
    content_hash: str
    job_id: uuid.UUID | None
    job_status: str | None
    duplicate: bool
    status: Literal["stored", "duplicate"]


def _remove_uncommitted_object(
    client: Minio,
    bucket: str,
    object_name: str,
) -> None:
    try:
        client.remove_object(bucket, object_name)
    except (MinioException, HTTPError):
        logger.exception("Could not remove an uncommitted uploaded object")


@router.post(
    "/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=DocumentUploadResponse,
    responses={200: {"description": "Duplicate content; existing document returned."}},
)
def upload_document(
    response: Response,
    file: UploadFile = File(...),
) -> DocumentUploadResponse:
    validated = validate_upload(file.filename, file.content_type, file.file)
    settings = get_settings()
    document_id = uuid.uuid4()
    version_id = uuid.uuid4()
    job_id = uuid.uuid4()
    content_hash = hashlib.sha256(validated.content).hexdigest()
    object_name = f"documents/{document_id}/{version_id}/source"
    source_uri = f"minio://{settings.minio_bucket}/{object_name}"
    metadata = json.dumps(
        {"original_filename": validated.filename, "media_type": validated.media_type}
    )
    client = get_minio_client()
    object_uploaded = False

    try:
        with get_engine().begin() as connection:
            # Serialize equal hashes until the object, version, and job commit.
            connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:hash, 0))"),
                {"hash": content_hash},
            )
            existing = connection.execute(
                text(
                    """
                    SELECT document.id, document.title, version.size_bytes,
                           version.media_type, job.id AS job_id,
                           job.status AS job_status
                    FROM document_versions AS version
                    JOIN documents AS document
                      ON document.id = version.document_id
                    LEFT JOIN LATERAL (
                        SELECT id, status
                        FROM ingestion_jobs
                        WHERE document_id = document.id
                          AND document_version_id = version.id
                        ORDER BY created_at DESC
                        LIMIT 1
                    ) AS job ON TRUE
                    WHERE version.content_hash = :content_hash
                    ORDER BY version.created_at
                    LIMIT 1
                    """
                ),
                {"content_hash": content_hash},
            ).mappings().first()
            if existing is not None:
                response.status_code = status.HTTP_200_OK
                return DocumentUploadResponse(
                    id=existing["id"],
                    filename=existing["title"] or validated.filename,
                    size_bytes=existing["size_bytes"],
                    media_type=existing["media_type"],
                    content_hash=content_hash,
                    job_id=existing["job_id"],
                    job_status=existing["job_status"],
                    duplicate=True,
                    status="duplicate",
                )

            try:
                if not client.bucket_exists(settings.minio_bucket):
                    try:
                        client.make_bucket(settings.minio_bucket)
                    except S3Error as error:
                        if error.code != "BucketAlreadyOwnedByYou":
                            raise
                client.put_object(
                    settings.minio_bucket,
                    object_name,
                    BytesIO(validated.content),
                    length=len(validated.content),
                    content_type=validated.media_type,
                )
                object_uploaded = True
            except (MinioException, HTTPError) as error:
                logger.exception("Could not store uploaded document in MinIO")
                _remove_uncommitted_object(
                    client,
                    settings.minio_bucket,
                    object_name,
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Object storage is unavailable; the file was not saved.",
                ) from error

            connection.execute(
                text(
                    """
                    INSERT INTO documents
                        (id, source_type, source_id, source_uri, title, metadata)
                    VALUES
                        (:id, 'upload', :source_id, :source_uri, :title,
                         CAST(:metadata AS jsonb))
                    """
                ),
                {
                    "id": document_id,
                    "source_id": str(document_id),
                    "source_uri": source_uri,
                    "title": validated.filename,
                    "metadata": metadata,
                },
            )
            connection.execute(
                text(
                    """
                    INSERT INTO document_versions
                        (id, document_id, version_number, content_hash, storage_key,
                         media_type, size_bytes, metadata)
                    VALUES
                        (:id, :document_id, 1, :content_hash, :storage_key,
                         :media_type, :size_bytes, CAST(:metadata AS jsonb))
                    """
                ),
                {
                    "id": version_id,
                    "document_id": document_id,
                    "content_hash": content_hash,
                    "storage_key": object_name,
                    "media_type": validated.media_type,
                    "size_bytes": len(validated.content),
                    "metadata": metadata,
                },
            )
            connection.execute(
                text(
                    """
                    INSERT INTO ingestion_jobs
                        (id, document_id, document_version_id, status)
                    VALUES
                        (:id, :document_id, :version_id, 'queued')
                    """
                ),
                {
                    "id": job_id,
                    "document_id": document_id,
                    "version_id": version_id,
                },
            )
    except SQLAlchemyError as error:
        if object_uploaded:
            _remove_uncommitted_object(client, settings.minio_bucket, object_name)
        logger.exception("Could not record uploaded document in PostgreSQL")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The file could not be registered; please retry the upload.",
        ) from error

    return DocumentUploadResponse(
        id=document_id,
        filename=validated.filename,
        size_bytes=len(validated.content),
        media_type=validated.media_type,
        content_hash=content_hash,
        job_id=job_id,
        job_status="queued",
        duplicate=False,
        status="stored",
    )
