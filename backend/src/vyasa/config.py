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
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "shubh"
    sarvam_tts_pace: float = 0.9  # slightly slower than default: Vyas Ji is never rushed
    sarvam_stt_model: str = "saaras:v4"

    # LiveKit (rooms for in-app calls, SIP for phone calls)
    livekit_url: str = Field(default="", validation_alias="LIVEKIT_URL")
    livekit_api_key: str = Field(default="", validation_alias="LIVEKIT_API_KEY")
    livekit_api_secret: str = Field(default="", validation_alias="LIVEKIT_API_SECRET")
    livekit_agent_name: str = "vyas-ji"
    livekit_sip_trunk_id: str = ""  # outbound trunk for PSTN calls (Exotel/Plivo/Vobiz)

    # WhatsApp Cloud API
    wa_phone_number_id: str = ""
    wa_business_number: str = ""  # E.164 of Vyas Ji's WhatsApp number, shown to users
    wa_access_token: str = ""
    wa_app_secret: str = ""  # verifies X-Hub-Signature-256 on webhooks
    wa_verify_token: str = ""  # webhook subscription handshake
    wa_api_version: str = "v23.0"
    wa_template_lang: str = "hi"
    wa_template_voice_note: str = "vyasji_sandesh"  # "Vyas ji ka sandesh aaya hai" + quick reply
    wa_template_gift_intro: str = "vyasji_gift_intro"
    wa_template_gift_first_call: str = "vyasji_gift_first_call"

    # Push (FCM HTTP v1) for the in-app incoming-call screen
    fcm_project_id: str = ""
    fcm_service_account_json: str = ""  # JSON content, injected from Secrets Manager

    # Storage
    s3_bucket: str = "vyasa-local"
    s3_endpoint_url: str | None = None  # MinIO locally, unset on AWS
    aws_region: str = "ap-south-1"

    # Ops
    internal_api_token: str = ""  # protects /internal endpoints (festival upload etc.)
    ops_alert_webhook_url: str = ""  # Slack-compatible incoming webhook for safety alerts
    gifts_per_day: int = 5
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
