# Vyas Ji backend: architecture v1

What the backend does for each screen in `.mockups/project`, how a morning call works end to end, and the decisions behind it. Code lives in `backend/`, infrastructure in `infra/terraform/`.

## Shape

```
 Android app ──HTTPS──▶ ALB ─▶ api (FastAPI) ─┐
 WhatsApp (Meta) ─webhook─▶ api ──────────────┤
                                              ▼
                                      Postgres (RDS) ◀── worker (scheduler + job queue)
                                              ▲                │  WhatsApp, FCM push,
                                              │                │  Sarvam TTS, Claude
 LiveKit Cloud (India) ◀──── agent (Vyas Ji) ─┘                ▼
   ▲   ▲  WebRTC (app)                                     media volume / S3 (voice notes, blessings)
   │   └─ SIP trunk (phone calls, Exotel/Plivo/Vobiz)
```

One Docker image, three processes:

| Process | What it does |
|---|---|
| `vyasa-api` | REST API for the app, the WhatsApp webhook, the public blessing landing data |
| `vyasa-worker` | Every 20 s: materialises due calls, queues due reminders, sweeps stuck calls, purges old data. Runs the job queue (dispatch call, post-call, reminders, gifts, inbound WhatsApp) |
| `vyasa-agent` | LiveKit agent worker. Joins each call room as Vyas Ji: Sarvam speech-to-text, Claude, Sarvam text-to-speech |

Postgres is the only stateful dependency. It also serves as the job queue (`FOR UPDATE SKIP LOCKED`), so there is no Redis or SQS to run, and every replica of every process can run safely in parallel.

## Screens to endpoints

| Screen (mockups) | Endpoint(s) |
|---|---|
| 3 · Signup with WhatsApp | `POST /v1/auth/start` → `wa_link` with "Namaste Vyas ji ABC123" prefilled; the person sends it; the app polls `POST /v1/auth/poll` and gets a session token. No OTP, no password. |
| 4 · Getting to know you | `POST /v1/me/onboarding` (name, city, household, morning, on_mind, call_time, wants_panchang). Answers become memories. |
| 5 · Vyas ji calling | FCM push `{type: incoming_call, call_id}` → `POST /v1/calls/{id}/answer` ("Uthaiye") returns a LiveKit token; `POST /v1/calls/{id}/snooze` ("Thodi der mein") rings again in 10 min |
| 6 · Morning call | LiveKit room; the agent speaks first. Captions on the `lk.transcription` text stream; the agent participant attribute `vj.stage` is `saans` / `vichaar` / `baatcheet` / `aaj` / `shaam`, then `closing` |
| (any) | `GET /v1/status`: which integrations are configured, booleans only, so the app can show a demo call when keys are missing |
| 7 · After the call | `GET /v1/calls/latest`: thought, evening prompt, reminders, day N/21 |
| 8 · The day on WhatsApp | Reminders as voice notes; free-text and voice-note chat with Vyas Ji; "Gupta ji ke liye sandesh" makes a blessing; BAND/SHURU |
| 9 · Home (Aaj) | `GET /v1/home`: greeting, day N/21, next call label, tithi, rahu kaal, today's reminders, notice, festival nudge, `live_call_id`. "Abhi baat kijiye" is `POST /v1/calls`. |
| 10 · Vyas ji aapke baare mein | `GET /v1/me/memories` (grouped), `DELETE /v1/me/memories/{id}` ("Bhool jaiye"), `DELETE /v1/me/memories` ("Sab bhool jaiye") |
| 11 · Settings | `PATCH /v1/me/settings` (time, days with Ravivaar first, language, the four toggles) |
| Blessing landing | `GET /v1/public/blessings/{slug}`: first names, text, audio. Never a phone number. |
| Gift to parents | `POST /v1/gifts` (giver signs in with WhatsApp first) |

Full schema at `/docs` on any non-prod API.

## A morning call, end to end

1. **Schedule.** Each user has an indexed `next_call_at`. The worker picks up users due in the next 10 minutes, inserts a `Call` (unique per user and slot, so a double tick cannot double-call), queues `dispatch_call` for the exact minute, and advances `next_call_at`. Users past the 21-day trial without a plan are not scheduled.
2. **Dispatch.** The worker creates the LiveKit room, dispatches the `vyas-ji` agent into it, and either pushes the incoming-call screen (app) or leaves the agent to dial the number over SIP (phone, or app users with no push token).
3. **Ring.** The agent waits 45 s. No answer → `MISSED` and exactly **one** retry 10 minutes later (never chase people). "Thodi der mein" → `SNOOZED` and the same single retry.
4. **Talk.** The agent's `llm_node` streams Claude's reply straight into TTS. The system prompt is the voice DNA (cached prefix) plus this person's context: name, today's tithi or rahu kaal if switched on, memories, today's reminders, yesterday's evening question, first-call AI disclosure, a gentle "Kal nahin mile" if a day was missed.
   - Endpointing is long (1–4 s): older speakers pause mid-thought.
   - Silence (6 s): first a gentle nudge without repeating the question, then "Koi baat nahin. Aaj rehne dijiye."
   - Time: a note at about 4.5 min moves to the closing; a hard cap at `max_call_minutes`.
   - Closing ritual: Claude says "Aaj ke liye bas itna. Dhyan rakhiyega. Dhanyavaad." and calls `end_call`; the agent plays a generated bell, waits 2 s, then hangs up. This answers the open question in `brand/voice`: the bell is synthesised in code, no voice-stack support needed.
