"""The fictional association itself: identity, staff, board, members, volunteer programme, internal records."""
from __future__ import annotations

from datetime import date, timedelta

from common import (DB, TODAY, LEDGER_START, add, add_months, address, chance, city, eur, fake, iban, nid, person,
                    phone, r, rdate, slug, wchoice, workday)
from reference import POOL

VEREIN: dict = {}


def build_identity() -> dict:
    hq = address(city("Köln"))
    bonn = address(city("Bonn"))
    VEREIN.update({
        "name": "Rhein-Hilfe Betreuungsverein e.V.",
        "short_name": "Rhein-Hilfe",
        "legal_form": "Registered non-profit association (eingetragener Verein, e.V.)",
        "founded": "1993-05-12",
        "register_court": "Amtsgericht Köln",
        "register_number": "VR 11842",
        "tax_number": "218/5761/2093",
        "tax_office": "Finanzamt Köln-Altstadt",
        "charitable_status": "Exempt from corporation tax as a charitable organisation (§ 5 Abs. 1 Nr. 9 KStG); exemption notice of 14 March 2024",
        "recognition": "Recognised as a guardianship association under § 14 BtOG by the Landschaftsverband Rheinland on 15 March 2023 (ref. 72.11-BtV-0457)",
        "hq": {**hq, "label": "Head office Köln"},
        "branch": {**bonn, "label": "Branch office Bonn"},
        "phone": phone(city("Köln")),
        "email": "info@rhein-hilfe.example",
        "website": "https://www.rhein-hilfe.example",
        "iban": iban(), "bank": "Sparkasse KölnBonn", "bic": "COLSDE33XXX",
        "iban_donations": iban(),
        "umbrella": "Member of the (fictional) Landesarbeitsgemeinschaft der Betreuungsvereine Rheinland",
        "service_area": "City of Köln, City of Bonn, Leverkusen, Rheinisch-Bergischer Kreis (Bergisch Gladbach)",
        "case_management_software": "CuraDesk 5 (fictional SaaS, hosted in Frankfurt am Main)",
        "dpo": "Datenschutz Rheinland GmbH (external data protection officer), dsb@datenschutz-rheinland.example",
    })
    add("association", {k: (v if not isinstance(v, dict) else f"{v['street']}, {v['plz']} {v['city']}") for k, v in VEREIN.items()})
    return VEREIN


# ----------------------------------------------------------------------------- staff
# role, title, fte, grade, monthly gross (100 %), case capacity, office, start, end
STAFF_PLAN = [
    ("managing_director", "Managing Director (Geschäftsführung)", 1.0, "TVöD E13", 6350, 0, "Köln", None, None),
    ("team_lead", "Team Lead Guardianship (Teamleitung Betreuung)", 1.0, "TVöD SuE S15", 5600, 18, "Köln", None, None),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 1.0, "TVöD SuE S12", 4850, 44, "Köln", None, None),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 1.0, "TVöD SuE S12", 4700, 44, "Köln", None, None),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 0.8, "TVöD SuE S12", 4980, 35, "Köln", None, None),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 1.0, "TVöD SuE S12", 4560, 44, "Köln", None, "2025-09-30"),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 1.0, "TVöD SuE S12", 4350, 44, "Köln", "2025-09-01", None),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 1.0, "TVöD SuE S12", 4900, 44, "Bonn", None, None),
    ("guardian", "Association guardian (Vereinsbetreuer:in)", 0.75, "TVöD SuE S12", 4620, 33, "Bonn", None, None),
    ("coordinator", "Volunteer Programme Coordinator (Querschnittsarbeit)", 0.75, "TVöD SuE S12", 4700, 0, "Köln", None, None),
    ("office_manager", "Office Manager (Verwaltung)", 1.0, "TVöD E6", 3350, 0, "Köln", None, None),
    ("finance_clerk", "Finance Clerk – ward accounts and bookkeeping", 0.5, "TVöD E8", 3720, 0, "Köln", None, None),
    ("office_assistant", "Office Assistant (Bonn branch)", 0.5, "TVöD E5", 3080, 0, "Bonn", None, None),
]
QUALIFICATIONS = {
    "managing_director": ["MA Social Management", "Diplom-Verwaltungswirtin (FH)", "LL.M. Social Law"],
    "team_lead": ["Diplom-Sozialpädagogin (FH)", "MA Social Work"],
    "guardian": ["BA Social Work", "Diplom-Sozialpädagoge (FH)", "BA Social Work", "Fully qualified lawyer (Volljurist:in)", "BA Social Management", "Diplom-Heilpädagogin"],
    "coordinator": ["BA Social Work", "MA Adult Education"],
    "office_manager": ["Kauffrau für Büromanagement"],
    "finance_clerk": ["Bankkaufmann", "Steuerfachangestellte"],
    "office_assistant": ["Verwaltungsfachangestellte"],
}


