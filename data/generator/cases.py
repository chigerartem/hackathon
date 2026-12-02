"""Guardianship cases handled by the association's professional guardians: wards, court, health, money, work log."""
from __future__ import annotations

import calendar
from datetime import date, timedelta

from common import (DB, LEDGER_START, BARBETRAG, KM_RATE, REGELSATZ, SCHONVERMOEGEN, TODAY, add, add_months, add_years, address,
                    chance, city, eur, fake, iban, last_workday, money, month_end, months_between, nid, person, phone, pick_city,
                    quarter_of, r, rdate, wchoice, workday, fdate)
from organization import VEREIN, active, departed_guardian, on_leave, sname, staff_get, successor_guardian
from reference import (AIDS, CREDITOR_FIRMS, GERIATRIC, ICD, PFLEGEGELD, POOL, RESIDENCE, SCOPES, SHOPS, VBVG_RATES,
                       by_name, court_for, near)

PENSION_STEPS = [(date(2025, 7, 1), 1.0374), (date(2026, 7, 1), 1.0424)]


def pension_factor(for_month: date) -> float:
    f = 1.0
    for d, k in PENSION_STEPS:
        if for_month >= d:
            f *= k
    return f


# ----------------------------------------------------------------------------- profiles
def prof_senior_dementia():
    res = wchoice([("home", 60), ("own", 28), ("assisted", 12)])
    return dict(age=r.randint(74, 96), female=0.68,
                dx=[wchoice([("G30.1", 45), ("F01.3", 30), ("F03", 25)])] + r.sample(GERIATRIC, r.randint(2, 4)),
                res=res, pflegegrad=wchoice([(3, 35), (4, 40), (5, 25)]) if res == "home" else wchoice([(2, 30), (3, 45), (4, 25)]),
                pension=("Old-age pension (Altersrente)", 850, 2000), widow=chance(0.45), social="auto", work=None,
                scope=["V", "G", "A", "B"] + (["H"] if res == "home" else ["W"]) + (["P"] if chance(0.6) else []) + (["U"] if chance(0.2) else []),
                evb=chance(0.03), against_will=chance(0.05), relations=["Daughter", "Son", "Wife", "Husband", "Niece", "Nephew"],
                wealth=wchoice([("none", 40), ("small", 35), ("rich", 25)]), debt=0.05,
                cash="barbetrag" if res == "home" else wchoice([("card", 40), ("weekly", 60)]), hospital=0.3, psych=False)


def prof_senior_frail():
    res = wchoice([("own", 75), ("assisted", 25)])
    return dict(age=r.randint(68, 90), female=0.6,
                dx=r.sample(GERIATRIC, r.randint(3, 5)) + (["F06.7"] if chance(0.6) else []) + (["F33.2"] if chance(0.3) else []),
                res=res, pflegegrad=wchoice([(1, 25), (2, 45), (3, 30)]), pension=("Old-age pension (Altersrente)", 650, 1500),
                widow=chance(0.4), social="auto", work=None,
                scope=["V", "B", "W"] + (["G"] if chance(0.7) else []) + (["P"] if chance(0.4) else []),
                evb=False, against_will=False, relations=["Daughter", "Son", "Niece", "Nephew", "Sister"],
                wealth=wchoice([("none", 50), ("small", 35), ("rich", 15)]), debt=0.12,
                cash=wchoice([("card", 50), ("weekly", 50)]), hospital=0.35, psych=False)


def prof_psychiatric():
    primary = wchoice([("F20.0", 40), ("F31.6", 20), ("F33.2", 20), ("F60.31", 20)])
    res = wchoice([("own", 62), ("supported", 18), ("family", 10), ("homeless", 10)])
    has_em = chance(0.4)
    return dict(age=r.randint(21, 62), female=0.45,
                dx=[primary] + (["F17.2"] if chance(0.6) else []) + (["F12.2"] if chance(0.15) else []) + (["E66.90"] if chance(0.25) else []),
                res=res, pflegegrad=wchoice([(0, 88), (1, 7), (2, 5)]),
                pension=("Full disability pension (Rente wegen voller Erwerbsminderung)", 650, 1250) if has_em else None, widow=False,
                social="auto" if has_em else "buergergeld", work="minijob" if chance(0.12) else None,
                scope=[s for s, p in [("V", .9), ("G", .75), ("A", .55), ("B", .95), ("W", .7 if res == "own" else 0), ("P", .4), ("U", .25)] if chance(p)] or ["B"],
                evb=chance(0.25), against_will=chance(0.3), relations=["Mother", "Father", "Sister", "Brother"],
                wealth=wchoice([("none", 85), ("small", 15)]), debt=0.55, cash=wchoice([("weekly", 70), ("card", 30)]), hospital=0.55, psych=True)


def prof_intellectual_disability():
    res = wchoice([("supported", 45), ("family", 35), ("own", 20)])
    dx = [wchoice([("F70.1", 40), ("F71.0", 40), ("F72.0", 20)])]
    if chance(0.12):
        dx += ["Q90.9", "E03.9"]
    if chance(0.25):
        dx.append("G40.9")
    return dict(age=r.randint(18, 60), female=0.42, dx=dx, res=res, pflegegrad=wchoice([(0, 35), (1, 10), (2, 25), (3, 30)]),
                pension=None, widow=False, social="auto", work="wfbm" if chance(0.75) else None,
                scope=["V", "G", "B"] + (["A"] if chance(0.6) else []) + (["W"] if res == "own" else []) + (["H"] if res == "supported" else []),
                evb=chance(0.05), against_will=False, relations=["Mother", "Father", "Sister", "Brother"],
                wealth=wchoice([("none", 30), ("small", 70)]), debt=0.04, cash=wchoice([("weekly", 60), ("card", 40)]), hospital=0.15, psych=True)


def prof_addiction():
    res = wchoice([("own", 55), ("supported", 22), ("home", 10), ("homeless", 13)])
    has_em = chance(0.4)
    dx = ["F10.2"] + [c for c, p in [("F10.6", .3), ("K70.3", .35), ("F17.2", .7), ("E11.90", .15), ("I10.90", .3)] if chance(p)]
    if res == "home" and "F10.6" not in dx:
        dx.append("F10.6")
    return dict(age=r.randint(35, 66), female=0.3, dx=dx, res=res,
                pflegegrad=wchoice([(2, 40), (3, 60)]) if res == "home" else wchoice([(0, 85), (1, 10), (2, 5)]),
                pension=("Full disability pension (Rente wegen voller Erwerbsminderung)", 650, 1200) if has_em else None, widow=False,
                social="auto" if has_em else "buergergeld", work=None,
                scope=["V", "B"] + [s for s, p in [("G", .8), ("A", .6), ("W", .7 if res == "own" else 0), ("P", .6), ("U", .15)] if chance(p)],
                evb=chance(0.4), against_will=chance(0.4), relations=["Sister", "Brother", "Mother", "Ex-wife"],
                wealth="none", debt=0.8, cash=wchoice([("weekly", 85), ("card", 15)]), hospital=0.6, psych=True)


def prof_brain_injury():
    res = wchoice([("home", 30), ("own", 45), ("family", 25)])
    age = r.randint(28, 75)
    dx = [r.choice(["I69.3", "T90.5"])] + [c for c, p in [("R47.0", .4), ("G81.9", .5), ("G40.9", .3), ("I10.90", .4)] if chance(p)]
    return dict(age=age, female=0.4, dx=dx, res=res, pflegegrad=wchoice([(2, 30), (3, 40), (4, 30)]),
                pension=("Old-age pension (Altersrente)", 800, 1700) if age >= 67 else ("Full disability pension (Rente wegen voller Erwerbsminderung)", 800, 1600),
                widow=False, social="auto", work=None,
                scope=["V", "G", "A", "B"] + (["W"] if res == "own" else []) + (["H"] if res == "home" else []) + (["P"] if chance(0.3) else []),
                evb=False, against_will=False, relations=["Wife", "Husband", "Mother", "Father", "Daughter", "Son"],
                wealth=wchoice([("none", 40), ("small", 40), ("rich", 20)]), debt=0.15,
                cash="barbetrag" if res == "home" else wchoice([("card", 50), ("weekly", 50)]), hospital=0.3, psych=False)


PROFILES = {"senior_dementia": (prof_senior_dementia, 34), "senior_frail": (prof_senior_frail, 12), "psychiatric": (prof_psychiatric, 22),
            "intellectual_disability": (prof_intellectual_disability, 14), "addiction": (prof_addiction, 10), "brain_injury": (prof_brain_injury, 8)}

