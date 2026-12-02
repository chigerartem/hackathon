"""Unstructured documents of the association: governance, policies, minutes, reports, finance."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from common import DB, LEDGER_START, TODAY, add_months, chance, eur, fdate, fslug, money, r, rdate
from docs_case import write_doc
from finance_verein import ACCOUNTS, OPENING_BANK_BALANCE, bank_balance_at, totals
from organization import VEREIN, active, meeting_dates, sname, staff_by_role, staff_get, departed_guardian, successor_guardian


def S(role):
    return staff_by_role(role)[0]


def board(role_prefix):
    return next(b for b in DB["board"] if b["role"].startswith(role_prefix))


def bname(b):
    return f"{b['first_name']} {b['last_name']}"


def active_cases(d: date) -> list[dict]:
    return [g for g in DB["guardianships"] if g["start_date"] <= str(d) and (not g["end_date"] or g["end_date"] >= str(d))]


def guardian_of(gs_id: str, d: date) -> str:
    for a in DB["guardianship_assignments"]:
        if a["guardianship_id"] == gs_id and a["from"] <= str(d) and (not a["to"] or str(d) <= a["to"]):
            return a["staff_id"]
    return ""


def caseload_table(d: date) -> str:
    cnt = Counter(guardian_of(g["id"], d) for g in active_cases(d))
    rows = [f"| {sname(staff_get(sid))} | {staff_get(sid)['office']} | {staff_get(sid)['fte']:.2f} | {n} |" for sid, n in sorted(cnt.items()) if sid]
    return "| Guardian | Office | FTE | Active cases |\n|---|---|---|---|\n" + "\n".join(rows) + f"\n| **Total** | | | **{sum(cnt.values())}** |"


def period_stats(a: date, b: date) -> dict:
    new = [g for g in DB["guardianships"] if a <= date.fromisoformat(g["start_date"]) <= b]
    closed = [g for g in DB["guardianships"] if g["end_date"] and a <= date.fromisoformat(g["end_date"]) <= b]
    ev = [e for e in DB["events"] if a <= date.fromisoformat(e["date"]) <= b and e["status"] == "held"]
    cons = [x for x in DB["consultations"] if a <= date.fromisoformat(x["date"]) <= b]
    acts = [x for x in DB["activities"] if a <= date.fromisoformat(x["date"]) <= b]
    return {"new": new, "closed": closed, "events": ev, "attendees": sum(e["attendees"] or 0 for e in ev), "consultations": cons, "activities": acts,
            "visits": sum(1 for x in acts if x["type"] == "Home visit"), "km": sum(x["travel_km"] for x in acts)}


def fin_table(year: int, until: date | None = None, budget: bool = False) -> str:
    t = totals(year, until)
    bud = {b["account_code"]: b["planned"] for b in DB["budget"] if b["year"] == year} if budget else {}
    head = "| Account | Actual" + (" | Budget (full year)" if budget else "") + " |\n|---|---" + ("|---" if budget else "") + "|"
    rows = []
    for code in sorted(ACCOUNTS, key=lambda c: (c[0] != "8", c)):
        if code in t or code in bud:
            rows.append(f"| {code} {ACCOUNTS[code][0]} | {money(t.get(code, 0))}" + (f" | {money(bud.get(code, 0))}" if budget else "") + " |")
    inc = sum(v for k, v in t.items() if k.startswith("8"))
    exp = sum(v for k, v in t.items() if not k.startswith("8"))
    rows.append(f"| **Total income** | **{money(inc)}**" + (f" | **{money(sum(v for k, v in bud.items() if k.startswith('8')))}**" if budget else "") + " |")
    rows.append(f"| **Total expenses** | **{money(exp)}**" + (f" | **{money(sum(v for k, v in bud.items() if not k.startswith('8')))}**" if budget else "") + " |")
    rows.append(f"| **Result** | **{money(inc + exp)}**" + (f" | **{money(sum(bud.values()))}**" if budget else "") + " |")
    return head + "\n" + "\n".join(rows)


def doc(rel, text, title, doc_type, d, sender=None):
    write_doc(rel, text, title=title, doc_type=doc_type, d=d, direction="internal", sender=sender or VEREIN["name"])


# ----------------------------------------------------------------------------- governance
def governance() -> None:
    ch, dc, tr, sec, ass = (board(x) for x in ("Chair", "Deputy", "Treasurer", "Secretary", "Board member"))
    md = S("managing_director")
    doc("01_Association/statutes.md", f"""---
document: Statutes (Satzung)
version: as amended by the general assembly of 13 June 2024
owner: Board
---

# Statutes of {VEREIN['name']}

**§ 1 Name, seat, financial year.** (1) The association bears the name "{VEREIN['name']}". It is registered in the register of associations at the {VEREIN['register_court']} under {VEREIN['register_number']}. (2) Its seat is Köln. (3) The financial year is the calendar year.

**§ 2 Purpose.** (1) The association pursues exclusively and directly charitable purposes within the meaning of the section "Tax-privileged purposes" of the German Fiscal Code (§§ 51 ff. AO). (2) The purpose of the association is the promotion of welfare for persons who, because of illness or disability, cannot take care of their own affairs. (3) The purpose is realised in particular by: a) conducting legal guardianships through employed association guardians (§ 14 BtOG); b) recruiting, introducing, training and advising volunteer guardians and supporting them under agreements according to § 15 BtOG; c) informing the public about lasting powers of attorney, care directives and advance directives and advising individuals on them (cross-sectional work, Querschnittsarbeit).