def build_staff() -> list[dict]:
    for role, title, fte, grade, gross, cap, office, start, end in STAFF_PLAN:
        first, last, female = person(chance(0.68))
        if start is None:
            start = str(rdate(date(2006, 1, 1), date(2023, 6, 30)))
        s = add("staff", {
            "id": nid("STF", 3), "first_name": first, "last_name": last, "gender": "female" if female else "male",
            "role": role, "job_title": title, "fte": fte, "pay_grade": grade,
            "monthly_gross_full_time": gross, "monthly_gross": round(gross * fte, 2),
            "case_capacity": cap, "office": office, "start_date": start, "end_date": end or "",
            "qualification": r.choice(QUALIFICATIONS[role]),
            "btog_registration": (f"Registered as professional guardian with Stadt {office} – Betreuungsbehörde, reg. no. BtOG-{r.randint(1000, 9999)}"
                                  if role in ("guardian", "team_lead") else ""),
            "email": f"{slug(first)[0]}.{slug(last)}@rhein-hilfe.example",
            "phone": f"{VEREIN['phone'][:-3]}{r.randint(100, 999)}" if office == "Köln" else phone(city("Bonn")),
            "mobile": phone() if role in ("guardian", "team_lead", "coordinator") else "",
            "reports_to": "",
        })
    staff = DB["staff"]
    md = next(s for s in staff if s["role"] == "managing_director")
    tl = next(s for s in staff if s["role"] == "team_lead")
    for s in staff:
        if s is md:
            s["reports_to"] = "Board (Vorstand)"
        elif s["role"] == "guardian":
            s["reports_to"] = tl["id"]
        elif s is not tl:
            s["reports_to"] = md["id"]
    tl["reports_to"] = md["id"]
    return staff


def staff_by_role(role: str, at: date | None = None) -> list[dict]:
    at = at or TODAY
    return [s for s in DB["staff"] if s["role"] == role and active(s, at)]


def active(s: dict, at: date) -> bool:
    return date.fromisoformat(s["start_date"]) <= at and (not s["end_date"] or date.fromisoformat(s["end_date"]) >= at)


def sname(s: dict) -> str:
    return f"{s['first_name']} {s['last_name']}"


def staff_get(sid: str) -> dict:
    return next(s for s in DB["staff"] if s["id"] == sid)


def departed_guardian() -> dict:
    return next(s for s in DB["staff"] if s["role"] == "guardian" and s["end_date"])


def successor_guardian() -> dict:
    return next(s for s in DB["staff"] if s["role"] == "guardian" and s["start_date"] == "2025-09-01")


# ----------------------------------------------------------------------------- board & members
BOARD_ROLES = [("Chair (1. Vorsitzende:r)", "Retired presiding judge at the Landgericht Köln"),
               ("Deputy Chair (2. Vorsitzende:r)", "Protestant pastor, Köln-Deutz parish"),
               ("Treasurer (Schatzmeister:in)", "Retired bank branch manager"),
               ("Secretary (Schriftführer:in)", "Social worker, municipal social psychiatric service"),
               ("Board member (Beisitzer:in)", "Volunteer guardian since 2016")]


