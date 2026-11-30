"""FCM HTTP v1: a high-priority data message wakes the Android app into the full-screen
"Vyasa Ji call kar rahe hain" screen. The push carries only ids; the app fetches the room token
from the API when the person taps "Uthaiye"."""

from __future__ import annotations

import asyncio
import json
import logging
from functools import lru_cache

import httpx
from google.auth.transport.requests import Request
from google.oauth2 import service_account

from vyasa.config import get_settings

log = logging.getLogger(__name__)
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


class PushError(RuntimeError):
    pass


@lru_cache
def _credentials() -> service_account.Credentials:
    info = json.loads(get_settings().fcm_service_account_json)
    return service_account.Credentials.from_service_account_info(info, scopes=[SCOPE])


async def _access_token() -> str:
    creds = _credentials()
    if not creds.valid:
        await asyncio.to_thread(creds.refresh, Request())
    return creds.token


async def send_incoming_call(push_token: str, call_id: int, ttl_s: int) -> None:
    s = get_settings()
    if not s.fcm_project_id:
        log.warning("fcm not configured; skipping push for call %s", call_id)
        return
    body = {
        "message": {
            "token": push_token,
            "data": {"type": "incoming_call", "call_id": str(call_id)},
            "android": {"priority": "HIGH", "ttl": f"{ttl_s}s"},
        }
    }
    url = f"https://fcm.googleapis.com/v1/projects/{s.fcm_project_id}/messages:send"
    async with httpx.AsyncClient(timeout=10) as http:
        r = await http.post(url, json=body, headers={"Authorization": f"Bearer {await _access_token()}"})
    if r.status_code >= 400:
        raise PushError(f"fcm {r.status_code}: {r.text[:200]}")
