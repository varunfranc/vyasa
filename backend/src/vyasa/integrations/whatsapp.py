"""WhatsApp Cloud API (Meta Graph). Only what Vyas Ji needs: text, voice notes, templates,
media download, and webhook parsing/verification.

Policy reminder: free-form messages (text, audio) are allowed only within 24 hours of the person's
last inbound message. Outside that window only approved templates can be sent; see
services/messaging.py for how voice notes are queued behind a template.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from typing import Any

import httpx

from vyasa.config import get_settings

GRAPH = "https://graph.facebook.com"


class WhatsAppError(RuntimeError):
    pass


def _base() -> str:
    s = get_settings()
    return f"{GRAPH}/{s.wa_api_version}"


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {get_settings().wa_access_token}"}


def _to(phone_e164: str) -> str:
    return phone_e164.lstrip("+")


async def _post_message(body: dict[str, Any]) -> str:
    s = get_settings()
    body = {"messaging_product": "whatsapp", **body}
    async with httpx.AsyncClient(timeout=15) as http:
        r = await http.post(f"{_base()}/{s.wa_phone_number_id}/messages", json=body, headers=_headers())
    if r.status_code >= 400:
        raise WhatsAppError(f"send failed {r.status_code}: {r.text[:300]}")
    return r.json()["messages"][0]["id"]


async def send_text(phone_e164: str, text: str) -> str:
    return await _post_message({"to": _to(phone_e164), "type": "text", "text": {"body": text}})


async def upload_audio(ogg_opus: bytes) -> str:
    s = get_settings()
    files = {"file": ("note.ogg", ogg_opus, "audio/ogg")}
    data = {"messaging_product": "whatsapp", "type": "audio/ogg"}
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post(f"{_base()}/{s.wa_phone_number_id}/media", files=files, data=data, headers=_headers())
    if r.status_code >= 400:
        raise WhatsAppError(f"media upload failed {r.status_code}: {r.text[:300]}")
    return r.json()["id"]


async def send_voice_note(phone_e164: str, ogg_opus: bytes) -> str:
    media_id = await upload_audio(ogg_opus)
    return await _post_message({"to": _to(phone_e164), "type": "audio", "audio": {"id": media_id}})


async def send_template(phone_e164: str, name: str, params: list[str], lang: str | None = None) -> str:
    components = []
    if params:
        components.append(
            {"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}
        )
    return await _post_message(
        {
            "to": _to(phone_e164),
            "type": "template",
            "template": {
                "name": name,
                "language": {"code": lang or get_settings().wa_template_lang},
                "components": components,
            },
        }
    )


async def download_media(media_id: str) -> tuple[bytes, str]:
    async with httpx.AsyncClient(timeout=30) as http:
        meta = await http.get(f"{_base()}/{media_id}", headers=_headers())
        meta.raise_for_status()
        info = meta.json()
        blob = await http.get(info["url"], headers=_headers())
        blob.raise_for_status()
    return blob.content, info.get("mime_type", "application/octet-stream")


def verify_signature(raw_body: bytes, header: str | None) -> bool:
    secret = get_settings().wa_app_secret
    if not secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


@dataclass(frozen=True)
class Inbound:
    message_id: str
    from_e164: str
    kind: str  # text | audio | button | other
    text: str | None = None
    media_id: str | None = None


def parse_webhook(payload: dict[str, Any]) -> list[Inbound]:
    out: list[Inbound] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for m in value.get("messages", []) or []:
                sender = "+" + m["from"].lstrip("+")
                t = m.get("type")
                if t == "text":
                    out.append(Inbound(m["id"], sender, "text", text=m["text"]["body"]))
                elif t in ("audio", "voice"):
                    out.append(Inbound(m["id"], sender, "audio", media_id=m[t]["id"]))
                elif t == "button":
                    out.append(Inbound(m["id"], sender, "button", text=m["button"].get("text")))
                elif t == "interactive":
                    reply = m["interactive"].get("button_reply") or m["interactive"].get("list_reply") or {}
                    out.append(Inbound(m["id"], sender, "button", text=reply.get("title")))
                else:
                    out.append(Inbound(m["id"], sender, "other"))
    return out
