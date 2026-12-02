"""Bookkeeping of the association itself: general ledger, bank balance, budget."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from common import DB, LEDGER_START, TODAY, KM_RATE, add, add_months, chance, eur, month_end, months_between, nid, r, rdate, workday
from organization import VEREIN, active, sname

OPENING_BANK_BALANCE = 412_350.27

ACCOUNTS = {
    "8100": ("Guardian compensation (VBVG)", "Guardianship"),
    "8200": ("Grant cross-sectional work – State of NRW", "Volunteer programme"),
    "8210": ("Grant cross-sectional work – City of Köln", "Volunteer programme"),
    "8220": ("Grant cross-sectional work – City of Bonn", "Volunteer programme"),
    "8300": ("Membership fees", "Association"),
    "8400": ("Donations", "Association"),
    "8410": ("Court fine allocations (Bußgeldzuweisungen)", "Association"),
    "8500": ("Interest income", "Association"),
    "6000": ("Salaries", None),
    "6010": ("Annual bonus (Jahressonderzahlung)", None),
    "6100": ("Employer social security contributions", None),
    "6200": ("Travel allowance (mileage)", None),
    "6300": ("Staff training", None),
    "6400": ("Board expense allowances (Ehrenamtspauschale)", "Association"),
    "6500": ("Rent head office Köln", "Administration"),
    "6505": ("Rent branch office Bonn", "Administration"),
    "6510": ("Utilities and cleaning", "Administration"),
    "6600": ("IT and case management software", "Administration"),
    "6610": ("Phone and internet", "Administration"),
    "6700": ("Insurance (liability, financial loss)", "Administration"),
    "6800": ("Office supplies and postage", "Administration"),
    "6810": ("Volunteer programme events", "Volunteer programme"),
    "6900": ("Tax advisor, payroll service and audit", "Administration"),
    "6910": ("Umbrella association fees", "Association"),
    "6950": ("Bank fees", "Administration"),
}


def cost_center(role: str) -> str:
    return {"guardian": "Guardianship", "team_lead": "Guardianship", "coordinator": "Volunteer programme"}.get(role, "Administration")


def post(d: date, code: str, amount: float, desc: str, counterparty: str = "", ref: str = "", cc: str | None = None) -> None:
    if d < LEDGER_START or d >= TODAY or not amount:
        return
    name, default_cc = ACCOUNTS[code]
    add("ledger", {"id": nid("BUC", 5), "date": str(d), "account_code": code, "account_name": name, "description": desc,
                   "amount": eur(amount), "cost_center": cc or default_cc or "Administration", "counterparty": counterparty, "reference": ref})


def build_ledger() -> None:
    # income: VBVG compensation actually received
    for inv in DB["vbvg_invoices"]:
        if inv["paid_date"]:
            post(date.fromisoformat(inv["paid_date"]), "8100", inv["amount_paid"],
                 f"Compensation {inv['period_from']}–{inv['period_to']}", inv["payer"], inv["id"])
    q1 = [i for i in DB["vbvg_invoices"] if i["period_from"] < "2025-04-01"]
    q4_2024 = sum(i["amount_claimed"] for i in q1) * 0.98
    for k, (d, share) in enumerate([(date(2025, 1, 21), 0.18), (date(2025, 2, 4), 0.47), (date(2025, 2, 25), 0.35)]):
        post(workday(d), "8100", q4_2024 * share, "Compensation Q4/2024 (claims submitted before ledger start), collective payment",
             "State treasury (Landeskasse NRW) / wards' assets", f"VRG-2024Q4-{k + 1}")
    for y in (2025, 2026):
        for q in range(4):
            post(workday(date(y, 1 + 3 * q, 14)), "8200", 14500 if y == 2025 else 14900, f"State grant cross-sectional work Q{q + 1}/{y}",
                 "Land NRW / LVR", f"Grant notice {y}-QSA-{r.randint(100, 999)}")
        post(workday(date(y, 3, 13)), "8210", 32000 if y == 2025 else 33500, f"Municipal grant cross-sectional work {y}", "Stadt Köln – Betreuungsbehörde")
        post(workday(date(y, 4, 8)), "8220", 12000, f"Municipal grant cross-sectional work {y}", "Stadt Bonn – Betreuungsbehörde")
        for m in DB["members"]:
            joined = date.fromisoformat(m["joined"])
            left = date.fromisoformat(m["left"]) if m["left"] else None
            if joined.year > y or (left and left.year < y):
                continue
            d = workday(date(y, 1, 15)) if m["payment_method"] == "SEPA direct debit" and joined.year < y else workday(rdate(max(joined, date(y, 1, 20)), date(y, 3, 31)))
            post(d, "8300", m["annual_fee"], f"Membership fee {y}", m["name"], m["id"])
        post(date(y, 12, 30), "8500", 1450 if y == 2025 else 1310, f"Interest on reserves {y}", VEREIN["bank"])
        post(workday(date(y, 1, 20)), "6700", -4860, f"Insurance premiums {y}", "Rheinland Versicherung AG")
        post(workday(date(y, 5, 20)), "6900", -5900, f"Annual accounts and audit {y - 1}", "Steuerbüro Rheinblick (fictional)")
        post(workday(date(y, 2, 10)), "6910", -1200, f"Membership fee umbrella association {y}", "LAG Betreuungsvereine Rheinland (fictional)")
        for b in DB["board"]:
            post(date(y, 12, 12), "6400", -b["allowance_per_year"], f"Expense allowance {y}", f"{b['first_name']} {b['last_name']}", b["id"])
        for _ in range(r.randint(3, 6)):
            post(workday(rdate(date(y, 1, 10), date(y, 12, 20))), "8410", r.choice([150, 200, 300, 500, 750, 1000]),
                 "Allocation of a court fine", r.choice(["Amtsgericht Köln", "Amtsgericht Bonn", "Staatsanwaltschaft Köln"]))
    for (y, m) in months_between(LEDGER_START, TODAY):
        d1 = workday(date(y, m, 1))
        post(d1, "6500", -2950, f"Rent head office {m:02d}/{y}", "Domblick Gewerbeimmobilien GmbH (fictional)")
        post(d1, "6505", -1060, f"Rent branch office {m:02d}/{y}", "Rheinaue Verwaltung GmbH (fictional)")
        post(workday(date(y, m, 5)), "6510", -r.uniform(560, 690), f"Utilities and cleaning {m:02d}/{y}", "Stadtwerke Köln / Reinigungsservice Blank")
        users = sum(1 for s in DB["staff"] if active(s, date(y, m, 15)))
        post(workday(date(y, m, 3)), "6600", -85.0 * users, f"CuraDesk licences ({users} users) {m:02d}/{y}", "CuraDesk Software GmbH (fictional)")
        post(workday(date(y, m, 8)), "6610", -r.uniform(290, 330), f"Phone and internet {m:02d}/{y}", "Telekom Deutschland GmbH")
        post(workday(date(y, m, 12)), "6800", -r.uniform(650, 1150), f"Postage and office supplies {m:02d}/{y}", "Deutsche Post AG / Bürobedarf Rhein")
        post(workday(date(y, m, 28)), "6900", -290, f"Payroll service {m:02d}/{y}", "Steuerbüro Rheinblick (fictional)")
        post(month_end(y, m), "6950", -38.5, f"Account fees {m:02d}/{y}", VEREIN["bank"])
        donations = r.randint(2, 6) + (12 if m == 12 else 0)
        for _ in range(donations):
            post(workday(rdate(date(y, m, 1), month_end(y, m))), "8400", r.choice([20, 25, 30, 50, 50, 100, 150, 250, 500]), "Donation", "Private donor")
        if (y, m) == (2025, 6):
            post(workday(date(y, m, 16)), "6600", -7840, "Replacement of 7 notebooks", "Systemhaus Rhein GmbH (fictional)")
        # salaries
        pay = workday(month_end(y, m) - timedelta(days=2))
        for s in DB["staff"]:
            m_start, m_end = date(y, m, 1), month_end(y, m)
            a = max(m_start, date.fromisoformat(s["start_date"]))
            b = min(m_end, date.fromisoformat(s["end_date"])) if s["end_date"] else m_end
            if a > b:
                continue
            frac = ((b - a).days + 1) / ((m_end - m_start).days + 1)
            gross = s["monthly_gross"] * frac
            cc = cost_center(s["role"])
            post(pay, "6000", -gross, f"Salary {m:02d}/{y} {sname(s)}", sname(s), s["id"], cc)
            post(pay, "6100", -gross * 0.21, f"Employer contributions {m:02d}/{y} {sname(s)}", "Social security funds", s["id"], cc)
            if m == 11:
                post(pay, "6010", -s["monthly_gross"] * 0.7 * frac, f"Annual bonus {y} {sname(s)}", sname(s), s["id"], cc)
    # mileage per staff, reimbursed the following month
    km = defaultdict(float)
    for a in DB["activities"]:
        if a["travel_km"]:
            d = date.fromisoformat(a["date"])
            km[(a["staff_id"], d.year, d.month)] += a["travel_km"]
    staff = {s["id"]: s for s in DB["staff"]}
    for (sid, y, m), total in km.items():
        d = workday(add_months(date(y, m, 10), 1))
        post(d, "6200", -total * KM_RATE, f"Mileage {m:02d}/{y}: {total:.0f} km x EUR {KM_RATE:.2f}", sname(staff[sid]), sid, cost_center(staff[sid]["role"]))
    for t in DB["staff_trainings"]:
        if t["cost"]:
            post(date.fromisoformat(t["date"]), "6300", -t["cost"], t["title"], t["provider"], t["staff_id"], cost_center(staff[t["staff_id"]]["role"]))
    for e in DB["events"]:
        if e["status"] == "held" and e["venue"] != "Online (video conference)":
            post(date.fromisoformat(e["date"]), "6810", -r.uniform(40, 180), f"Catering/venue: {e['title'][:60]}", e["venue"], e["id"])
    DB["ledger"].sort(key=lambda x: (x["date"], x["id"]))
    bal = OPENING_BANK_BALANCE
    for row in DB["ledger"]:
        bal += row["amount"]
        row["bank_balance_after"] = eur(bal)


def totals(year: int, until: date | None = None) -> dict[str, float]:
    out = defaultdict(float)
    for row in DB["ledger"]:
        d = date.fromisoformat(row["date"])
        if d.year == year and (until is None or d <= until):
            out[row["account_code"]] += row["amount"]
    return {k: eur(v) for k, v in out.items()}


def bank_balance_at(d: date) -> float:
    bal = OPENING_BANK_BALANCE
    for row in DB["ledger"]:
        if date.fromisoformat(row["date"]) <= d:
            bal = row["bank_balance_after"]
    return bal


def build_budget() -> None:
    actual = totals(2025)
    factors = {"8100": 1.03, "8200": 14900 / 14500, "8210": 33500 / 32000, "6000": 1.045, "6010": 1.045, "6100": 1.05, "6600": 1.02, "6800": 1.04}
    for code, (name, _) in ACCOUNTS.items():
        a = actual.get(code, 0.0)
        plan = eur(round(a * factors.get(code, 1.0), -2))
        if code == "6600":
            plan += 0.0
        add("budget", {"year": 2026, "account_code": code, "account_name": name, "planned": plan, "actual_prior_year": a,
                       "approved_by_board": "2025-11-20"})