COMM_NOTES = {
    "senior_dementia": ["Short-term memory severely impaired; conversations work best in the morning.", "Hard of hearing – speak loudly, slowly and face to face.",
                        "Usually no longer recognises the guardian; involve the key nurse.", "Becomes restless in the evening; visit before 3 pm."],
    "senior_frail": ["Easy to reach by phone but forgets agreements – confirm in writing.", "Very independent, wants to be involved in every decision.", "Visually impaired – letters in large print."],
    "psychiatric": ["Distrustful of authorities; announce appointments in writing.", "In a crisis, contact via the social psychiatric service.",
                    "Often does not open mail – mail is redirected to the office.", "Responds well to a fixed weekly routine."],
    "intellectual_disability": ["Use plain language (Leichte Sprache).", "Communicates mostly non-verbally; involve the key worker.", "Cannot read – explain important content verbally."],
    "addiction": ["Best reached in the morning; postpone conversations when under the influence.", "No own phone – contact via the facility.", "Rarely keeps appointments; reminder the day before."],
    "brain_injury": ["Aphasia – use yes/no questions and picture cards.", "Tires quickly; conversations max. 20 minutes.", "Spouse helps when communication is difficult."],
}
WISHES = {
    "senior_dementia": ["Wishes to stay in familiar surroundings; move only if unavoidable.", "Wishes regular visits from the family.", "Values the Sunday service in the home.",
                        "No life-prolonging measures (see advance directive)."],
    "senior_frail": ["Wants to stay in her/his own flat as long as possible.", "Prefers help with shopping over meals on wheels.", "Wants to keep the cat."],
    "psychiatric": ["Wants the weekly allowance in two instalments.", "Wishes to live in an own flat without support.", "Rejects depot medication.", "Wants to work again (supported employment)."],
    "intellectual_disability": ["Wants to keep working in the workshop.", "Would like a holiday at the North Sea.", "Wants to move in with partner."],
    "addiction": ["Wants to start long-term rehabilitation.", "Wants to sort out the debts.", "Wishes contact with the daughter."],
    "brain_injury": ["Wants to drive a car again.", "Wishes to continue occupational therapy.", "Wants to return to the own flat."],
}
END_REASONS = [("Death of the ward", 50), ("Guardianship lifted by the court (Aufhebung)", 25), ("Transferred to a volunteer guardian (§ 1817 BGB)", 15),
               ("Ward moved out of the service area – guardian replaced", 10)]


# ----------------------------------------------------------------------------- context per case
class Case:
    def __init__(self, arch: str):
        self.arch = arch
        self.p = PROFILES[arch][0]()
        self.ctx: dict = {}

    @property
    def res(self):
        return self.p["res"]


def guardian_at(case: Case, d: date) -> dict:
    for a in case.assign:
        if date.fromisoformat(a["from"]) <= d and (not a["to"] or d <= date.fromisoformat(a["to"])):
            return staff_get(a["staff_id"])
    return staff_get(case.assign[-1]["staff_id"])


def build_cases(capacity_scale: float = 1.0) -> list[Case]:
    guardians = [s for s in DB["staff"] if s["case_capacity"]]
    departed, succ = departed_guardian(), successor_guardian()
    cases: list[Case] = []
    for g in guardians:
        if g is succ:
            continue
        n_active_now = round(g["case_capacity"] * capacity_scale * r.uniform(0.9, 1.0))
        for _ in range(n_active_now):
            cases.append(new_case(g))
        for _ in range(r.randint(1, 3)):  # closed during 2025/26
            cases.append(new_case(g, closed=True))
    # successor: inherits departed guardian's cases and gets new ones
    for _ in range(r.randint(3, 6)):
        cases.append(new_case(succ, new_only=True))
    return cases


def new_case(g: dict, closed: bool = False, new_only: bool = False) -> Case:
    c = Case(wchoice([(k, v[1]) for k, v in PROFILES.items()]))
    gstart = date.fromisoformat(g["start_date"])
    birth_age = c.p["age"]
    if new_only:
        start = rdate(date(2025, 9, 15), TODAY - timedelta(days=20))
    elif chance(0.22):
        start = rdate(max(LEDGER_START, gstart), TODAY - timedelta(days=20))  # new case in the ledger window
    elif c.arch == "intellectual_disability" and birth_age < 30:
        start = add_years(TODAY, -(birth_age - 18)) - timedelta(days=r.randint(0, 300))  # around the 18th birthday
        if start < date(2008, 1, 1) or start > TODAY - timedelta(days=30):
            start = rdate(date(2012, 1, 1), date(2024, 12, 31))
    elif c.arch.startswith("senior"):
        start = rdate(date(2019, 1, 1), date(2024, 12, 31))
    else:
        start = rdate(date(2012, 1, 1), date(2024, 12, 31))
    c.start = start
    c.end = None
    c.end_reason = ""
    if closed:
        c.end = rdate(date(2025, 3, 1), TODAY - timedelta(days=15))
        if c.start and c.start >= c.end:
            c.start = rdate(date(2019, 1, 1), date(2024, 12, 31))
        c.end_reason = wchoice(END_REASONS)
    # assignment history
    c.first_guardian = g
    return c


def assign(c: Case) -> None:
    departed, succ = departed_guardian(), successor_guardian()
    g = c.first_guardian
    start = c.start
    if g is departed and (not c.end or c.end > date(2025, 10, 14)):
        handover = date(2025, 10, 14)
        if start >= handover:
            start = rdate(LEDGER_START, date(2025, 8, 31))
            c.start = start
        c.assign = [{"staff_id": g["id"], "from": str(start), "to": str(handover - timedelta(days=1)), "court_decision": str(start)},
                    {"staff_id": succ["id"], "from": str(handover), "to": str(c.end) if c.end else "", "court_decision": str(handover - timedelta(days=r.randint(3, 12)))}]
    else:
        if g is departed and c.end and c.end > date(2025, 9, 30):
            c.end = rdate(date(2025, 3, 1), date(2025, 9, 20))
        if g is departed and start > date(2025, 9, 1):
            start = c.start = rdate(LEDGER_START, date(2025, 6, 30))
        c.assign = [{"staff_id": g["id"], "from": str(start), "to": str(c.end) if c.end else "", "court_decision": str(start)}]
    if c.end and c.start >= c.end:
        c.start = rdate(date(2019, 1, 1), date(2024, 12, 31))
        c.assign[0]["from"] = c.assign[0]["court_decision"] = str(c.start)


# ----------------------------------------------------------------------------- ward
def gen_ward(c: Case) -> dict:
    p = c.p
    first, last, female = person(chance(p["female"]))
    age = p["age"]
    birth = rdate(add_years(TODAY, -age - 1) + timedelta(days=1), add_years(TODAY, -age))
    g = c.first_guardian
    office_city = "Bonn" if g["office"] == "Bonn" else None
    ct = city(office_city) if office_city and chance(0.85) else (city("Köln") if chance(0.7) else pick_city())
    if ct["name"] == "Bonn" and g["office"] != "Bonn" and chance(0.8):
        ct = city("Köln")
    facility = None
    if c.res == "home":
        facility = near("Nursing home", ct["name"])
    elif c.res == "supported":
        facility = near("Supported housing", ct["name"])
    if facility:
        a = {"street": facility["street"], "plz": facility["postcode"], "city": facility["city"]}
    elif c.res == "homeless":
        sh = near("Emergency shelter", ct["name"])
        a = {"street": f"c/o emergency shelter, {sh['street']}", "plz": sh["postcode"], "city": sh["city"]}
    else:
        a = address(ct)
    if age >= 70:
        marital = wchoice([("widowed", 50), ("married", 22), ("divorced", 16), ("single", 12)])
    elif c.arch == "intellectual_disability":
        marital = "single"
    else:
        marital = wchoice([("single", 60), ("divorced", 25), ("married", 12), ("widowed", 3)])
    if marital == "widowed":
        p["relations"] = [x for x in p["relations"] if x not in ("Wife", "Husband")] or ["Daughter"]
    kk = r.choice(POOL["Health insurance"])
    gdb, merk = 0, []
    if p["pflegegrad"] >= 2 or c.arch in ("intellectual_disability", "brain_injury") or chance(0.25):
        gdb = r.choice([50, 60, 70, 80, 90, 100])
        merk = [m for m, q in [("G", .6), ("B", .35), ("aG", .15 if p["pflegegrad"] >= 4 else 0), ("H", .3 if c.arch == "intellectual_disability" else .05)] if chance(q)]
    nat = wchoice([("German", 86), ("Turkish", 4), ("Polish", 3), ("Italian", 2), ("Syrian", 2), ("Russian", 3)])
    lang = {"German": "German", "Turkish": "Turkish, German", "Polish": "Polish, German", "Italian": "Italian, German",
            "Syrian": "Arabic, basic German", "Russian": "Russian, German"}[nat]
    moved_in = rdate(max(add_years(birth, 18), date(1985, 1, 1)), c.start - timedelta(days=10)) if c.res in ("own", "family") else \
        rdate(max(c.start - timedelta(days=700), add_years(birth, 18)), min(TODAY - timedelta(days=30), c.start + timedelta(days=500)))
    w = add("wards", {
        "id": nid("BTR"), "salutation": "Ms" if female else "Mr", "first_name": first, "last_name": last,
        "birth_name": fake.last_name() if female and marital != "single" and chance(0.7) else "",
        "birth_date": str(birth), "place_of_birth": r.choice(["Köln", "Bonn", "Düsseldorf", "Essen", "Aachen", "Leverkusen", fake.city()]),
        "age": age, "gender": "female" if female else "male", "marital_status": marital, "nationality": nat, "languages": lang,
        "religion": wchoice([("Roman Catholic", 38), ("Protestant", 22), ("Muslim", 6), ("none", 30), ("Orthodox", 4)]),
        "street": a["street"], "postcode": a["plz"], "city": a["city"], "registered_since": str(moved_in),
        "residence_type": RESIDENCE[c.res], "facility_id": facility["id"] if facility else "",
        "phone": phone(ct) if chance(0.6 if c.res != "homeless" else 0.3) else "",
        "health_insurance": kk["name"], "insurance_number": f"{r.choice('ABCDEFGHKLMNPRSTWZ')}{r.randint(100000000, 999999999)}",
        "pension_insurance_number": f"{r.randint(10, 79)} {birth.strftime('%d%m%y')} {last[0].upper()} {r.randint(100, 999)}",
        "tax_id": f"{r.randint(10, 99)} {r.randint(100, 999)} {r.randint(100, 999)} {r.randint(100, 999)}",
        "id_card_number": f"L{r.choice('0123456789CFGHJKLMNPRTVWXYZ')}{r.randint(1000000, 9999999)}",
        "id_card_valid_until": str(rdate(TODAY - timedelta(days=90), add_years(TODAY, 8))),
        "pflegegrad": p["pflegegrad"], "gdb": gdb, "merkzeichen": merk, "aids": r.sample(AIDS, r.randint(1, 4)) if p["pflegegrad"] >= 2 else [],
        "advance_directive": chance(0.45) if age >= 65 else chance(0.08),
        "communication_notes": r.choice(COMM_NOTES[c.arch]), "wishes": r.choice(WISHES[c.arch]), "profile": c.arch,
        "date_of_death": str(c.end) if c.end and c.end_reason.startswith("Death") else "",
    })
    c.ward = w
    c.city = w["city"]
    c.facility = facility
    return w


