"""Shared GCS photo-upload helper. Two call sites use this:
  - routers/players.py  — admin-managed tournament-Player photos, key prefix "players/"
  - routers/users.py    — a player's own account photo, key prefix "profiles/"
Same bucket (GCS_BUCKET_NAME), disjoint prefixes so the two never collide."""
from __future__ import annotations

import os

from fastapi import HTTPException, UploadFile, status
from google.cloud import storage

GCS_BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME")
_bucket = storage.Client().bucket(GCS_BUCKET_NAME) if GCS_BUCKET_NAME else None

ALLOWED_PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MIN_PHOTO_BYTES = 250 * 1024
MAX_PHOTO_BYTES = 500 * 1024


def _object_prefix(prefix: str, object_id: str) -> str:
    return f"{prefix}/{object_id}."


def delete_existing_photo(prefix: str, object_id: str) -> None:
    if _bucket is None:
        return
    for blob in _bucket.list_blobs(prefix=_object_prefix(prefix, object_id)):
        blob.delete()


async def upload_photo(prefix: str, object_id: str, file: UploadFile) -> str:
    """Validates type/size, replaces any existing photo for object_id under
    `prefix`, and returns the new public photo_url."""
    if _bucket is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Photo storage is not configured (GCS_BUCKET_NAME) on this server",
        )

    ext = ALLOWED_PHOTO_TYPES.get(file.content_type or "")
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type — expected JPEG, PNG, or WebP",
        )

    content = await file.read()
    if len(content) < MIN_PHOTO_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image is below the 250KB minimum size")
    if len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image exceeds the 500KB maximum size")

    delete_existing_photo(prefix, object_id)
    blob = _bucket.blob(f"{prefix}/{object_id}.{ext}")
    blob.upload_from_string(content, content_type=file.content_type)
    return f"https://storage.googleapis.com/{GCS_BUCKET_NAME}/{prefix}/{object_id}.{ext}"