**§ 3 Selflessness.** The association acts selflessly; it does not primarily pursue its own economic purposes. Funds may only be used for the purposes set out in the statutes. Members do not receive any share of profits.

**§ 4 Membership.** (1) Any natural person of full age and any legal person supporting the purposes may become a member. (2) The board decides on written applications. (3) Membership ends by death, resignation (in writing, at the end of a calendar year), or exclusion.

**§ 5 Membership fees.** Members pay an annual fee set by the general assembly. It is currently EUR 36 for individuals and EUR 150 for institutions.

**§ 6 Bodies.** The bodies of the association are the general assembly and the board.

**§ 7 General assembly.** (1) The ordinary general assembly takes place once a year, usually in June. (2) It is convened by the board in writing with four weeks' notice. (3) It in particular approves the annual accounts, discharges the board, elects the board and the two auditors, and decides on amendments to the statutes and dissolution. (4) Resolutions are passed by simple majority; amendments to the statutes require a two-thirds majority.

**§ 8 Board.** (1) The board consists of the chair, the deputy chair, the treasurer, the secretary and up to two further members. (2) The association is represented in and out of court by two board members jointly, one of whom must be the chair or deputy chair (§ 26 BGB). (3) The board is elected for three years. (4) Board members work on a voluntary basis; they may receive an expense allowance within the limits of § 3 Nr. 26a EStG.

**§ 9 Management.** The board appoints a managing director for day-to-day business. The managing director is a special representative under § 30 BGB for current business up to EUR 25,000 per transaction and for all employment matters except the appointment of the team lead.

**§ 10 Auditors.** The general assembly elects two auditors for two years who audit the annual accounts and report to the general assembly.

**§ 11 Data protection.** The association processes personal data of members, wards and volunteers in compliance with the GDPR and the BtOG. Details are laid down in the data protection policy.

**§ 12 Dissolution.** On dissolution or loss of tax-privileged status, the assets go to a legal person under public law or another tax-privileged body for use in the care of persons under guardianship.

Köln, 13 June 2024 – {bname(ch)} (Chair), {bname(sec)} (Secretary)""", "Statutes", "Governance", date(2024, 6, 13))

    doc("01_Association/register_extract.md", f"""# Extract from the register of associations (Vereinsregister)

**{VEREIN['register_court']} – {VEREIN['register_number']}** · Printout of {fdate(date(2024, 7, 9))}

| No. | Entry |
|---|---|
| 1 | Name: {VEREIN['name']} · Seat: Köln |
| 2 | Statutes of 12 May 1993, last amended 13 June 2024 (§§ 7, 8) |
| 3 | General representation: the association is represented by two board members jointly, including the chair or deputy chair. |
| 4 | Board: {bname(ch)} (chair); {bname(dc)} (deputy chair); {bname(tr)} (treasurer); {bname(sec)} (secretary); {bname(ass)} (board member) |
| 5 | Special representative (§ 30 BGB): {sname(md)}, managing director, for current business up to EUR 25,000 per transaction |""",
        "Register extract", "Governance", date(2024, 7, 9), VEREIN["register_court"])

    doc("01_Association/recognition_notice_BtOG.md", f"""# Notice of recognition as a guardianship association

**Landschaftsverband Rheinland – overarching guardianship authority** · ref. 72.11-BtV-0457 · {fdate(date(2023, 3, 15))}

{VEREIN['name']} is recognised as a guardianship association (anerkannter Betreuungsverein) under § 14 BtOG in conjunction with the NRW implementing act.

Conditions of recognition (§ 14 Abs. 1 BtOG): a) a sufficient number of suitable employees who are registered as professional guardians; b) supervision and continuing education of employees; c) liability insurance of at least EUR 1,000,000 per claim; d) systematic recruitment, introduction, training and support of volunteer guardians and authorised representatives; e) regular exchange of experience; f) information on precautionary instruments.

The association must report annually by 31 March on its staffing, the number of guardianships conducted and its cross-sectional work.""", "Recognition notice (§ 14 BtOG)", "Governance", date(2023, 3, 15), "Landschaftsverband Rheinland (LVR)")

    doc("01_Association/tax_exemption_notice.md", f"""# Exemption notice (Freistellungsbescheid) – corporation tax and trade tax 2021–2023

**{VEREIN['tax_office']}** · tax no. {VEREIN['tax_number']} · {fdate(date(2024, 3, 14))}