# ----------------------------------------------------------------------------- guardianship & court
def guardianship(c: Case) -> dict:
    p, w = c.p, c.ward
    court = court_for(c.city)
    period = 2 if p["against_will"] else 7
    decision = c.start
    while add_years(decision, period) <= TODAY:
        decision = add_years(decision, period) - timedelta(days=r.randint(5, 60))
    if c.end and decision > c.end:
        decision = c.start
    scopes = [SCOPES[s] for s in dict.fromkeys(p["scope"])]
    evb = "Consent reservation for asset management (Einwilligungsvorbehalt, § 1825 BGB)" if p["evb"] and "V" in p["scope"] else ""
    gs = add("guardianships", {
        "id": nid("BTG"), "ward_id": w["id"], "court_id": court["id"],
        "case_number": f"{court['case_prefix']} XVII {r.randint(100, 2999)}/{c.start.strftime('%y')}",
        "judge": r.choice(court["judges"]), "rechtspfleger": r.choice(court["rechtspfleger"]),
        "start_date": str(c.start), "last_decision": str(decision), "review_due": str(add_years(decision, period)),
        "against_declared_will": p["against_will"], "scope": scopes, "scope_codes": list(dict.fromkeys(p["scope"])),
        "consent_reservation": evb, "current_guardian_id": c.assign[-1]["staff_id"],
        "status": "closed" if c.end else "active", "end_date": str(c.end) if c.end else "", "end_reason": c.end_reason,
        "means_status": "", "residence_category": "stationary" if c.res in ("home", "supported") else "ambulant",
        "annual_report_period": "calendar year", "annual_report_due_day": "31 March" if court["city"] in ("Köln", "Leverkusen") else "30 April",
    })
    for a in c.assign:
        add("guardianship_assignments", {"id": nid("ZUW"), "guardianship_id": gs["id"], **a})
    c.gs = gs
    return gs


def report_due(c: Case, year: int) -> date:
    return date(year + 1, 3, 31) if c.gs["annual_report_due_day"] == "31 March" else date(year + 1, 4, 30)


def court_reports(c: Case) -> None:
    gs, p = c.gs, c.p
    has_v = "V" in p["scope"]

    def rep(kind, frm, to, due, done_prob=0.97):
        submitted = ""
        status = "due" if due >= TODAY else "overdue"
        if due < TODAY + timedelta(days=30) and chance(done_prob) and to < TODAY:
            sub = min(TODAY - timedelta(days=1), due + timedelta(days=r.randint(-30, 25)))
            if sub > to:
                submitted = str(sub)
                age = (TODAY - sub).days
                status = "submitted" if age < 60 else wchoice([("approved", 85), ("court query", 15)]) if age < 300 else "approved"
        return add("court_reports", {"id": nid("BER"), "guardianship_id": gs["id"], "ward_id": c.ward["id"], "type": kind,
                                     "period_from": str(frm), "period_to": str(to), "due_date": str(due), "submitted": submitted, "status": status,
                                     "prepared_by": guardian_at(c, min(to, TODAY))["id"]})

    if c.start >= LEDGER_START:
        rep("Initial report (Anfangsbericht, § 1863 Abs. 1 BGB)", c.start, c.start, c.start + timedelta(days=90), 0.9)
        if has_v:
            rep("Asset inventory (Vermögensverzeichnis, § 1835 BGB)", c.start, c.start, c.start + timedelta(days=90), 0.9)
    for y in (2024, 2025, 2026):
        frm, to = max(c.start, date(y, 1, 1)), date(y, 12, 31)
        if c.end and c.end < frm:
            break
        if frm > to or (c.end and c.end <= to):
            continue
        if y == 2024 and c.start > date(2024, 12, 31):
            continue
        due = report_due(c, y)
        done = 0.93 if y == 2025 else 0.99
        rep("Annual report (Jahresbericht, § 1863 Abs. 3 BGB)", frm, to, due, done)
        if has_v:
            rep("Annual accounts (Rechnungslegung, § 1865 BGB)", frm, to, due, done)
    if c.end:
        frm = max(c.start, date(c.end.year, 1, 1))
        rep("Final report (Schlussbericht, § 1872 BGB)", frm, c.end, c.end + timedelta(days=42), 0.85)
        if has_v:
            rep("Final accounts (Schlussrechnung, § 1872 BGB)", frm, c.end, c.end + timedelta(days=42), 0.85)