def build_board() -> None:
    for role, bg in BOARD_ROLES:
        first, last, female = person()
        add("board", {"id": nid("BRD", 2), "first_name": first, "last_name": last, "role": role, "background": bg,
                      "elected": "2024-06-13", "term_ends": "2027-06-30", "honorary": True,
                      "allowance_per_year": 840.0, "email": f"{slug(first)}.{slug(last)}@vorstand.rhein-hilfe.example"})


def build_members(n: int = 92) -> None:
    institutions = ["Kath. Kirchengemeinde St. Severin", "Ev. Kirchengemeinde Köln-Deutz", "Seniorenzentrum Am Rheinpark gGmbH",
                    "Lindenhof-Werkstätten gGmbH", "Bürgerstiftung Rheinland (fictional)", "Pflegeteam Rhein GmbH", "Lebenshilfe-Ortsverein Rheinblick"]
    for i in range(n):
        inst = i < len(institutions)
        if inst:
            name, kind, fee = institutions[i], "Institutional member", 150.0
        else:
            first, last, _ = person()
            name, kind, fee = f"{first} {last}", "Individual member", 36.0
        joined = rdate(date(1993, 6, 1), date(2026, 9, 30))
        left = str(rdate(date(2025, 3, 1), date(2026, 10, 31))) if chance(0.05) and joined < date(2025, 1, 1) else ""
        add("members", {"id": nid("MBR", 3), "name": name, "type": kind, "joined": str(joined), "left": left,
                        "annual_fee": fee, "payment_method": wchoice([("SEPA direct debit", 80), ("Bank transfer", 20)]),
                        "city": r.choice(["Köln", "Köln", "Bonn", "Leverkusen", "Bergisch Gladbach"])})


# ----------------------------------------------------------------------------- volunteer programme (Querschnittsarbeit)
VENUES = ["Gemeindesaal St. Severin, Köln", "Stadtbibliothek Köln – Zentralbibliothek", "Seniorennetzwerk Köln-Nippes",
          "Haus der Familie Bonn", "Rhein-Hilfe head office, meeting room", "Rhein-Hilfe branch office Bonn", "Bürgerhaus Leverkusen-Opladen",
          "Ev. Gemeindezentrum Bergisch Gladbach", "Online (video conference)"]


def build_volunteers(n: int = 46) -> None:
    coord = staff_by_role("coordinator")[0]
    for _ in range(n):
        first, last, female = person()
        family = chance(0.7)
        rel = r.choice(["Daughter", "Son", "Spouse", "Mother", "Father", "Sibling", "Niece/Nephew"]) if family else "Unrelated volunteer (Fremdbetreuer:in)"
        c = wchoice([("Köln", 6), ("Bonn", 3), ("Leverkusen", 1), ("Bergisch Gladbach", 1)])
        since = rdate(date(2014, 1, 1), date(2026, 9, 30))
        add("volunteers", {
            "id": nid("VOL", 3), "first_name": first, "last_name": last, "city": c,
            "relationship_to_ward": rel, "ward_initials": f"{fake.first_name()[0]}. {fake.last_name()[0]}.",
            "ward_age_group": r.choice(["18-39", "40-64", "65-79", "80+"]),
            "court": f"Amtsgericht {c} – Betreuungsgericht", "guardian_since": str(since),
            "support_agreement_15_btog": str(rdate(since, min(TODAY, since + timedelta(days=200)))) if not family or chance(0.6) else "",
            "introductory_course_completed": chance(0.75), "contact_person": coord["id"],
            "phone": phone(), "email": f"{slug(first)}.{slug(last)}@example.org", "status": "active" if chance(0.92) else "inactive",
        })


