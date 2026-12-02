#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["faker>=30"]
# ///
"""Synthetic dataset for a German legal guardianship (rechtliche Betreuung) system.

Every person, account, case number and record is fictional. Same seed -> same data.

    uv run data/generator/generate.py                     # 150 wards, seed 42
    uv run data/generator/generate.py --wards 400 --seed 7
"""
from __future__ import annotations

import argparse
import calendar
import csv
import json
import random
import re
import sqlite3
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

TODAY = date(2026, 12, 2)
TX_START = date(2025, 12, 1)  # 12 months of bank transactions: 2025-12 .. 2026-11
REGELSATZ = 563.00  # Regelbedarf Stufe 1
BARBETRAG = 152.01  # 27 % of Regelsatz (Heimbewohner)
EHRENAMT_PAUSCHALE = 449.00

r = random.Random()
fake = Faker("de_DE")

TABLES = [
    "organizations", "courts", "guardians", "wards", "guardianships", "contacts",
    "accounts", "transactions", "assets", "debts", "benefits",
    "diagnoses", "medications", "hospital_stays", "court_approvals", "appointments",
    "activities", "court_reports", "mail", "documents", "tasks",
]
T: dict[str, list[dict]] = {t: [] for t in TABLES}
POOL: dict[str, list[dict]] = {}
_ids: dict[str, int] = {}


# ----------------------------------------------------------------------------- helpers
def nid(prefix: str, width: int = 4) -> str:
    _ids[prefix] = _ids.get(prefix, 0) + 1
    return f"{prefix}-{_ids[prefix]:0{width}d}"


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_years(d: date, n: int) -> date:
    return add_months(d, 12 * n)


def rdate(a: date, b: date) -> date:
    return a + timedelta(days=r.randint(0, max(0, (b - a).days)))


def wchoice(pairs):
    items, weights = zip(*pairs)
    return r.choices(items, weights)[0]


def chance(p: float) -> bool:
    return r.random() < p


def eur(x: float) -> float:
    return round(x + 1e-9, 2)


def workday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def last_workday(y: int, m: int) -> date:
    d = date(y, m, calendar.monthrange(y, m)[1])
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("ß", "ss")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def iban() -> str:
    bban = f"{r.randint(10000000, 89999999)}{r.randint(0, 9999999999):010d}"
    check = 98 - int(bban + "131400") % 97  # D=13, E=14
    return f"DE{check:02d}{bban}"