# ----------------------------------------------------------------------------- money
def finances(c: Case) -> None:
    w, p, ctx = c.ward, c.p, c.ctx
    res = c.res
    ct = c.city
    bank_org = r.choice(POOL["Bank"])
    win_start = max(c.start, LEDGER_START)
    win_end = min(c.end or TODAY, TODAY)
    ctx["win"] = (win_start, win_end)

    # housing
    landlord = None
    housing = 0.0
    if res == "own":
        landlord = r.choice(POOL["Landlord"])["name"] if chance(0.6) else f"{fake.first_name()} {fake.last_name()} (private landlord)"
        housing = r.uniform(420, 820)
    elif res == "assisted":
        landlord = f"Betreutes Wohnen {r.choice(['Am Park', 'Lindenhof', 'Rheinaue'])} GmbH"
        housing = r.uniform(680, 1150)
    elif res == "supported":
        housing = r.uniform(380, 560)
    elif res == "family":
        housing = r.uniform(150, 320)
    elif res == "homeless":
        housing = r.uniform(140, 240)
    housing = eur(housing)

    incomes = []  # (label, counterparty, base_amount, kind)
    pension = 0.0
    if p["pension"]:
        label, lo, hi = p["pension"]
        pension = eur(r.uniform(lo, hi))
        incomes.append((label, "Deutsche Rentenversicherung Rheinland", pension, "pension"))
    if p["widow"]:
        wv = eur(r.uniform(320, 950))
        incomes.append(("Survivor's pension (Witwen-/Witwerrente)", "Deutsche Rentenversicherung Rheinland", wv, "pension"))
        pension += wv
    work = 0.0
    if p["work"] == "wfbm":
        ctx["wfbm"] = near("Sheltered workshop (WfbM)", ct)
        work = eur(r.uniform(180, 330))
        incomes.append(("Workshop wages (WfbM)", ctx["wfbm"]["name"], work, "wage"))
    elif p["work"] == "minijob":
        work = eur(r.uniform(250, 603))
        incomes.append(("Mini-job wages", f"{fake.last_name()} {r.choice(['Gebäudereinigung GmbH', 'Logistik GmbH', 'Gastro KG'])}", work, "wage"))
    pflegegeld = 0.0
    if res in ("own", "family") and p["pflegegrad"] >= 2 and chance(0.55):
        pflegegeld = PFLEGEGELD[p["pflegegrad"]]
        incomes.append(("Care allowance (Pflegegeld)", pflegekasse(w), pflegegeld, "care"))
    counted = pension * 1.05 + max(0.0, work - 100) * 0.7
    social_amt, social_kind, social_payer = 0.0, None, None
    if res != "home":
        need = REGELSATZ + housing
        if p["social"] == "buergergeld":
            social_amt, social_kind, social_payer = eur(max(0.0, need - counted)), "Citizen's income (Bürgergeld, SGB II)", f"Jobcenter {ct}"
        elif p["social"] == "auto" and need - counted > 30:
            social_amt = eur(need - counted)
            social_kind = "Basic income support in old age (Grundsicherung im Alter, SGB XII)" if w["age"] >= 67 else \
                "Basic income support for reduced earning capacity (Grundsicherung bei Erwerbsminderung, SGB XII)"
            social_payer = f"Stadt {ct} – Amt für Soziales"
        if social_kind:
            incomes.append((social_kind, social_payer, social_amt, "social"))
    wohngeld = 0.0
    if res in ("own", "assisted") and not social_kind and pension < 1450:
        wohngeld = eur(r.uniform(90, 320))
        incomes.append(("Housing benefit (Wohngeld)", f"Stadt {ct} – Wohngeldstelle", wohngeld, "wohngeld"))

    wealth = p["wealth"]
    savings = {"none": 0.0, "small": r.uniform(300, 9000), "rich": r.uniform(12000, 95000)}[wealth]
    if social_kind and savings > SCHONVERMOEGEN:
        savings = r.uniform(1000, 9800)
    savings = eur(savings)
    heim_payment = topup = 0.0
    hzp = False
    eigenanteil = 0.0
    if res == "home":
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
    ctx.update(landlord=landlord, housing=housing, pension=pension, social_kind=social_kind, social_amt=social_amt, social_payer=social_payer,
               wohngeld=wohngeld, pflegegeld=pflegegeld, eigenanteil=eigenanteil, heim_payment=heim_payment, hzp=hzp, incomes=incomes, work=work)
    c.gs["means_status"] = "vermögend (has assets above EUR 10,000)" if savings > SCHONVERMOEGEN else "mittellos (no assets above EUR 10,000)"
    ctx["vermoegend"] = savings > SCHONVERMOEGEN

    # debts
    debts = []
    if chance(p["debt"]):
        for _ in range(r.choice([1, 1, 2, 3, 4])):
            kind, name = r.choice(CREDITOR_FIRMS + [("Energy arrears", None), ("Rent arrears", None), ("Health insurance contribution arrears", None),
                                                    ("Fine", None), ("Broadcasting fee arrears", None)])
            name = name or {"Energy arrears": f"Stadtwerke {ct}", "Rent arrears": landlord or r.choice(POOL["Landlord"])["name"],
                            "Health insurance contribution arrears": w["health_insurance"], "Fine": f"Stadt {ct} – Bußgeldstelle",
                            "Broadcasting fee arrears": "ARD ZDF Deutschlandradio Beitragsservice"}[kind]
            original = eur(r.uniform(80, 4500) if kind != "Consumer loan" else r.uniform(2000, 12000))
            status = wchoice([("Instalment plan", 35), ("With debt collector", 20), ("Enforceable title", 10), ("Unclear – being checked", 15),
                              ("Deferred", 8), ("Referred to debt counselling", 12)])
            rate = float(r.choice([10, 15, 20, 25, 30, 50])) if status == "Instalment plan" else 0.0
            debts.append(add("debts", {"id": nid("SCH"), "ward_id": w["id"], "creditor": name, "kind": kind, "original_amount": original,
                                       "open_amount": eur(original * (r.uniform(0.35, 1.0) if rate else r.uniform(1.0, 1.35))), "monthly_rate": rate,
                                       "status": status, "since": str(rdate(add_years(TODAY, -6), win_start - timedelta(days=30))),
                                       "file_reference": f"{r.choice(['Ref.', 'Cust. no.', 'File'])} {r.randint(100000, 9999999)}"}))
        if chance(0.12) and sum(d["open_amount"] for d in debts) > 3000:
            for d in debts:
                d["status"], d["monthly_rate"] = "Consumer insolvency proceedings", 0.0
    ctx["debts"] = debts

    # accounts
    giro = add("accounts", {"id": nid("KTO"), "ward_id": w["id"], "type": "Current account (Girokonto, guardianship account)",
                            "bank": bank_org["name"], "bic": bank_org["specialty"], "iban": iban(), "holder": f"{w['first_name']} {w['last_name']}",
                            "opened": str(rdate(date(1995, 1, 1), win_start - timedelta(days=60))), "opening_balance": 0.0,
                            "opening_balance_date": str(win_start), "balance": 0.0, "balance_date": str(win_end),
                            "online_banking_by_guardian": True, "closed": str(c.end) if c.end and not c.end_reason.startswith("Transferred") else ""})
    ctx["giro"] = giro
    ctx["bank"] = bank_org
    sav = None
    rundfunk = res in ("own", "assisted") and not social_kind
    ctx["rundfunk_exempt"] = res in ("own", "assisted") and bool(social_kind)
    strom = eur(r.uniform(45, 110))
    telefon = float(r.choice([19.99, 24.99, 29.99, 34.99, 39.99])) if chance(0.75) and res not in ("home", "homeless") else 0.0
    pflegedienst = eur(r.uniform(20, 220)) if res in ("own", "assisted") and p["pflegegrad"] >= 2 and chance(0.6) else 0.0
    ctx["care_service"] = near("Home care service", ct) if pflegedienst else None
    fixed = sum(x[2] for x in incomes) + topup
    fixed -= (heim_payment + BARBETRAG + 30) if res == "home" else housing
    fixed -= (strom if res in ("own", "assisted") else 0) + telefon + pflegedienst + sum(d["monthly_rate"] for d in debts) + (55.08 / 3 if rundfunk else 0) + 15
    if ctx["vermoegend"]:
        fixed -= 300  # guardian compensation paid from assets
    budget = max(40.0, fixed * r.uniform(0.82, 0.98))
    cap = 260.0 if res == "home" else r.uniform(420, 750)
    to_savings = eur(budget - cap) if budget > cap + 100 else 0.0
    if to_savings:
        budget = cap
        if not savings:
            savings = eur(r.uniform(200, 2000))
    if savings:
        sav = add("accounts", {"id": nid("KTO"), "ward_id": w["id"], "type": r.choice(["Savings account (Tagesgeld)", "Savings book (Sparbuch)"]),
                               "bank": bank_org["name"], "bic": bank_org["specialty"], "iban": iban(), "holder": giro["holder"],
                               "opened": str(rdate(date(1990, 1, 1), win_start - timedelta(days=60))), "opening_balance": savings,
                               "opening_balance_date": str(win_start), "balance": 0.0, "balance_date": str(win_end),
                               "online_banking_by_guardian": True, "closed": giro["closed"]})
    ctx["sav"] = sav
    weekly = eur(max(30, min(250, round(budget * 12 / 52 / 10) * 10))) if p["cash"] == "weekly" else 0.0
    ctx["weekly_allowance"] = weekly
    family_payee = ctx.setdefault("family_contact", f"{fake.first_name()} {w['last_name']}")
    haft_month, nk_month = r.randint(1, 12), r.choice([3, 4, 5, 6])
    ctx["service_charge"] = {}
    giro_tx, sav_tx = [], []

    def tx(lst, d, amount, cp, purpose, cat, kind, anomaly="", cp_iban=""):
        if win_start <= d <= win_end:
            lst.append({"date": d, "amount": eur(amount), "counterparty": cp, "counterparty_iban": cp_iban, "purpose": purpose,
                        "category": cat, "type": kind, "anomaly": anomaly})

    fac_name = c.facility["name"] if c.facility else ""
    bonus = {}
    for (y, m) in months_between(win_start, win_end):
        first = workday(date(y, m, 1))
        for label, cp, amt, kind in incomes:
            if kind == "pension":
                nxt = add_months(date(y, m, 1), 1)
                tx(giro_tx, last_workday(y, m), amt * pension_factor(nxt), cp, f"{label} {nxt.strftime('%m/%Y')} pension no. {w['pension_insurance_number']}", "Pension", "Credit transfer")
            elif kind == "wage":
                tx(giro_tx, workday(date(y, m, 15)), amt * r.uniform(0.92, 1.05), cp, f"Wages {m:02d}/{y}", "Wages", "Credit transfer")
            else:
                cat = {"social": "Social benefits", "wohngeld": "Housing benefit", "care": "Care allowance"}[kind]
                tx(giro_tx, first, amt, cp, f"{label.split(' (')[0]} {m:02d}/{y}", cat, "Credit transfer")
        if topup:
            tx(giro_tx, first, topup, giro["holder"], "Transfer from savings account", "Internal transfer", "Internal transfer", cp_iban=sav["iban"] if sav else "")
            tx(sav_tx, first, -topup, giro["holder"], "Transfer to current account", "Internal transfer", "Internal transfer", cp_iban=giro["iban"])
        if res in ("own", "assisted"):
            tx(giro_tx, workday(date(y, m, 3)), -housing, landlord, f"Rent {m:02d}/{y} incl. service charge advance", "Rent", "Standing order", cp_iban=cp_iban_for(landlord))
            tx(giro_tx, workday(date(y, m, 15)), -strom, f"Stadtwerke {ct}", f"Electricity instalment {m:02d}/{y}", "Energy", "Direct debit", cp_iban=cp_iban_for(f"Stadtwerke {ct}"))
        elif res == "supported":
            tx(giro_tx, workday(date(y, m, 3)), -housing, fac_name, f"Accommodation and living costs {m:02d}/{y}", "Supported housing costs", "Standing order", cp_iban=cp_iban_for(fac_name))
        elif res == "family":
            tx(giro_tx, workday(date(y, m, 3)), -housing, family_payee, f"Board and lodging {m:02d}/{y}", "Board paid to relatives", "Standing order", cp_iban=cp_iban_for(family_payee))
        elif res == "homeless":
            tx(giro_tx, workday(date(y, m, 5)), -housing, f"Stadt {ct} – Wohnungslosenhilfe", f"Shelter usage fee {m:02d}/{y}", "Accommodation", "Direct debit")
        elif res == "home":
            tx(giro_tx, workday(date(y, m, 5)), -heim_payment, fac_name, f"Care home fee, own contribution {m:02d}/{y}", "Care home fees", "Direct debit", cp_iban=cp_iban_for(fac_name))
            tx(giro_tx, workday(date(y, m, 5)), -BARBETRAG, fac_name, f"Personal allowance (Barbetrag) {m:02d}/{y} {giro['holder']}", "Personal allowance", "Standing order", cp_iban=cp_iban_for(fac_name))
            if chance(0.7):
                tx(giro_tx, rdate(date(y, m, 8), date(y, m, 25)), -r.uniform(15, 45), "Friseursalon im Haus", "Hairdresser", "Personal needs", "Direct debit")
        if telefon:
            tx(giro_tx, workday(date(y, m, 7)), -telefon, "FunkNetz Mobil GmbH", f"Mobile phone bill {m:02d}/{y}", "Phone/Internet", "Direct debit")
        if pflegedienst:
            tx(giro_tx, workday(date(y, m, 20)), -pflegedienst * r.uniform(0.85, 1.15), ctx["care_service"]["name"], f"Care services {m:02d}/{y} own share", "Home care", "Direct debit")
        if rundfunk and m in (2, 5, 8, 11):
            tx(giro_tx, workday(date(y, m, 15)), -55.08, "ARD ZDF Deutschlandradio Beitragsservice", "Broadcasting fee quarter", "Broadcasting fee", "Direct debit")
        if m == haft_month and res != "homeless":
            tx(giro_tx, workday(date(y, m, 1)), -r.uniform(55, 95), "Rheinland Versicherung AG", f"Personal liability insurance {y}", "Insurance", "Direct debit")
        for d in debts:
            if d["monthly_rate"]:
                tx(giro_tx, workday(date(y, m, 10)), -d["monthly_rate"], d["creditor"], f"Instalment {d['file_reference']}", "Debt repayment", "Standing order")
        if res in ("own", "assisted") and m == nk_month:
            if chance(0.6):
                amt = -r.uniform(40, 420)
                tx(giro_tx, workday(date(y, m, 18)), amt, landlord, f"Service charge arrears {y - 1}", "Rent", "Credit transfer")
            else:
                amt = r.uniform(20, 260)
                tx(giro_tx, workday(date(y, m, 18)), amt, landlord, f"Service charge credit {y - 1}", "Rent", "Credit transfer")
            ctx["service_charge"][y - 1] = (workday(date(y, m, 18)), eur(amt))
        if weekly:
            d = date(y, m, 1)
            while d.month == m:
                if d.weekday() == 0:
                    tx(giro_tx, d, -weekly, f"Cash withdrawal {bank_org['name']}", f"Weekly allowance week {d.isocalendar().week}", "Weekly allowance", "Cash withdrawal")
                d += timedelta(days=1)
        elif p["cash"] == "card":
            spend = budget * r.uniform(0.85, 1.15)
            if chance(0.5):
                cash = min(spend * 0.4, r.choice([50, 100, 150]))
                tx(giro_tx, rdate(date(y, m, 1), date(y, m, 28)), -cash, f"ATM {bank_org['name']}", "Cash withdrawal", "Cash", "Cash withdrawal")
                spend -= cash
            parts = [r.random() + 0.3 for _ in range(r.randint(8, 16))]
            for wt in parts:
                shop = r.choice(SHOPS)
                tx(giro_tx, rdate(date(y, m, 1), month_end(y, m)), -max(1.5, spend * wt / sum(parts)), shop, f"Card payment {shop}", "Living expenses", "Card payment")
        elif p["cash"] == "barbetrag" and budget > 60 and chance(0.5):
            tx(giro_tx, rdate(date(y, m, 1), date(y, m, 28)), -budget * r.uniform(0.3, 0.9),
               r.choice(["Sanitätshaus Rheinland", "Optik am Markt", "Hörakustik Schmitz", "Takko Fashion", "Fußpflege mobil"]),
               "Personal needs (approved by guardian)", "Personal needs", "Credit transfer")
        if not social_kind and res != "home" and chance(0.5):
            tx(giro_tx, rdate(date(y, m, 1), date(y, m, 28)), -r.uniform(5, 30), "Apotheke am Markt", "Prescription co-payment", "Health", "Card payment")
        if chance(0.12):
            tx(giro_tx, rdate(date(y, m, 1), date(y, m, 28)), -r.uniform(30, 160), r.choice(["Takko Fashion", "KiK", "Deichmann", "C&A"]),
               "Clothing (approved by guardian)", "Clothing", "Credit transfer")
        if to_savings and chance(0.85):
            amt = eur(to_savings * r.uniform(0.9, 1.0))
            tx(giro_tx, workday(date(y, m, 2)), -amt, giro["holder"], "Transfer to savings account", "Internal transfer", "Internal transfer", cp_iban=sav["iban"])
            tx(sav_tx, workday(date(y, m, 2)), amt, giro["holder"], "Transfer from current account", "Internal transfer", "Internal transfer", cp_iban=giro["iban"])
        if sav and m == 12:
            bonus[y] = True
    ctx["giro_tx"], ctx["sav_tx"] = giro_tx, sav_tx
    ctx["savings_opening"] = savings