EVENT_TYPES = [
    ("Introductory course for volunteer guardians (Einführungskurs), session {k}/3", "Training", 14, 6, 14),
    ("Exchange evening for volunteer guardians (Erfahrungsaustausch)", "Peer exchange", 0, 6, 16),
    ("Information evening: Lasting power of attorney and advance directive (Vorsorgevollmacht & Patientenverfügung)", "Public information", 0, 12, 60),
    ("Workshop: Applying for social benefits as a guardian", "Training", 0, 8, 20),
    ("Workshop: Communicating with people living with dementia", "Training", 0, 8, 22),
]


def build_events() -> None:
    coord = staff_by_role("coordinator")[0]
    speakers = [s for s in DB["staff"] if s["role"] in ("guardian", "team_lead", "coordinator")]
    d = date(2025, 1, 1)
    end = date(2027, 2, 28)
    while d <= end:
        y, m = d.year, d.month
        if m in (2, 5, 9, 11):  # introductory course: 3 evenings
            start = workday(date(y, m, 8))
            for k in range(1, 4):
                ev(EVENT_TYPES[0][0].format(k=k), "Training", start + timedelta(days=7 * (k - 1)), coord, r.randint(8, 15))
        if m not in (7, 8, 12):
            ev(EVENT_TYPES[1][0], "Peer exchange", workday(date(y, m, 20)), coord, r.randint(6, 16))
        for _ in range(r.choice([1, 2, 2, 3])):
            ev(EVENT_TYPES[2][0], "Public information", workday(date(y, m, r.randint(3, 27))), r.choice([coord] + speakers), r.randint(12, 60))
        if m in (3, 10):
            ev(EVENT_TYPES[3][0], "Training", workday(date(y, m, 25)), r.choice(speakers), r.randint(8, 20))
        if m in (6, 11):
            ev(EVENT_TYPES[4][0], "Training", workday(date(y, m, 14)), r.choice(speakers), r.randint(8, 22))
        d = add_months(d, 1)


def ev(title, kind, d, speaker, attendees):
    past = d < TODAY
    add("events", {"id": nid("EVT", 3), "date": str(d), "start_time": "18:00" if kind != "Training" or "Workshop" not in title else "17:00",
                   "title": title, "type": kind, "venue": r.choice(VENUES), "speaker_staff_id": speaker["id"],
                   "attendees": attendees if past else None, "registered": attendees if not past else r.randint(5, 30),
                   "status": "held" if past else "planned"})


def build_consultations() -> None:
    advisers = [s for s in DB["staff"] if s["role"] in ("coordinator", "team_lead", "guardian")]
    coord = staff_by_role("coordinator")[0]
    vols = DB["volunteers"]
    topics_cit = ["Drafting a lasting power of attorney", "Advance directive (Patientenverfügung)", "Care directive (Betreuungsverfügung)",
                  "Registration in the Central Register of Precautionary Powers (ZVR)", "Emergency representation by spouses (§ 1358 BGB)",
                  "Question about an existing guardianship of a relative"]
    topics_vol = ["Annual report to the court", "Annual accounts (Rechnungslegung)", "Application for basic income support",
                  "Nursing home contract and fee increase", "Debt problems of the ward", "Approval requirements of the court",
                  "Conflict with care home", "Moving the ward to a nursing home", "Handling the ward's wishes (§ 1821 BGB)"]
    for (y, m) in [(d.year, d.month) for d in [add_months(LEDGER_START, i) for i in range(23)]]:
        for _ in range(r.randint(18, 34)):
            d = workday(date(y, m, r.randint(1, 28)))
            if d >= TODAY:
                continue
            if chance(0.45):
                v = r.choice(vols)
                client, topic, vid, adv = "Volunteer guardian", r.choice(topics_vol), v["id"], coord if chance(0.7) else r.choice(advisers)
            else:
                client, topic, vid, adv = r.choice(["Citizen", "Citizen", "Relative of a person concerned", "Authorised representative (Bevollmächtigte:r)"]), r.choice(topics_cit), "", coord if chance(0.6) else r.choice(advisers)
            add("consultations", {"id": nid("BER", 4), "date": str(d), "staff_id": adv["id"], "client_type": client, "volunteer_id": vid,
                                  "topic": topic, "channel": wchoice([("Phone", 45), ("In person", 35), ("Email", 12), ("Video", 8)]),
                                  "duration_min": r.choice([15, 20, 30, 30, 45, 60, 90])})