def fmt_eur(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def de(d: date) -> str:
    return d.strftime("%d.%m.%Y")


MONTHS = [(add_months(TX_START, i).year, add_months(TX_START, i).month) for i in range(12)]

CITIES = [
    {"name": "Köln", "plz": (50667, 51149), "w": 5, "area": "0221"},
    {"name": "Bonn", "plz": (53111, 53229), "w": 2, "area": "0228"},
    {"name": "Leverkusen", "plz": (51371, 51381), "w": 1, "area": "0214"},
    {"name": "Bergisch Gladbach", "plz": (51427, 51469), "w": 1, "area": "02202"},
]


def pick_city() -> dict:
    return wchoice([(c, c["w"]) for c in CITIES])


def city_obj(name: str) -> dict:
    return next(c for c in CITIES if c["name"] == name)


def phone(city: dict | None = None) -> str:
    if city and chance(0.7):
        return f"{city['area']} {r.randint(100000, 9999999)}"
    return f"01{r.choice(['51', '52', '57', '60', '62', '70', '72', '76'])} {r.randint(1000000, 99999999)}"


def address(city: dict | None = None) -> dict:
    c = city or pick_city()
    return {"street": f"{fake.street_name()} {fake.building_number()}", "plz": str(r.randint(*c["plz"])), "city": c["name"]}


def person_email(first: str, last: str) -> str:
    return f"{slug(first)}.{slug(last)}@example.org"


def org(name: str, type_: str, city: dict | None = None, specialty: str = "") -> dict:
    c = city or pick_city()
    a = address(c)
    o = {
        "id": nid("ORG"), "name": name, "type": type_, "specialty": specialty,
        "street": a["street"], "plz": a["plz"], "city": a["city"],
        "phone": phone(c), "email": f"kontakt@{slug(name)[:40]}.example",
    }
    T["organizations"].append(o)
    POOL.setdefault(type_ if not specialty else specialty, []).append(o)
    return o


def near(kind: str, city: str) -> dict:
    cands = [o for o in POOL[kind] if o["city"] == city] or POOL[kind]
    return r.choice(cands)


def one(kind: str) -> dict:
    return POOL[kind][0]


# ----------------------------------------------------------------------------- reference data
KRANKENKASSEN = ["AOK Rheinland/Hamburg", "Techniker Krankenkasse", "BARMER", "DAK-Gesundheit", "IKK classic", "KKH Kaufmännische Krankenkasse"]
BANKS = ["Sparkasse KölnBonn", "Kreissparkasse Köln", "Volksbank Köln Bonn eG", "Postbank", "Commerzbank"]
HEIME = ["Seniorenzentrum Am Rheinpark", "Haus St. Anna", "Seniorenresidenz Sonnenhof", "Altenzentrum Lindenhof",
         "Pflegezentrum Am Stadtwald", "Haus Rosengarten", "Seniorenhaus St. Josef", "Pflegeheim Kastanienhof"]
WOHNHEIME = ["Wohnhaus Regenbogen", "Wohngemeinschaft Brücke", "Wohnheim Am Mühlenbach", "Haus Lebensweg",
             "Soziotherapeutisches Zentrum Neuanfang", "Wohnverbund Rheinblick"]
WFBM = ["Rheinwerk Werkstätten gGmbH", "Lindenhof-Werkstätten gGmbH", "Werkstatt Brückenschlag gGmbH"]
KLINIKEN = [("Klinikum Rheinufer", "Krankenhaus"), ("St.-Elisabeth-Krankenhaus", "Krankenhaus"),
            ("Evangelisches Klinikum Domblick", "Krankenhaus"),
            ("Fachklinik für Psychiatrie und Psychotherapie Am Waldrand", "Psychiatrische Klinik"),
            ("Zentrum für seelische Gesundheit Rhein", "Psychiatrische Klinik")]
VERMIETER = ["Rheinische Wohnungsbau eG", "Wohnungsgenossenschaft Am Dom eG", "Stadtbau Wohnen GmbH",
             "Rheinblick Immobilien GmbH", "Siedlungsbau Nord eG", "Gemeinnützige Wohnstätten Rhein eG"]
SHOPS = [("REWE", 8, 70), ("ALDI SÜD", 6, 55), ("Lidl", 6, 55), ("EDEKA", 5, 60), ("Netto Marken-Discount", 4, 40),
         ("PENNY", 4, 35), ("dm-drogerie markt", 3, 30), ("Rossmann", 3, 25), ("Bäckerei Schmitz", 2, 9),
         ("KiK", 8, 40), ("Kiosk am Bahnhof", 2, 12)]
CREDITORS = [("Mobilfunk", "FunkNetz Mobil GmbH"), ("Versandhandel", "Versandhaus Weststern GmbH"),
             ("Inkasso", "Rhein-Ruhr Inkasso GmbH"), ("Inkasso", "Credita Forderungsmanagement GmbH"),
             ("Ratenkredit", "Sofortkredit Bank AG"), ("Fitnessstudio", "FitPoint Studios GmbH"),
             ("Energieversorger", None), ("Mietschulden", None), ("Krankenkasse Beitragsrückstand", None),
             ("Bußgeld", None), ("Rundfunkbeitrag", None)]

SCOPES = {
    "V": "Vermögenssorge",
    "G": "Gesundheitssorge",
    "A": "Aufenthaltsbestimmung",
    "B": "Vertretung gegenüber Behörden, Versicherungen, Renten- und Sozialleistungsträgern",
    "W": "Wohnungsangelegenheiten",
    "H": "Vertretung gegenüber Einrichtungen (Heim-/Wohnvertrag)",
    "P": "Entgegennahme, Öffnen und Anhalten der Post",
    "U": "Entscheidung über freiheitsentziehende Unterbringung und Maßnahmen",
}

# ICD-10-GM code -> (text, specialty treating it, [(drug, dose, schedule)])
ICD = {
    "G30.1": ("Alzheimer-Krankheit mit spätem Beginn", "Neurologie", [("Donepezil", "10 mg", "0-0-1"), ("Memantin", "20 mg", "1-0-0")]),
    "F01.3": ("Gemischte kortikale und subkortikale vaskuläre Demenz", "Neurologie", [("Acetylsalicylsäure", "100 mg", "1-0-0")]),
    "F03": ("Nicht näher bezeichnete Demenz", "Neurologie", [("Melperon", "25 mg", "0-0-1")]),
    "F06.7": ("Leichte kognitive Störung", "Neurologie", []),
    "I10.90": ("Essentielle Hypertonie", "Allgemeinmedizin", [("Ramipril", "5 mg", "1-0-0"), ("Amlodipin", "5 mg", "1-0-0")]),
    "E11.90": ("Diabetes mellitus Typ 2 ohne Komplikationen", "Allgemeinmedizin", [("Metformin", "1000 mg", "1-0-1")]),
    "I48.9": ("Vorhofflimmern, nicht näher bezeichnet", "Innere Medizin", [("Apixaban", "5 mg", "1-0-1"), ("Bisoprolol", "2,5 mg", "1-0-0")]),
    "E78.0": ("Reine Hypercholesterinämie", "Allgemeinmedizin", [("Atorvastatin", "20 mg", "0-0-1")]),
    "J44.99": ("Chronische obstruktive Lungenkrankheit", "Innere Medizin", [("Tiotropium (Inhalation)", "18 µg", "1-0-0")]),
    "M17.1": ("Primäre Gonarthrose, beidseitig", "Orthopädie", [("Metamizol", "500 mg", "bei Bedarf, max. 4x täglich")]),
    "N39.48": ("Sonstige näher bezeichnete Harninkontinenz", "Urologie", []),
    "H91.9": ("Hörverlust, nicht näher bezeichnet", "Allgemeinmedizin", []),
    "F20.0": ("Paranoide Schizophrenie", "Psychiatrie und Psychotherapie", [("Olanzapin", "10 mg", "0-0-1")]),
    "F31.6": ("Bipolare affektive Störung, gegenwärtig gemischte Episode", "Psychiatrie und Psychotherapie", [("Lithiumcarbonat", "450 mg", "1-0-1"), ("Quetiapin", "100 mg", "0-0-1")]),
    "F33.2": ("Rezidivierende depressive Störung, gegenwärtig schwere Episode", "Psychiatrie und Psychotherapie", [("Sertralin", "100 mg", "1-0-0"), ("Mirtazapin", "15 mg", "0-0-1")]),
    "F60.31": ("Emotional instabile Persönlichkeitsstörung, Borderline-Typ", "Psychiatrie und Psychotherapie", [("Quetiapin", "25 mg", "bei Bedarf")]),
    "F12.2": ("Abhängigkeitssyndrom durch Cannabinoide", "Psychiatrie und Psychotherapie", []),
    "F17.2": ("Abhängigkeitssyndrom durch Tabak", "Allgemeinmedizin", []),
    "E66.90": ("Adipositas", "Allgemeinmedizin", []),
    "F10.2": ("Psychische und Verhaltensstörungen durch Alkohol: Abhängigkeitssyndrom", "Psychiatrie und Psychotherapie", [("Thiamin (Vitamin B1)", "100 mg", "1-0-0")]),
    "F10.6": ("Amnestisches Syndrom durch Alkohol (Korsakow-Syndrom)", "Neurologie", [("Thiamin (Vitamin B1)", "100 mg", "1-0-1")]),
    "K70.3": ("Alkoholische Leberzirrhose", "Innere Medizin", [("Spironolacton", "50 mg", "1-0-0"), ("Lactulose", "10 ml", "1-0-1")]),
    "F70.1": ("Leichte Intelligenzminderung mit deutlicher Verhaltensstörung", "Psychiatrie und Psychotherapie", [("Risperidon", "1 mg", "0-0-1")]),
    "F71.0": ("Mittelgradige Intelligenzminderung", "Psychiatrie und Psychotherapie", []),
    "F72.0": ("Schwere Intelligenzminderung", "Psychiatrie und Psychotherapie", []),
    "Q90.9": ("Down-Syndrom, nicht näher bezeichnet", "Allgemeinmedizin", []),
    "E03.9": ("Hypothyreose, nicht näher bezeichnet", "Allgemeinmedizin", [("Levothyroxin", "50 µg", "1-0-0 (nüchtern)")]),
    "G40.9": ("Epilepsie, nicht näher bezeichnet", "Neurologie", [("Levetiracetam", "500 mg", "1-0-1")]),
    "I69.3": ("Folgen eines Hirninfarktes", "Neurologie", [("Acetylsalicylsäure", "100 mg", "1-0-0"), ("Atorvastatin", "40 mg", "0-0-1")]),
    "T90.5": ("Folgen einer intrakraniellen Verletzung", "Neurologie", [("Levetiracetam", "500 mg", "1-0-1")]),
    "R47.0": ("Dysphasie und Aphasie", "Neurologie", []),
    "G81.9": ("Hemiparese und Hemiplegie", "Neurologie", [("Baclofen", "10 mg", "1-1-1")]),
}
GERIATRIC = ["I10.90", "E11.90", "I48.9", "E78.0", "M17.1", "N39.48", "H91.9", "J44.99"]
PFLEGEGELD = {0: 0, 1: 0, 2: 347, 3: 599, 4: 800, 5: 990}


# ----------------------------------------------------------------------------- ward profiles
def prof_senior_dementia():
    res = wchoice([("Pflegeheim", 60), ("Eigene Wohnung", 28), ("Betreutes Wohnen", 12)])
    return dict(
        age=r.randint(74, 96), female=0.68,
        dx=[wchoice([("G30.1", 45), ("F01.3", 30), ("F03", 25)])] + r.sample(GERIATRIC, r.randint(2, 4)),
        residence=res,
        pflegegrad=wchoice([(3, 35), (4, 40), (5, 25)]) if res == "Pflegeheim" else wchoice([(2, 30), (3, 45), (4, 25)]),
        pension=("Altersrente", 850, 2000), widow=chance(0.45), social="auto", work=None,
        scope=["V", "G", "A", "B"] + (["H"] if res == "Pflegeheim" else ["W"]) + (["P"] if chance(0.6) else []) + (["U"] if chance(0.2) else []),
        evb=chance(0.03), against_will=chance(0.05), volunteer=0.45,
        relations=["Tochter", "Sohn", "Ehefrau", "Ehemann", "Nichte", "Neffe"],
        wealth=wchoice([("none", 40), ("small", 35), ("rich", 25)]), debt=0.05,
        cash="barbetrag" if res == "Pflegeheim" else wchoice([("card", 40), ("wochengeld", 60)]),
        hospital=0.3, psych=False,
    )


def prof_senior_frail():
    res = wchoice([("Eigene Wohnung", 75), ("Betreutes Wohnen", 25)])
    return dict(
        age=r.randint(68, 90), female=0.6,
        dx=r.sample(GERIATRIC, r.randint(3, 5)) + (["F06.7"] if chance(0.6) else []) + (["F33.2"] if chance(0.3) else []),
        residence=res, pflegegrad=wchoice([(1, 25), (2, 45), (3, 30)]),
        pension=("Altersrente", 650, 1500), widow=chance(0.4), social="auto", work=None,
        scope=["V", "B", "W"] + (["G"] if chance(0.7) else []) + (["P"] if chance(0.4) else []),
        evb=False, against_will=False, volunteer=0.35, relations=["Tochter", "Sohn", "Nichte", "Neffe", "Schwester"],
        wealth=wchoice([("none", 50), ("small", 35), ("rich", 15)]), debt=0.12,
        cash=wchoice([("card", 50), ("wochengeld", 50)]), hospital=0.35, psych=False,
    )


def prof_psychiatric():
    primary = wchoice([("F20.0", 40), ("F31.6", 20), ("F33.2", 20), ("F60.31", 20)])
    res = wchoice([("Eigene Wohnung", 62), ("Besondere Wohnform", 18), ("Bei Angehörigen", 10), ("Wohnungslos", 10)])
    has_em = chance(0.4)
    return dict(
        age=r.randint(21, 62), female=0.45,
        dx=[primary] + (["F17.2"] if chance(0.6) else []) + (["F12.2"] if chance(0.15) else []) + (["E66.90"] if chance(0.25) else []),
        residence=res, pflegegrad=wchoice([(0, 88), (1, 7), (2, 5)]),
        pension=("EM-Rente", 650, 1250) if has_em else None, widow=False,
        social="auto" if has_em else "buergergeld", work="minijob" if chance(0.12) else None,
        scope=[s for s, p in [("V", .9), ("G", .75), ("A", .55), ("B", .95), ("W", .7 if res == "Eigene Wohnung" else 0), ("P", .4), ("U", .25)] if chance(p)] or ["B"],
        evb=chance(0.25), against_will=chance(0.3), volunteer=0.1, relations=["Mutter", "Vater", "Schwester", "Bruder"],
        wealth=wchoice([("none", 85), ("small", 15)]), debt=0.55,
        cash=wchoice([("wochengeld", 70), ("card", 30)]), hospital=0.55, psych=True,
    )


def prof_intellectual_disability():
    res = wchoice([("Besondere Wohnform", 45), ("Bei Angehörigen", 35), ("Eigene Wohnung", 20)])
    dx = [wchoice([("F70.1", 40), ("F71.0", 40), ("F72.0", 20)])]
    if chance(0.12):
        dx += ["Q90.9", "E03.9"]
    if chance(0.25):
        dx.append("G40.9")
    return dict(
        age=r.randint(18, 60), female=0.42, dx=dx, residence=res, pflegegrad=wchoice([(0, 35), (1, 10), (2, 25), (3, 30)]),
        pension=None, widow=False, social="auto", work="wfbm" if chance(0.75) else None,
        scope=["V", "G", "B"] + (["A"] if chance(0.6) else []) + (["W"] if res == "Eigene Wohnung" else []) + (["H"] if res == "Besondere Wohnform" else []),
        evb=chance(0.05), against_will=False, volunteer=0.7, relations=["Mutter", "Vater", "Schwester", "Bruder"],
        wealth=wchoice([("none", 30), ("small", 70)]), debt=0.04,
        cash=wchoice([("wochengeld", 60), ("card", 40)]), hospital=0.15, psych=True,
    )


def prof_addiction():
    res = wchoice([("Eigene Wohnung", 55), ("Besondere Wohnform", 22), ("Pflegeheim", 10), ("Wohnungslos", 13)])
    has_em = chance(0.4)
    dx = ["F10.2"] + [c for c, p in [("F10.6", .3), ("K70.3", .35), ("F17.2", .7), ("E11.90", .15), ("I10.90", .3)] if chance(p)]
    if res == "Pflegeheim" and "F10.6" not in dx:
        dx.append("F10.6")
    return dict(
        age=r.randint(35, 66), female=0.3, dx=dx, residence=res,
        pflegegrad=wchoice([(2, 40), (3, 60)]) if res == "Pflegeheim" else wchoice([(0, 85), (1, 10), (2, 5)]),
        pension=("EM-Rente", 650, 1200) if has_em else None, widow=False,
        social="auto" if has_em else "buergergeld", work=None,
        scope=["V", "B"] + [s for s, p in [("G", .8), ("A", .6), ("W", .7 if res == "Eigene Wohnung" else 0), ("P", .6), ("U", .15)] if chance(p)],
        evb=chance(0.4), against_will=chance(0.4), volunteer=0.05, relations=["Schwester", "Bruder", "Mutter", "Ex-Ehefrau"],
        wealth="none", debt=0.8,
        cash=wchoice([("wochengeld", 85), ("card", 15)]), hospital=0.6, psych=True,
    )


def prof_brain_injury():
    res = wchoice([("Pflegeheim", 30), ("Eigene Wohnung", 45), ("Bei Angehörigen", 25)])
    age = r.randint(28, 75)
    dx = [r.choice(["I69.3", "T90.5"])] + [c for c, p in [("R47.0", .4), ("G81.9", .5), ("G40.9", .3), ("I10.90", .4)] if chance(p)]
    return dict(
        age=age, female=0.4, dx=dx, residence=res, pflegegrad=wchoice([(2, 30), (3, 40), (4, 30)]),
        pension=("Altersrente", 800, 1700) if age >= 67 else ("EM-Rente", 800, 1600), widow=False, social="auto", work=None,
        scope=["V", "G", "A", "B"] + (["W"] if res == "Eigene Wohnung" else []) + (["H"] if res == "Pflegeheim" else []) + (["P"] if chance(0.3) else []),
        evb=False, against_will=False, volunteer=0.5, relations=["Ehefrau", "Ehemann", "Mutter", "Vater", "Tochter", "Sohn"],
        wealth=wchoice([("none", 40), ("small", 40), ("rich", 20)]), debt=0.15,
        cash="barbetrag" if res == "Pflegeheim" else wchoice([("card", 50), ("wochengeld", 50)]),
        hospital=0.3, psych=False,
    )


PROFILES = {
    "senior_dementia": (prof_senior_dementia, 34),
    "senior_frail": (prof_senior_frail, 12),
    "psychiatric": (prof_psychiatric, 22),
    "intellectual_disability": (prof_intellectual_disability, 14),
    "addiction": (prof_addiction, 10),
    "brain_injury": (prof_brain_injury, 8),
}

COMM_NOTES = {
    "senior_dementia": ["Kurzzeitgedächtnis stark eingeschränkt; Gespräche am besten vormittags.", "Schwerhörig – laut, langsam und von vorne sprechen.", "Erkennt Betreuer:in meist nicht mehr; Bezugspflege einbeziehen.", "Wird abends unruhig; Besuche bis 15 Uhr."],
    "senior_frail": ["Telefonisch gut erreichbar, vergisst aber Absprachen – schriftlich bestätigen.", "Sehr selbstständig, möchte in Entscheidungen einbezogen werden.", "Sehbehinderung – Schreiben in großer Schrift."],
    "psychiatric": ["Misstrauisch gegenüber Behörden; Termine schriftlich ankündigen.", "In Krisen Kontakt über den sozialpsychiatrischen Dienst.", "Öffnet Post häufig nicht – Post wird ans Büro umgeleitet.", "Reagiert gut auf feste Wochenstruktur."],
    "intellectual_disability": ["Leichte Sprache verwenden.", "Kommuniziert überwiegend nonverbal; Bezugsbetreuer:in einbeziehen.", "Liest nicht – wichtige Inhalte mündlich erklären."],
    "addiction": ["Erreichbar meist vormittags; bei Alkoholeinfluss Gespräch vertagen.", "Kein eigenes Telefon – Kontakt über Einrichtung.", "Hält Termine selten ein; Erinnerung am Vortag."],
    "brain_injury": ["Aphasie – Ja/Nein-Fragen und Bildkarten nutzen.", "Ermüdet schnell, Gespräche max. 20 Minuten.", "Ehepartner:in übersetzt bei Verständigungsproblemen."],
}
WISHES = {
    "senior_dementia": ["Möchte im vertrauten Umfeld bleiben, Umzug nur wenn unvermeidbar.", "Wünscht regelmäßige Besuche der Familie.", "Legt Wert auf den Gottesdienst im Haus.", "Keine lebensverlängernden Maßnahmen (siehe Patientenverfügung)."],
    "senior_frail": ["Möchte so lange wie möglich in der eigenen Wohnung bleiben.", "Wünscht Hilfe beim Einkaufen statt Essen auf Rädern.", "Möchte die Katze behalten."],
    "psychiatric": ["Möchte Wochengeld in zwei Raten pro Woche.", "Wünscht sich eine eigene Wohnung ohne Betreuung.", "Lehnt Depotmedikation ab.", "Möchte wieder arbeiten (Zuverdienst)."],
    "intellectual_disability": ["Möchte weiter in der Werkstatt arbeiten.", "Wünscht sich einen Urlaub an der Nordsee.", "Möchte mit Freund:in zusammenziehen."],
    "addiction": ["Möchte eine Langzeittherapie beginnen.", "Möchte die Schulden regulieren.", "Wünscht Kontakt zur Tochter."],
    "brain_injury": ["Möchte wieder selbst Auto fahren.", "Wünscht die Ergotherapie fortzusetzen.", "Möchte zurück in die eigene Wohnung."],
}
HILFSMITTEL = ["Rollator", "Pflegebett", "Inkontinenzmaterial", "Hörgerät", "Rollstuhl", "Duschstuhl", "Hausnotruf", "Brille"]


# ----------------------------------------------------------------------------- reference build
def build_reference():
    for c in CITIES:
        a = address(c)
        crt = {
            "id": nid("CRT", 2), "name": f"Amtsgericht {c['name']} – Betreuungsgericht", "city": c["name"],
            "street": a["street"], "plz": a["plz"], "phone": phone(c), "email": f"betreuung@ag-{slug(c['name'])}.example",
            "judges": [f"{fake.first_name()} {fake.last_name()}" for _ in range(3)],
            "rechtspfleger": [f"{fake.first_name()} {fake.last_name()}" for _ in range(2)],
        }
        T["courts"].append(crt)
        for kind, name in [("Jobcenter", f"Jobcenter {c['name']}"), ("Sozialamt", f"Stadt {c['name']} – Amt für Soziales"),
                           ("Wohngeldstelle", f"Stadt {c['name']} – Wohngeldstelle"), ("Betreuungsbehörde", f"Stadt {c['name']} – Betreuungsstelle"),
                           ("Schwerbehindertenstelle", f"Stadt {c['name']} – Schwerbehindertenangelegenheiten"),
                           ("Energieversorger", f"Stadtwerke {c['name']}"), ("Bußgeldstelle", f"Stadt {c['name']} – Bußgeldstelle"),
                           ("Notunterkunft", f"Stadt {c['name']} – Wohnungslosenhilfe")]:
            org(name, kind, c)
    org("Deutsche Rentenversicherung Rheinland", "Rentenversicherung", city_obj("Köln"))
    for n in KRANKENKASSEN:
        org(n, "Krankenkasse")
    for n in BANKS:
        org(n, "Bank")
    org("Landschaftsverband Rheinland – Eingliederungshilfe", "Eingliederungshilfeträger", city_obj("Köln"))
    org("ARD ZDF Deutschlandradio Beitragsservice", "Beitragsservice", city_obj("Köln"))
    org("Medizinischer Dienst Nordrhein", "Medizinischer Dienst", city_obj("Köln"))
    for spec, n in [("Allgemeinmedizin", 14), ("Psychiatrie und Psychotherapie", 6), ("Neurologie", 4),
                    ("Innere Medizin", 4), ("Orthopädie", 2), ("Urologie", 2)]:
        for _ in range(n):
            org(f"Praxis Dr. med. {fake.first_name()} {fake.last_name()}", "Arztpraxis", specialty=spec)
    for _ in range(8):
        org(r.choice(["Ambulanter Pflegedienst ", "Pflegeteam ", "Häusliche Krankenpflege "]) + fake.last_name(), "Pflegedienst")
    for n in HEIME:
        org(n, "Pflegeheim")
    for n in WOHNHEIME:
        org(n, "Wohnheim")
    for n in WFBM:
        org(n, "WfbM")
    for n, t in KLINIKEN:
        org(n, t, city_obj("Köln") if chance(0.6) else None)
    for n in VERMIETER:
        org(n, "Vermieter")
    for kind, n in CREDITORS:
        if n:
            org(n, "Gläubiger", specialty="")


def court_for(city: str) -> dict:
    return next(c for c in T["courts"] if c["city"] == city)


# ----------------------------------------------------------------------------- guardians
QUALI = [("Diplom-Sozialpädagogin", "C"), ("Sozialarbeiter B.A.", "C"), ("Volljuristin", "C"),
         ("Bankkaufmann", "B"), ("Verwaltungsfachangestellte", "B"), ("Heilerziehungspfleger", "A")]


def make_professional(kind: str, org_name: str | None) -> dict:
    female = chance(0.65)
    first = fake.first_name_female() if female else fake.first_name_male()
    last = fake.last_name()
    q, table = r.choice(QUALI)
    c = city_obj("Köln")
    a = address(c)
    g = {
        "id": nid("BET", 3), "type": kind, "salutation": "Frau" if female else "Herr", "first_name": first, "last_name": last,
        "organization": org_name or f"Betreuungsbüro {last}", "qualification": q, "vbvg_table": table,
        "registered_since": str(rdate(date(2023, 1, 1), date(2024, 6, 30))),
        "street": a["street"], "plz": a["plz"], "city": a["city"], "phone": phone(c), "email": person_email(first, last),
        "max_caseload": r.choice([35, 40, 45, 50]), "relation_to_ward": "",
    }
    T["guardians"].append(g)
    return g


def make_volunteer(ward: dict, relation: str) -> dict:
    female = relation in ("Tochter", "Ehefrau", "Mutter", "Schwester", "Nichte", "Ex-Ehefrau")
    first = fake.first_name_female() if female else fake.first_name_male()
    last = ward["last_name"] if relation not in ("Nichte", "Neffe") and (relation not in ("Tochter",) or chance(0.5)) else fake.last_name()
    c = city_obj(ward["city"]) if chance(0.7) else pick_city()
    a = address(c)
    g = {
        "id": nid("BET", 3), "type": "Ehrenamtliche:r Betreuer:in (Angehörige:r)", "salutation": "Frau" if female else "Herr",
        "first_name": first, "last_name": last, "organization": "", "qualification": "", "vbvg_table": "",
        "registered_since": "", "street": a["street"], "plz": a["plz"], "city": a["city"], "phone": phone(c),
        "email": person_email(first, last), "max_caseload": 1, "relation_to_ward": relation,
    }
    T["guardians"].append(g)
    return g


# ----------------------------------------------------------------------------- one ward
def gen_ward(arch: str):
    p = PROFILES[arch][0]()
    p["arch"] = arch
    female = chance(p["female"])
    first = fake.first_name_female() if female else fake.first_name_male()
    last = fake.last_name()
    age = p["age"]
    birth = rdate(add_years(TODAY, -age - 1) + timedelta(days=1), add_years(TODAY, -age))
    city = pick_city()
    res = p["residence"]
    facility = None
    if res == "Pflegeheim":
        facility = near("Pflegeheim", city["name"])
    elif res == "Besondere Wohnform":
        facility = near("Wohnheim", city["name"])
    if facility:
        a = {"street": facility["street"], "plz": facility["plz"], "city": facility["city"]}
    elif res == "Wohnungslos":
        notu = near("Notunterkunft", city["name"])
        a = {"street": f"c/o Notunterkunft, {notu['street']}", "plz": notu["plz"], "city": notu["city"]}
    else:
        a = address(city)
    city_name = a["city"]
    if age >= 70:
        marital = wchoice([("verwitwet", 50), ("verheiratet", 22), ("geschieden", 16), ("ledig", 12)])
    elif arch == "intellectual_disability":
        marital = "ledig"
    else:
        marital = wchoice([("ledig", 60), ("geschieden", 25), ("verheiratet", 12), ("verwitwet", 3)])
    if marital == "verwitwet":
        p["relations"] = [x for x in p["relations"] if x not in ("Ehefrau", "Ehemann")] or ["Tochter"]
    kk = r.choice(POOL["Krankenkasse"])
    gdb = 0
    merk = []
    if p["pflegegrad"] >= 2 or arch in ("intellectual_disability", "brain_injury") or chance(0.25):
        gdb = r.choice([50, 60, 70, 80, 90, 100])
        merk = [m for m, q in [("G", .6), ("B", .35), ("aG", .15 if p["pflegegrad"] >= 4 else 0), ("H", .3 if arch == "intellectual_disability" else .05)] if chance(q)]
    nationality = wchoice([("deutsch", 86), ("türkisch", 4), ("polnisch", 3), ("italienisch", 2), ("syrisch", 2), ("russisch", 3)])
    language = {"deutsch": "Deutsch", "türkisch": "Türkisch, Deutsch", "polnisch": "Polnisch, Deutsch",
                "italienisch": "Italienisch, Deutsch", "syrisch": "Arabisch, wenig Deutsch", "russisch": "Russisch, Deutsch"}[nationality]
    hilfsmittel = r.sample(HILFSMITTEL, r.randint(1, 4)) if p["pflegegrad"] >= 2 else []
    ward = {
        "id": nid("BTR"), "salutation": "Frau" if female else "Herr", "first_name": first, "last_name": last,
        "birth_date": str(birth), "age": age, "gender": "weiblich" if female else "männlich", "marital_status": marital,
        "nationality": nationality, "languages": language,
        "street": a["street"], "plz": a["plz"], "city": city_name, "residence_type": res,
        "facility_id": facility["id"] if facility else "",
        "phone": phone(city) if chance(0.6 if res != "Wohnungslos" else 0.3) else "",
        "health_insurance": kk["name"], "insurance_number": f"{r.choice('ABCDEFGHKLMNPRSTWZ')}{r.randint(100000000, 999999999)}",
        "id_card_valid_until": str(rdate(TODAY - timedelta(days=90), add_years(TODAY, 8))),
        "pflegegrad": p["pflegegrad"], "gdb": gdb, "merkzeichen": merk, "aids": hilfsmittel,
        "patient_directive": chance(0.45) if age >= 65 else chance(0.08),
        "communication_notes": r.choice(COMM_NOTES[arch]), "wishes": r.choice(WISHES[arch]),
        "profile": arch,
    }
    T["wards"].append(ward)
    return ward, p


# ----------------------------------------------------------------------------- finance
def finance(ward: dict, p: dict, guardian: dict, ctx: dict):
    res = ward["residence_type"]
    city = ward["city"]
    bank = r.choice(POOL["Bank"])
    acct = {"id": nid("KTO"), "ward_id": ward["id"], "type": "Girokonto (Betreuungskonto)", "bank": bank["name"],
            "iban": iban(), "holder": f"{ward['first_name']} {ward['last_name']}", "opened": "", "balance": 0.0,
            "balance_date": str(TODAY), "online_banking_guardian": guardian["type"] != "Ehrenamtliche:r Betreuer:in (Angehörige:r)" or chance(0.5)}
    acct["opened"] = str(rdate(date(1995, 1, 1), date(2024, 12, 31)))
    T["accounts"].append(acct)
    txs: list[dict] = []

    def tx(d, amount, cp, purpose, cat, kind, anomaly=""):
        txs.append({"date": d, "amount": eur(amount), "counterparty": cp, "purpose": purpose, "category": cat, "type": kind, "anomaly": anomaly})

    # ---- housing cost
    landlord = None
    housing = 0.0
    if res == "Eigene Wohnung":
        landlord = r.choice(POOL["Vermieter"])["name"] if chance(0.6) else f"{fake.first_name()} {fake.last_name()} (privat)"
        housing = r.uniform(420, 820)
    elif res == "Betreutes Wohnen":
        landlord = f"Betreutes Wohnen {r.choice(['Am Park', 'Lindenhof', 'Rheinaue'])} GmbH"
        housing = r.uniform(680, 1150)
    elif res == "Besondere Wohnform":
        housing = r.uniform(380, 560)
    elif res == "Bei Angehörigen":
        housing = r.uniform(150, 320)
    elif res == "Wohnungslos":
        housing = r.uniform(140, 240)
    housing = eur(housing)

    # ---- income
    incomes = []  # (category, counterparty, amount, kind)
    rente = 0.0
    if p["pension"]:
        kind_, lo, hi = p["pension"]
        rente = eur(r.uniform(lo, hi))
        incomes.append((kind_, "Deutsche Rentenversicherung Rheinland", rente, "rente"))
    if p["widow"]:
        w = eur(r.uniform(320, 950))
        incomes.append(("Witwen-/Witwerrente", "Deutsche Rentenversicherung Rheinland", w, "rente"))
        rente += w
    work = 0.0
    if p["work"] == "wfbm":
        wf = near("WfbM", city)
        work = eur(r.uniform(180, 330))
        incomes.append(("Arbeitsentgelt WfbM", wf["name"], work, "lohn"))
        ctx["wfbm"] = wf
    elif p["work"] == "minijob":
        work = eur(r.uniform(250, 603))
        incomes.append(("Erwerbseinkommen (Minijob)", f"{fake.last_name()} {r.choice(['Gebäudereinigung GmbH', 'Logistik GmbH', 'Gastro KG'])}", work, "lohn"))
    pflegegeld = 0.0
    if res in ("Eigene Wohnung", "Bei Angehörigen") and p["pflegegrad"] >= 2 and chance(0.55):
        pflegegeld = PFLEGEGELD[p["pflegegrad"]]
        incomes.append(("Pflegegeld", kk_name(ward), pflegegeld, "pflegegeld"))
    counted = rente + max(0.0, work - 100) * 0.7
    social_amt = 0.0
    social_kind = None
    if res != "Pflegeheim":
        need = REGELSATZ + housing
        if p["social"] == "buergergeld":
            social_amt, social_kind = eur(max(0.0, need - counted)), "Bürgergeld"
        elif p["social"] == "auto" and need - counted > 30:
            social_amt, social_kind = eur(need - counted), "Grundsicherung"
        if social_kind == "Bürgergeld":
            incomes.append(("Bürgergeld", f"Jobcenter {city}", social_amt, "social"))
        elif social_kind:
            title = "Grundsicherung im Alter" if ward["age"] >= 67 else "Grundsicherung bei Erwerbsminderung"
            incomes.append((title, f"Stadt {city} – Amt für Soziales", social_amt, "social"))
            social_kind = title
    wohngeld = 0.0
    if res in ("Eigene Wohnung", "Betreutes Wohnen") and not social_kind and rente < 1450:
        wohngeld = eur(r.uniform(90, 320))
        incomes.append(("Wohngeld", f"Stadt {city} – Wohngeldstelle", wohngeld, "wohngeld"))
    ctx.update(social_kind=social_kind, social_amt=social_amt, rente=rente, wohngeld=wohngeld, pflegegeld=pflegegeld, landlord=landlord, housing=housing)

    # ---- wealth (savings / assets)
    wealth = p["wealth"]
    savings = 0.0
    if wealth == "small":
        savings = r.uniform(300, 9000)
    elif wealth == "rich":
        savings = r.uniform(12000, 95000)
    savings = eur(savings)
    if social_kind and savings > 10000:
        savings = eur(r.uniform(1000, 9800))  # Schonvermögen when on benefits
    ctx["savings"] = savings

    # ---- nursing home: Eigenanteil
    heim_payment = 0.0
    topup = 0.0
    hzp = False
    if res == "Pflegeheim":
        eigenanteil = eur(r.uniform(2350, 3450))
        avail = sum(x[2] for x in incomes) - BARBETRAG
        if avail >= eigenanteil:
            heim_payment = eigenanteil
        elif wealth == "rich":
            heim_payment = eigenanteil
            topup = eur(eigenanteil - avail + 60)
        else:
            heim_payment = eur(max(0.0, avail - 25))
            hzp = True
        ctx["eigenanteil"] = eigenanteil
    ctx["hzp"] = hzp

    # ---- debts
    debts = []
    if chance(p["debt"]):
        for _ in range(r.choice([1, 1, 2, 3, 4])):
            kind, name = r.choice(CREDITORS)
            if kind == "Energieversorger":
                name = f"Stadtwerke {city}"
            elif kind == "Mietschulden":
                name = landlord or r.choice(POOL["Vermieter"])["name"]
            elif kind == "Krankenkasse Beitragsrückstand":
                name = ward["health_insurance"]
            elif kind == "Bußgeld":
                name = f"Stadt {city} – Bußgeldstelle"
            elif kind == "Rundfunkbeitrag":
                name = "ARD ZDF Deutschlandradio Beitragsservice"
            original = eur(r.uniform(80, 4500) if kind != "Ratenkredit" else r.uniform(2000, 12000))
            status = wchoice([("Ratenzahlung", 35), ("Inkasso", 20), ("Tituliert", 10), ("Ungeklärt", 15), ("Stundung", 8), ("Schuldnerberatung", 12)])
            rate = eur(r.choice([10, 15, 20, 25, 30, 50])) if status == "Ratenzahlung" else 0.0
            open_amt = eur(original * r.uniform(0.35, 1.0)) if status == "Ratenzahlung" else eur(original * r.uniform(1.0, 1.35))
            d = {"id": nid("SCH"), "ward_id": ward["id"], "creditor": name, "kind": kind, "original_amount": original,
                 "open_amount": open_amt, "monthly_rate": rate, "status": status,
                 "since": str(rdate(add_years(TODAY, -6), TODAY - timedelta(days=60))),
                 "file_reference": f"{r.choice(['AZ', 'Kd.-Nr.', 'Vg.-Nr.'])} {r.randint(100000, 9999999)}"}
            debts.append(d)
        if chance(0.12) and sum(d["open_amount"] for d in debts) > 3000:
            for d in debts:
                d["status"], d["monthly_rate"] = "Insolvenzverfahren", 0.0
        T["debts"].extend(debts)
    ctx["debts"] = debts

    # ---- recurring per month
    rundfunk = res in ("Eigene Wohnung", "Betreutes Wohnen") and not social_kind and "RF" not in ward["merkzeichen"]
    ctx["rundfunk_befreit"] = res in ("Eigene Wohnung", "Betreutes Wohnen") and bool(social_kind)
    strom = eur(r.uniform(45, 110))
    telefon = eur(r.choice([19.99, 24.99, 29.99, 34.99, 39.99])) if chance(0.75) and res not in ("Pflegeheim", "Wohnungslos") else 0.0
    pflegedienst = eur(r.uniform(20, 220)) if res in ("Eigene Wohnung", "Betreutes Wohnen") and p["pflegegrad"] >= 2 and chance(0.6) else 0.0
    vermoegend = savings > 10000
    fee = 0.0
    if guardian["type"] != "Ehrenamtliche:r Betreuer:in (Angehörige:r)" and vermoegend:
        fee = eur(3 * r.choice([187.0, 211.0, 238.0, 265.0, 317.0]))
    ctx["fee_quarterly"] = fee
    haft_month = r.randint(1, 12)
    nk_month = r.choice([3, 4, 5, 6])
    rente_factor = 1.0372  # Rentenanpassung 01.07.2026
    pd_name = near("Pflegedienst", city)["name"] if pflegedienst else ""
    if ctx.get("vol_relation"):
        family_payee = f"{guardian['first_name']} {guardian['last_name']}"
    else:
        family_payee = ctx.setdefault("family_contact", f"{fake.first_name()} {ward['last_name']}")

    # ---- living budget: spend what is left after fixed costs; surplus goes to savings
    fixed = sum(x[2] for x in incomes) + topup
    if res == "Pflegeheim":
        fixed -= heim_payment + BARBETRAG + 30
    elif res != "Wohnungslos" or housing:
        fixed -= housing
    fixed -= (strom if res in ("Eigene Wohnung", "Betreutes Wohnen") else 0) + telefon + pflegedienst
    fixed -= sum(d["monthly_rate"] for d in debts) + fee / 3 + (55.08 / 3 if rundfunk else 0) + 15
    budget = max(40.0, fixed * r.uniform(0.82, 0.98))
    cap = 260.0 if res == "Pflegeheim" else r.uniform(420, 750)
    to_savings = eur(budget - cap) if budget > cap + 100 else 0.0
    budget = min(budget, cap) if to_savings else budget
    if to_savings and not savings:
        savings = eur(r.uniform(200, 2000))
        ctx["savings"] = savings
    wochengeld = eur(max(30, min(250, round(budget * 12 / 52 / 10) * 10))) if p["cash"] == "wochengeld" else 0.0
    card_budget = budget if p["cash"] == "card" else (budget if p["cash"] == "barbetrag" else 0.0)
    ctx["pflegedienst"] = pd_name

    for (y, m) in MONTHS:
        first = workday(date(y, m, 1))
        for cat, cp, amt, kind in incomes:
            if kind == "rente":
                a = amt * (rente_factor if (y, m) >= (2026, 6) else 1.0)  # paid end of month for next month
                tx(last_workday(y, m), a, cp, f"{cat} {add_months(date(y, m, 1), 1).strftime('%m/%Y')} RV-Nr. {ward['insurance_number'][1:]}", cat, "Gutschrift")
            elif kind == "lohn":
                tx(workday(date(y, m, 15)), amt * r.uniform(0.92, 1.05), cp, f"Lohn/Gehalt {m:02d}/{y}", cat, "Gutschrift")
            else:
                tx(first, amt, cp, f"{cat} {m:02d}/{y}", cat, "Gutschrift")
        if topup:
            tx(first, topup, f"{ward['first_name']} {ward['last_name']} (Tagesgeld)", "Umbuchung vom Tagesgeldkonto", "Umbuchung", "Umbuchung")
        if res in ("Eigene Wohnung", "Betreutes Wohnen"):
            tx(workday(date(y, m, 3)), -housing, landlord, f"Miete {m:02d}/{y} inkl. NK-Vorauszahlung", "Miete", "Dauerauftrag")
            tx(workday(date(y, m, 15)), -strom, f"Stadtwerke {city}", f"Abschlag Strom {m:02d}/{y}", "Energie", "Lastschrift")
        elif res == "Besondere Wohnform":
            tx(workday(date(y, m, 3)), -housing, ward_facility_name(ward), f"Wohn- und Lebensunterhaltskosten {m:02d}/{y}", "Wohnkosten Einrichtung", "Dauerauftrag")
        elif res == "Bei Angehörigen":
            tx(workday(date(y, m, 3)), -housing, family_payee, f"Kostgeld {m:02d}/{y}", "Kostgeld Angehörige", "Dauerauftrag")
        elif res == "Wohnungslos":
            tx(workday(date(y, m, 5)), -housing, f"Stadt {city} – Wohnungslosenhilfe", f"Nutzungsentgelt Notunterkunft {m:02d}/{y}", "Unterkunft", "Lastschrift")
        elif res == "Pflegeheim":
            tx(workday(date(y, m, 5)), -heim_payment, ward_facility_name(ward), f"Heimentgelt Eigenanteil {m:02d}/{y}", "Heimkosten", "Lastschrift")
            tx(workday(date(y, m, 5)), -BARBETRAG, ward_facility_name(ward), f"Barbetrag/Verwahrgeld {m:02d}/{y} {ward['first_name']} {ward['last_name']}", "Barbetrag", "Dauerauftrag")
            if chance(0.7):
                tx(rdate(date(y, m, 8), date(y, m, 25)), -r.uniform(15, 45), "Friseursalon im Haus", "Friseur", "Persönlicher Bedarf", "Lastschrift")
        if telefon:
            tx(workday(date(y, m, 7)), -telefon, "FunkNetz Mobil GmbH", f"Mobilfunk Rechnung {m:02d}/{y}", "Telefon/Internet", "Lastschrift")
        if pflegedienst:
            tx(workday(date(y, m, 20)), -pflegedienst * r.uniform(0.85, 1.15), pd_name, f"Rechnung Pflegeleistungen {m:02d}/{y} Eigenanteil", "Pflege", "Lastschrift")
        if rundfunk and m in (2, 5, 8, 11):
            tx(workday(date(y, m, 15)), -55.08, "ARD ZDF Deutschlandradio Beitragsservice", "Rundfunkbeitrag Quartal", "Rundfunkbeitrag", "Lastschrift")
        if m == haft_month and res != "Wohnungslos":
            tx(workday(date(y, m, 1)), -r.uniform(55, 95), "Rheinland Versicherung AG", f"Privathaftpflicht {y}", "Versicherung", "Lastschrift")
        if fee and m in (12, 3, 6, 9):
            tx(workday(date(y, m, 25)), -fee, guardian["organization"] or f"{guardian['first_name']} {guardian['last_name']}", f"Betreuervergütung gem. VBVG Quartal {m:02d}/{y}", "Betreuervergütung", "Überweisung")
        for d in debts:
            if d["monthly_rate"]:
                tx(workday(date(y, m, 10)), -d["monthly_rate"], d["creditor"], f"Ratenzahlung {d['file_reference']}", "Schuldentilgung", "Dauerauftrag")
        if res in ("Eigene Wohnung", "Betreutes Wohnen") and m == nk_month:
            if chance(0.6):
                tx(workday(date(y, m, 18)), -r.uniform(40, 420), landlord, "Nebenkostennachzahlung 2025", "Miete", "Überweisung")
            else:
                tx(workday(date(y, m, 18)), r.uniform(20, 260), landlord, "Guthaben Nebenkostenabrechnung 2025", "Miete", "Gutschrift")
        if wochengeld:
            d = date(y, m, 1)
            while d.month == m:
                if d.weekday() == 0:
                    tx(d, -wochengeld, f"Barauszahlung {bank['name']}", f"Wochengeld KW {d.isocalendar().week}", "Wochengeld", "Bargeldauszahlung")
                d += timedelta(days=1)
        elif p["cash"] == "card":
            spend = card_budget * r.uniform(0.85, 1.15)
            if chance(0.5):
                cash = min(spend * 0.4, r.choice([50, 100, 150]))
                tx(rdate(date(y, m, 1), date(y, m, 28)), -cash, f"Geldautomat {bank['name']}", "Bargeldauszahlung", "Bargeld", "Bargeldauszahlung")
                spend -= cash
            n = r.randint(8, 16)
            parts = [r.random() + 0.3 for _ in range(n)]
            for w_ in parts:
                shop = r.choice(SHOPS)[0]
                tx(rdate(date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])), -max(1.5, spend * w_ / sum(parts)), shop, f"Kartenzahlung {shop}", "Lebensunterhalt", "Kartenzahlung")
        elif p["cash"] == "barbetrag" and card_budget > 60 and chance(0.5):
            tx(rdate(date(y, m, 1), date(y, m, 28)), -card_budget * r.uniform(0.3, 0.9), r.choice(["Sanitätshaus Rheinland", "Optik am Markt", "Hörakustik Schmitz", "Takko Fashion", "Fußpflege mobil"]),
               "Persönlicher Bedarf (Freigabe Betreuer)", "Persönlicher Bedarf", "Überweisung")
        if to_savings and chance(0.85):
            tx(workday(date(y, m, 2)), -to_savings * r.uniform(0.9, 1.0), f"{ward['first_name']} {ward['last_name']} (Tagesgeld)", "Umbuchung auf Tagesgeldkonto", "Umbuchung", "Umbuchung")
        if not social_kind and res != "Pflegeheim" and chance(0.5):
            tx(rdate(date(y, m, 1), date(y, m, 28)), -r.uniform(5, 30), "Apotheke am Markt", "Zuzahlung Rezept", "Gesundheit", "Kartenzahlung")
        if chance(0.12):
            tx(rdate(date(y, m, 1), date(y, m, 28)), -r.uniform(30, 160), r.choice(["Takko Fashion", "KiK", "Deichmann", "C&A"]), "Bekleidung (Freigabe Betreuer)", "Bekleidung", "Überweisung")

    # ---- anomalies (ground truth for fraud / irregularity detection)
    if chance(0.12) and txs:
        for kind in r.sample(["duplicate_payment", "large_cash_withdrawal", "unknown_transfer", "subscription_trap", "returned_debit"], r.choice([1, 1, 2])):
            if kind == "duplicate_payment":
                src = r.choice([t for t in txs if t["amount"] < -30] or txs)
                tx(src["date"], src["amount"], src["counterparty"], src["purpose"], src["category"], src["type"], kind)
            elif kind == "large_cash_withdrawal":
                tx(rdate(TX_START, TODAY - timedelta(days=3)), -r.choice([800, 1000, 1500, 2000, 2500]), f"Geldautomat {r.choice(BANKS)}", "Bargeldauszahlung", "Bargeld", "Bargeldauszahlung", kind)
            elif kind == "unknown_transfer":
                tx(rdate(TX_START, TODAY - timedelta(days=3)), -r.uniform(250, 1800), f"{fake.first_name()} {fake.last_name()}", r.choice(["Darlehen", "Rückzahlung", "Geschenk", "Hilfe Umzug", ""]), "Überweisung privat", "Überweisung", kind)
            elif kind == "subscription_trap":
                cp = r.choice(["Gewinnspiel-Club 24 Ltd.", "Mobile Premium Services", "DatingPlus Abo", "Lotto-Tipp-Service GmbH"])
                amt = r.choice([9.99, 14.99, 29.99, 49.90])
                for (y, m) in MONTHS[r.randint(4, 10):]:
                    tx(workday(date(y, m, 12)), -amt, cp, f"Abo {m:02d}/{y} Mitglieds-Nr. {r.randint(10000, 99999)}", "Abonnement", "Lastschrift", kind)
            elif kind == "returned_debit":
                src = r.choice([t for t in txs if t["type"] == "Lastschrift"] or txs)
                tx(src["date"] + timedelta(days=2), -src["amount"], src["counterparty"], f"Rücklastschrift: {src['purpose']}", src["category"], "Rücklastschrift", kind)
                tx(src["date"] + timedelta(days=2), -3.50, bank["name"], "Entgelt Rücklastschrift", "Bankgebühren", "Lastschrift", kind)

    # ---- running balance
    txs = [t for t in txs if t["date"] <= TODAY]
    txs.sort(key=lambda t: (t["date"], -t["amount"]))
    run, low = 0.0, 0.0
    for t in txs:
        run += t["amount"]
        low = min(low, run)
    start = r.uniform(120, 2200)
    if start + low < 30:
        start = 30 - low + r.uniform(0, 250)
    bal = start
    for t in txs:
        bal += t["amount"]
        t.update(id=nid("TRX", 6), account_id=acct["id"], ward_id=ward["id"], date=str(t["date"]), balance_after=eur(bal))
        T["transactions"].append(t)
    acct["balance"] = eur(bal)
    ctx["giro_balance"] = acct["balance"]
    ctx["anomalies"] = sorted({t["anomaly"] for t in txs if t["anomaly"]})

    # ---- assets
    def asset(type_, desc, value, account_id=""):
        T["assets"].append({"id": nid("VRM"), "ward_id": ward["id"], "type": type_, "description": desc, "value": eur(value),
                            "as_of": str(TODAY), "account_id": account_id})

    asset("Girokonto", f"{bank['name']}, {acct['iban']}", acct["balance"], acct["id"])
    if savings:
        sav_bank = bank if chance(0.7) else r.choice(POOL["Bank"])
        sav = {"id": nid("KTO"), "ward_id": ward["id"], "type": r.choice(["Tagesgeldkonto", "Sparbuch"]), "bank": sav_bank["name"],
               "iban": iban(), "holder": acct["holder"], "opened": str(rdate(date(1990, 1, 1), date(2024, 12, 31))),
               "balance": eur(max(0.0, savings - topup * 12)) if topup else savings, "balance_date": str(TODAY),
               "online_banking_guardian": acct["online_banking_guardian"]}
        T["accounts"].append(sav)
        asset(sav["type"], f"{sav['bank']}, {sav['iban']}", sav["balance"], sav["id"])
    if ward["age"] >= 65 and chance(0.3):
        asset("Bestattungsvorsorge", "Treuhandvertrag Bestattungsvorsorge (Schonvermögen)", r.uniform(3500, 8500))
    if wealth == "rich" and chance(0.25):
        asset("Immobilie", f"Eigentumswohnung {fake.street_name()} {fake.building_number()}, {city} (vermietet)", r.uniform(140000, 380000))
    if wealth != "none" and chance(0.15):
        asset("Lebensversicherung", "Kapitallebensversicherung, Rückkaufswert", r.uniform(2000, 25000))
    if ward["age"] < 70 and chance(0.06):
        asset("Kfz", f"{r.choice(['VW Golf', 'Opel Corsa', 'Ford Fiesta', 'Skoda Fabia'])}, Bj. {r.randint(2008, 2019)}", r.uniform(1200, 6500))
    if res == "Pflegeheim":
        asset("Verwahrgeld", f"Barbetragskonto bei {ward_facility_name(ward)}", r.uniform(20, 400))
    ctx["total_assets"] = sum(a["value"] for a in T["assets"] if a["ward_id"] == ward["id"])


