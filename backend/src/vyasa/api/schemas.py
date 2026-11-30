"""Request/response shapes. Field names follow the screens in .mockups/ so the UI can bind directly."""

from __future__ import annotations

from datetime import datetime, time

from pydantic import BaseModel, Field

from vyasa.models import CallStatus, Language, MemoryCategory


class AuthStartIn(BaseModel):
    ref: str | None = Field(default=None, description="Blessing slug when arriving from a forwarded blessing")


class AuthStartOut(BaseModel):
    code: str
    poll_secret: str
    wa_link: str  # wa.me link with "Namaste Vyasa Ji <code>" prefilled
    expires_at: datetime


class AuthPollIn(BaseModel):
    code: str
    poll_secret: str


class AuthPollOut(BaseModel):
    status: str  # pending | verified | expired
    token: str | None = None
    phone_masked: str | None = None  # "+91 98390 12xxx"
    vyas_ji_number: str | None = None  # to save as a contact
    needs_onboarding: bool | None = None


class OnboardingIn(BaseModel):
    """The seven questions on the "Getting to know you" screen."""

    name: str = Field(min_length=1, max_length=80)  # "Sunita ji"
    city: str | None = Field(default=None, max_length=80)
    household: str | None = Field(default=None, max_length=120)
    morning: str | None = Field(default=None, max_length=120)
    on_mind: str | None = Field(default=None, max_length=120)  # "how are your days going"
    comfort: str | None = Field(default=None, max_length=120)  # what gives them peace
    # Optional: the app now asks for the daily time after the first call (PATCH /me/settings).
    call_time: time | None = None
    wants_panchang: bool = True
    language: Language | None = None


class SettingsIn(BaseModel):
    call_time: time | None = None
    days: list[bool] | None = Field(default=None, min_length=7, max_length=7, description="Ravivaar first")
    language: Language | None = None
    include_tithi: bool | None = None
    include_rahu_kaal: bool | None = None
    include_reminders: bool | None = None
    include_food: bool | None = None
    include_faith: bool | None = None  # devotional lines and faith questions (wisdom flow)
    city: str | None = None
    lat: float | None = None
    lon: float | None = None


class MeOut(BaseModel):
    id: int
    phone_masked: str
    display_name: str | None
    language: Language
    city: str | None
    call_time: time | None
    days: list[bool]
    call_channel: str
    include_tithi: bool
    include_rahu_kaal: bool
    include_reminders: bool
    include_food: bool
    include_faith: bool
    onboarded: bool
    next_call_at: datetime | None
    day_number: int | None
    trial_days: int


class PushTokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=512)


class MemoryItem(BaseModel):
    id: int
    text: str


class MemoryGroup(BaseModel):
    category: MemoryCategory
    title: str  # Parivar | Sehat | Pasand | Dincharya | Aur
    items: list[MemoryItem]


class MemoriesOut(BaseModel):
    groups: list[MemoryGroup]


class TodayItem(BaseModel):
    kind: str  # tithi | rahu_kaal | reminder
    label: str
    value: str | None = None


class HomeOut(BaseModel):
    greeting: str  # "Suprabhat, Sunita ji"
    day_number: int | None
    trial_days: int
    next_call_label: str | None  # "Kal subah 6:30 par milte hain"
    next_call_at: datetime | None
    today: list[TodayItem]
    notice: str | None  # "Aapne teen din rahu kaal poochha. Ab se roz bataunga."
    festival_nudge: str | None  # "Parson Diwali. Apnon ko aashirvaad bhejiye"
    live_call_id: int | None


class CallJoinOut(BaseModel):
    call_id: int
    livekit_url: str
    token: str
    room: str


class CallOut(BaseModel):
    id: int
    kind: str
    status: CallStatus
    scheduled_for: datetime
    duration_s: int | None
    day_number: int | None
    thought: str | None = None
    evening_prompt: str | None = None
    reminders: list[dict] = []
    next_call_label: str | None = None


class SnoozeOut(BaseModel):
    retry_call_id: int
    retry_at: datetime


class BlessingIn(BaseModel):
    recipient_name: str = Field(min_length=1, max_length=80)
    occasion: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=200)


class BlessingOut(BaseModel):
    slug: str
    text: str
    audio_url: str
    audio_seconds: float | None
    share_url: str


class PublicBlessingOut(BaseModel):
    """The landing page. First names only; never a phone number."""

    sender_name: str
    recipient_name: str
    occasion: str | None
    text: str
    language: Language
    audio_url: str
    audio_seconds: float | None
    trial_days: int


class GiftIn(BaseModel):
    relation: str  # Mummy | Papa | Dadi / Nani | Dadaji / Nanaji
    recipient_name: str = Field(min_length=1, max_length=80)
    recipient_phone: str
    giver_name: str = Field(min_length=1, max_length=80)
    giver_relation_word: str | None = Field(default=None, max_length=24)  # "bete", "beti"
    consent: bool


class GiftOut(BaseModel):
    gift_id: int
    intro_text: str


class FestivalIn(BaseModel):
    on_date: str  # YYYY-MM-DD
    name: str
    blessing_nudge: bool = True
