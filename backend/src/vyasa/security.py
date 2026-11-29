from __future__ import annotations

import hashlib
import re
import secrets

import phonenumbers

# Crockford-ish alphabet without look-alikes; the code travels inside a WhatsApp message.
_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_link_code(length: int = 6) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def new_slug() -> str:
    return secrets.token_urlsafe(9)  # 12 chars, unguessable share links


class InvalidPhone(ValueError):
    pass


def normalize_phone(raw: str, default_region: str = "IN") -> str:
    try:
        num = phonenumbers.parse(raw, default_region)
    except phonenumbers.NumberParseException as exc:
        raise InvalidPhone(str(exc)) from exc
    if not phonenumbers.is_valid_number(num):
        raise InvalidPhone("not a valid number")
    return phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)


def mask_phone(e164: str) -> str:
    """+919839012345 -> +91 98390 12xxx (the Signup screen's "Jud gaye" line)."""
    digits = e164.removeprefix("+91")
    if len(digits) == 10:
        return f"+91 {digits[:5]} {digits[5:7]}xxx"
    return e164[:-3] + "xxx"


# Vyas Ji never asks for these; if a person says one anyway it must not reach storage or logs.
_OTP_CONTEXT = re.compile(r"(?i)\b(otp|pin|cvv|password|passcode)\b\D{0,20}(\d[\d\s-]{2,8}\d)")
_AADHAAR = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_CARD = re.compile(r"\b(?:\d[\s-]?){13,19}\b")
_LONG_DIGITS = re.compile(r"\b\d{9,}\b")  # account numbers and the like


def scrub_sensitive(text: str) -> str:
    text = _OTP_CONTEXT.sub(lambda m: m.group(0).replace(m.group(2), "[number hataya]"), text)
    text = _CARD.sub("[number hataya]", text)
    text = _AADHAAR.sub("[number hataya]", text)
    text = _LONG_DIGITS.sub("[number hataya]", text)
    return text