def kk_name(ward):
    return ward["health_insurance"].replace("Krankenkasse", "Pflegekasse") if "Krankenkasse" in ward["health_insurance"] else f"{ward['health_insurance']} – Pflegekasse"


def ward_facility_name(ward):
    return next(o["name"] for o in T["organizations"] if o["id"] == ward["facility_id"])


# ----------------------------------------------------------------------------- benefits
def benefits(ward, p, ctx):
    city = ward["city"]

    def ben(type_, provider, amount, frm, until, status, notes=""):
        T["benefits"].append({"id": nid("LST"), "ward_id": ward["id"], "type": type_, "provider": provider,
                              "amount_monthly": eur(amount) if amount is not None else None,
                              "approved_from": str(frm) if frm else "", "approved_until": str(until) if until else "",
                              "status": status, "file_number": f"{r.randint(10000, 99999)}/{r.randint(100, 999)}{r.choice('ABCDEFGH')}",
                              "notes": notes})

    def term(months=12):
        frm = add_months(TODAY.replace(day=1), -r.randint(1, months - 1))
        until = add_months(frm, months) - timedelta(days=1)
        if until < TODAY + timedelta(days=60):
            status = wchoice([("Weiterbewilligung erforderlich", 50), ("Weiterbewilligungsantrag gestellt", 50)])
        else:
            status = "bewilligt"
        return frm, until, status

    if ctx["rente"]:
        kind = p["pension"][0] if p["pension"] else "Witwen-/Witwerrente"
        if kind == "EM-Rente" and chance(0.5):
            frm = add_months(TODAY, -r.randint(6, 34)).replace(day=1)
            until = add_months(frm, 36) - timedelta(days=1)
            st = "bewilligt" if until > TODAY + timedelta(days=120) else "Weitergewährungsantrag erforderlich"
            ben("Rente wegen voller Erwerbsminderung (befristet)", "Deutsche Rentenversicherung Rheinland", ctx["rente"] * 1.0372, frm, until, st)
        else:
            label = "Rente wegen voller Erwerbsminderung" if kind == "EM-Rente" else kind
            ben(label, "Deutsche Rentenversicherung Rheinland", ctx["rente"] * 1.0372,
                rdate(add_years(TODAY, -20), add_years(TODAY, -1)), None, "laufend", "Rentenanpassung zum 01.07.2026 berücksichtigt")
    if ctx["social_kind"]:
        frm, until, st = term(12)
        prov = f"Jobcenter {city}" if ctx["social_kind"] == "Bürgergeld" else f"Stadt {city} – Amt für Soziales"
        ben(ctx["social_kind"], prov, ctx["social_amt"], frm, until, st, "inkl. Kosten der Unterkunft")
    if ctx["wohngeld"]:
        frm, until, st = term(r.choice([12, 18]))
        ben("Wohngeld (Mietzuschuss)", f"Stadt {city} – Wohngeldstelle", ctx["wohngeld"], frm, until, st)
    if ward["pflegegrad"]:
        st = wchoice([("festgestellt", 85), ("Höherstufungsantrag gestellt", 15)]) if ward["pflegegrad"] < 5 else "festgestellt"
        ctx["hoeherstufung"] = st != "festgestellt"
        ben(f"Pflegegrad {ward['pflegegrad']}", kk_name(ward), ctx["pflegegeld"] or None, rdate(add_years(TODAY, -6), add_months(TODAY, -2)), None, st,
            "Pflegegeld" if ctx["pflegegeld"] else ("vollstationäre Pflege" if ward["residence_type"] == "Pflegeheim" else "Pflegesachleistung"))
    if ctx.get("hzp"):
        frm, until, st = term(12)
        ben("Hilfe zur Pflege (SGB XII)", f"Stadt {city} – Amt für Soziales", ctx["eigenanteil"] - 0, frm, until, st, "Zahlung direkt an die Einrichtung")
    if ward["residence_type"] == "Besondere Wohnform" or (p["arch"] == "intellectual_disability" and ward["residence_type"] == "Eigene Wohnung"):
        frm = add_months(TODAY.replace(day=1), -r.randint(2, 22))
        until = add_months(frm, 24) - timedelta(days=1)
        ben("Eingliederungshilfe – Assistenzleistungen", "Landschaftsverband Rheinland – Eingliederungshilfe", None, frm, until,
            "bewilligt" if until > TODAY + timedelta(days=90) else "Hilfeplanverfahren läuft", "Fachleistung wird direkt an den Leistungserbringer gezahlt")
    if ward["gdb"]:
        until = None if chance(0.6) else rdate(TODAY - timedelta(days=30), add_years(TODAY, 4))
        ben(f"Schwerbehindertenausweis GdB {ward['gdb']}" + (f", Merkzeichen {' '.join(ward['merkzeichen'])}" if ward["merkzeichen"] else ""),
            f"Stadt {city} – Schwerbehindertenangelegenheiten", None, rdate(add_years(TODAY, -10), add_months(TODAY, -3)), until,
            "Verlängerung beantragen" if until and until < TODAY + timedelta(days=90) else "gültig")
    if ctx["rundfunk_befreit"]:
        frm, until, st = term(12)
        ben("Befreiung Rundfunkbeitrag", "ARD ZDF Deutschlandradio Beitragsservice", None, frm, until, st)
    if ctx["social_kind"] or ctx.get("hzp"):
        ben("Befreiung von Zuzahlungen 2026", ward["health_insurance"], None, date(2026, 1, 1), date(2026, 12, 31), "bewilligt", "Antrag für 2027 stellen")