The association is exempt from corporation tax under § 5 Abs. 1 Nr. 9 KStG and from trade tax under § 3 Nr. 6 GewStG because it exclusively and directly pursues tax-privileged charitable purposes (promotion of welfare, § 52 Abs. 2 Nr. 9 AO). It is entitled to issue donation receipts (Zuwendungsbestätigungen) for donations and membership fees.""",
        "Tax exemption notice", "Governance", date(2024, 3, 14), VEREIN["tax_office"])


def organisation_docs() -> None:
    md = S("managing_director")
    staff = [s for s in DB["staff"] if not s["end_date"]]
    lines = ["# Organisation chart", "", f"As of {fdate(TODAY)}", "", "```", "General assembly (92 members)", "  └─ Board (Vorstand, honorary)",
             f"       └─ Managing Director: {sname(md)}"]
    for s in staff:
        if s["reports_to"] == md["id"]:
            lines.append(f"            ├─ {s['job_title'].split(' (')[0]}: {sname(s)} ({s['office']}, {s['fte']:.2f} FTE)")
            for k in staff:
                if k["reports_to"] == s["id"]:
                    lines.append(f"            │    └─ {k['job_title'].split(' (')[0]}: {sname(k)} ({k['office']}, {k['fte']:.2f} FTE)")
    lines += ["```", "", f"External data protection officer: {VEREIN['dpo']}"]
    doc("01_Association/org_chart.md", "\n".join(lines), "Organisation chart", "Organisation", TODAY)
    rows = "\n".join(f"| {sname(s)} | {s['job_title']} | {s['office']} | {s['fte']:.2f} | {s['email']} | {s['phone']} | {fdate(s['start_date'])} |" for s in staff)
    doc("03_Staff/staff_directory.md", f"# Staff directory\n\nAs of {fdate(TODAY)}\n\n| Name | Position | Office | FTE | Email | Phone | Since |\n|---|---|---|---|---|---|---|\n{rows}",
        "Staff directory", "Organisation", TODAY)
    jd = {
        "guardian": ("Association guardian (Vereinsbetreuer:in)", "Team Lead Guardianship", ["Conduct legal guardianships in accordance with §§ 1814 ff. BGB within the scope ordered by the court, giving priority to the wishes of the ward (§ 1821 BGB).",
                     "Personal contact with each ward at least once per month as a rule; documentation of all activities in CuraDesk on the same day.",
                     "Management of the ward's income and assets, applications for benefits, debt regulation.", "Reports and accounts to the guardianship court on time.",
                     "Deputy cover for colleagues according to the deputy plan.", "Participation in team meetings, case conferences and supervision."],
                     "Degree in social work or comparable; registration as professional guardian under § 24 BtOG; driving licence. Caseload: up to 44 cases at 1.0 FTE."),
        "team_lead": ("Team Lead Guardianship", "Managing Director", ["Professional and organisational lead of the guardian team; case allocation and deputy planning.", "Quality assurance: random file checks (at least 2 files per guardian per quarter), monitoring of report deadlines.",
                      "Own caseload of up to 18 cases.", "Handling of complaints regarding guardianships."], "Degree in social work; at least five years' experience as guardian; leadership experience."),
        "coordinator": ("Volunteer Programme Coordinator", "Managing Director", ["Recruitment, introduction and continuing education of volunteer guardians.", "Support agreements under § 15 BtOG and individual advice.",
                        "Information events on precautionary powers; advice to citizens.", "Grant applications and usage reports for cross-sectional work."], "Degree in social work or adult education."),
        "finance_clerk": ("Finance Clerk", "Managing Director", ["Bookkeeping of the association; payroll preparation.", "Processing of ward account payments in online banking under the four-eyes principle.",
                          "Monitoring of returned direct debits and unusual transactions on ward accounts; reporting to the responsible guardian.", "VBVG billing and payment monitoring."], "Commercial training; experience in bookkeeping."),
        "office_manager": ("Office Manager", "Managing Director", ["Front office, post registry and scanning into CuraDesk.", "Data protection coordination with the external DPO; incident log.", "Facility and IT administration."], "Commercial training."),
    }
    for role, (title, rep, tasks, req) in jd.items():
        doc(f"03_Staff/job_descriptions/{fslug(title).lower()}.md", f"""---
document: Job description
position: {title}
reports_to: {rep}
version: 2024-01
---

# Job description: {title}

**Reports to:** {rep}

## Main tasks
{chr(10).join('- ' + t for t in tasks)}

## Requirements
{req}""", f"Job description {title}", "Job description", date(2024, 1, 15))
    tr = "\n".join(f"| {fdate(t['date'])} | {sname(staff_get(t['staff_id']))} | {t['title']} | {t['provider']} | {t['hours']} h | {money(t['cost'])} |"
                   for t in sorted(DB["staff_trainings"], key=lambda x: x["date"]))
    doc("03_Staff/training_record_2025_2026.md", f"# Continuing education record 2025–2026\n\nRequired under § 14 Abs. 1 Nr. 2 BtOG.\n\n| Date | Employee | Course | Provider | Hours | Cost |\n|---|---|---|---|---|---|\n{tr}",
        "Training record", "HR", TODAY)


# ----------------------------------------------------------------------------- policies
def policies() -> None:
    md, tl, om, fc = S("managing_director"), S("team_lead"), S("office_manager"), S("finance_clerk")
    pol = [
        ("data_protection_policy", "Data protection policy", om, "2024-05-02", f"""## 1. Scope
Applies to all processing of personal data of wards, relatives, volunteers, members and staff. Health data are special categories of data (Art. 9 GDPR); processing is based on Art. 9 Abs. 2 lit. b, h GDPR in conjunction with §§ 1814 ff. BGB and the BtOG.

## 2. Principles
- Case data are stored exclusively in {VEREIN['case_management_software']}. Local copies on notebooks or private devices are not permitted.
- Notebooks are encrypted (BitLocker) and must never be left in vehicles.
- Emails containing health or financial data are sent only to verified addresses of authorities and institutions; bulk letters are checked by a second person.
- Information to relatives is given only with the ward's consent or where necessary to protect the ward's interests.