def cp_iban_for(name: str) -> str:
    """Stable fictional IBAN per counterparty name."""
    key = "_cp_iban"
    store = DB.setdefault(key, [{}])[0]
    if name not in store:
        store[name] = iban()
    return store[name]


def pflegekasse(w: dict) -> str:
    return f"{w['health_insurance']} – Pflegekasse"


# ----------------------------------------------------------------------------- VBVG billing (association income)
def bill(c: Case) -> None:
    """Quarterly compensation claims of the association (§§ 7, 8, 15 VBVG), simplified."""
    ctx = c.ctx
    rates = VBVG_RATES[(c.gs["residence_category"], "vermoegend" if ctx["vermoegend"] else "mittellos")]
    start = c.start
    end = min(c.end or date(2100, 1, 1), TODAY)
    q = date(max(LEDGER_START, start).year, ((max(LEDGER_START, start).month - 1) // 3) * 3 + 1, 1)
    while True:
        q_end = add_months(q, 3) - timedelta(days=1)
        if q_end >= TODAY or q > end:
            break
        amount = 0.0
        months = 0.0
        for (y, m) in months_between(q, q_end):
            m_start, m_end = date(y, m, 1), month_end(y, m)
            a, b = max(m_start, start), min(m_end, end)
            if a > b:
                continue
            frac = ((b - a).days + 1) / ((m_end - m_start).days + 1)
            idx = (y - start.year) * 12 + (m - start.month)  # months since start
            bucket = 0 if idx < 3 else 1 if idx < 6 else 2 if idx < 12 else 3 if idx < 24 else 4
            amount += rates[bucket] * frac
            months += frac
        if months:
            amount = eur(amount)
            submitted = workday(min(q_end, end) + timedelta(days=r.randint(8, 25)))
            payer = "Ward's assets (vermögend)" if ctx["vermoegend"] else "State treasury (Landeskasse NRW)"
            paid_amount, status = amount, "paid"
            if ctx["vermoegend"]:
                paid = workday(submitted + timedelta(days=r.randint(2, 8)))
            else:
                paid = workday(submitted + timedelta(days=r.randint(18, 75)))
                if chance(0.04):
                    paid_amount, status = eur(amount * r.uniform(0.6, 0.95)), "paid (reduced by court)"
            if paid >= TODAY:
                paid, paid_amount, status = None, 0.0, "submitted – awaiting payment"
            add("vbvg_invoices", {"id": nid("VRG", 5), "guardianship_id": c.gs["id"], "ward_id": c.ward["id"], "period_from": str(max(q, start)),
                                  "period_to": str(min(q_end, end)), "months": round(months, 2), "rate_table": "C", "payer": payer,
                                  "amount_claimed": amount, "submitted": str(submitted), "status": status,
                                  "paid_date": str(paid) if paid else "", "amount_paid": paid_amount,
                                  "guardian_id": guardian_at(c, min(q_end, end))["id"]})
            if ctx["vermoegend"] and paid:
                ctx["giro_tx"].append({"date": paid, "amount": -amount, "counterparty": VEREIN["name"], "counterparty_iban": VEREIN["iban"],
                                       "purpose": f"Guardian compensation (VBVG) {max(q, start).strftime('%d.%m.%Y')}–{min(q_end, end).strftime('%d.%m.%Y')} case {c.gs['case_number']}",
                                       "category": "Guardian compensation", "type": "Credit transfer", "anomaly": ""})
        q = add_months(q, 3)


def anomalies(c: Case) -> None:
    ctx = c.ctx
    txs = ctx["giro_tx"]
    win_start, win_end = ctx["win"]
    if not txs or not chance(0.12):
        return
    for kind in r.sample(["duplicate_payment", "large_cash_withdrawal", "unknown_transfer", "subscription_trap", "returned_debit"], r.choice([1, 1, 2])):
        if kind == "duplicate_payment":
            src = r.choice([t for t in txs if t["amount"] < -30] or txs)
            txs.append({**src, "anomaly": kind})
        elif kind == "large_cash_withdrawal":
            txs.append({"date": rdate(win_start, win_end), "amount": -float(r.choice([800, 1000, 1500, 2000, 2500])), "counterparty": f"ATM {r.choice(POOL['Bank'])['name']}",
                        "counterparty_iban": "", "purpose": "Cash withdrawal", "category": "Cash", "type": "Cash withdrawal", "anomaly": kind})
        elif kind == "unknown_transfer":
            txs.append({"date": rdate(win_start, win_end), "amount": -eur(r.uniform(250, 1800)), "counterparty": f"{fake.first_name()} {fake.last_name()}",
                        "counterparty_iban": iban(), "purpose": r.choice(["Loan", "Repayment", "Gift", "Help with move", ""]), "category": "Private transfer",
                        "type": "Credit transfer", "anomaly": kind})
        elif kind == "subscription_trap":
            cp = r.choice(["Gewinnspiel-Club 24 Ltd.", "Mobile Premium Services", "DatingPlus Abo", "Lotto-Tipp-Service GmbH"])
            amt = r.choice([9.99, 14.99, 29.99, 49.90])
            months = months_between(win_start, win_end)
            ref = r.randint(10000, 99999)
            for (y, m) in months[len(months) // 2:]:
                d = workday(date(y, m, 12))
                if win_start <= d <= win_end:
                    txs.append({"date": d, "amount": -amt, "counterparty": cp, "counterparty_iban": "", "purpose": f"Membership {m:02d}/{y} no. {ref}",
                                "category": "Subscription", "type": "Direct debit", "anomaly": kind})
            ctx["subscription_cp"] = cp
        elif kind == "returned_debit":
            src = r.choice([t for t in txs if t["type"] == "Direct debit"] or txs)
            d = src["date"] + timedelta(days=2)
            if d <= win_end:
                txs.append({**src, "date": d, "amount": -src["amount"], "purpose": f"Returned direct debit: {src['purpose']}", "type": "Returned direct debit", "anomaly": kind})
                txs.append({"date": d, "amount": -3.50, "counterparty": ctx["bank"]["name"], "counterparty_iban": "", "purpose": "Fee for returned direct debit",
                            "category": "Bank fees", "type": "Direct debit", "anomaly": kind})


def post_transactions(c: Case) -> None:
    ctx, w = c.ctx, c.ward
    giro, sav = ctx["giro"], ctx["sav"]
    win_start, win_end = ctx["win"]
    txs = sorted([t for t in ctx["giro_tx"] if win_start <= t["date"] <= win_end], key=lambda t: (t["date"], -t["amount"]))
    run = low = 0.0
    for t in txs:
        run += t["amount"]
        low = min(low, run)
    start = r.uniform(120, 2200)
    if start + low < 30:
        start = 30 - low + r.uniform(0, 250)
    giro["opening_balance"] = eur(start)
    bal = start
    for t in txs:
        bal += t["amount"]
        add("transactions", {"id": nid("TRX", 6), "account_id": giro["id"], "ward_id": w["id"], "date": str(t["date"]), "amount": t["amount"],
                             "counterparty": t["counterparty"], "counterparty_iban": t["counterparty_iban"], "purpose": t["purpose"],
                             "category": t["category"], "type": t["type"], "balance_after": eur(bal), "anomaly": t["anomaly"]})
    giro["balance"] = eur(bal)
    if sav:
        stx = list(ctx["sav_tx"])
        for y in range(win_start.year, win_end.year + 1):
            d = date(y, 12, 31)
            if win_start <= d <= win_end:
                prior = sav["opening_balance"] + sum(t["amount"] for t in stx if t["date"] <= d)
                stx.append({"date": d, "amount": eur(max(0, prior) * 0.0075), "counterparty": ctx["bank"]["name"], "counterparty_iban": "",
                            "purpose": f"Interest {y}", "category": "Interest", "type": "Credit", "anomaly": ""})
        stx.sort(key=lambda t: (t["date"], -t["amount"]))
        bal = sav["opening_balance"]
        for t in stx:
            bal += t["amount"]
            add("transactions", {"id": nid("TRX", 6), "account_id": sav["id"], "ward_id": w["id"], "date": str(t["date"]), "amount": t["amount"],
                                 "counterparty": t["counterparty"], "counterparty_iban": t["counterparty_iban"], "purpose": t["purpose"],
                                 "category": t["category"], "type": t["type"], "balance_after": eur(bal), "anomaly": ""})
        sav["balance"] = eur(bal)
    ctx["anomalies"] = sorted({t["anomaly"] for t in txs if t["anomaly"]})


def assets(c: Case) -> None:
    w, ctx = c.ward, c.ctx
    win_start = ctx["win"][0]

    def a(kind, desc, opening, current, acc=""):
        add("assets", {"id": nid("VRM"), "ward_id": w["id"], "type": kind, "description": desc, "value_at_start": eur(opening),
                       "value_current": eur(current), "valuation_date_start": str(win_start), "valuation_date_current": str(ctx["win"][1]), "account_id": acc})

    g = ctx["giro"]
    a("Current account", f"{g['bank']}, {g['iban']}", g["opening_balance"], g["balance"], g["id"])
    if ctx["sav"]:
        s = ctx["sav"]
        a(s["type"], f"{s['bank']}, {s['iban']}", s["opening_balance"], s["balance"], s["id"])
    if w["age"] >= 65 and chance(0.3):
        v = r.uniform(3500, 8500)
        a("Funeral provision (Bestattungsvorsorge)", "Trust agreement with Bestattungshaus Rheinfrieden (protected asset)", v, v)
    if c.p["wealth"] == "rich" and chance(0.25):
        v = r.uniform(140000, 380000)
        rent = eur(v * 0.0035)
        ctx["property_rent"] = rent
        a("Real estate", f"Freehold flat {fake.street_name()} {fake.building_number()}, {c.city} (let, monthly rent {money(rent)} paid to landlord's agent and held in trust)", v, v * 1.02)
    if c.p["wealth"] != "none" and chance(0.15):
        v = r.uniform(2000, 25000)
        a("Life insurance", "Endowment policy, surrender value", v, v * 1.02)
    if w["age"] < 70 and chance(0.06):
        v = r.uniform(1200, 6500)
        a("Vehicle", f"{r.choice(['VW Golf', 'Opel Corsa', 'Ford Fiesta', 'Skoda Fabia'])}, built {r.randint(2008, 2019)}", v, v * 0.88)
    if c.res == "home":
        v = r.uniform(20, 400)
        a("Personal allowance account (Verwahrgeld)", f"Held by {c.facility['name']}", v, r.uniform(20, 400))


# ----------------------------------------------------------------------------- benefits
def benefits(c: Case) -> None:
    w, ctx, p = c.ward, c.ctx, c.p
    ct = c.city

    def ben(kind, provider, amount, frm, until, status, notes=""):
        return add("benefits", {"id": nid("LST"), "ward_id": w["id"], "type": kind, "provider": provider,
                                "amount_monthly": eur(amount) if amount is not None else None,
                                "approved_from": str(frm) if frm else "", "approved_until": str(until) if until else "", "status": status,
                                "file_number": f"{r.randint(10000, 99999)}/{r.randint(100, 999)}{r.choice('ABCDEFGH')}", "notes": notes})

    def periods(months: int):
        """Consecutive approval periods covering the case window up to beyond today."""
        out = []
        frm = add_months(ctx["win"][0].replace(day=1), -r.randint(0, months - 1))
        while frm <= ctx["win"][1]:
            until = add_months(frm, months) - timedelta(days=1)
            out.append((frm, until))
            frm = until + timedelta(days=1)
        return out

    def period_status(until):
        if c.end:
            return "ended (case closed)"
        if until < TODAY:
            return "expired"
        if until < TODAY + timedelta(days=60):
            return wchoice([("renewal due", 50), ("renewal applied for", 50)])
        return "approved"

    ctx["benefit_decisions"] = []
    for label, cp, amt, kind in ctx["incomes"]:
        if kind == "pension":
            since = rdate(add_years(TODAY, -20), ctx["win"][0] - timedelta(days=30))
            b = ben(label, cp, amt * pension_factor(date(2026, 7, 1)), since, None, "ended (case closed)" if c.end else "current",
                    "Amount after pension adjustments of 1 July 2025 (+3.74 %) and 1 July 2026 (+4.24 %)")
            ctx["benefit_decisions"].append((b, since, amt))
        elif kind in ("social", "wohngeld"):
            months = 12 if kind == "social" else r.choice([12, 18])
            for frm, until in periods(months):
                st = period_status(until) if until >= TODAY or frm > TODAY - timedelta(days=400) else "expired"
                if until < TODAY and not c.end:
                    st = "expired – renewed"
                b = ben(label, cp, amt, frm, until, st, "includes housing costs (Kosten der Unterkunft)" if kind == "social" else "")
                ctx["benefit_decisions"].append((b, frm, amt))
        elif kind == "care":
            pass
    if w["pflegegrad"]:
        st = wchoice([("assessed", 85), ("application for higher care level pending", 15)]) if w["pflegegrad"] < 5 and not c.end else "assessed"
        ctx["upgrade_pending"] = st != "assessed"
        since = rdate(add_years(TODAY, -6), add_months(TODAY, -3))
        b = ben(f"Care level {w['pflegegrad']} (Pflegegrad {w['pflegegrad']})", pflegekasse(w), ctx["pflegegeld"] or None, since, None, st,
                "care allowance paid to ward" if ctx["pflegegeld"] else ("full inpatient care" if c.res == "home" else "care in kind via home care service"))
        ctx["benefit_decisions"].append((b, since, ctx["pflegegeld"]))
    if ctx["hzp"]:
        for frm, until in periods(12):
            b = ben("Long-term care assistance (Hilfe zur Pflege, SGB XII)", f"Stadt {ct} – Amt für Soziales", eur(ctx["eigenanteil"] - ctx["heim_payment"]),
                    frm, until, period_status(until) if until >= TODAY else "expired – renewed", "paid directly to the care home")
            ctx["benefit_decisions"].append((b, frm, b["amount_monthly"]))
    if c.res == "supported" or (c.arch == "intellectual_disability" and c.res == "own"):
        frm = add_months(TODAY.replace(day=1), -r.randint(2, 22))
        until = add_months(frm, 24) - timedelta(days=1)
        b = ben("Integration assistance – support services (Eingliederungshilfe, SGB IX)", "Landschaftsverband Rheinland (LVR)", None, frm, until,
                "approved" if until > TODAY + timedelta(days=90) else "needs assessment in progress (Gesamtplanverfahren)", "paid directly to the service provider")
        ctx["benefit_decisions"].append((b, frm, None))
    if w["gdb"]:
        until = None if chance(0.6) else rdate(TODAY - timedelta(days=30), add_years(TODAY, 4))
        since = rdate(add_years(TODAY, -10), add_months(TODAY, -3))
        b = ben(f"Severe disability pass, degree of disability {w['gdb']}" + (f", marks {' '.join(w['merkzeichen'])}" if w["merkzeichen"] else ""),
                f"Stadt {ct} – Schwerbehindertenangelegenheiten", None, since, until,
                "extension required" if until and until < TODAY + timedelta(days=90) else "valid")
        ctx["benefit_decisions"].append((b, since, None))
    if ctx["rundfunk_exempt"]:
        for frm, until in periods(12)[-1:]:
            ben("Broadcasting fee exemption (Rundfunkbeitragsbefreiung)", "ARD ZDF Deutschlandradio Beitragsservice", None, frm, until, period_status(until))
    if ctx["social_kind"] or ctx["hzp"]:
        ben("Exemption from prescription co-payments 2026 (Zuzahlungsbefreiung)", w["health_insurance"], None, date(2026, 1, 1), date(2026, 12, 31),
            "approved", "apply for 2027 in December")


# ----------------------------------------------------------------------------- health
def health(c: Case) -> None:
    w, p, ctx = c.ward, c.p, c.ctx
    ct = c.city
    doctors = {"General practice": near("General practice", ct)}
    birth = date.fromisoformat(w["birth_date"])
    seen = set()
    for i, code in enumerate(dict.fromkeys(p["dx"])):
        text, spec, meds = ICD[code]
        doctors.setdefault(spec, near(spec, ct))
        since = add_years(birth, r.randint(3, 8)) if c.arch == "intellectual_disability" and i == 0 else \
            rdate(max(add_years(birth, 18), add_years(TODAY, -25)), min(c.start + timedelta(days=200), TODAY - timedelta(days=60)))
        add("diagnoses", {"id": nid("DIA"), "ward_id": w["id"], "icd10": code, "description": text,
                          "kind": "Primary diagnosis" if i == 0 else "Secondary diagnosis", "since": str(since), "treated_by": doctors[spec]["name"]})
        for drug, dose, sched in meds:
            if drug in seen:
                continue
            seen.add(drug)
            if code == "F20.0" and chance(0.35):
                drug, dose, sched = "Paliperidone palmitate (depot)", "100 mg", "every 4 weeks i.m."
            add("medications", {"id": nid("MED"), "ward_id": w["id"], "drug": drug, "dose": dose, "schedule": sched, "indication_icd10": code,
                                "prescribed_by": doctors[spec]["name"], "since": str(rdate(since, TODAY - timedelta(days=14))),
                                "administered_by": "care home staff" if c.res == "home" else ("home care service" if ctx.get("care_service") else
                                                                                               wchoice([("self", 60), ("facility staff", 25), ("relatives", 15)])),
                                "notes": "serum level check every 3 months" if drug == "Lithium carbonate" else ""})
    ctx["doctors"] = doctors
    stays = []
    win_start, win_end = ctx["win"]
    if chance(p["hospital"]):
        for _ in range(r.choice([1, 1, 2])):
            psych = p["psych"] and chance(0.8)
            clinic = r.choice(POOL["Psychiatric hospital" if psych else "Hospital"])
            adm = rdate(win_start, win_end - timedelta(days=3))
            los = r.randint(5, 60) if psych else r.randint(2, 18)
            dis = adm + timedelta(days=los)
            if c.end and dis > c.end:
                dis = c.end
            current = dis > TODAY
            if c.arch == "addiction" and psych:
                reason, dept = "Qualified alcohol withdrawal treatment", "Addiction medicine"
            elif psych:
                reason, dept = "Acute exacerbation of the underlying psychiatric illness", "General psychiatry"
            else:
                reason, dept = r.choice([("Fall with femoral neck fracture", "Trauma surgery"), ("Pneumonia", "Internal medicine"), ("Dehydration", "Geriatrics"),
                                         ("Hypertensive crisis", "Cardiology"), ("Epileptic seizure", "Neurology"), ("Urinary tract infection with delirium", "Geriatrics")])
            legal = "voluntary"
            if psych and chance(0.4):
                legal = wchoice([("§ 1831 Abs. 1 BGB (placement by guardian, court-approved)", 70), ("PsychKG NRW (public-law placement)", 30)])
            stays.append(add("hospital_stays", {"id": nid("KH"), "ward_id": w["id"], "clinic_id": clinic["id"], "clinic": clinic["name"], "department": dept,
                                                "admission": str(adm), "discharge": "" if current else str(dis), "reason": reason, "legal_basis": legal}))
    ctx["stays"] = stays

    def appr(kind, frm, until, status, ref=""):
        add("court_approvals", {"id": nid("GEN"), "ward_id": w["id"], "guardianship_id": c.gs["id"], "type": kind, "decided": str(frm),
                                "valid_until": str(until) if until else "", "status": status, "related_record": ref})

    for s in stays:
        if s["legal_basis"].startswith("§ 1831"):
            frm = date.fromisoformat(s["admission"]) + timedelta(days=r.randint(0, 2))
            until = frm + timedelta(weeks=r.choice([6, 8, 12, 26]))
            appr("Approval of placement depriving liberty (§ 1831 Abs. 1 BGB)", frm, until, "expired" if until < TODAY else "in force", s["id"])
            if chance(0.15):
                appr("Approval of consent to coercive medical treatment (§ 1832 BGB)", frm + timedelta(days=7), frm + timedelta(weeks=6),
                     "expired" if frm + timedelta(weeks=6) < TODAY else "in force", s["id"])
    if c.res == "home" and c.arch == "senior_dementia" and chance(0.25):
        frm = rdate(max(c.start, add_years(TODAY, -2)), add_months(TODAY, -1))
        until = add_years(frm, 2)
        appr("Approval of measures restricting liberty (§ 1831 Abs. 4 BGB): " + r.choice(["bed rails at night", "lap belt in wheelchair", "bed rails and sensor mat"]),
             frm, until, "in force" if until > TODAY + timedelta(days=60) else ("expiring" if until > TODAY else "expired"))
    if c.res == "home" and chance(0.3):
        appr("Approval of termination of the ward's tenancy (§ 1833 BGB)", rdate(max(c.start, add_years(TODAY, -3)), add_months(TODAY, -2)), None, "granted")
    if ctx["vermoegend"] and chance(0.2):
        appr("Approval of disposal of invested assets (§ 1849 BGB)", rdate(max(win_start, add_months(TODAY, -10)), add_months(TODAY, -1)), None, "granted", ctx["sav"]["id"] if ctx["sav"] else "")


def contacts(c: Case) -> None:
    w, p, ctx = c.ward, c.p, c.ctx
    ct = city(c.city)

    def k(role, name, relation="", org_id="", ph="", email="", emergency=False, notes=""):
        add("contacts", {"id": nid("KON"), "ward_id": w["id"], "role": role, "name": name, "relation": relation, "organization_id": org_id,
                         "phone": ph, "email": email, "emergency_contact": emergency, "notes": notes})

    for spec, d in ctx["doctors"].items():
        k("GP" if spec == "General practice" else f"Specialist ({spec})", d["name"], org_id=d["id"], ph=d["phone"], email=d["email"])
    n_rel = r.choice([0, 1, 1, 2, 2, 3]) if c.arch != "addiction" else r.choice([0, 0, 1])
    if c.res == "family":
        n_rel = max(1, n_rel)
    for i in range(n_rel):
        rel = r.choice(p["relations"])
        female = rel in ("Daughter", "Wife", "Mother", "Sister", "Niece", "Ex-wife")
        name = ctx["family_contact"] if i == 0 else f"{fake.first_name_female() if female else fake.first_name_male()} {w['last_name'] if chance(0.6) else fake.last_name()}"
        notes = "ward lives with this relative" if i == 0 and c.res == "family" else r.choice(["", "", "occasional contact", "visits weekly", "lives abroad", "ward does not wish contact"])
        k("Relative", name, rel, ph=phone(ct) if chance(0.85) else "", email=f"{name.split()[0].lower()}.{name.split()[-1].lower()}@example.org" if chance(0.5) else "",
          emergency=(i == 0), notes=notes)
        if i == 0:
            ctx["relative"] = {"name": name, "relation": rel}
    if c.facility:
        f = c.facility
        k("Facility / key worker", f"{fake.first_name()} {fake.last_name()} ({f['name']})", org_id=f["id"], ph=f["phone"], email=f["email"])
    if ctx.get("wfbm"):
        k("Workshop social services", f"{fake.first_name()} {fake.last_name()} ({ctx['wfbm']['name']})", org_id=ctx["wfbm"]["id"], ph=ctx["wfbm"]["phone"])
    if ctx.get("care_service"):
        k("Home care service", ctx["care_service"]["name"], org_id=ctx["care_service"]["id"], ph=ctx["care_service"]["phone"])
    if ctx["social_kind"]:
        o = by_name(ctx["social_payer"])
        cw = f"{fake.first_name()} {fake.last_name()}"
        ctx["caseworker"] = cw
        k("Benefits caseworker", f"{cw} ({o['name']})", org_id=o["id"], ph=o["phone"], email=f"{cw.split()[0][0].lower()}.{cw.split()[-1].lower()}@{o['email'].split('@')[1]}")
    if p["psych"] and chance(0.5):
        o = by_name("Sozialpsychiatrischer Dienst (SpDi)")
        k("Social psychiatric service", f"{fake.first_name()} {fake.last_name()} (SpDi)", org_id=o["id"], ph=o["phone"])
    if ctx["landlord"]:
        k("Landlord", ctx["landlord"], ph=phone(ct))


# ----------------------------------------------------------------------------- work log, appointments, tasks
ACTIVITIES = [
    ("Home visit", "in person", (45, 120), ["Visited {first}; discussed current situation and wishes.", "Home visit; went through the mail and discussed the weekly allowance.",
                                             "Visit at the facility; talked to the key nurse about wellbeing and medication.", "Personal meeting about the housing situation.",
                                             "Visited {first} together with the relative; discussed plans for the coming months."]),
    ("Phone call with ward", "phone", (5, 30), ["{first} called about money; explained the weekly allowance.", "Short call; condition stable.", "{first} asked for help with a letter."]),
    ("Phone call with doctor", "phone", (10, 25), ["Discussed medication with {doctor}.", "Results discussed with {doctor}; informed consent for planned treatment."]),
    ("Correspondence with authority", "letter", (15, 60), ["Prepared and sent application for continued benefits.", "Replied to request for documents and sent missing papers.",
                                                           "Filed an objection (Widerspruch) against a decision.", "Notified the benefits agency of a change in circumstances."]),
    ("Banking", "online banking", (10, 40), ["Checked account statements.", "Adjusted standing orders.", "Paid service charge arrears.", "Clarified a returned direct debit."]),
    ("Court correspondence", "letter", (20, 90), ["Sent annual report to the guardianship court.", "Wrote statement on the extension of the guardianship.",
                                                  "Answered query of the Rechtspfleger on the annual accounts."]),
    ("Contact with relatives", "phone", (10, 40), ["Talked with relatives about visits and birthday.", "Informed relatives about hospital stay."]),
    ("Case conference", "in person", (60, 120), ["Attended needs assessment meeting with LVR and facility.", "Case conference with home care service and GP."]),
    ("Debt management", "letter", (20, 60), ["Negotiated instalment plan with creditor.", "Requested statement of claim; checked limitation period.", "Booked appointment with debt counselling."]),
]


def activities(c: Case) -> None:
    w, ctx = c.ward, c.ctx
    win_start, win_end = ctx["win"]
    n = int(((win_end - win_start).days / 30) * r.uniform(1.8, 4.0))
    doctor = next(iter(ctx["doctors"].values()))["name"]
    weights = [6, 5, 2, 4, 4, 1, 2, 1, 3 if ctx["debts"] else 0]
    for _ in range(n):
        typ, ch, (lo, hi), texts = r.choices(ACTIVITIES, weights)[0]
        d = workday(rdate(win_start, win_end - timedelta(days=1)))
        if d > win_end:
            continue
        g = guardian_at(c, d)
        leave = on_leave(g["id"], d)
        by = leave["deputy_staff_id"] if leave else g["id"]
        km = r.randint(3, 28) * 2 if ch == "in person" else 0
        add("activities", {"id": nid("TAT", 5), "guardianship_id": c.gs["id"], "ward_id": w["id"], "staff_id": by, "date": str(d), "type": typ,
                           "channel": ch, "duration_min": r.randrange(lo, hi + 1, 5), "travel_km": km,
                           "description": r.choice(texts).format(first=w["first_name"], doctor=doctor) + (" (as deputy)" if leave else "")})


def appointments(c: Case) -> None:
    if c.end:
        return
    w, ctx = c.ward, c.ctx
    g = staff_get(c.gs["current_guardian_id"])

    def ap(d, kind, location, attends, notes=""):
        st = wchoice([("done", 85), ("cancelled", 8), ("no-show", 7)]) if d < TODAY else "planned"
        add("appointments", {"id": nid("TER"), "ward_id": w["id"], "staff_id": g["id"], "date": str(d), "time": f"{r.randint(8, 16):02d}:{r.choice(['00', '15', '30', '45'])}",
                             "type": kind, "location": location, "guardian_attends": attends, "status": st, "notes": notes})

    a, b = TODAY - timedelta(days=90), TODAY + timedelta(days=90)
    for spec, d in ctx["doctors"].items():
        for _ in range(r.randint(1, 2)):
            ap(workday(rdate(a, b)), "GP appointment" if spec == "General practice" else f"Specialist appointment ({spec})", d["name"], chance(0.15))
    if any(m["drug"].startswith("Paliperidone") for m in DB["medications"] if m["ward_id"] == w["id"]):
        d = workday(TODAY - timedelta(days=r.randint(0, 27)))
        while d < b:
            ap(d, "Depot injection", ctx["doctors"].get("Psychiatry", ctx["doctors"]["General practice"])["name"], False)
            d = workday(d + timedelta(days=28))
    if ctx.get("upgrade_pending"):
        ap(workday(TODAY + timedelta(days=r.randint(5, 40))), "Care level assessment by Medizinischer Dienst", f"{w['street']}, {w['city']}", True)
    rd = date.fromisoformat(c.gs["review_due"])
    if rd < TODAY + timedelta(days=150):
        ap(workday(min(rd - timedelta(days=21), TODAY + timedelta(days=60))), "Court hearing on extension of guardianship", court_for(c.city)["name"], True)
    if ctx["social_kind"] and "Bürgergeld" in ctx["social_kind"] and chance(0.5):
        ap(workday(rdate(a, b)), "Jobcenter appointment", f"Jobcenter {c.city}", chance(0.5))
    if c.res == "supported" or ctx.get("wfbm"):
        ap(workday(rdate(a, b)), "Needs assessment meeting (Gesamtplankonferenz, Eingliederungshilfe)", c.facility["name"] if c.facility else "Landschaftsverband Rheinland (LVR)", True)
    for _ in range(r.randint(1, 3)):
        ap(workday(rdate(a, b)), "Home visit by guardian", f"{w['street']}, {w['city']}", True)


def tasks(c: Case) -> None:
    if c.end and c.end < TODAY - timedelta(days=60):
        return
    w, ctx = c.ward, c.ctx
    g = staff_get(c.gs["current_guardian_id"])

    def t(title, cat, due, prio, status="open", source="automatic"):
        add("tasks", {"id": nid("AUF"), "staff_id": g["id"], "ward_id": w["id"], "guardianship_id": c.gs["id"], "title": title, "category": cat,
                      "due_date": str(due), "priority": prio, "status": status, "source": source})

    for rep in DB["court_reports"]:
        if rep["guardianship_id"] != c.gs["id"]:
            continue
        due = date.fromisoformat(rep["due_date"])
        if rep["status"] == "overdue":
            t(f"OVERDUE: {rep['type'].split(' (')[0]} for {rep['period_from'][:4]}", "Court", due, "high")
        elif rep["status"] == "due" and due < TODAY + timedelta(days=120):
            t(f"Prepare {rep['type'].split(' (')[0].lower()} for {rep['period_from'][:4]}", "Court", due, "medium")
        elif rep["status"] == "court query":
            t(f"Answer court query on {rep['type'].split(' (')[0].lower()} {rep['period_from'][:4]}", "Court", TODAY + timedelta(days=14), "high")
    if c.end:
        return
    rd = date.fromisoformat(c.gs["review_due"])
    if rd < TODAY + timedelta(days=180):
        t("Prepare statement on extension of the guardianship", "Court", rd - timedelta(days=60), "high" if rd < TODAY + timedelta(days=90) else "medium")
    for b in DB["benefits"]:
        if b["ward_id"] == w["id"] and b["status"] in ("renewal due", "extension required"):
            t(f"Apply for renewal: {b['type'].split(' (')[0]}", "Benefits", date.fromisoformat(b["approved_until"]) - timedelta(days=30) if b["approved_until"] else TODAY, "high")
    for a in DB["court_approvals"]:
        if a["ward_id"] == w["id"] and a["status"] == "expiring":
            t("Check whether approval of liberty-restricting measures must be renewed", "Court", date.fromisoformat(a["valid_until"]) - timedelta(days=21), "high")
    for d in ctx["debts"]:
        if d["status"] in ("With debt collector", "Unclear – being checked", "Enforceable title"):
            t(f"Check claim of {d['creditor']} ({money(d['open_amount'])})", "Debts", TODAY + timedelta(days=r.randint(3, 30)), "medium")
    if ctx["giro"]["balance"] < 100:
        t("Low balance – check expenses and standing orders", "Finance", TODAY + timedelta(days=2), "high")
    if date.fromisoformat(w["id_card_valid_until"]) < TODAY + timedelta(days=90):
        t("Renew identity card (book appointment at Bürgeramt)", "Authorities", date.fromisoformat(w["id_card_valid_until"]), "medium")
    total = ctx["giro"]["balance"] + (ctx["sav"]["balance"] if ctx["sav"] else 0)
    if ctx["social_kind"] and total > 9000:
        t("Assets close to protected limit (EUR 10,000) – inform benefits agency?", "Finance", TODAY + timedelta(days=14), "low")
    for _ in range(r.randint(0, 2)):
        t(r.choice(["Plan home visit", "Buy winter clothes (release budget)", "Cancel mobile phone contract", "Birthday card",
                    "Talk to GP about medication", "Organise transport for specialist appointment"]), "Other",
          rdate(TODAY - timedelta(days=30), TODAY + timedelta(days=45)), "low", wchoice([("open", 60), ("done", 40)]), "manual")


def build_all(cases: list[Case]) -> None:
    for c in cases:
        assign(c)
        gen_ward(c)
        guardianship(c)
        finances(c)
        bill(c)
        anomalies(c)
        post_transactions(c)
        assets(c)
        benefits(c)
        health(c)
        contacts(c)
        court_reports(c)
        activities(c)
        appointments(c)
        tasks(c)