# ----------------------------------------------------------------------------- health
def health(ward, p, ctx, guardian):
    city = ward["city"]
    doctors = {"Allgemeinmedizin": near("Allgemeinmedizin", city)}
    birth = date.fromisoformat(ward["birth_date"])
    seen = set()
    for i, code in enumerate(dict.fromkeys(p["dx"])):
        text, spec, meds = ICD[code]
        if spec not in doctors:
            doctors[spec] = near(spec, city)
        if p["arch"] == "intellectual_disability" and i == 0:
            since = add_years(birth, r.randint(3, 8))
        else:
            since = rdate(max(add_years(birth, 18), add_years(TODAY, -25)), add_months(TODAY, -2))
        T["diagnoses"].append({"id": nid("DIA"), "ward_id": ward["id"], "icd10": code, "description": text,
                               "kind": "Hauptdiagnose" if i == 0 else "Nebendiagnose", "since": str(since), "treated_by": doctors[spec]["name"]})
        for drug, dose, sched in meds:
            if drug in seen:
                continue
            seen.add(drug)
            if code == "F20.0" and chance(0.35):
                drug, dose, sched = "Paliperidonpalmitat (Depot)", "100 mg", "alle 4 Wochen i.m."
            T["medications"].append({"id": nid("MED"), "ward_id": ward["id"], "drug": drug, "dose": dose, "schedule": sched,
                                     "indication_icd10": code, "prescribed_by": doctors[spec]["name"],
                                     "since": str(rdate(since, TODAY - timedelta(days=14))),
                                     "administered_by": "Pflegeheim" if ward["residence_type"] == "Pflegeheim" else
                                     ("Pflegedienst" if ctx["pflegedienst"] else wchoice([("selbst", 60), ("Einrichtung", 25), ("Angehörige", 15)])),
                                     "notes": "Spiegelkontrolle alle 3 Monate" if drug == "Lithiumcarbonat" else ""})
    ctx["doctors"] = doctors

    # hospital stays
    stays = []
    if chance(p["hospital"]):
        for _ in range(r.choice([1, 1, 2])):
            psych = p["psych"] and chance(0.8)
            clinic = r.choice(POOL["Psychiatrische Klinik" if psych else "Krankenhaus"])
            adm = rdate(add_months(TODAY, -14), TODAY - timedelta(days=3))
            los = r.randint(5, 60) if psych else r.randint(2, 18)
            dis = adm + timedelta(days=los)
            current = dis > TODAY
            if p["arch"] == "addiction" and psych:
                reason, dept = "Qualifizierter Alkoholentzug", "Suchtmedizin"
            elif psych:
                reason, dept = "Akute Exazerbation der Grunderkrankung", "Allgemeinpsychiatrie"
            else:
                reason, dept = r.choice([("Sturz mit Schenkelhalsfraktur", "Unfallchirurgie"), ("Pneumonie", "Innere Medizin"),
                                         ("Exsikkose", "Geriatrie"), ("Hypertensive Entgleisung", "Kardiologie"),
                                         ("Krampfanfall", "Neurologie"), ("Harnwegsinfekt mit Delir", "Geriatrie")])
            legal = "freiwillig"
            if psych and chance(0.4):
                legal = wchoice([("§ 1831 Abs. 1 BGB (betreuungsrechtliche Unterbringung)", 70), ("PsychKG NRW", 30)])
            s = {"id": nid("KH"), "ward_id": ward["id"], "clinic_id": clinic["id"], "clinic": clinic["name"], "department": dept,
                 "admission": str(adm), "discharge": "" if current else str(dis), "reason": reason, "legal_basis": legal}
            stays.append(s)
            T["hospital_stays"].append(s)
    ctx["stays"] = stays

    # court approvals (Genehmigungen)
    def appr(type_, frm, until, status, ref=""):
        T["court_approvals"].append({"id": nid("GEN"), "ward_id": ward["id"], "guardianship_id": "", "type": type_,
                                     "decided": str(frm), "valid_until": str(until) if until else "", "status": status, "related": ref})

    for s in stays:
        if s["legal_basis"].startswith("§ 1831"):
            frm = date.fromisoformat(s["admission"]) + timedelta(days=r.randint(0, 2))
            until = frm + timedelta(weeks=r.choice([6, 8, 12, 26]))
            appr("Genehmigung der freiheitsentziehenden Unterbringung (§ 1831 Abs. 1 BGB)", frm, until,
                 "abgelaufen" if until < TODAY else "wirksam", s["id"])
            if chance(0.15):
                appr("Genehmigung der Einwilligung in eine ärztliche Zwangsmaßnahme (§ 1832 BGB)", frm + timedelta(days=7),
                     frm + timedelta(weeks=6), "abgelaufen" if frm + timedelta(weeks=6) < TODAY else "wirksam", s["id"])
    if ward["residence_type"] == "Pflegeheim" and p["arch"] == "senior_dementia" and chance(0.25):
        frm = rdate(add_years(TODAY, -2), add_months(TODAY, -1))
        until = add_years(frm, 2)
        st = "wirksam" if until > TODAY + timedelta(days=60) else ("läuft ab" if until > TODAY else "abgelaufen")
        appr("Genehmigung freiheitsentziehender Maßnahmen (§ 1831 Abs. 4 BGB): " + r.choice(["Bettgitter beidseitig nachts", "Sitzgurt im Rollstuhl", "Bettgitter und Sensormatte"]), frm, until, st)
    if ward["residence_type"] == "Pflegeheim" and chance(0.3):
        appr("Genehmigung der Kündigung des Mietverhältnisses (§ 1833 BGB)", rdate(add_years(TODAY, -3), add_months(TODAY, -2)), None, "erteilt")
    if ctx["savings"] > 10000 and chance(0.2):
        appr("Genehmigung der Verfügung über Anlagevermögen (§ 1849 BGB)", rdate(add_months(TODAY, -10), add_months(TODAY, -1)), None, "erteilt", "Tagesgeldkonto")