## 3. Incidents
Any suspected data breach must be reported immediately to the office manager ({sname(om)}), who documents it in the incident log and informs the external DPO ({VEREIN['dpo'].split(',')[0]}). The DPO assesses within 48 hours whether notification under Art. 33 GDPR is required.

## 4. Retention
Case files are kept for 10 years after the end of the guardianship (see records retention policy)."""),
        ("four_eyes_payment_policy", "Four-eyes principle for payments from ward accounts", fc, "2023-09-01", f"""## Rules
1. All payments from ward accounts are initiated by the responsible guardian in online banking.
2. Individual payments **above EUR 1,000** and all payments to private persons require approval by a second authorised person (team lead or finance clerk) before release.
3. Guardians may not make payments to themselves, colleagues or the association, except VBVG compensation approved under § 1879 BGB, which is released by the finance clerk.
4. The finance clerk ({sname(fc)}) checks all ward accounts weekly for returned direct debits, unusual cash withdrawals (> EUR 500), recurring debits from unknown creditors and duplicate payments, and informs the guardian by email.
5. Cash may only be handed over against a signed receipt."""),
        ("cash_handling_policy", "Cash handling policy (weekly allowances)", fc, "2023-09-01", """## Weekly allowances
- Weekly allowances are paid out by cash withdrawal at the ward's bank (Monday) or transferred to a card account.
- The amount is set in the budget plan with the ward and documented in CuraDesk.
- The office does not keep cash for wards. Exceptions (emergency cash up to EUR 50) require a receipt and same-day booking."""),
        ("case_allocation_and_deputy_policy", "Case allocation and deputy policy", tl, "2024-02-01", f"""## Case allocation
- New requests from the courts/Betreuungsbehörde are allocated by the team lead ({sname(tl)}) in the weekly allocation meeting based on caseload, office location and specific expertise.
- Target caseload: 44 cases per full-time guardian; the team lead carries up to 18 cases.

## Deputies
- Each guardian has a fixed deputy within the same office. During leave of more than 3 working days, the guardian sends a handover email listing open issues.
- The deputy handles urgent matters only and documents them in CuraDesk marked "as deputy".
- Change of guardian: when a guardian leaves, the association applies to the court for a change of guardian (§ 1868 BGB) in good time and organises a personal handover."""),
        ("complaints_policy", "Complaints policy", tl, "2023-06-15", "## Procedure\n1. Complaints are recorded in the complaints log within one working day.\n2. The team lead contacts the complainant within 5 working days.\n3. The outcome is documented and discussed anonymised in the team meeting.\n4. Complainants are informed of their right to contact the guardianship court."),
        ("home_visit_safety_policy", "Home visit safety policy", tl, "2024-03-01", "## Rules\n- Home visits are entered in the shared calendar with address and expected end time.\n- First visits to unknown wards with a known risk of aggression are made in pairs.\n- If a visit ends later than planned by more than 60 minutes, the office calls the guardian's mobile phone.\n- Mileage is reimbursed at EUR 0.30 per km; trips are recorded in CuraDesk with the activity."),
        ("records_retention_policy", "Records retention policy", om, "2024-05-02", "## Retention periods\n| Record | Period |\n|---|---|\n| Case files | 10 years after end of guardianship |\n| Account statements of wards | 10 years |\n| Association bookkeeping | 10 years (§ 147 AO) |\n| Personnel files | 3 years after leaving (excluding payroll: 10 years) |\n| Volunteer data | 3 years after end of support |\n\nDeletion is carried out annually in January by the office manager and documented."),
    ]
    for slug_, title, owner, since, body in pol:
        doc(f"02_Policies/{slug_}.md", f"""---
document: {title}
owner: {sname(owner)}
approved_by: {sname(md)} (managing director)
valid_from: {since}
review_due: {str(date.fromisoformat(since).replace(year=date.fromisoformat(since).year + 3))}
classification: internal
---

# {title}

{body}""", title, "Policy", date.fromisoformat(since))


# ----------------------------------------------------------------------------- minutes
def board_minutes() -> None:
    md = S("managing_director")
    dates = meeting_dates()["board"]
    prev = LEDGER_START
    for i, d in enumerate(dates):
        ps = period_stats(prev, d)
        y = d.year
        t = totals(y, d)
        inc = sum(v for k, v in t.items() if k.startswith("8"))
        exp = sum(v for k, v in t.items() if not k.startswith("8"))
        present = [b for b in DB["board"] if chance(0.9)]
        absent = [b for b in DB["board"] if b not in present]
        items = []
        dep, succ = departed_guardian(), successor_guardian()
        if d.month == 5 and y == 2025:
            items.append(f"**Staff.** The managing director reports that {sname(dep)} has given notice effective {fdate(dep['end_date'])}. *Resolution:* the position is to be filled as of 1 September 2025 to allow a handover period (unanimous).")
        if d.month == 9 and y == 2025:
            items.append(f"**Staff.** {sname(succ)} started on {fdate(succ['start_date'])}. The association has applied to the courts for the change of guardian in {sum(1 for a in DB['guardianship_assignments'] if a['staff_id'] == succ['id'] and a['from'] == '2025-10-14')} cases, effective 14 October 2025.")
        if d.month == 11 and y == 2025:
            items.append(f"**Budget 2026.** The treasurer presents the draft budget 2026 (see 05_Finance/budget_2026.md). Planned result: {money(sum(b['planned'] for b in DB['budget']))}. *Resolution:* the budget 2026 is approved (unanimous). The board asks the managing director to lobby with the LAG for an adjustment of the VBVG rates.")
        if d.month == 2 and y == 2026:
            t25 = totals(2025)
            items.append(f"**Preliminary result 2025.** Income {money(sum(v for k, v in t25.items() if k.startswith('8')))}, expenses {money(sum(v for k, v in t25.items() if not k.startswith('8')))}, result {money(sum(t25.values()))}. The deficit is covered by reserves; bank balance on 31 Dec 2025: {money(bank_balance_at(date(2025, 12, 31)))}.")
        if d.month == 5 and y == 2026:
            items.append("**General assembly 2026.** Agenda approved; the annual accounts 2025 were audited by the two auditors without objections.")
        if d.month == 9 and y == 2026:
            items.append("**IT.** The board approves the renewal of the CuraDesk contract for three years and asks for an offer for a secure document upload portal for wards and relatives.")
        if d.month == 11 and y == 2026:
            items.append("**Budget 2027.** First draft discussed; final resolution in the January 2027 meeting. Expected staff cost increase of 5.5 % from the collective agreement.")
        incidents = [x for x in DB["data_protection_incidents"] if str(prev) < x["date"] <= str(d)]
        comp = [x for x in DB["complaints"] if str(prev) < x["received"] <= str(d)]
        doc(f"01_Association/board_minutes/{d}_board_meeting.md", f"""# Minutes of the board meeting of {fdate(d)}

