"""Runtime configuration. Every value comes from the environment (prefix VYASA_ for our own
settings; third-party SDKs keep their conventional names such as ANTHROPIC_API_KEY)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VYASA_", env_file=".env", extra="ignore")

    env: str = "local"  # local | staging | prod
    public_base_url: str = "http://localhost:8000"  # used for blessing share links
    database_url: str = "postgresql+asyncpg://vyasa:vyasa@localhost:5432/vyasa"

    # Product rules
    trial_days: int = 21
    default_timezone: str = "Asia/Kolkata"
    ring_timeout_s: int = 45
    snooze_minutes: int = 10
    missed_call_retry_minutes: int = 10
    max_call_minutes: int = 8
    reminder_lead_minutes: int = 30
    schedule_lead_minutes: int = 10  # how far ahead the scheduler materialises a call row
    transcript_retention_days: int = 30
    call_audio_retention_hours: int = 24  # promise made on the onboarding screen
    link_code_ttl_minutes: int = 30

    # Claude. Opus 5.5 by default; the live-call route runs at low effort for latency.
    claude_model: str = "claude-opus-5-5"
    claude_live_effort: str = "low"
    claude_offline_effort: str = "medium"
    claude_fallbacks: bool = True  # server-side refusal fallback ("default" routing)

    # Voice providers
    sarvam_api_key: str = Field(default="", validation_alias="SARVAM_API_KEY")
    # Girish, devotional style (chosen by ear, 30 Nov): an unhurried elder. v4-flash voice names carry
    # the language, so English speakers get the same voice's English variant.
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_tts_speaker: str = "girish_hi_devotional"
    sarvam_tts_speaker_en: str = "girish_en_devotional"
    # 0.8 sounded sleepy and breathy in real calls (feedback, 30 Nov): a touch quicker, and a lower
    # temperature keeps the delivery steady instead of drawn-out.
    sarvam_tts_pace: float = 0.95
    sarvam_tts_temperature: float = 0.35
    sarvam_shloka_pace: float = 0.75  # verses are recited a little slower than talk
    sarvam_stt_model: str = "saaras:v4"

    # LiveKit (rooms for in-app calls, SIP for phone calls)
    livekit_url: str = Field(default="", validation_alias="LIVEKIT_URL")
    livekit_api_key: str = Field(default="", validation_alias="LIVEKIT_API_KEY")
    livekit_api_secret: str = Field(default="", validation_alias="LIVEKIT_API_SECRET")
    livekit_public_url: str = ""  # what the browser connects to, if different (e.g. ws://localhost:7880)
    livekit_agent_name: str = "vyas-ji"
    agent_idle_processes: int = 1
    # Tanpura under calls (0 turns it off); ducked to call_music_duck while Vyasa Ji speaks.
    call_music_level: float = 0.06  # halved after the first calls (Varun, 30 Nov): it should sit far behind his voice
    call_music_duck: float = 0.025
    livekit_sip_trunk_id: str = ""  # outbound trunk for PSTN calls (Exotel/Plivo/Vobiz)

    # WhatsApp. "baileys" (default): Hooly's linked number through the whatsapp/ sidecar; no
    # templates and no 24h window. "cloud": the official Cloud API (production path).
    wa_provider: str = "baileys"
    wa_sidecar_url: str = "http://whatsapp:3100"
    wa_sidecar_token: str = ""
    # wa_provider="relay": no linked number here; the live server sends the welcome (api/routes/relay.py).
    # The key is public on purpose (judges run with no .env); the server only ever sends its own fixed
    # welcome, capped per number and per day.
    wa_relay_url: str = "https://vyasaji.com/api/relay/welcome"
    wa_relay_key: str = "vyasa-ji-hackathon-relay"
    wa_relay_per_phone_per_day: int = 2
    wa_relay_per_day: int = 60
    # WhatsApp Cloud API
    wa_phone_number_id: str = ""
    wa_business_number: str = ""  # E.164 of Vyasa Ji's WhatsApp number, shown to users
    wa_access_token: str = ""
    wa_app_secret: str = ""  # verifies X-Hub-Signature-256 on webhooks
    wa_verify_token: str = ""  # webhook subscription handshake
    wa_api_version: str = "v23.0"
    wa_template_lang: str = "hi"
    wa_template_voice_note: str = "vyasji_sandesh"  # "Vyasa Ji ka sandesh aaya hai" + quick reply
    wa_template_gift_intro: str = "vyasji_gift_intro"
    wa_template_gift_first_call: str = "vyasji_gift_first_call"

    # Push (FCM HTTP v1) for the in-app incoming-call screen
    fcm_project_id: str = ""
    fcm_service_account_json: str = ""  # JSON content, injected from Secrets Manager

    # Storage: "local" (docker compose, a shared volume) or "s3" (AWS)
    storage_backend: str = "local"
    media_dir: str = "/data/media"
    media_base_url: str = ""  # default: {public_base_url}/api, i.e. through the web app's /api proxy
    media_signing_key: str = "dev-media-signing-key"
    s3_bucket: str = "vyasa-local"
    s3_endpoint_url: str | None = None  # MinIO locally, unset on AWS
    aws_region: str = "ap-south-1"

    # Ops
    internal_api_token: str = ""  # protects /internal endpoints (festival upload etc.)
    ops_alert_webhook_url: str = ""  # Slack-compatible incoming webhook for safety alerts
    gifts_per_day: int = 5
    # Wisdom repository items marked [V] ("check wording or reference before going live") stay out
    # until someone has checked them.
    wisdom_include_unverified: bool = False
    demo_login: bool = False  # POST /v1/auth/demo even while WhatsApp is linked
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