# ----------------------------------------------------------------------------- contacts
def contacts(ward, p, ctx, guardian):
    def c(role, name, relation="", org_id="", phone_="", email="", emergency=False, notes=""):
        T["contacts"].append({"id": nid("KON"), "ward_id": ward["id"], "role": role, "name": name, "relation": relation,
                              "organization_id": org_id, "phone": phone_, "email": email, "emergency_contact": emergency, "notes": notes})

    city = city_obj(ward["city"])
    for spec, d in ctx["doctors"].items():
        c("Hausarzt" if spec == "Allgemeinmedizin" else f"Facharzt ({spec})", d["name"], org_id=d["id"], phone_=d["phone"], email=d["email"])
    rels = [r_ for r_ in p["relations"] if r_ not in (ctx.get("vol_relation"),)]
    n_rel = r.choice([0, 1, 1, 2, 2, 3]) if p["arch"] != "addiction" else r.choice([0, 0, 1])
    if ward["residence_type"] == "Bei Angehörigen" and not ctx.get("vol_relation"):
        n_rel = max(n_rel, 1)
    fam_name = None
    if ctx.get("vol_relation"):
        fam_name = f"{guardian['first_name']} {guardian['last_name']}"
        c("Angehörige:r (zugleich Betreuer:in)", fam_name, ctx["vol_relation"], phone_=guardian["phone"], email=guardian["email"], emergency=True)
    for i in range(n_rel):
        rel = r.choice(rels) if rels else "Bekannte:r"
        female = rel in ("Tochter", "Ehefrau", "Mutter", "Schwester", "Nichte", "Ex-Ehefrau")
        name = f"{fake.first_name_female() if female else fake.first_name_male()} {ward['last_name'] if chance(0.6) else fake.last_name()}"
        if i == 0 and ctx.get("family_contact") and not fam_name:
            name = ctx["family_contact"]
        fam_name = fam_name or name
        notes = r.choice(["", "", "Kontakt sporadisch", "Besucht wöchentlich", "Wohnt im Ausland", "Kein Kontakt erwünscht (Wunsch des Betreuten)"])
        c("Angehörige:r", name, rel, phone_=phone(city) if chance(0.85) else "", emergency=(i == 0 and not ctx.get("vol_relation")), notes=notes)
    ctx["family_contact"] = fam_name or f"{fake.first_name()} {ward['last_name']}"
    if ward["facility_id"]:
        f = next(o for o in T["organizations"] if o["id"] == ward["facility_id"])
        c("Einrichtung / Bezugspflege", f"{f['name']} – {fake.first_name()} {fake.last_name()}", org_id=f["id"], phone_=f["phone"], email=f["email"])
    if ctx.get("wfbm"):
        c("Werkstatt (WfbM) – Sozialdienst", f"{ctx['wfbm']['name']} – {fake.first_name()} {fake.last_name()}", org_id=ctx["wfbm"]["id"], phone_=ctx["wfbm"]["phone"])
    if ctx["social_kind"]:
        prov = f"Jobcenter {ward['city']}" if ctx["social_kind"] == "Bürgergeld" else f"Stadt {ward['city']} – Amt für Soziales"
        o = next(o for o in T["organizations"] if o["name"] == prov)
        c("Sachbearbeitung Leistungsträger", f"{fake.first_name()} {fake.last_name()} ({prov})", org_id=o["id"], phone_=o["phone"], email=o["email"])
    if p["psych"] and chance(0.5):
        c("Sozialpsychiatrischer Dienst", f"{fake.first_name()} {fake.last_name()}", phone_=phone(city))