# ----------------------------------------------------------------------------- HR records
TRAININGS = [("Social law update 2025 (SGB II/XII)", 190), ("New guardianship law – two years on", 240), ("Supported decision-making (§ 1821 BGB)", 210),
             ("De-escalation in home visits", 160), ("Debt counselling basics for guardians", 180), ("Data protection refresher (GDPR)", 0),
             ("Dementia: legal and practical aspects", 175), ("Psychiatric crises and placement law", 230), ("Online banking security", 0),
             ("Leadership in social organisations", 690), ("Bookkeeping for associations", 320)]


def build_hr() -> None:
    for s in DB["staff"]:
        start = max(date.fromisoformat(s["start_date"]), LEDGER_START)
        end = date.fromisoformat(s["end_date"]) if s["end_date"] else TODAY
        for t, cost in r.sample(TRAININGS, r.randint(2, 4)):
            d = workday(rdate(start, end))
            add("staff_trainings", {"id": nid("FB", 3), "staff_id": s["id"], "date": str(d), "title": t, "provider": r.choice(
                ["Betreuungsgerichtstag e.V. (fictional chapter)", "LVR Fortbildungszentrum", "Akademie für soziale Arbeit Köln (fictional)", "In-house"]),
                "cost": float(cost), "hours": r.choice([4, 6, 8, 16])})
        # holidays & sick leave -> deputy coverage
        y = start.year
        while date(y, 1, 1) <= end:
            for _ in range(r.choice([2, 3])):
                a = workday(rdate(max(start, date(y, 1, 5)), min(end, date(y, 12, 10))))
                b = a + timedelta(days=r.choice([4, 7, 11, 14, 18]))
                add("absences", {"id": nid("ABW", 3), "staff_id": s["id"], "type": "Annual leave", "from": str(a), "to": str(b), "deputy_staff_id": ""})
            if chance(0.7):
                a = workday(rdate(max(start, date(y, 1, 5)), min(end, date(y, 12, 10))))
                add("absences", {"id": nid("ABW", 3), "staff_id": s["id"], "type": "Sick leave", "from": str(a),
                                 "to": str(a + timedelta(days=r.choice([1, 2, 3, 4, 9, 20]))), "deputy_staff_id": ""})
            y += 1
    for a in DB["absences"]:
        s = staff_get(a["staff_id"])
        frm = date.fromisoformat(a["from"])
        if s["role"] in ("guardian", "team_lead"):
            peers = [p for p in DB["staff"] if p["role"] in ("guardian", "team_lead") and p is not s and active(p, frm) and p["office"] == s["office"]] \
                or [p for p in DB["staff"] if p["role"] in ("guardian", "team_lead") and p is not s and active(p, frm)]
            a["deputy_staff_id"] = r.choice(peers)["id"]
        elif s["role"] in ("office_manager", "office_assistant", "finance_clerk"):
            peers = [p for p in DB["staff"] if p["role"] in ("office_manager", "office_assistant", "finance_clerk") and p is not s]
            a["deputy_staff_id"] = r.choice(peers)["id"]
        else:
            a["deputy_staff_id"] = next(p["id"] for p in DB["staff"] if p["role"] == ("team_lead" if s["role"] == "managing_director" else "managing_director"))


def on_leave(staff_id: str, d: date) -> dict | None:
    for a in DB["absences"]:
        if a["staff_id"] == staff_id and date.fromisoformat(a["from"]) <= d <= date.fromisoformat(a["to"]):
            return a
    return None


