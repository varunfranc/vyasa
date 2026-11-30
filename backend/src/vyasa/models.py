"""Database schema. Postgres is the only stateful dependency: it also serves as the job queue
(SELECT ... FOR UPDATE SKIP LOCKED), so there is no Redis to run."""

from __future__ import annotations

import enum
from datetime import date, datetime, time
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSONB, list[Any]: JSONB}


def _enum(e: type[enum.Enum]) -> Enum:
    return Enum(e, native_enum=False, length=24, values_callable=lambda x: [m.value for m in x])


class Language(enum.StrEnum):
    HINGLISH = "hinglish"
    HINDI = "hindi"
    EN = "en"


class UserStatus(enum.StrEnum):
    INVITED = "invited"  # created by a gift; has not spoken to Vyasa Ji yet
    ACTIVE = "active"
    PAUSED = "paused"  # said "band kijiye" / STOP, or trial ended without a plan
    DELETED = "deleted"


class CallChannel(enum.StrEnum):
    APP = "app"  # push -> incoming-call screen -> WebRTC room
    PHONE = "phone"  # PSTN via LiveKit SIP trunk


class CallKind(enum.StrEnum):
    SCHEDULED = "scheduled"
    RETRY = "retry"  # after a snooze or a missed ring
    ON_DEMAND = "on_demand"  # "Abhi baat kijiye"


class CallStatus(enum.StrEnum):
    SCHEDULED = "scheduled"
    RINGING = "ringing"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    MISSED = "missed"
    SNOOZED = "snoozed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ReminderStatus(enum.StrEnum):
    PENDING = "pending"
    SENT = "sent"
    CANCELLED = "cancelled"
    FAILED = "failed"


class JobStatus(enum.StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    DEAD = "dead"


class MemoryCategory(enum.StrEnum):
    PARIVAR = "parivar"
    SEHAT = "sehat"
    PASAND = "pasand"
    DINCHARYA = "dincharya"
    OTHER = "other"


def _now() -> Any:
    return func.now()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    phone_e164: Mapped[str] = mapped_column(String(20), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(80))  # how Vyasa Ji addresses them: "Sunita ji"
    language: Mapped[Language] = mapped_column(_enum(Language), default=Language.HINGLISH)
    city: Mapped[str | None] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Kolkata")
    status: Mapped[UserStatus] = mapped_column(_enum(UserStatus), default=UserStatus.ACTIVE)

    # Daily call
    call_time: Mapped[time | None] = mapped_column(Time)
    call_days_mask: Mapped[int] = mapped_column(SmallInteger, default=0b1111111)  # bit 0 = Monday
    call_channel: Mapped[CallChannel] = mapped_column(_enum(CallChannel), default=CallChannel.APP)
    next_call_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    # What the morning call includes ("Aaj ke din mein bataiye")
    include_tithi: Mapped[bool] = mapped_column(Boolean, default=True)
    include_rahu_kaal: Mapped[bool] = mapped_column(Boolean, default=False)
    include_reminders: Mapped[bool] = mapped_column(Boolean, default=True)
    include_food: Mapped[bool] = mapped_column(Boolean, default=False)
    # Devotional [D] lines and the faith questions (C9) are for faith opt-in users only.
    faith_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    rahu_kaal_asks: Mapped[int] = mapped_column(SmallInteger, default=0)  # 3 asks -> switch on

    # Lifecycle
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trial_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # first completed call
    entitled_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # paid plan, later
    referred_by_blessing_id: Mapped[int | None] = mapped_column(ForeignKey("blessings.id", use_alter=True, name="fk_users_referred_by_blessing", ondelete="SET NULL"))
    push_token: Mapped[str | None] = mapped_column(String(512))
    wa_last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 24h service window
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=_now(), onupdate=func.now()
    )

    memories: Mapped[list[Memory]] = relationship(back_populates="user", cascade="all, delete-orphan")


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LinkCode(Base):
    """WhatsApp signup: the app opens wa.me with a prefilled "Namaste Vyasa Ji <code>". When that
    message arrives the code is bound to the sender's number; the app polls with its secret."""

    __tablename__ = "link_codes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(12), unique=True)
    poll_secret_hash: Mapped[str] = mapped_column(String(64))
    referral_slug: Mapped[str | None] = mapped_column(String(24))
    # Phone sign-in: the number we messaged, and the hash of the tap-to-join token in that message.
    phone_e164: Mapped[str | None] = mapped_column(String(20), index=True)
    confirm_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Memory(Base):
    """What Vyasa Ji has understood about the person ("Vyasa Ji aapke baare mein")."""

    __tablename__ = "memories"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[MemoryCategory] = mapped_column(_enum(MemoryCategory))
    text: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(16))  # onboarding | call | whatsapp
    source_call_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    user: Mapped[User] = relationship(back_populates="memories")