**Place:** {VEREIN['hq']['label']}, {VEREIN['hq']['street']} · **Time:** 18:00–20:15
**Present:** {', '.join(bname(b) + ' (' + b['role'].split(' (')[0] + ')' for b in present)}; {sname(md)} (managing director, guest)
**Excused:** {', '.join(bname(b) for b in absent) or '–'}
**Minutes:** {bname(board('Secretary'))}

## 1. Approval of the minutes of the previous meeting
Approved without amendments.

## 2. Report of the managing director
Active guardianships on {fdate(d)}: **{len(active_cases(d))}**. Since the last meeting ({fdate(prev)}): {len(ps['new'])} new cases, {len(ps['closed'])} closed cases, {ps['visits']} home visits documented.

{caseload_table(d)}

## 3. Finances
Year to date {y} (until {fdate(d)}): income {money(inc)}, expenses {money(exp)}, result {money(inc + exp)}. Bank balance: {money(bank_balance_at(d))}.

## 4. Volunteer programme and cross-sectional work
Since the last meeting: {len(ps['events'])} events with {ps['attendees']} participants; {len(ps['consultations'])} individual consultations. Volunteer guardians under support agreement: {sum(1 for v in DB['volunteers'] if v['support_agreement_15_btog'] and v['support_agreement_15_btog'] <= str(d))}.

## 5. Complaints and data protection
{len(comp)} complaint(s) received{': ' + '; '.join(x['summary'] for x in comp) if comp else ''}. {len(incidents)} data protection incident(s){': ' + '; '.join(x['description'] for x in incidents) if incidents else ''}.

## 6. Other items
{chr(10).join(items) or 'None.'}

Next meeting: {fdate(dates[i + 1]) if i + 1 < len(dates) else 'to be scheduled'}.

{bname(board('Chair'))} (Chair) · {bname(board('Secretary'))} (Minutes)""", f"Board minutes {d}", "Minutes", d)
        prev = d


def assembly_minutes() -> None:
    for d in meeting_dates()["assembly"]:
        members = [m for m in DB["members"] if m["joined"] <= str(d) and (not m["left"] or m["left"] > str(d))]
        present = r.randint(19, 31)
        prev_year = d.year - 1
        if prev_year >= 2025:
            t = totals(prev_year)
            fin = f"The treasurer presents the annual accounts {prev_year}: income {money(sum(v for k, v in t.items() if k.startswith('8')))}, expenses {money(sum(v for k, v in t.items() if not k.startswith('8')))}, result {money(sum(t.values()))}. Bank balance on 31 December {prev_year}: {money(bank_balance_at(date(prev_year, 12, 31)))}."
        else:
            fin = f"The treasurer presents the annual accounts {prev_year} (see separate report; bank balance on 31 December {prev_year}: {money(OPENING_BANK_BALANCE)})."
        doc(f"01_Association/general_assembly/{d}_general_assembly.md", f"""# Minutes of the ordinary general assembly of {fdate(d)}

**Place:** Gemeindesaal St. Severin, Köln · **Time:** 18:30–20:40
**Members present:** {present} of {len(members)} · **Chair:** {bname(board('Chair'))} · **Minutes:** {bname(board('Secretary'))}

1. **Opening.** The chair establishes that the assembly was duly convened on {fdate(d - timedelta(days=30))} and has a quorum.
2. **Annual report of the board.** The managing director {sname(S('managing_director'))} reports on {len(active_cases(date(prev_year, 12, 31)))} guardianships conducted on 31 December {prev_year} and on the volunteer programme.
3. **Annual accounts.** {fin}
4. **Auditors' report.** The auditors examined the books on {fdate(d - timedelta(days=r.randint(20, 40)))} by random sampling; there were no objections.
5. **Discharge of the board.** The board is discharged with {present - 4} votes in favour, 0 against, 4 abstentions (board members did not vote).
6. **Membership fees.** Unchanged (EUR 36 / EUR 150).
7. **Miscellaneous.** Members suggest a stronger presence at senior centres in Bonn.

