# Vyas ji web app

Mobile-first web app for Vyas ji (Next.js 16). Screens: splash, intro, WhatsApp signup, getting to know you, incoming call, morning call, after the call, home, aapke baare mein, settings, blessing landing (`/b/[slug]`) and gift.

## Run

```bash
# whole thing, from the repo root (no keys or .env needed)
docker compose up --build      # http://localhost:3000

# or just the web app
cd apps/web && npm install && npm run dev
```

With no backend running, the app switches to demo mode: data comes from `src/lib/mock.ts`, the call plays a scripted conversation read by the phone's voice, and screens show "Demo mode" / "key not set".

## How it fits together

- **Design system:** `scripts/sync-brand.mjs` copies `brand/design-system` (tokens, components, art slots) into the app before `dev` and `build`. Edit the brand folder, never the copies. Final art in `brand/design-system/assets/final/` replaces placeholders automatically.
- **API:** `src/app/api/[...path]/route.ts` proxies `/api/*` to `${API_URL}/v1/*` (the FastAPI backend in `backend/`). The typed client is `src/lib/api.ts`; shapes are in `src/lib/types.ts`.
- **Calls:** `src/lib/useLiveCall.ts` joins the LiveKit room. Captions come from the `lk.transcription` text stream, and the call stage from the agent's `vj.stage` attribute.
- **Language:** `src/lib/i18n.tsx`. Hinglish (Roman) by default, Hindi and English as options. Copy follows `brand/voice`.
- **Theme:** the evening skin (Sandhya) turns on from 6 pm to 5 am; `?theme=subah|sandhya` forces one.

## Env

| Variable | Default | Use |
|---|---|---|
| `API_URL` | `http://localhost:8000` | Backend base URL for the `/api` proxy (read at runtime) |