def meeting_dates() -> dict[str, list[date]]:
    """Team meetings: first Tuesday of each month; board: quarterly; general assembly: June."""
    team, board, assembly = [], [], []
    d = date(2025, 1, 1)
    while d < TODAY:
        t = d
        while t.weekday() != 1:
            t += timedelta(days=1)
        if t < TODAY and d.month != 8:
            team.append(t)
        if d.month in (2, 5, 9, 11):
            b = date(d.year, d.month, 18)
            while b.weekday() != 3:
                b += timedelta(days=1)
            if b < TODAY:
                board.append(b)
        if d.month == 6:
            a = date(d.year, 6, 12)
            while a.weekday() != 3:
                a += timedelta(days=1)
            assembly.append(a)
        d = add_months(d, 1)
    return {"team": team, "board": board, "assembly": assembly}


def build_internal_logs() -> None:
    guardians = [s for s in DB["staff"] if s["role"] == "guardian"]
    complaints = [
        ("Relative", "Daughter complains that she is not informed about her mother's finances.", "Explained data protection limits and the ward's wishes; agreed quarterly update with the ward's consent.", "resolved"),
        ("Ward", "Ward complains that the weekly allowance is too low.", "Budget reviewed with the ward; allowance increased by EUR 10 from next month.", "resolved"),
        ("Care home", "Care home complains about late payment of the home fee.", "Payment delay caused by late benefit decision; paid in full, standing order adjusted.", "resolved"),
        ("Neighbour", "Neighbour reports noise and alcohol consumption in the ward's flat.", "Not a guardianship matter as such; spoke with the ward and the social psychiatric service.", "closed – no action"),
        ("Relative", "Son disputes the decision to move his father to a nursing home.", "Court approval obtained; son referred to the court; mediation meeting held.", "resolved"),
        ("Ward", "Ward asks for a different guardian.", "Discussed in team meeting; request forwarded to court with statement; court decision pending.", "open"),
        ("Authority", "Jobcenter complains about missing documents despite reminder.", "Documents had been sent by post; resent by email with proof; guardian reminded of fax/email confirmation.", "resolved"),
        ("Relative", "Sister complains that guardian is hard to reach by phone.", "Callback hours communicated; voicemail added; team lead spoke with guardian.", "resolved"),
        ("Ward", "Ward complains that a letter was opened without permission.", "Mail scope covers opening mail; explained to ward; letter handed over at next visit.", "resolved"),
    ]
    for kind, text, outcome, st in complaints:
        d = workday(rdate(date(2025, 2, 1), TODAY - timedelta(days=10)))
        add("complaints", {"id": nid("BES", 3), "received": str(d), "complainant_type": kind, "about_staff_id": r.choice(guardians)["id"],
                           "summary": text, "handled_by": staff_by_role("team_lead")[0]["id"], "outcome": outcome, "status": st,
                           "closed": "" if st == "open" else str(min(TODAY, d + timedelta(days=r.randint(5, 40))))})
    incidents = [
        ("2025-04-09", "Letter for one ward sent to the address of another ward (wrong envelope).", "Recipient returned letter unopened; affected ward informed; no notification to supervisory authority required (low risk).", "Two-person check introduced for serial letters."),
        ("2025-11-21", "Laptop of a guardian stolen from a car during a home visit.", "Device encrypted (BitLocker), remote wipe executed; risk assessed as low; documented.", "Reminder: devices must not be left in vehicles."),
        ("2026-06-03", "Email with bank statements sent to an outdated address of a Jobcenter caseworker.", "Mailbox belonged to the same Jobcenter; recipient confirmed deletion.", "Address book in CuraDesk cleaned up."),
    ]
    for d, what, assess, measure in incidents:
        add("data_protection_incidents", {"id": nid("DSV", 2), "date": d, "description": what, "assessment": assess, "measures": measure,
                                          "reported_to_authority": False, "documented_by": staff_by_role("office_manager")[0]["id"]})
