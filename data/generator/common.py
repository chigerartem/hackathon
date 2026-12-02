"""Shared state and helpers for the Betreuungsverein dataset generator."""
from __future__ import annotations

import calendar
import random
from collections import defaultdict
import re
import unicodedata
from datetime import date, timedelta

from faker import Faker

TODAY = date(2026, 12, 2)
LEDGER_START = date(2025, 1, 1)  # bank statements and bookkeeping are covered from here
REGELSATZ = 563.00               # standard needs rate, level 1 (2025 and 2026)
BARBETRAG = 152.01               # personal allowance for nursing-home residents (27 % of Regelsatz)
SCHONVERMOEGEN = 10_000.00       # protected assets limit (SGB XII / VBVG "mittellos")
KM_RATE = 0.30                   # travel allowance per km

r = random.Random()
fake = Faker("de_DE")

DB: dict[str, list[dict]] = defaultdict(list)
_ids: dict[str, int] = {}


def seed(n: int) -> None:
    r.seed(n)
    Faker.seed(n)


def table(name: str) -> list[dict]:
    return DB.setdefault(name, [])


def add(name: str, row: dict) -> dict:
    table(name).append(row)
    return row


def nid(prefix: str, width: int = 4) -> str:
    _ids[prefix] = _ids.get(prefix, 0) + 1
    return f"{prefix}-{_ids[prefix]:0{width}d}"


# ---------------------------------------------------------------- dates
def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_years(d: date, n: int) -> date:
    return add_months(d, 12 * n)


def rdate(a: date, b: date) -> date:
    return a + timedelta(days=r.randint(0, max(0, (b - a).days)))


def workday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def last_workday(y: int, m: int) -> date:
    d = date(y, m, calendar.monthrange(y, m)[1])
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def month_end(y: int, m: int) -> date:
    return date(y, m, calendar.monthrange(y, m)[1])


def months_between(a: date, b: date) -> list[tuple[int, int]]:
    """All (year, month) from the month of a to the month of b inclusive."""
    out, d = [], date(a.year, a.month, 1)
    while d <= b:
        out.append((d.year, d.month))
        d = add_months(d, 1)
    return out


def quarter_of(d: date) -> tuple[int, int]:
    return d.year, (d.month - 1) // 3 + 1


def fdate(d: date | str | None) -> str:
    if not d:
        return ""
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return f"{d.day} {d.strftime('%B')} {d.year}"


# ---------------------------------------------------------------- random
def wchoice(pairs):
    items, weights = zip(*pairs)
    return r.choices(items, weights)[0]


def chance(p: float) -> bool:
    return r.random() < p


def eur(x: float) -> float:
    return round(x + 1e-9, 2)


def money(x: float) -> str:
    return f"EUR {x:,.2f}"


# ---------------------------------------------------------------- text / ids
def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("ß", "ss")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def fslug(s: str) -> str:
    """Filename-safe slug that keeps capitals."""
    s = unicodedata.normalize("NFKD", s.replace("ß", "ss")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def iban() -> str:
    bban = f"{r.randint(10000000, 89999999)}{r.randint(0, 9999999999):010d}"
    check = 98 - int(bban + "131400") % 97  # D=13, E=14
    return f"DE{check:02d}{bban}"


def fmt_iban(i: str) -> str:
    return " ".join(i[k:k + 4] for k in range(0, len(i), 4))


CITIES = [
    {"name": "Köln", "plz": (50667, 51149), "w": 6, "area": "0221"},
    {"name": "Bonn", "plz": (53111, 53229), "w": 3, "area": "0228"},
    {"name": "Leverkusen", "plz": (51371, 51381), "w": 1, "area": "0214"},
    {"name": "Bergisch Gladbach", "plz": (51427, 51469), "w": 1, "area": "02202"},
]


def pick_city() -> dict:
    return wchoice([(c, c["w"]) for c in CITIES])


def city(name: str) -> dict:
    return next(c for c in CITIES if c["name"] == name)


def phone(c: dict | None = None) -> str:
    if c and chance(0.75):
        return f"+49 {c['area'][1:]} {r.randint(100000, 9999999)}"
    return f"+49 1{r.choice(['51', '52', '57', '60', '62', '70', '72', '76'])} {r.randint(1000000, 99999999)}"


def address(c: dict | None = None) -> dict:
    c = c or pick_city()
    return {"street": f"{fake.street_name()} {fake.building_number()}", "plz": str(r.randint(*c["plz"])), "city": c["name"]}


def person(female: bool | None = None) -> tuple[str, str, bool]:
    if female is None:
        female = chance(0.5)
    return (fake.first_name_female() if female else fake.first_name_male()), fake.last_name(), female
