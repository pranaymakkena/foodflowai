"""
Neon Object Storage client (S3-compatible).

Reads AWS_* env vars injected by `neon deploy` / `neon env pull`.
Falls back gracefully when no credentials are configured so the app
still runs in environments without object storage set up.
"""

import io
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger("uvicorn.error")

_s3_client = None


def _get_s3():
    """Lazy-initialize the S3 client once."""
    global _s3_client
    if _s3_client is not None:
        return _s3_client

    if not settings.AWS_ACCESS_KEY_ID or not settings.AWS_ENDPOINT_URL_S3:
        return None

    try:
        import boto3
        _s3_client = boto3.client(
            "s3",
            endpoint_url=settings.AWS_ENDPOINT_URL_S3,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION,
            # Neon Object Storage requires path-style addressing
            config=__import__("botocore").config.Config(s3={"addressing_style": "path"}),
        )
        logger.info("[Storage] Neon Object Storage client initialized.")
    except Exception as exc:
        logger.warning(f"[Storage] Could not initialize S3 client: {exc}")
        _s3_client = None

    return _s3_client


def is_available() -> bool:
    """Return True when object storage credentials are configured."""
    return _get_s3() is not None


def upload_file(
    key: str,
    data: bytes,
    content_type: str = "application/octet-stream",
    bucket: Optional[str] = None,
) -> Optional[str]:
    """
    Upload bytes to Neon Object Storage.

    Returns the object key on success, None if storage is unavailable.
    """
    s3 = _get_s3()
    if s3 is None:
        return None

    bucket_name = bucket or settings.NEON_STORAGE_BUCKET
    try:
        s3.put_object(
            Bucket=bucket_name,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        logger.info(f"[Storage] Uploaded {key} to bucket {bucket_name}")
        return key
    except Exception as exc:
        logger.warning(f"[Storage] Upload failed for {key}: {exc}")
        return None


def get_presigned_url(
    key: str,
    expires_in: int = 3600,
    bucket: Optional[str] = None,
) -> Optional[str]:
    """
    Generate a presigned GET URL for a stored object.

    Returns the URL string on success, None if storage is unavailable.
    """
    s3 = _get_s3()
    if s3 is None:
        return None

    bucket_name = bucket or settings.NEON_STORAGE_BUCKET
    try:
        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket_name, "Key": key},
            ExpiresIn=expires_in,
        )
        return url
    except Exception as exc:
        logger.warning(f"[Storage] Presign failed for {key}: {exc}")
        return None


def delete_file(key: str, bucket: Optional[str] = None) -> bool:
    """Delete an object. Returns True on success."""
    s3 = _get_s3()
    if s3 is None:
        return False

    bucket_name = bucket or settings.NEON_STORAGE_BUCKET
    try:
        s3.delete_object(Bucket=bucket_name, Key=key)
        return True
    except Exception as exc:
        logger.warning(f"[Storage] Delete failed for {key}: {exc}")
        return False


def download_file(
    key: str,
    bucket: Optional[str] = None,
) -> Optional[bytes]:
    """
    Download an object from Neon Object Storage.

    Returns the raw bytes on success, None if unavailable or not found.
    """
    s3 = _get_s3()
    if s3 is None:
        return None

    bucket_name = bucket or settings.NEON_STORAGE_BUCKET
    try:
        response = s3.get_object(Bucket=bucket_name, Key=key)
        return response["Body"].read()
    except Exception as exc:
        logger.warning(f"[Storage] Download failed for {key}: {exc}")
        return None


def delete_prefix(prefix: str, bucket: Optional[str] = None) -> int:
    """Delete every object under a prefix. Returns the number deleted (0 if storage is off)."""
    s3 = _get_s3()
    if s3 is None:
        return 0
    bucket_name = bucket or settings.NEON_STORAGE_BUCKET
    deleted = 0
    try:
        token = None
        while True:
            kw = {"Bucket": bucket_name, "Prefix": prefix}
            if token:
                kw["ContinuationToken"] = token
            resp = s3.list_objects_v2(**kw)
            keys = [{"Key": o["Key"]} for o in resp.get("Contents", [])]
            if keys:
                s3.delete_objects(Bucket=bucket_name, Delete={"Objects": keys})
                deleted += len(keys)
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
    except Exception as exc:
        logger.warning(f"[Storage] Prefix delete failed for {prefix}: {exc}")
    return deleted
