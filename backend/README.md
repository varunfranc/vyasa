# Vyas Ji backend

API, scheduler/worker and voice agent for Vyas Ji. Architecture and decisions: [`docs/backend-architecture.md`](../docs/backend-architecture.md). Infrastructure: [`infra/README.md`](../infra/README.md).

## Run locally
```sh
docker compose up --build     # no .env needed: postgres, livekit, migrations, api (:8000), worker, agent, whatsapp (:3100)
open http://localhost:8000/docs
open "http://localhost:3100/qr?token=dev-sidecar-token"   # link Vyas ji's WhatsApp (Hooly's number)
```
With no keys, `GET /v1/status` reports what's missing and everything else runs. Add `ANTHROPIC_API_KEY` and `SARVAM_API_KEY` (see `.env.example`) for real calls and voice notes.

## Develop
```sh
uv sync
docker compose up -d postgres            # tests use localhost:55432/vyasa_test
docker compose exec postgres createdb -U vyasa vyasa_test
uv run pytest                            # 64 tests, real Postgres, external services faked
uv run ruff check src tests
uv run alembic revision --autogenerate -m "..."   # after changing models.py
```

## Layout
```
src/vyasa/
  api/           FastAPI routes, one file per screen group; schemas.py mirrors the mockups
  services/      business rules: calls lifecycle, users/context, messaging (24h window), gifts, blessings, inbound WhatsApp, job queue
  llm/           persona.py (Vyas Ji's prompt, from brand/voice), live turns, post-call extraction, WhatsApp chat, blessings
  agent/         LiveKit voice agent (main.py) and its pure helpers (convo.py)
  worker/        scheduler tick + job consumers; handlers.py has every job
  domain/        panchang, schedule, Hindi spoken time, cities: pure, no I/O
  integrations/  WhatsApp Cloud API, Sarvam REST, LiveKit, FCM, S3
```

## Where to change things
- **What Vyas Ji says and how:** `llm/persona.py`. Keep it in step with `brand/voice/voice-dna.md`.
- **Call timing rules** (ring timeout, snooze, retry, max length, trial days): `config.py`, all overridable with `VYASA_*` env vars.
- **Model:** `VYASA_CLAUDE_MODEL`, `VYASA_CLAUDE_LIVE_EFFORT`.
- **Voice:** `VYASA_SARVAM_TTS_SPEAKER`, `VYASA_SARVAM_TTS_PACE`.
