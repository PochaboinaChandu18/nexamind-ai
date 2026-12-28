"""
Cloudflare R2 storage service for document uploads.

Uses boto3 (optional dependency) for S3-compatible R2 uploads.
Follows import-guard pattern for optional dependencies.
"""

import logging
import os
import uuid as _uuid
from dataclasses import dataclass

logger = logging.getLogger(__name__)

try:
    import boto3  # type: ignore

    _BOTO3_AVAILABLE = True
except Exception:
    _BOTO3_AVAILABLE = False
    boto3 = None


@dataclass
class R2UploadResult:
    storage_key: str
    storage_provider: str = "r2"
    bucket: str = ""
    error: str | None = None


class R2StorageClient:
    """Client for uploading files to Cloudflare R2 (S3-compatible)."""

    def __init__(
        self,
        account_id: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        bucket_name: str = "nexamind-documents",
    ):
        self.account_id = account_id or os.environ.get("R2_ACCOUNT_ID")
        self.access_key_id = access_key_id or os.environ.get("R2_ACCESS_KEY_ID")
        self.secret_access_key = secret_access_key or os.environ.get("R2_SECRET_ACCESS_KEY")
        self.bucket_name = bucket_name or os.environ.get("R2_BUCKET_NAME", "nexamind-documents")

    @property
    def available(self) -> bool:
        return _BOTO3_AVAILABLE and bool(
            self.access_key_id and self.secret_access_key and self.account_id
        )

    def upload(self, content: bytes, filename: str, user_id: str) -> R2UploadResult:
        """Upload content to R2. Returns storage key. Mock-friendly."""
        if not self.available:
            return R2UploadResult(
                storage_key="",
                storage_provider="local",
                error="R2 not configured; storing reference only",
            )
        try:
            client = boto3.client(
                "s3",
                endpoint_url=f"https://{self.account_id}.r2.cloudflarestorage.com",
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
            )
            storage_key = f"{user_id}/{_uuid.uuid4()}/{filename}"
            client.put_object(Bucket=self.bucket_name, Key=storage_key, Body=content)
            return R2UploadResult(storage_key=storage_key, bucket=self.bucket_name)
        except Exception as e:
            logger.error("R2 upload failed: %s", e)
            return R2UploadResult(storage_key="", error=str(e))
