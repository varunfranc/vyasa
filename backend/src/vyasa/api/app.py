from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from vyasa.api.routes import auth, calls, home, me, relay, sharing, webhooks
from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.integrations import whatsapp


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = FastAPI(title="Vyasa Ji API", version="0.1.0",
                  docs_url="/docs" if settings.env != "prod" else None, redoc_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    for r in (auth.router, me.router, home.router, calls.router, sharing.router, webhooks.router, relay.router):
        app.include_router(r)

    @app.get("/healthz", include_in_schema=False)
    async def healthz() -> dict:
        return {"ok": True}

    @app.get("/v1/status", tags=["meta"])
    async def integrations_status() -> dict[str, bool]:
        """Which integrations are configured (booleans only, never values). The app shows
        "key not set" and falls back to a demo call when llm or livekit is false."""
        s = get_settings()
        if whatsapp.relay():
            wa = bool(s.wa_relay_url)  # the welcome goes out through the live server's number
        elif whatsapp.baileys():
            wa = bool(s.wa_sidecar_token) and bool((await whatsapp.sidecar_status()).get("connected"))
        else:
            wa = bool(s.wa_access_token and s.wa_phone_number_id)
        return {
            "llm": bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")),
            "stt": bool(s.sarvam_api_key),
            "tts": bool(s.sarvam_api_key),
            "whatsapp": wa,  # baileys: true only while the number is actually linked
            "livekit": bool(s.livekit_url and s.livekit_api_key and s.livekit_api_secret),
        }

    @app.get("/readyz", include_in_schema=False)
    async def readyz() -> dict:
        async with session_scope() as s:
            await s.execute(text("select 1"))
        return {"ok": True}

    return app


app = create_app()


def run() -> None:
    import uvicorn

    uvicorn.run("vyasa.api.app:app", host="0.0.0.0", port=8000, proxy_headers=True, forwarded_allow_ips="*")
