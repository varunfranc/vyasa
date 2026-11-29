import os
import time

import pytest

from vyasa.config import get_settings
from vyasa.integrations import storage


@pytest.fixture
def media_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "storage_backend", "local")
    monkeypatch.setattr(get_settings(), "media_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "media_base_url", "")
    return tmp_path


async def test_round_trip_and_signed_link(media_dir, client):
    await storage.put("blessings/abc.mp3", b"ID3audio", "audio/mpeg")
    assert await storage.get("blessings/abc.mp3") == b"ID3audio"
    url = storage.presigned_url("blessings/abc.mp3", 60)
    assert url.startswith("https://vyasji.test/api/media/blessings/abc.mp3?exp=")
    path = url.removeprefix("https://vyasji.test/api").replace("/media/", "/v1/media/", 1)
    r = await client.get(path)
    assert r.status_code == 200 and r.content == b"ID3audio" and r.headers["content-type"] == "audio/mpeg"
    assert (await client.get(path.replace("sig=", "sig=0"))).status_code == 403
    part = await client.get(path, headers={"Range": "bytes=0-2"})  # Safari needs this for <audio>
    assert part.status_code == 206 and part.content == b"ID3"


def test_expired_and_tampered_links_fail(media_dir):
    exp = int(time.time()) + 60
    sig = storage._sign("notes/a.ogg", exp)
    assert storage.verify("notes/a.ogg", exp, sig)
    assert not storage.verify("notes/b.ogg", exp, sig)
    assert not storage.verify("notes/a.ogg", int(time.time()) - 1, storage._sign("notes/a.ogg", int(time.time()) - 1))


async def test_path_escape_is_refused(media_dir):
    with pytest.raises(storage.StorageError):
        await storage.put("../../etc/passwd", b"x", "text/plain")


async def test_local_retention(media_dir):
    await storage.put("tmp/wa/old.ogg", b"x", "audio/ogg")
    await storage.put("blessings/keep.mp3", b"x", "audio/mpeg")
    two_days_ago = time.time() - 2 * 86400
    os.utime(media_dir / "tmp/wa/old.ogg", (two_days_ago, two_days_ago))
    os.utime(media_dir / "blessings/keep.mp3", (two_days_ago, two_days_ago))
    assert storage.purge_local() == 1
    assert not (media_dir / "tmp/wa/old.ogg").exists() and (media_dir / "blessings/keep.mp3").exists()