{bname(board('Chair'))} · {bname(board('Secretary'))}""", f"General assembly {d.year}", "Minutes", d)


def team_minutes() -> None:
    tl = S("team_lead")
    for d in meeting_dates()["team"]:
        att = [s for s in DB["staff"] if active(s, d) and s["role"] not in ("finance_clerk",) and not on_leave_simple(s["id"], d)]
        month_start = add_months(d, -1)
        ps = period_stats(month_start, d)
        items = []
        for st in [x for x in DB["hospital_stays"] if str(month_start) <= x["admission"] <= str(d)][:3]:
            w = next(x for x in DB["wards"] if x["id"] == st["ward_id"])
            items.append(f"- **{w['first_name'][0]}. {w['last_name']}** – hospital admission {fdate(st['admission'])} ({st['clinic']}, {st['legal_basis']}). Discharge planning discussed.")
        for rep in [x for x in DB["court_reports"] if x["status"] == "overdue" and x["due_date"] < str(d)][:3]:
            w = next(x for x in DB["wards"] if x["id"] == rep["ward_id"])
            items.append(f"- **{w['first_name'][0]}. {w['last_name']}** – {rep['type'].split(' (')[0].lower()} {rep['period_from'][:4]} overdue since {fdate(rep['due_date'])}; responsible guardian to submit within 14 days.")
        for g in [x for x in DB["guardianships"] if str(month_start) <= x["start_date"] <= str(d)][:4]:
            w = next(x for x in DB["wards"] if x["id"] == g["ward_id"])
            items.append(f"- New case **{w['first_name'][0]}. {w['last_name']}** ({g['case_number']}) allocated to {sname(staff_get(guardian_of(g['id'], date.fromisoformat(g['start_date']))))}.")
        for g in [x for x in DB["guardianships"] if x["end_date"] and str(month_start) <= x["end_date"] <= str(d)]:
            w = next(x for x in DB["wards"] if x["id"] == g["ward_id"])
            items.append(f"- Case **{w['first_name'][0]}. {w['last_name']}** closed on {fdate(g['end_date'])}: {g['end_reason']}.")
        absn = [a for a in DB["absences"] if str(d) <= a["from"] <= str(add_months(d, 1)) and a["type"] == "Annual leave"]
        inc = [x for x in DB["data_protection_incidents"] if str(month_start) < x["date"] <= str(d)]
        doc(f"07_Team_Meetings/{d}_team_meeting.md", f"""# Team meeting {fdate(d)}

**Present:** {', '.join(sname(s) for s in att)}
**Chair:** {sname(tl)}

## 1. Figures
Active cases: {len(active_cases(d))} · new last month: {len(ps['new'])} · closed: {len(ps['closed'])} · home visits: {ps['visits']} · mileage: {ps['km']} km.

## 2. Case reviews (Fallbesprechungen)
{chr(10).join(items) or '- No case reviews requested.'}

## 3. Organisation
- Leave next month: {', '.join(sname(staff_get(a['staff_id'])) + ' (' + fdate(a['from']) + ' – ' + fdate(a['to']) + ', deputy ' + sname(staff_get(a['deputy_staff_id'])) + ')' for a in absn) or 'none'}.
{chr(10).join('- Data protection: ' + x['description'] + ' Measure: ' + x['measures'] for x in inc)}
- Reminder: document activities in CuraDesk on the same day.""", f"Team meeting {d}", "Minutes", d)


def on_leave_simple(sid: str, d: date) -> bool:
    return any(a["staff_id"] == sid and a["from"] <= str(d) <= a["to"] for a in DB["absences"])


# ----------------------------------------------------------------------------- reports & finance
def annual_report_2025() -> None:
    a, b = date(2025, 1, 1), date(2025, 12, 31)
    ps = period_stats(a, b)
    act_end = active_cases(b)
    wards = {w["id"]: w for w in DB["wards"]}
    prof = Counter(wards[g["ward_id"]]["profile"] for g in act_end)
    res = Counter(wards[g["ward_id"]]["residence_type"] for g in act_end)
    reasons = Counter(g["end_reason"] for g in ps["closed"])
    t = totals(2025)
    topics = Counter(x["topic"] for x in ps["consultations"])
    doc("01_Association/annual_activity_report_2025.md", f"""# Annual activity report 2025 (Tätigkeitsbericht)

{VEREIN['name']} · submitted to the Landschaftsverband Rheinland and the Betreuungsbehörden of Köln and Bonn on {fdate(date(2026, 3, 24))}

## 1. Organisation
{len([s for s in DB['staff'] if active(s, b)])} employees ({sum(s['fte'] for s in DB['staff'] if active(s, b)):.2f} FTE) on 31 December 2025, of which {len([s for s in DB['staff'] if active(s, b) and s['role'] in ('guardian', 'team_lead')])} registered professional guardians. One guardian left the association in September 2025; the position was filled seamlessly.

## 2. Guardianships
| Indicator | 2025 |
|---|---|
| Active guardianships on 1 January | {len(active_cases(a))} |
| New guardianships | {len(ps['new'])} |
| Ended guardianships | {len(ps['closed'])} |
| Active guardianships on 31 December | {len(act_end)} |
| Documented activities | {len(ps['activities'])} |
| Home visits | {ps['visits']} |

Reasons for ending: {'; '.join(f'{k} ({v})' for k, v in reasons.items()) or '–'}.