# ----------------------------------------------------------------------------- guardianship
def guardianship(ward, p, guardian, ctx):
    city = ward["city"]
    court = court_for(city)
    age = ward["age"]
    birth = date.fromisoformat(ward["birth_date"])
    if p["arch"] == "intellectual_disability" and age < 30:
        start = add_years(birth, 18) - timedelta(days=r.randint(0, 40))
    elif p["arch"].startswith("senior"):
        start = rdate(add_years(TODAY, -6), add_months(TODAY, -2))
    else:
        start = rdate(max(add_years(birth, 18), add_years(TODAY, -14)), add_months(TODAY, -2))
    period = 2 if p["against_will"] else 7
    decision = start
    while add_years(decision, period) <= TODAY:
        decision = add_years(decision, period) - timedelta(days=r.randint(5, 60))
    review_due = add_years(decision, period)
    volunteer = guardian["type"].startswith("Ehrenamtlich")
    exempt = volunteer and ctx.get("vol_relation") in ("Tochter", "Sohn", "Ehefrau", "Ehemann", "Mutter", "Vater")
    scopes = [SCOPES[s] for s in dict.fromkeys(p["scope"])]
    evb = "Einwilligungsvorbehalt für den Aufgabenkreis Vermögenssorge (§ 1825 BGB)" if p["evb"] and "V" in p["scope"] else ""
    if volunteer:
        payer = f"ehrenamtlich – Aufwandspauschale {fmt_eur(EHRENAMT_PAUSCHALE)}/Jahr"
    else:
        payer = "Betreute:r (vermögend, § 1879 BGB)" if ctx["savings"] > 10000 else "Staatskasse (mittellos)"
    gs = {
        "id": nid("BTG"), "ward_id": ward["id"], "guardian_id": guardian["id"], "court_id": court["id"],
        "case_number": f"{r.randint(10, 79)} XVII {r.randint(100, 2999)}/{start.strftime('%y')}",
        "judge": r.choice(court["judges"]), "rechtspfleger": r.choice(court["rechtspfleger"]),
        "start_date": str(start), "last_decision": str(decision), "review_due": str(review_due),
        "against_declared_will": p["against_will"], "scope": scopes, "consent_reservation": evb,
        "exempt_guardian": exempt, "compensation_payer": payer, "status": "aktiv",
        "next_annual_report_due": "",
    }
    T["guardianships"].append(gs)
    for a in T["court_approvals"]:
        if a["ward_id"] == ward["id"]:
            a["guardianship_id"] = gs["id"]

    # court reports
    k = 1
    next_due = None
    while True:
        due = add_years(start, k)
        if due > TODAY:
            next_due = due
            break
        if due >= add_years(TODAY, -4):
            last = add_years(start, k + 1) > TODAY
            overdue = last and chance(0.1) and (TODAY - due).days > 20
            for typ in ["Jahresbericht"] + (["Rechnungslegung"] if "V" in p["scope"] and not exempt else []):
                sub = "" if overdue else str(min(TODAY, due + timedelta(days=r.randint(-25, 45))))
                st = "überfällig" if overdue else ("eingereicht" if (TODAY - due).days < 90 else
                                                 wchoice([("geprüft", 80), ("Rückfrage des Gerichts", 20)]) if (TODAY - due).days < 365 else "geprüft")
                T["court_reports"].append({"id": nid("BER"), "guardianship_id": gs["id"], "ward_id": ward["id"], "type": typ,
                                           "period_from": str(add_years(start, k - 1)), "period_to": str(due - timedelta(days=1)),
                                           "due_date": str(due), "submitted": sub, "status": st})
        k += 1
    if (TODAY - start).days < 365:
        for typ in ["Anfangsbericht", "Vermögensverzeichnis"] if "V" in p["scope"] else ["Anfangsbericht"]:
            due = start + timedelta(days=90)
            done = due < TODAY - timedelta(days=10) or chance(0.3)
            T["court_reports"].append({"id": nid("BER"), "guardianship_id": gs["id"], "ward_id": ward["id"], "type": typ,
                                       "period_from": str(start), "period_to": str(start), "due_date": str(due),
                                       "submitted": str(min(TODAY, due - timedelta(days=r.randint(0, 30)))) if done else "",
                                       "status": "eingereicht" if done else ("überfällig" if due < TODAY else "offen")})
    gs["next_annual_report_due"] = str(next_due)
    ctx["gs"] = gs
    return gs


