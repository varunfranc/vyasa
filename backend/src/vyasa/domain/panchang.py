"""Tithi and rahu kaal, computed locally from sun and moon positions (pyephem), so there is no
third-party panchang API to depend on.

- Tithi: the lunar day prevailing at local sunrise. Each tithi is 12 degrees of moon-minus-sun
  elongation. The ayanamsa cancels out in the difference, so tropical longitudes are fine.
- Rahu kaal: daylight (sunrise to sunset) split into eight equal parts; the part depends on the
  weekday (Mon 2, Tue 7, Wed 5, Thu 6, Fri 4, Sat 3, Sun 8).

These match published panchangs to within a minute or two for rahu kaal. Tithi can differ from a
printed panchang on days when a tithi changes within minutes of sunrise; that is acceptable for a
conversational mention, not for muhurat advice (which Vyasa Ji does not give).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import ephem

TITHI_NAMES = [
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi", "Saptami", "Ashtami",
    "Navami", "Dashami", "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi",
]  # fmt: skip

# 1-indexed eighth of the day, by Python weekday (Monday = 0)
RAHU_KAAL_PART = {0: 2, 1: 7, 2: 5, 3: 6, 4: 4, 5: 3, 6: 8}


@dataclass(frozen=True)
class Tithi:
    number: int  # 1..30
    paksha: str  # "Shukla" | "Krishna"
    name: str  # "Ekadashi", "Purnima", "Amavasya"

    @property
    def label(self) -> str:
        if self.name in ("Purnima", "Amavasya"):
            return self.name
        return f"{self.paksha} {self.name}"


@dataclass(frozen=True)
class DayPanchang:
    on: date
    sunrise: datetime
    sunset: datetime
    tithi: Tithi
    rahu_kaal_start: datetime
    rahu_kaal_end: datetime


def _observer(lat: float, lon: float) -> ephem.Observer:
    obs = ephem.Observer()
    obs.lat, obs.lon = str(lat), str(lon)
    obs.pressure = 0
    obs.horizon = "-0:34"  # standard refraction; matches almanac sunrise
    return obs


def _to_local(d: ephem.Date, tz: ZoneInfo) -> datetime:
    return d.datetime().replace(tzinfo=ZoneInfo("UTC")).astimezone(tz)


def sun_times(on: date, lat: float, lon: float, tz: ZoneInfo) -> tuple[datetime, datetime]:
    obs = _observer(lat, lon)
    local_midnight = datetime.combine(on, time(0), tz).astimezone(ZoneInfo("UTC"))
    obs.date = ephem.Date(local_midnight.replace(tzinfo=None))
    sun = ephem.Sun()
    sunrise = _to_local(obs.next_rising(sun), tz)
    sunset = _to_local(obs.next_setting(sun), tz)
    return sunrise, sunset


def tithi_at(moment: datetime) -> Tithi:
    utc = moment.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    d = ephem.Date(utc)
    sun, moon = ephem.Sun(d), ephem.Moon(d)
    sun_lon = ephem.Ecliptic(sun, epoch=d).lon
    moon_lon = ephem.Ecliptic(moon, epoch=d).lon
    elongation = math.degrees(moon_lon - sun_lon) % 360.0
    number = int(elongation // 12) + 1  # 1..30
    paksha = "Shukla" if number <= 15 else "Krishna"
    if number == 15:
        name = "Purnima"
    elif number == 30:
        name = "Amavasya"
    else:
        name = TITHI_NAMES[(number - 1) % 15]
    return Tithi(number=number, paksha=paksha, name=name)


def rahu_kaal(sunrise: datetime, sunset: datetime) -> tuple[datetime, datetime]:
    part = RAHU_KAAL_PART[sunrise.weekday()]
    eighth = (sunset - sunrise) / 8
    start = sunrise + eighth * (part - 1)
    return start, start + eighth


def panchang_for(on: date, lat: float, lon: float, tz_name: str) -> DayPanchang:
    tz = ZoneInfo(tz_name)
    sunrise, sunset = sun_times(on, lat, lon, tz)
    rk_start, rk_end = rahu_kaal(sunrise, sunset)
    return DayPanchang(
        on=on,
        sunrise=sunrise,
        sunset=sunset,
        tithi=tithi_at(sunrise),
        rahu_kaal_start=rk_start,
        rahu_kaal_end=rk_end,
    )


def round_to_5min(dt: datetime) -> datetime:
    """Spoken times are rounded: "saadhe das baje", not 10:31."""
    minutes = round((dt.minute + dt.second / 60) / 5) * 5
    return dt.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=minutes)