**Wards by profile (31 Dec):** {', '.join(f'{k.replace("_", " ")}: {v}' for k, v in prof.most_common())}.
**Wards by type of residence:** {', '.join(f'{k}: {v}' for k, v in res.most_common())}.

## 3. Cross-sectional work (§ 15 BtOG)
| Indicator | 2025 |
|---|---|
| Events held | {len(ps['events'])} |
| Participants | {ps['attendees']} |
| Individual consultations | {len(ps['consultations'])} |
| Volunteer guardians with support agreement (31 Dec) | {sum(1 for v in DB['volunteers'] if v['support_agreement_15_btog'] and v['support_agreement_15_btog'] <= str(b))} |

Most frequent consultation topics: {'; '.join(f'{k} ({v})' for k, v in topics.most_common(5))}.

## 4. Finances
Total income {money(sum(v for k, v in t.items() if k.startswith('8')))}, of which VBVG compensation {money(t.get('8100', 0))} and public grants {money(t.get('8200', 0) + t.get('8210', 0) + t.get('8220', 0))}. Total expenses {money(sum(v for k, v in t.items() if not k.startswith('8')))}. Result {money(sum(t.values()))}, covered by reserves.

## 5. Outlook
The VBVG flat rates do not cover the full costs of association guardianships. The association will continue to campaign for an adjustment and is planning a digital upload portal to reduce postage and processing time.""",
        "Annual activity report 2025", "Report", date(2026, 3, 24))


def finance_docs() -> None:
    tr = board("Treasurer")
    doc("05_Finance/annual_financial_statement_2025.md", f"""# Annual financial statement 2025 (income and expenditure account)

{VEREIN['name']} · prepared by Steuerbüro Rheinblick (fictional) on {fdate(date(2026, 4, 28))}, approved by the general assembly on {fdate(meeting_dates()['assembly'][-1]) if meeting_dates()['assembly'] else ''}

{fin_table(2025)}

| Bank | Amount |
|---|---|
| Balance 1 January 2025 | {money(OPENING_BANK_BALANCE)} |
| Balance 31 December 2025 | {money(bank_balance_at(date(2025, 12, 31)))} |

The result corresponds to the change in the bank balance (cash accounting). VBVG claims submitted but not yet paid on 31 December 2025: {money(sum(i['amount_claimed'] for i in DB['vbvg_invoices'] if i['submitted'] <= '2025-12-31' and (not i['paid_date'] or i['paid_date'] > '2025-12-31')))}.

{bname(tr)} (Treasurer)""", "Annual financial statement 2025", "Finance", date(2026, 4, 28), "Steuerbüro Rheinblick (fictional)")
    rows = "\n".join(f"| {b['account_code']} {b['account_name']} | {money(b['actual_prior_year'])} | {money(b['planned'])} |" for b in DB["budget"])
    doc("05_Finance/budget_2026.md", f"""# Budget 2026

Approved by the board on {fdate(date(2025, 11, 20))}. Basis: actual figures 2025 (projected in November 2025, final figures shown here), collective agreement increase of 4.5 %, higher state grant.

| Account | Actual 2025 | Budget 2026 |
|---|---|---|
{rows}
| **Planned result** | {money(sum(b['actual_prior_year'] for b in DB['budget']))} | **{money(sum(b['planned'] for b in DB['budget']))}** |""",
        "Budget 2026", "Finance", date(2025, 11, 20))
    last = max(d for d in meeting_dates()["board"])
    doc("05_Finance/budget_report_2026_ytd.md", f"""# Budget report 2026 – year to date ({fdate(last)})

{fin_table(2026, last, budget=True)}

Bank balance on {fdate(last)}: {money(bank_balance_at(last))}.""", "Budget report 2026 YTD", "Finance", last)
    ps = period_stats(date(2025, 1, 1), date(2025, 12, 31))
    coord = S("coordinator")
    sal = sum(-x["amount"] for x in DB["ledger"] if x["reference"] == coord["id"] and x["date"].startswith("2025") and x["account_code"] in ("6000", "6010", "6100"))
    doc("05_Finance/grant_usage_report_2025_city_of_koeln.md", f"""# Grant usage report 2025 (Verwendungsnachweis) – cross-sectional work

To: Stadt Köln – Betreuungsbehörde · Grant notice of {fdate(date(2025, 2, 20))}: {money(32000)}

## Factual report
- Events held: {len(ps['events'])} with {ps['attendees']} participants.
- Individual consultations: {len(ps['consultations'])} (citizens: {sum(1 for x in ps['consultations'] if x['client_type'] != 'Volunteer guardian')}, volunteer guardians: {sum(1 for x in ps['consultations'] if x['client_type'] == 'Volunteer guardian')}).
- New support agreements under § 15 BtOG: {sum(1 for v in DB['volunteers'] if v['support_agreement_15_btog'].startswith('2025'))}.

## Financial report
| Item | Amount |
|---|---|
| Personnel costs volunteer programme coordinator ({coord['fte']:.2f} FTE) | {money(sal)} |
| Event costs | {money(-totals(2025).get('6810', 0))} |
| **Total costs** | **{money(sal - totals(2025).get('6810', 0))}** |
| Grant State of NRW | {money(totals(2025).get('8200', 0))} |
| Grant City of Köln | {money(totals(2025).get('8210', 0))} |
| Grant City of Bonn | {money(totals(2025).get('8220', 0))} |
| Own funds | {money(sal - totals(2025).get('6810', 0) - totals(2025).get('8200', 0) - totals(2025).get('8210', 0) - totals(2025).get('8220', 0))} |

