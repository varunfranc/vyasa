"""S3 (MinIO locally). Prefixes carry the retention policy, enforced by bucket lifecycle rules in
infra/terraform: `tmp/` expires after 1 day; `blessings/` and `notes/` after 90 days."""

from __future__ import annotations

import asyncio
from functools import lru_cache

import boto3

from vyasa.config import get_settings


@lru_cache
def _s3():
    s = get_settings()
    return boto3.client("s3", region_name=s.aws_region, endpoint_url=s.s3_endpoint_url)


async def put(key: str, data: bytes, content_type: str) -> None:
    s = get_settings()
    await asyncio.to_thread(
        _s3().put_object, Bucket=s.s3_bucket, Key=key, Body=data, ContentType=content_type
    )


async def get(key: str) -> bytes:
    s = get_settings()
    obj = await asyncio.to_thread(_s3().get_object, Bucket=s.s3_bucket, Key=key)
    return await asyncio.to_thread(obj["Body"].read)


def presigned_url(key: str, expires_s: int = 3600) -> str:
    s = get_settings()
    return _s3().generate_presigned_url(
        "get_object", Params={"Bucket": s.s3_bucket, "Key": key}, ExpiresIn=expires_s
    )
