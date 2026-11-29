# Vyas Ji backend

API, scheduler/worker and voice agent for Vyas Ji. Architecture and decisions: [`docs/backend-architecture.md`](../docs/backend-architecture.md). Infrastructure: [`infra/README.md`](../infra/README.md).

## Run locally
```sh
cp .env.example .env          # add ANTHROPIC_API_KEY, SARVAM_API_KEY, LIVEKIT_*, WhatsApp keys
docker compose up --build     # postgres, minio, migrations, api (:8000), worker, agent
open http://localhost:8000/docs
```
Without provider keys, the API, scheduling and memories all work; anything that speaks or sends fails in its job and is retried.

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