# ----------------------------------------------------------------------------- activities, appointments, mail, documents, tasks
ACTIVITY_TEMPLATES = [
    ("Persönlicher Besuch", "vor Ort", (45, 120), ["Besuch bei {first}; aktuelle Situation und Wünsche besprochen.", "Hausbesuch; Post durchgesehen und Wochengeld besprochen.",
                                                    "Besuch in der Einrichtung; Gespräch mit Bezugspflege über Befinden und Medikation.", "Persönliches Gespräch zur Wohnsituation."]),
    ("Telefonat mit Betreutem", "Telefon", (5, 30), ["{first} rief wegen Geldfragen an, Wochengeld erklärt.", "Kurzes Telefonat, Befinden stabil.", "{first} bat um Unterstützung bei einem Schreiben."]),
    ("Telefonat mit Arzt", "Telefon", (10, 25), ["Rücksprache mit {doctor} zur Medikation.", "Befundbesprechung mit {doctor}; Aufklärung zur geplanten Behandlung."]),
    ("Schriftverkehr Behörde", "Post", (15, 60), ["Weiterbewilligungsantrag vorbereitet und versandt.", "Mitwirkungsaufforderung beantwortet, Unterlagen nachgereicht.",
                                                  "Widerspruch gegen Bescheid eingelegt.", "Änderungsmitteilung an Leistungsträger geschickt."]),
    ("Bankangelegenheit", "Online-Banking", (10, 40), ["Kontoauszüge geprüft.", "Daueraufträge angepasst.", "Überweisung Nebenkostennachzahlung veranlasst.", "Rücklastschrift geklärt."]),
    ("Gerichtskorrespondenz", "Post", (20, 90), ["Jahresbericht an das Betreuungsgericht übersandt.", "Stellungnahme zur Verlängerung der Betreuung verfasst.", "Rückfrage des Rechtspflegers zur Rechnungslegung beantwortet."]),
    ("Gespräch mit Angehörigen", "Telefon", (10, 40), ["Abstimmung mit Angehörigen zu Besuchen und Geburtstag.", "Angehörige über Krankenhausaufenthalt informiert."]),
    ("Hilfeplan-/Fallgespräch", "vor Ort", (60, 120), ["Teilnahme am Hilfeplangespräch mit LVR und Einrichtung.", "Fallkonferenz mit Pflegedienst und Hausarzt."]),
    ("Schuldenregulierung", "Post", (20, 60), ["Ratenzahlungsvereinbarung mit Gläubiger verhandelt.", "Forderungsaufstellung angefordert, Verjährung geprüft.", "Termin bei der Schuldnerberatung vereinbart."]),
]


def activities(ward, p, guardian, ctx):
    volunteer = guardian["type"].startswith("Ehrenamtlich")
    start = max(date.fromisoformat(ctx["gs"]["start_date"]), add_months(TODAY, -12))
    n = int(((TODAY - start).days / 30) * (r.uniform(0.6, 1.4) if volunteer else r.uniform(1.8, 4.0)))
    doctor = next(iter(ctx["doctors"].values()))["name"]
    weights = [6, 5, 2, 4, 4, 1, 2, 1, 3 if ctx["debts"] else 0]
    for _ in range(n):
        typ, ch, (lo, hi), texts = r.choices(ACTIVITY_TEMPLATES, weights)[0]
        d = rdate(start, TODAY - timedelta(days=1))
        T["activities"].append({"id": nid("TAT", 5), "guardian_id": guardian["id"], "ward_id": ward["id"], "date": str(d),
                                "type": typ, "channel": ch, "duration_min": r.randrange(lo, hi + 1, 5),
                                "description": r.choice(texts).format(first=ward["first_name"], doctor=doctor)})


def appointments(ward, p, guardian, ctx):
    def ap(d, typ, location, attend, notes=""):
        past = d < TODAY
        st = wchoice([("erledigt", 85), ("abgesagt", 8), ("nicht erschienen", 7)]) if past else "geplant"
        T["appointments"].append({"id": nid("TER"), "ward_id": ward["id"], "guardian_id": guardian["id"], "date": str(d),
                                  "time": f"{r.randint(8, 16):02d}:{r.choice(['00', '15', '30', '45'])}", "type": typ,
                                  "location": location, "guardian_attends": attend, "status": st, "notes": notes})

    win_a, win_b = TODAY - timedelta(days=90), TODAY + timedelta(days=90)
    for spec, d in ctx["doctors"].items():
        for _ in range(r.randint(1, 2)):
            ap(workday(rdate(win_a, win_b)), "Hausarzttermin" if spec == "Allgemeinmedizin" else f"Facharzttermin {spec}", d["name"], chance(0.15))
    if any(m["drug"].startswith("Paliperidon") for m in T["medications"] if m["ward_id"] == ward["id"]):
        d = workday(TODAY - timedelta(days=r.randint(0, 27)))
        while d < win_b:
            ap(d, "Depotinjektion", ctx["doctors"].get("Psychiatrie und Psychotherapie", ctx["doctors"]["Allgemeinmedizin"])["name"], False)
            d = workday(d + timedelta(days=28))
    if ctx.get("hoeherstufung"):
        ap(workday(TODAY + timedelta(days=r.randint(5, 40))), "Begutachtung Medizinischer Dienst (Pflegegrad)", ward["street"] + ", " + ward["city"], True)
    rd = date.fromisoformat(ctx["gs"]["review_due"])
    if rd < TODAY + timedelta(days=150):
        ap(workday(min(rd - timedelta(days=21), TODAY + timedelta(days=60))), "Anhörung Betreuungsgericht (Verlängerung)", court_for(ward["city"])["name"], True)
    if ctx["social_kind"] == "Bürgergeld" and chance(0.5):
        ap(workday(rdate(win_a, win_b)), "Termin Jobcenter", f"Jobcenter {ward['city']}", chance(0.5))
    if ward["residence_type"] == "Besondere Wohnform" or ctx.get("wfbm"):
        ap(workday(rdate(win_a, win_b)), "Hilfeplangespräch (Eingliederungshilfe)", ward_facility_name(ward) if ward["facility_id"] else "Landschaftsverband Rheinland", True)
    for _ in range(r.randint(1, 3)):
        ap(workday(rdate(win_a, win_b)), "Besuch Betreuer:in", ward["street"] + ", " + ward["city"], True)


def mail(ward, p, guardian, ctx):
    name = f"{ward['first_name']} {ward['last_name']}"
    city = ward["city"]
    gs = ctx["gs"]
    M = []

    def m(sender, subject, category, body, action, days=None):
        M.append((sender, subject, category, body, action, days))

    if ctx["social_kind"] == "Bürgergeld":
        m(f"Jobcenter {city}", "Mitwirkungsaufforderung – fehlende Unterlagen", "Leistungen",
          f"Sehr geehrte Damen und Herren, für die Prüfung des Weiterbewilligungsantrags von {name} benötigen wir die lückenlosen Kontoauszüge der letzten drei Monate sowie die aktuelle Nebenkostenabrechnung. Bitte reichen Sie die Unterlagen bis zum {{deadline}} ein. Andernfalls können die Leistungen nach § 66 SGB I ganz oder teilweise versagt werden.", True, 14)
    if ctx["social_kind"] and ctx["social_kind"] != "Bürgergeld":
        m(f"Stadt {city} – Amt für Soziales", f"Bescheid über {ctx['social_kind']}", "Leistungen",
          f"Für {name} werden Leistungen nach dem SGB XII in Höhe von {fmt_eur(ctx['social_amt'])} monatlich bewilligt. Bitte teilen Sie Änderungen der Einkommens- und Vermögensverhältnisse unverzüglich mit.", False)
    if ctx["rente"]:
        m("Deutsche Rentenversicherung Rheinland", "Rentenanpassung zum 01.07.2026", "Rente",
          f"Die Rente von {name} wird zum 01.07.2026 angepasst. Neuer monatlicher Zahlbetrag: {fmt_eur(ctx['rente'] * 1.0372)}. Bitte prüfen Sie, ob die Änderung anderen Leistungsträgern mitzuteilen ist.", chance(0.5) and bool(ctx["social_kind"]), 30)
    for d in ctx["debts"]:
        if d["status"] in ("Inkasso", "Ungeklärt", "Tituliert"):
            m(d["creditor"], "Letzte Mahnung vor gerichtlichem Mahnverfahren" if d["status"] != "Tituliert" else "Ankündigung Zwangsvollstreckung", "Schulden",
              f"Trotz mehrfacher Aufforderung ist die Forderung ({d['file_reference']}) gegen {name} in Höhe von {fmt_eur(d['open_amount'])} weiterhin offen. Bitte begleichen Sie den Betrag bis zum {{deadline}} oder nehmen Sie Kontakt zur Vereinbarung einer Ratenzahlung auf.", True, 10)
    if ctx["landlord"]:
        m(ctx["landlord"], "Betriebskostenabrechnung 2025", "Wohnen",
          f"Anbei erhalten Sie die Betriebskostenabrechnung 2025 für die Wohnung von {name}. Bitte prüfen Sie die Abrechnung; Einwendungen sind innerhalb von 12 Monaten möglich. Die neue Vorauszahlung gilt ab dem übernächsten Monat.", True, 30)
    if ward["residence_type"] == "Pflegeheim":
        m(ward_facility_name(ward), "Ankündigung Entgelterhöhung zum 01.01.2027", "Einrichtung",
          f"Aufgrund gestiegener Personal- und Sachkosten erhöht sich das Heimentgelt für {name} ab dem 01.01.2027 um {fmt_eur(r.uniform(90, 260))} monatlich. Die Erhöhung wurde mit den Kostenträgern verhandelt. Bitte prüfen Sie ggf. einen Antrag auf Hilfe zur Pflege.", True, 28)
    if ctx.get("hoeherstufung"):
        m("Medizinischer Dienst Nordrhein", "Begutachtung zur Feststellung der Pflegebedürftigkeit", "Pflege",
          f"Im Auftrag der Pflegekasse kündigen wir einen Hausbesuch bei {name} zur Begutachtung an. Bitte stellen Sie sicher, dass aktuelle Arztberichte und ein Medikamentenplan vorliegen. Eine Anwesenheit der Betreuerin bzw. des Betreuers ist erwünscht.", True, 21)
    if gs["next_annual_report_due"] and date.fromisoformat(gs["next_annual_report_due"]) < TODAY + timedelta(days=60):
        m(court_for(city)["name"], f"Anforderung Jahresbericht – {gs['case_number']}", "Gericht",
          f"In der Betreuungssache {name} werden Sie gebeten, den Jahresbericht (§ 1863 BGB) über die persönlichen Verhältnisse für den zurückliegenden Zeitraum bis zum {{deadline}} einzureichen. Bitte nutzen Sie das beigefügte Formular.", True,
          max(5, (date.fromisoformat(gs["next_annual_report_due"]) - TODAY).days))
    if date.fromisoformat(gs["review_due"]) < TODAY + timedelta(days=150):
        m(court_for(city)["name"], f"Überprüfung der Betreuung – {gs['case_number']}", "Gericht",
          f"Die Frist zur Überprüfung der Betreuung für {name} endet am {de(date.fromisoformat(gs['review_due']))}. Bitte nehmen Sie bis zum {{deadline}} Stellung, ob und in welchem Umfang die Betreuung fortbestehen soll. Ein Sachverständigengutachten wurde in Auftrag gegeben.", True, 21)
    for s in ctx["stays"]:
        if s["discharge"]:
            m(s["clinic"], f"Entlassungsbericht – {s['department']}", "Gesundheit",
              f"Wir berichten über {name}, stationär vom {de(date.fromisoformat(s['admission']))} bis {de(date.fromisoformat(s['discharge']))}. Anlass: {s['reason']}. Die Medikation wurde angepasst; eine hausärztliche Kontrolle in 1–2 Wochen wird empfohlen.", chance(0.4), 14)
    if ctx["rundfunk_befreit"]:
        m("ARD ZDF Deutschlandradio Beitragsservice", "Ihre Befreiung läuft ab", "Leistungen",
          f"Die Befreiung von der Rundfunkbeitragspflicht für {name} endet demnächst. Bitte senden Sie uns einen aktuellen Leistungsbescheid, damit die Befreiung verlängert werden kann.", True, 30)
    if ctx["social_kind"] or ctx.get("hzp"):
        m(ward["health_insurance"], "Zuzahlungsbefreiung 2027", "Gesundheit",
          f"Die Befreiung von Zuzahlungen für {name} gilt bis 31.12.2026. Für 2027 kann die Befreiung vorab beantragt werden; bitte reichen Sie den aktuellen Bescheid ein.", True, 30)
    if ward["residence_type"] in ("Eigene Wohnung", "Betreutes Wohnen"):
        m(f"Stadtwerke {city}", "Anpassung Ihres Abschlags", "Wohnen",
          f"Ihr monatlicher Abschlag für Strom wird für den Kunden {name} ab dem nächsten Monat angepasst. Sie müssen nichts weiter tun.", False)
    if "subscription_trap" in ctx["anomalies"]:
        m("Gewinnspiel-Club 24 Ltd.", "Willkommen im Premium-Club!", "Sonstiges",
          f"Herzlichen Glückwunsch {name}! Ihre Premium-Mitgliedschaft ist aktiv. Der Monatsbeitrag wird bequem per Lastschrift eingezogen.", True, 14)

    for sender, subject, category, body, action, days in m_sample(M):
        recv = rdate(TODAY - timedelta(days=45), TODAY - timedelta(days=1))
        deadline = recv + timedelta(days=days) if days else None
        st = "neu" if (TODAY - recv).days < 7 else wchoice([("neu", 25), ("gelesen", 35), ("erledigt", 40)])
        T["mail"].append({"id": nid("POS"), "ward_id": ward["id"], "guardian_id": guardian["id"], "received": str(recv),
                          "sender": sender, "subject": subject, "category": category,
                          "body": body.replace("{deadline}", de(deadline) if deadline else ""),
                          "action_required": action, "deadline": str(deadline) if deadline and action else "", "status": st})