We confirm that the grant was used economically and exclusively for the intended purpose.

{sname(S('managing_director'))}, Managing Director""", "Grant usage report 2025", "Finance", date(2026, 3, 30))


def volunteer_docs() -> None:
    coord = S("coordinator")
    doc("06_Volunteer_Programme/introductory_course_curriculum.md", f"""# Introductory course for volunteer guardians – curriculum

Three evenings, 18:00–20:30, held four times a year (February, May, September, November). Lead: {sname(coord)}.

1. **Evening 1 – Basics:** what guardianship is (and is not); the ward's wishes as the guiding principle (§ 1821 BGB); scope of duties; the role of the court and the Betreuungsbehörde.
2. **Evening 2 – Practice:** money matters, the guardianship account, annual accounts; applying for benefits; dealing with care homes and doctors; approvals required from the court.
3. **Evening 3 – Support:** the support agreement with the association (§ 15 BtOG); exchange evenings; where to get help; case studies.

Participants receive the handbook "Volunteer guardianship – a practical guide" and a certificate of attendance.""", "Introductory course curriculum", "Volunteer programme", date(2024, 9, 1))
    doc("06_Volunteer_Programme/support_agreement_template.md", f"""# Agreement on support and assistance (§ 15 Abs. 1 BtOG) – template

between {VEREIN['name']} ("association") and [name of volunteer guardian] ("volunteer").

1. The association advises and supports the volunteer in conducting the guardianship for [initials of ward], court [court], case no. [no.].
2. The association names a contact person (currently {sname(coord)}) and offers participation in the introductory course and exchange evenings free of charge.
3. In case of prevention, the association helps to organise a deputy.
4. The volunteer attends at least one training event per year.
5. The agreement may be terminated by either party with one month's notice.""", "Support agreement template", "Template", date(2023, 3, 1))
    rows = "\n".join(f"| {fdate(e['date'])} | {e['title'][:70]} | {e['venue']} | {e['attendees'] if e['attendees'] is not None else 'planned (' + str(e['registered']) + ' registered)'} |"
                     for e in sorted(DB["events"], key=lambda x: x["date"]))
    doc("06_Volunteer_Programme/event_programme_2025_2027.md", f"# Event programme 2025–2027\n\n| Date | Event | Venue | Participants |\n|---|---|---|---|\n{rows}", "Event programme", "Volunteer programme", TODAY)


def data_protection_docs() -> None:
    om = S("office_manager")
    doc("08_Data_Protection/record_of_processing_activities.md", f"""# Record of processing activities (Art. 30 GDPR) – excerpt

**Controller:** {VEREIN['name']}, represented by the board · **DPO:** {VEREIN['dpo']}

| No. | Processing activity | Data subjects | Data categories | Legal basis | Recipients | Retention |
|---|---|---|---|---|---|---|
| 1 | Conducting guardianships | Wards, relatives | Identity, contact, health, finances, social data | Art. 6(1)(c), 9(2)(b),(h) GDPR; §§ 1814 ff. BGB | Courts, authorities, benefit agencies, banks, doctors | 10 years after end |
| 2 | Online banking for ward accounts | Wards | Account and transaction data | Art. 6(1)(c) GDPR | Banks | 10 years |
| 3 | Volunteer programme | Volunteers | Contact, ward initials | Art. 6(1)(b) GDPR | – | 3 years after end |
| 4 | Membership administration | Members | Contact, bank data | Art. 6(1)(b) GDPR | Bank | 10 years |
| 5 | HR administration | Staff | HR, payroll | Art. 6(1)(b),(c), 88 GDPR; § 26 BDSG | Payroll service, social insurance | per law |
| 6 | VBVG billing | Wards | Case data, residence, means | Art. 6(1)(c) GDPR; VBVG | Courts, state treasury | 10 years |

Technical and organisational measures: encryption of devices, role-based access in CuraDesk, two-factor authentication, four-eyes principle for payments, annual training.""",
        "Record of processing activities", "Data protection", date(2025, 1, 10))
    rows = "\n".join(f"| {fdate(x['date'])} | {x['description']} | {x['assessment']} | {x['measures']} | {'yes' if x['reported_to_authority'] else 'no'} |" for x in DB["data_protection_incidents"])
    doc("08_Data_Protection/incident_log.md", f"# Data protection incident log\n\nMaintained by {sname(om)}.\n\n| Date | Description | Assessment | Measures | Reported to authority |\n|---|---|---|---|---|\n{rows}",
        "Data protection incident log", "Data protection", TODAY)
    rows = "\n".join(f"| {fdate(x['received'])} | {x['complainant_type']} | {x['summary']} | {x['outcome']} | {x['status']} |" for x in DB["complaints"])
    doc("02_Policies/complaints_log.md", f"# Complaints log 2025–2026\n\n| Received | From | Summary | Outcome | Status |\n|---|---|---|---|---|\n{rows}", "Complaints log", "Log", TODAY)


def render_org() -> None:
    governance()
    organisation_docs()
    policies()
    board_minutes()
    assembly_minutes()
    team_minutes()
    annual_report_2025()
    finance_docs()
    volunteer_docs()
    data_protection_docs()
