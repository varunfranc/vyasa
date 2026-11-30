"""WhatsApp Cloud API (Meta Graph). Only what Vyasa Ji needs: text, voice notes, templates,
media download, and webhook parsing/verification.

Policy reminder: free-form messages (text, audio) are allowed only within 24 hours of the person's
last inbound message. Outside that window only approved templates can be sent; see
services/messaging.py for how voice notes are queued behind a template.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from dataclasses import dataclass
from typing import Any

import httpx

from vyasa.config import get_settings
from vyasa.security import is_demo_phone

log = logging.getLogger(__name__)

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


def baileys() -> bool:
    return get_settings().wa_provider == "baileys"


def relay() -> bool:
    """A copy with no linked number (a judge's `docker compose up`): the live server sends its
    welcome (api/routes/relay.py); every other message is skipped."""
    return get_settings().wa_provider == "relay"


async def relay_welcome(phone_e164: str, name: str, call_time: Any, language: str | None) -> str:
    """Ask the live server to send its welcome from Vyasa Ji's number. Returns a short note."""
    if _demo(phone_e164):
        return ""
    s = get_settings()
    body = {"phone": phone_e164, "name": name, "language": language,
            "call_time": call_time.strftime("%H:%M") if call_time else None}
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post(s.wa_relay_url, json=body, headers={"x-relay-key": s.wa_relay_key})
    if r.status_code >= 400:
        raise WhatsAppError(f"relay {r.status_code}: {r.text[:200]}")
    return f"relayed: {r.json().get('status', '')}"


async def _sidecar(path: str, body: dict[str, Any]) -> str:
    s = get_settings()
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post(f"{s.wa_sidecar_url.rstrip('/')}{path}", json=body,
                            headers={"x-sidecar-token": s.wa_sidecar_token})
    if r.status_code >= 400:
        raise WhatsAppError(f"sidecar {path} {r.status_code}: {r.text[:200]}")
    return r.json().get("id") or ""


async def on_whatsapp(phone_e164: str) -> bool:
    """Whether the number has a WhatsApp account. The Cloud API has no lookup, so it assumes yes."""
    if not baileys():
        return True
    s = get_settings()
    async with httpx.AsyncClient(timeout=15) as http:
        r = await http.post(f"{s.wa_sidecar_url.rstrip('/')}/check", json={"to": phone_e164},
                            headers={"x-sidecar-token": s.wa_sidecar_token})
    if r.status_code >= 400:
        raise WhatsAppError(f"sidecar /check {r.status_code}: {r.text[:200]}")
    return bool(r.json().get("exists"))


async def sidecar_status() -> dict[str, Any]:
    s = get_settings()
    try:
        async with httpx.AsyncClient(timeout=1.5) as http:
            r = await http.get(f"{s.wa_sidecar_url.rstrip('/')}/status",
                               headers={"x-sidecar-token": s.wa_sidecar_token})
        return r.json() if r.status_code == 200 else {"connected": False}
    except httpx.HTTPError:
        return {"connected": False}


# With a linked number there are no Meta templates, so the same moments go out as plain text.
TEMPLATE_TEXT = {
    "vyasji_sandesh": "Namaste {0}. Vyasa Ji ka ek chhota sa sandesh aaya hai.",
    "vyasji_gift_intro": "Namaste {0}. Aapke {1} ne aapke liye Vyasa Ji ko bheja hai. Roz subah paanch minute "
                         "ki pyaari si baatcheet. Suniye: 🙏",
    "vyasji_gift_first_call": "{0} ji, {1} ne aaj Vyasa Ji se pehli baar baat ki. Unki baatein sirf unki "
                              "rahengi. 🙏",
}


def _demo(phone_e164: str) -> bool:
    """Demo users (+999, no such country) are never messaged; the send is dropped, not failed."""
    if is_demo_phone(phone_e164):
        log.info("skipping WhatsApp send to demo user")
        return True
    return False


def _relay_skip(what: str) -> bool:
    if relay():
        log.info("relay mode: %s not sent (only the welcome goes through the live server)", what)
        return True
    return False


async def send_text(phone_e164: str, text: str) -> str:
    if _demo(phone_e164) or _relay_skip("text"):
        return ""
    if baileys():
        return await _sidecar("/send/text", {"to": phone_e164, "text": text})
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
    if _demo(phone_e164) or _relay_skip("voice note"):
        return ""
    if baileys():
        return await _sidecar("/send/voice", {"to": phone_e164, "audio_b64": base64.b64encode(ogg_opus).decode()})
    media_id = await upload_audio(ogg_opus)
    return await _post_message({"to": _to(phone_e164), "type": "audio", "audio": {"id": media_id}})


async def send_template(phone_e164: str, name: str, params: list[str], lang: str | None = None) -> str:
    if _demo(phone_e164) or _relay_skip(name):
        return ""
    if baileys():
        return await send_text(phone_e164, TEMPLATE_TEXT.get(name, "{0}").format(*params, "", ""))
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
    if media_id.startswith("s3:"):  # Baileys: the sidecar sent the bytes; the webhook parked them in S3
        from vyasa.integrations import storage

        return await storage.get(media_id.removeprefix("s3:")), "audio/ogg"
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
