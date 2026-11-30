"""Media storage: voice notes, blessing audio, inbound WhatsApp audio.

Two backends, chosen by VYASA_STORAGE_BACKEND:
- "local" (default, used by docker compose): files in VYASA_MEDIA_DIR, a volume shared by the api
  and worker containers, served by GET /v1/media/{key} with an HMAC-signed, expiring link.
- "s3": the production path (infra/terraform), with presigned URLs.

Key prefixes carry retention: tmp/ 1 day, notes/ 30 days, blessings/ 1 year (S3 lifecycle rules,
or purge_local() in the worker for the local backend).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
from functools import lru_cache
from pathlib import Path

from vyasa.config import get_settings

RETENTION_DAYS = {"tmp/": 1, "notes/": 30, "blessings/": 365}


class StorageError(RuntimeError):
    pass


def _local() -> bool:
    return get_settings().storage_backend == "local"


def _path(key: str) -> Path:
    root = Path(get_settings().media_dir).resolve()
    p = (root / key).resolve()
    if root not in p.parents:  # no ../ escapes
        raise StorageError("bad key")
    return p


def local_path(key: str) -> Path | None:
    """The file behind `key` on the local backend (for range-capable serving), else None."""
    return _path(key) if _local() else None


@lru_cache
def _s3():
    import boto3

    s = get_settings()
    return boto3.client("s3", region_name=s.aws_region, endpoint_url=s.s3_endpoint_url)


async def put(key: str, data: bytes, content_type: str) -> None:
    s = get_settings()
    if _local():
        p = _path(key)
        await asyncio.to_thread(p.parent.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(p.write_bytes, data)
        return
    await asyncio.to_thread(_s3().put_object, Bucket=s.s3_bucket, Key=key, Body=data, ContentType=content_type)


async def get(key: str) -> bytes:
    if _local():
        try:
            return await asyncio.to_thread(_path(key).read_bytes)
        except FileNotFoundError as exc:
            raise StorageError(f"missing {key}") from exc
    obj = await asyncio.to_thread(_s3().get_object, Bucket=get_settings().s3_bucket, Key=key)
    return await asyncio.to_thread(obj["Body"].read)


async def exists(key: str) -> bool:
    if _local():
        return await asyncio.to_thread(_path(key).is_file)
    try:
        await asyncio.to_thread(_s3().head_object, Bucket=get_settings().s3_bucket, Key=key)
        return True
    except Exception:
        return False


def _sign(key: str, exp: int) -> str:
    secret = get_settings().media_signing_key.encode()
    return hmac.new(secret, f"{key}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def verify(key: str, exp: int, sig: str) -> bool:
    return exp >= int(time.time()) and hmac.compare_digest(_sign(key, exp), sig)


def presigned_url(key: str, expires_s: int = 3600) -> str:
    s = get_settings()
    if _local():
        exp = int(time.time()) + expires_s
        base = (s.media_base_url or f"{s.public_base_url.rstrip('/')}/api").rstrip("/")
        return f"{base}/media/{key}?exp={exp}&sig={_sign(key, exp)}"
    return _s3().generate_presigned_url("get_object", Params={"Bucket": s.s3_bucket, "Key": key},
                                        ExpiresIn=expires_s)


def purge_local(now: float | None = None) -> int:
    """Local backend only: enforce the same retention the S3 lifecycle rules do."""
    if not _local():
        return 0
    now = now or time.time()
    root = Path(get_settings().media_dir)
    removed = 0
    for prefix, days in RETENTION_DAYS.items():
        d = root / prefix
        if not d.exists():
            continue
        for f in d.rglob("*"):
            if f.is_file() and now - f.stat().st_mtime > days * 86400:
                f.unlink(missing_ok=True)
                removed += 1
    return removed
