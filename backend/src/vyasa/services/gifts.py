"""Gift Vyasa Ji to parents. The recipient is called on their phone (they may not have the app).
Privacy promise on the Gift screen: the giver never sees the conversations, only that the first
call happened."""

from __future__ import annotations

from datetime import datetime, time

from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.models import CallChannel, Gift, User, UserStatus
from vyasa.services import jobs
from vyasa.services.users import get_or_create_by_phone, refresh_next_call

RELATIONS = ("Mummy", "Papa", "Dadi / Nani", "Dadaji / Nanaji")
DEFAULT_GIFT_CALL_TIME = time(7, 0)


class GiftError(ValueError):
    pass


def intro_text(recipient_name: str, giver_name: str, giver_relation_word: str | None) -> str:
    """Matches the Gift screen preview: "Namaste Kamla ji. Aapke bete Rahul ne mujhe aapke liye
    bheja hai. Kal subah saat baje main aapko call karunga." """
    giver = f"Aapke {giver_relation_word} {giver_name}" if giver_relation_word else giver_name
    return (
        f"Namaste {recipient_name}. {giver} ne mujhe aapke liye bheja hai. "
        "Kal subah saat baje main aapko call karunga."
    )


def honorific(name: str) -> str:
    name = name.strip()
    return name if name.lower().endswith(" ji") else f"{name} ji"


async def create_gift(
    session: AsyncSession, *, giver_user: User | None, giver_name: str, giver_phone_e164: str,
    giver_relation_word: str | None, recipient_name: str, recipient_phone_e164: str, relation: str,
    consent: bool, now: datetime,
) -> Gift:
    if not consent:
        raise GiftError("consent_required")
    if relation not in RELATIONS:
        raise GiftError("bad_relation")
    if recipient_phone_e164 == giver_phone_e164:
        raise GiftError("same_number")
    recipient, created = await get_or_create_by_phone(session, recipient_phone_e164)
    display = honorific(recipient_name)
    if created:
        recipient.status = UserStatus.INVITED
        recipient.display_name = display
        recipient.call_channel = CallChannel.PHONE
        recipient.call_time = DEFAULT_GIFT_CALL_TIME
        refresh_next_call(recipient, now)
    gift = Gift(
        giver_user_id=giver_user.id if giver_user else None, giver_name=giver_name.strip()[:80],
        giver_phone_e164=giver_phone_e164, giver_relation_word=giver_relation_word,
        recipient_user_id=recipient.id, relation=relation, consent_confirmed_at=now,
        intro_text=intro_text(recipient.display_name or display, giver_name.strip(), giver_relation_word),
    )
    session.add(gift)
    await session.flush()
    await jobs.enqueue(session, "gift_intro", {"gift_id": gift.id}, dedupe_key=f"gift_intro:{gift.id}")
    return gift
