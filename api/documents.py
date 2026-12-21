import hashlib
import json
import logging
import uuid
from io import BytesIO

from fastapi import APIRouter, File, HTTPException, UploadFile, status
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
    status: str


@router.post(
    "/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=DocumentUploadResponse,
)
def upload_document(file: UploadFile = File(...)) -> DocumentUploadResponse:
    validated = validate_upload(file.filename, file.content_type, file.file)
    settings = get_settings()
    document_id = uuid.uuid4()
    version_id = uuid.uuid4()
    content_hash = hashlib.sha256(validated.content).hexdigest()
    object_name = f"documents/{document_id}/{version_id}/source"
    source_uri = f"minio://{settings.minio_bucket}/{object_name}"
    metadata = json.dumps(
        {"original_filename": validated.filename, "media_type": validated.media_type}
    )
    client = get_minio_client()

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
    except (MinioException, HTTPError) as error:
        logger.exception("Could not store uploaded document in MinIO")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Object storage is unavailable; the file was not saved.",
        ) from error

    try:
        with get_engine().begin() as connection:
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
    except SQLAlchemyError as error:
        try:
            client.remove_object(settings.minio_bucket, object_name)
        except (MinioException, HTTPError):
            logger.exception("Could not remove an unregistered uploaded object")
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
        status="stored",
    )