class Call(Base):
    __tablename__ = "calls"
    __table_args__ = (
        UniqueConstraint("user_id", "scheduled_for", "kind", name="uq_call_slot"),
        Index("ix_calls_status_scheduled_for", "status", "scheduled_for"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[CallKind] = mapped_column(_enum(CallKind))
    channel: Mapped[CallChannel] = mapped_column(_enum(CallChannel))
    status: Mapped[CallStatus] = mapped_column(_enum(CallStatus), default=CallStatus.SCHEDULED)
    attempt: Mapped[int] = mapped_column(SmallInteger, default=1)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    room_name: Mapped[str | None] = mapped_column(String(64), unique=True)
    ringing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(String(40))
    day_number: Mapped[int | None] = mapped_column(SmallInteger)
    # After-call screen: {"thought": ..., "evening_prompt": ..., "reminders": [...], "summary": ...}
    summary: Mapped[dict[str, Any] | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    @property
    def duration_s(self) -> int | None:
        if self.started_at and self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds())
        return None


class CallTurn(Base):
    """Transcript lines. Purged after transcript_retention_days. Audio itself is never stored."""

    __tablename__ = "call_turns"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    speaker: Mapped[str] = mapped_column(String(8))  # vyas | user
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now(), index=True)


class Reminder(Base):
    __tablename__ = "reminders"
    __table_args__ = (Index("ix_reminders_due", "status", "remind_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(200))  # "Riya ko tuition se lena"
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[ReminderStatus] = mapped_column(_enum(ReminderStatus), default=ReminderStatus.PENDING)
    source: Mapped[str] = mapped_column(String(16))  # call | whatsapp | app
    source_call_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


class Blessing(Base):
    """An aashirvaad voice note a user sends to someone. The public landing page is keyed by slug
    and shows only first names, the text and the audio: never phone numbers."""

    __tablename__ = "blessings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(24), unique=True)
    sender_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    sender_name: Mapped[str] = mapped_column(String(80))
    recipient_name: Mapped[str] = mapped_column(String(80))
    occasion: Mapped[str | None] = mapped_column(String(80))
    language: Mapped[Language] = mapped_column(_enum(Language))
    text: Mapped[str] = mapped_column(Text)
    audio_key: Mapped[str | None] = mapped_column(String(200))
    audio_seconds: Mapped[float | None] = mapped_column(Float)
    plays: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


class Gift(Base):
    """A son or daughter gifting Vyasa Ji to a parent. The giver never sees the conversations:
    they only hear that the first call happened."""

    __tablename__ = "gifts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    giver_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    giver_name: Mapped[str] = mapped_column(String(80))
    giver_phone_e164: Mapped[str] = mapped_column(String(20))
    giver_relation_word: Mapped[str | None] = mapped_column(String(24))  # "bete", "beti"
    recipient_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    relation: Mapped[str] = mapped_column(String(24))  # Mummy | Papa | Dadi / Nani | Dadaji / Nanaji
    consent_confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    intro_text: Mapped[str] = mapped_column(Text)
    intro_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_call_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


class PendingVoiceNote(Base):
    """A voice note that could not be sent because the WhatsApp 24h service window was closed.
    We send a template with a "Suniye" button instead; the reply opens the window and we deliver."""

    __tablename__ = "pending_voice_notes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    audio_key: Mapped[str] = mapped_column(String(200))
    caption: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Festival(Base):
    __tablename__ = "festivals"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    on_date: Mapped[date] = mapped_column(Date, unique=True)
    name: Mapped[str] = mapped_column(String(80))  # Roman Hindi, e.g. "Diwali"
    blessing_nudge: Mapped[bool] = mapped_column(Boolean, default=True)


class WisdomEvent(Base):
    """One problem worked through in one conversation (wisdom repository, INDEX.md). Drives the
    14-day no-repeat window, "raised 3 times in 7 days becomes L2", the L2 voice note and the next
    call's status check."""

    __tablename__ = "wisdom_events"
    __table_args__ = (Index("ix_wisdom_events_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    call_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"))
    code: Mapped[str] = mapped_column(String(8))  # "C1.1"
    slots: Mapped[dict[str, Any]] = mapped_column(default=dict)
    permission: Mapped[str] = mapped_column(String(8), default="none")
    line_id: Mapped[str | None] = mapped_column(String(40))  # shared on the call
    katha_id: Mapped[str | None] = mapped_column(String(40))  # told in the L2 voice note
    l2_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


class SafetyEvent(Base):
    """An L3 safety override, logged for human review."""

    __tablename__ = "safety_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    call_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(16))  # self_harm | abuse | medical | scam
    source: Mapped[str] = mapped_column(String(16))  # phrase | model
    excerpt: Mapped[str] = mapped_column(String(300))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


class ProcessedWebhook(Base):
    """Idempotency for at-least-once webhooks (WhatsApp retries)."""

    __tablename__ = "processed_webhooks"

    external_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_ready", "status", "run_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[JobStatus] = mapped_column(_enum(JobStatus), default=JobStatus.QUEUED)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    max_attempts: Mapped[int] = mapped_column(SmallInteger, default=5)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    dedupe_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
