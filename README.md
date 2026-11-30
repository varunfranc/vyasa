# vyasa

Vyasa Ji (व्यास जी): a calm elder who calls every morning for five minutes, in Hindi and Hinglish.
A short guided breath, one good thought from the old books, and a gentle talk about your day.

Live: **https://vyasaji.com**

## Run it

```sh
docker compose up --build
```

Then open **http://localhost:3000** (or `http://<your-host>:3000`). That one command starts the web
app and the whole backend: Postgres, a local LiveKit server, migrations, the API, the worker, the
voice agent and the WhatsApp sidecar.

No keys and no `.env` are needed. Without keys the app runs end to end: sign up with any phone
number, onboarding, and a scripted demo morning call. `GET /api/status` shows which features have
a key (`"llm": false` means "key not set").

WhatsApp needs nothing either: when onboarding is done, a welcome message arrives on the number you
signed up with, from Vyasa Ji's own WhatsApp number (+91 78922 49654). Your copy asks the live server
at vyasaji.com to send it; that is the only message relayed.

To turn on the real voice and conversation, copy `.env.example` to `.env` and add what you have:
`ANTHROPIC_API_KEY` (Claude), `SARVAM_API_KEY` (Hindi voice and speech-to-text), and optionally
LiveKit Cloud and a linked WhatsApp number. Every variable is listed and explained there.

| Folder | What |
|---|---|
| `apps/web/` | The app people use (Next.js): splash, introduction, onboarding, the call, blessings |
| `backend/` | API, scheduler/worker and LiveKit voice agent (Python). See `backend/README.md` |
| `whatsapp/` | WhatsApp sidecar (Baileys): sign-in, reminders, voice notes |
| `brand/` | Visual identity (Subah) and voice identity (persona, voice DNA) |
| `infra/` | Terraform and runbook for a cloud deployment. See `infra/README.md` |
| `docs/backend-architecture.md` | How a morning call works end to end, decisions, open questions |
