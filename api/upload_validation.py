import io
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO

from fastapi import HTTPException

from api.settings import get_settings


_CANONICAL_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".html": "text/html",
    ".htm": "text/html",
    ".csv": "text/csv",
}
_DECLARED_MEDIA_TYPES = {
    ".pdf": {"application/pdf"},
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/x-markdown", "text/plain"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    },
    ".html": {"text/html", "application/xhtml+xml", "text/plain"},
    ".htm": {"text/html", "application/xhtml+xml", "text/plain"},
    ".csv": {
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
        "text/plain",
    },
}
_GENERIC_MEDIA_TYPES = {"", "application/octet-stream"}


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    media_type: str
    content: bytes


def validate_upload(
    filename: str | None,
    content_type: str | None,
    stream: BinaryIO,
) -> ValidatedUpload:
    if not filename:
        raise HTTPException(status_code=400, detail="A filename is required.")

    safe_filename = PurePosixPath(filename.replace("\\", "/")).name
    extension = PurePosixPath(safe_filename).suffix.lower()
    settings = get_settings()
    allowed_extensions = settings.allowed_upload_extensions

    if extension == ".htm" and ".html" in allowed_extensions:
        extension_is_allowed = True
    else:
        extension_is_allowed = extension in allowed_extensions
    if not extension_is_allowed or extension not in _CANONICAL_MEDIA_TYPES:
        accepted = ", ".join(sorted(allowed_extensions))
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Allowed extensions: {accepted}.",
        )

    declared_media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if (
        declared_media_type not in _GENERIC_MEDIA_TYPES
        and declared_media_type not in _DECLARED_MEDIA_TYPES[extension]
    ):
        raise HTTPException(
            status_code=415,
            detail=(
                f"Content type '{declared_media_type}' does not match "
                f"the {extension} file extension."
            ),
        )

    content = stream.read(settings.max_upload_size_bytes + 1)
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File exceeds the {settings.upload_max_size_mib} MiB upload limit."
            ),
        )
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=415,
            detail="The uploaded .pdf file does not have a valid PDF signature.",
        )
    if extension == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                names = set(archive.namelist())
        except (OSError, zipfile.BadZipFile):
            names = set()
        if not {"[Content_Types].xml", "word/document.xml"} <= names:
            raise HTTPException(
                status_code=415,
                detail="The uploaded .docx file is not a valid DOCX document.",
            )
    elif extension not in {".pdf", ".docx"}:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise HTTPException(
                status_code=415,
                detail="Text documents must use UTF-8 encoding.",
            ) from error
        if "\x00" in text:
            raise HTTPException(
                status_code=415,
                detail="Text documents must not contain binary data.",
            )

    return ValidatedUpload(
        filename=safe_filename,
        media_type=_CANONICAL_MEDIA_TYPES[extension],
        content=content,
    )