def m_sample(M):
    return M if len(M) <= 5 else r.sample(M, 5)


def documents(ward, p, ctx):
    gs = ctx["gs"]

    def doc(title, typ, d, issuer):
        T["documents"].append({"id": nid("DOK"), "ward_id": ward["id"], "title": title, "doc_type": typ, "date": str(d),
                               "issuer": issuer, "file_name": f"{ward['id']}/{d.isoformat()}_{slug(title)[:50]}.pdf"})

    start = date.fromisoformat(gs["start_date"])
    court = court_for(ward["city"])["name"]
    doc("Beschluss über die Bestellung des Betreuers", "Gerichtsbeschluss", start, court)
    doc("Betreuerausweis", "Ausweis", start + timedelta(days=r.randint(3, 20)), court)
    if gs["last_decision"] != gs["start_date"]:
        doc("Beschluss über die Verlängerung der Betreuung", "Gerichtsbeschluss", date.fromisoformat(gs["last_decision"]), court)
    for b in T["benefits"]:
        if b["ward_id"] == ward["id"] and b["approved_from"]:
            doc(f"Bescheid {b['type']}", "Bescheid", date.fromisoformat(b["approved_from"]) - timedelta(days=r.randint(3, 25)), b["provider"])
    for s in ctx["stays"]:
        if s["discharge"]:
            doc(f"Entlassungsbericht {s['clinic']}", "Arztbrief", date.fromisoformat(s["discharge"]), s["clinic"])
    if ctx["landlord"]:
        doc("Mietvertrag", "Vertrag", rdate(date(2000, 1, 1), add_years(TODAY, -1)), ctx["landlord"])
    if ward["facility_id"]:
        doc("Heim-/Wohn- und Betreuungsvertrag (WBVG)", "Vertrag", rdate(add_years(TODAY, -5), add_months(TODAY, -3)), ward_facility_name(ward))
    if ward["patient_directive"]:
        doc("Patientenverfügung", "Verfügung", rdate(date(2010, 1, 1), add_years(TODAY, -1)), f"{ward['first_name']} {ward['last_name']}")
    for (y, m) in MONTHS[-3:]:
        doc(f"Kontoauszug {m:02d}/{y}", "Kontoauszug", last_workday(y, m), next(a["bank"] for a in T["accounts"] if a["ward_id"] == ward["id"]))
    doc("Medikationsplan (bundeseinheitlich)", "Medikationsplan", rdate(add_months(TODAY, -4), TODAY), next(iter(ctx["doctors"].values()))["name"])


def tasks(ward, p, guardian, ctx):
    gs = ctx["gs"]

    def t(title, cat, due, prio, status="offen", source="automatisch"):
        T["tasks"].append({"id": nid("AUF"), "guardian_id": guardian["id"], "ward_id": ward["id"], "title": title, "category": cat,
                           "due_date": str(due), "priority": prio, "status": status, "source": source})

    nd = date.fromisoformat(gs["next_annual_report_due"])
    if nd < TODAY + timedelta(days=90):
        t("Jahresbericht an das Betreuungsgericht erstellen", "Gericht", nd, "hoch" if nd < TODAY + timedelta(days=30) else "mittel")
    for rep in T["court_reports"]:
        if rep["ward_id"] == ward["id"] and rep["status"] == "überfällig":
            t(f"{rep['type']} ist überfällig – sofort einreichen", "Gericht", date.fromisoformat(rep["due_date"]), "hoch")
    rd = date.fromisoformat(gs["review_due"])
    if rd < TODAY + timedelta(days=180):
        t("Stellungnahme zur Verlängerung der Betreuung vorbereiten", "Gericht", rd - timedelta(days=60), "hoch" if rd < TODAY + timedelta(days=90) else "mittel")
    for b in T["benefits"]:
        if b["ward_id"] == ward["id"] and b["status"] in ("Weiterbewilligung erforderlich", "Weitergewährungsantrag erforderlich", "Verlängerung beantragen"):
            t(f"Weiterbewilligung beantragen: {b['type']}", "Leistungen", date.fromisoformat(b["approved_until"]) - timedelta(days=30) if b["approved_until"] else TODAY, "hoch")
    for a in T["court_approvals"]:
        if a["ward_id"] == ward["id"] and a["status"] == "läuft ab":
            t(f"Verlängerung prüfen: {a['type'][:60]}", "Gericht", date.fromisoformat(a["valid_until"]) - timedelta(days=21), "hoch")
    for d in ctx["debts"]:
        if d["status"] in ("Inkasso", "Ungeklärt", "Tituliert"):
            t(f"Forderung {d['creditor']} prüfen ({fmt_eur(d['open_amount'])})", "Schulden", TODAY + timedelta(days=r.randint(3, 30)), "mittel")
    if ctx["giro_balance"] < 100:
        t("Kontostand niedrig – Ausgaben und Daueraufträge prüfen", "Finanzen", TODAY + timedelta(days=2), "hoch")
    if date.fromisoformat(ward["id_card_valid_until"]) < TODAY + timedelta(days=90):
        t("Personalausweis verlängern (Termin Bürgeramt)", "Behörden", date.fromisoformat(ward["id_card_valid_until"]), "mittel")
    if ctx["giro_balance"] + ctx["savings"] > 9000 and ctx["social_kind"]:
        t("Vermögen nähert sich der Schonvermögensgrenze (10.000 €) – Leistungsträger informieren?", "Finanzen", TODAY + timedelta(days=14), "niedrig")
    for _ in range(r.randint(0, 2)):
        title = r.choice(["Hausbesuch planen", "Kleidung für den Winter besorgen (Budget freigeben)", "Handyvertrag kündigen",
                          "Geburtstag – Glückwunschkarte", "Rücksprache mit Hausarzt wegen Medikation", "Fahrdienst für Facharzttermin organisieren"])
        t(title, "Sonstiges", rdate(TODAY - timedelta(days=30), TODAY + timedelta(days=45)), "niedrig",
          status=wchoice([("offen", 60), ("erledigt", 40)]), source="manuell")


# ----------------------------------------------------------------------------- orchestration
def generate(n_wards: int):
    build_reference()
    archs = [wchoice([(k, v[1]) for k, v in PROFILES.items()]) for _ in range(n_wards)]
    plan = []
    for a in archs:
        ward, p = gen_ward(a)
        volunteer = chance(p["volunteer"])
        plan.append((ward, p, volunteer))
    n_pro = sum(1 for _, _, v in plan if not v)
    n_guardians = max(2, round(n_pro / 30))
    pros = [make_professional("Vereinsbetreuer:in", "Betreuungsverein Rhein-Hilfe e.V.") for _ in range(min(2, n_guardians))]
    pros += [make_professional("Berufsbetreuer:in", None) for _ in range(n_guardians - len(pros))]
    for ward, p, volunteer in plan:
        ctx: dict = {}
        if volunteer:
            rel = r.choice(p["relations"])
            ctx["vol_relation"] = rel
            guardian = make_volunteer(ward, rel)
        else:
            guardian = r.choice(pros)
        finance(ward, p, guardian, ctx)
        benefits(ward, p, ctx)
        health(ward, p, ctx, guardian)
        contacts(ward, p, ctx, guardian)
        guardianship(ward, p, guardian, ctx)
        activities(ward, p, guardian, ctx)
        appointments(ward, p, guardian, ctx)
        mail(ward, p, guardian, ctx)
        documents(ward, p, ctx)
        tasks(ward, p, guardian, ctx)
    for c in T["courts"]:
        c["judges"] = ", ".join(c["judges"])
        c["rechtspfleger"] = ", ".join(c["rechtspfleger"])


# ----------------------------------------------------------------------------- output
def write(out: Path, seed: int, n_wards: int):
    (out / "json").mkdir(parents=True, exist_ok=True)
    (out / "csv").mkdir(parents=True, exist_ok=True)
    db_path = out / "betreuung.sqlite"
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    for name, rows in T.items():
        (out / "json" / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        if not rows:
            continue
        cols = list(rows[0].keys())
        with open(out / "csv" / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, cols)
            w.writeheader()
            for row in rows:
                w.writerow({k: ("; ".join(v) if isinstance(v, list) else v) for k, v in row.items()})

        def sqltype(v):
            return "INTEGER" if isinstance(v, (bool, int)) else "REAL" if isinstance(v, float) else "TEXT"
        sample = {c: next((row[c] for row in rows if row[c] not in (None, "")), "") for c in cols}
        db.execute(f'CREATE TABLE "{name}" ({", ".join(f"{c} {sqltype(sample[c])}" + (" PRIMARY KEY" if c == "id" else "") for c in cols)})')
        db.executemany(f'INSERT INTO "{name}" VALUES ({", ".join("?" for _ in cols)})',
                       [[json.dumps(row[c], ensure_ascii=False) if isinstance(row[c], list) else row[c] for c in cols] for row in rows])
    db.commit()
    db.close()
    meta = {"generated_for_date": str(TODAY), "seed": seed, "wards": n_wards,
            "transactions_period": [str(TX_START), str(TODAY)], "counts": {k: len(v) for k, v in T.items()},
            "note": "Vollständig synthetische Daten. Alle Personen, Konten und Aktenzeichen sind frei erfunden."}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wards", type=int, default=150)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "output")
    a = ap.parse_args()
    r.seed(a.seed)
    Faker.seed(a.seed)
    generate(a.wards)
    meta = write(a.out, a.seed, a.wards)
    width = max(map(len, meta["counts"]))
    for k, v in meta["counts"].items():
        print(f"{k:<{width}}  {v:>6}")
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