5. **After.** The transcript (with OTP, Aadhaar and card numbers scrubbed) is saved and a `post_call` job runs one structured-output Claude request: thought of the day, evening prompt, new memories, memories to forget ("yeh baat bhool jaiye"), reminders with resolved times, rahu-kaal asks (three asks switch it on, with the Home notice), stop requests (confirmed by WhatsApp, never acted on silently), and a wellbeing flag (crisis → ops alert).
6. **Through the day.** Reminders go out 30 minutes early as WhatsApp voice notes, with the time spoken in Hindi ("साढ़े तीन बजे").

## Decisions

| Decision | Why |
|---|---|
| **Python + FastAPI + SQLAlchemy async** | The voice frameworks (LiveKit Agents, Pipecat) are Python-first; one language across API, worker and agent. |
| **LiveKit (Cloud, India region)** for calls | One stack for in-app WebRTC and PSTN over SIP; agent dispatch, turn detection and interruption handling built in. Self-hosting LiveKit is possible later without code changes. |
| **Sarvam** for speech (`saaras` STT, `bulbul` TTS) | Built for Indian languages and Hindi-English code-mixing; Indian data residency. The voice is one setting (`VYASA_SARVAM_TTS_SPEAKER`). |
| **Claude Opus 5.5** for every model call | Live turns run at `effort: low` for latency; extraction at `medium`. Server-side refusal fallback is on (`fallbacks: "default"`), so a safety decline is answered by a fallback model instead of silence. The model is one env var (`VYASA_CLAUDE_MODEL`). |
| **Postgres as the queue** | Fewer moving parts. `SKIP LOCKED` claims, exponential backoff, dead letters, dedupe keys for webhooks and dispatches. |
| **WhatsApp through Hooly's linked number (Baileys)** for the demo | Decided with Varun: Vyas ji takes over Hooly's number. A small Node sidecar (`whatsapp/`, ported from `~/Work/ferry`) keeps the session and talks to the backend over HTTP. No templates and no 24-hour window. It refuses to run as any number outside `VYASA_WA_ALLOWED_NUMBERS` (Hooly's lesson). Risk: unofficial, so a linked number can be banned for cold outbound; gifts are consent-gated and rate-limited. Production path: set `VYASA_WA_PROVIDER=cloud` (official API, templates in `infra/README.md`). |
| **Demo deployment: docker compose** (one command, no keys) | Postgres, a local LiveKit server, api, worker, agent, the WhatsApp sidecar; media on a shared volume behind signed links. Runs on the Hetzner box. The AWS Terraform in `infra/` is the production plan, not used for the demo. |
| **AWS Mumbai (ap-south-1), ECS Fargate, RDS, S3** | Latency to users and DPDP data residency. Fargate means no servers to patch. |
| **Panchang computed locally** (pyephem) | No third-party API to fail at 6:30 am. Tithi at sunrise and rahu kaal by weekday; verified against known Purnima and Amavasya dates. |

## Privacy and safety, as built

- **Audio is never stored.** Calls are not recorded. Only text transcripts are kept, for 30 days (`VYASA_TRANSCRIPT_RETENTION_DAYS`), and voice-note files expire through S3 lifecycle rules.
- Sensitive numbers are scrubbed before storage and before extraction. The persona never asks for them and stops people who start to share one.
- "Bhool jaiye" is a hard delete, on screen, on WhatsApp, and in a call (applied after the call).
- Gift givers learn only that the first call happened, never what was said.
- Account deletion is a hard delete with cascades (`DELETE /v1/me`).
- Crisis language in a call: in the moment, Vyas Ji shares Tele-MANAS (14416) calmly; afterwards an ops alert goes to `VYASA_OPS_ALERT_WEBHOOK_URL`.
- Logs never contain transcripts or message bodies.

## Open questions for the team

1. **Phone calls vs app calls.** The Signup screen says "Isi par Vyas ji call karenge" (a phone call), while the Incoming screen is an in-app call. Both are built; the default is app when a push token exists, else phone. PSTN needs an Indian SIP trunk with a DLT-registered caller ID (Exotel, Plivo or Vobiz), which takes weeks to provision. **Start this now.**
2. **WhatsApp templates** must be approved by Meta before launch (exact text in `infra/README.md`).
3. **Latency.** Opus 5.5 at low effort is the default. If the first audio of a reply is slower than about 1.5 s on real calls, try a smaller model for live turns only (`VYASA_CLAUDE_MODEL` per process). That is a product call; measure first.
4. **After the trial.** Day 22 simply stops scheduling. Pricing and payment are not designed yet, and `entitled_until` is ready for them.
5. **Festival dates** vary by region and tradition, so they are curated (`PUT /internal/festivals`), not computed.
6. **Food tip ("Aaj kya khaayein")** has a toggle, but no content source is decided.
7. **WhatsApp chat memory.** Replies use the person's memories but no message history yet. Add a short rolling history if conversations need it.
