"""Unstructured case documents (Markdown letters, decisions, reports) and case-related e-mails."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from common import (DB, LEDGER_START, REGELSATZ, TODAY, add, add_months, chance, eur, fdate, fslug, money, nid, r, rdate, wchoice, workday, fake)
from cases import Case, guardian_at, pension_factor, PENSION_STEPS
from export import email
from organization import VEREIN, sname, staff_by_role, staff_get, departed_guardian, successor_guardian
from reference import ICD, by_name, court_for

ROOT: Path = Path(".")
TX_BY_ACCT: dict[str, list[dict]] = defaultdict(list)


def setup(out: Path) -> None:
    global ROOT
    ROOT = out
    for t in DB["transactions"]:
        TX_BY_ACCT[t["account_id"]].append(t)


def write_doc(rel: str, text: str, *, ward_id: str = "", gs_id: str = "", title: str, doc_type: str, d: date, direction: str,
              sender: str, recipient: str = "") -> None:
    p = ROOT / "documents" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.strip() + "\n", encoding="utf-8")
    add("documents", {"id": nid("DOK", 5), "ward_id": ward_id, "guardianship_id": gs_id, "title": title, "doc_type": doc_type, "date": str(d),
                      "direction": direction, "sender": sender, "recipient": recipient, "path": f"documents/{rel}"})


def letter(sender_lines: list[str], to_lines: list[str], d: date, ref: str, title: str, body: str, sign: str = "") -> str:
    return "\n".join([
        "  \n".join(sender_lines), "", "---", "", "  \n".join(to_lines), "", f"**Date:** {fdate(d)}  ", f"**Reference:** {ref}", "",
        f"## {title}", "", body.strip(), "", sign]).strip()


def verein_lines(g: dict | None = None) -> list[str]:
    off = VEREIN["branch"] if g and g["office"] == "Bonn" else VEREIN["hq"]
    lines = [f"**{VEREIN['name']}**", f"{off['label']} · {off['street']} · {off['plz']} {off['city']}", f"Phone {VEREIN['phone']} · {VEREIN['email']}"]
    if g:
        lines.insert(1, f"{sname(g)}, {g['job_title'].split(' (')[0]} · {g['email']} · {g['phone']}")
    return lines


def signature(g: dict) -> str:
    return f"Kind regards\n\n{sname(g)}  \n{g['job_title']}  \n{VEREIN['name']}"


def ward_name(w: dict) -> str:
    return f"{w['first_name']} {w['last_name']}"


def ward_lines(w: dict) -> list[str]:
    return [f"{w['salutation']} {ward_name(w)}", w["street"], f"{w['postcode']} {w['city']}"]


def folder(c: Case) -> str:
    return f"04_Cases/{c.gs['case_number'].replace(' ', '_').replace('/', '-')}_{fslug(c.ward['last_name'])}_{fslug(c.ward['first_name'])}"


def acct_summary(acct: dict, frm: date, to: date) -> dict:
    txs = TX_BY_ACCT[acct["id"]]
    before = [t for t in txs if t["date"] < str(frm)]
    opening = before[-1]["balance_after"] if before else acct["opening_balance"]
    period = [t for t in txs if str(frm) <= t["date"] <= str(to)]
    closing = period[-1]["balance_after"] if period else opening
    inc, exp = defaultdict(float), defaultdict(float)
    for t in period:
        (inc if t["amount"] > 0 else exp)[t["category"]] += t["amount"]
    return {"opening": eur(opening), "closing": eur(closing), "income": {k: eur(v) for k, v in inc.items()},
            "expenses": {k: eur(v) for k, v in exp.items()}, "count": len(period)}


# ----------------------------------------------------------------------------- per case
def render_case(c: Case) -> None:
    w, gs, ctx = c.ward, c.gs, c.ctx
    f = folder(c)
    court = court_for(c.city)
    g_now = staff_get(gs["current_guardian_id"])
    g_first = staff_get(c.assign[0]["staff_id"])
    primary = next(x for x in DB["diagnoses"] if x["ward_id"] == w["id"] and x["kind"] == "Primary diagnosis")
    meta = dict(ward_id=w["id"], gs_id=gs["id"])
    court_lines = [f"**{court['name']}**", f"{court['street']} · {court['postcode']} {court['city']}", f"Phone {court['phone']} · {court['email']}"]
    ages = (c.start - date.fromisoformat(w["birth_date"])).days // 365

    # 00 cover sheet
    rel = next((x for x in DB["contacts"] if x["ward_id"] == w["id"] and x["role"] == "Relative"), None)
    cover = [f"# Case cover sheet (Aktenvorblatt) – {ward_name(w)}", "",
             f"| Field | Value |", "|---|---|",
             f"| Case number | {gs['case_number']} ({court['name']}) |", f"| Internal ID | {w['id']} / {gs['id']} |",
             f"| Ward | {w['salutation']} {ward_name(w)}" + (f", née {w['birth_name']}" if w["birth_name"] else "") + f", born {fdate(w['birth_date'])} in {w['place_of_birth']} |",
             f"| Address | {w['street']}, {w['postcode']} {w['city']} ({w['residence_type']}) |", f"| Phone | {w['phone'] or '–'} |",
             f"| Health insurance | {w['health_insurance']}, no. {w['insurance_number']} |", f"| Care level / disability | {w['pflegegrad'] or 'none'} / GdB {w['gdb'] or '–'} {' '.join(w['merkzeichen'])} |",
             f"| Guardianship since | {fdate(gs['start_date'])}; next review by {fdate(gs['review_due'])} |",
             f"| Scope of duties | {'; '.join(gs['scope'])} |", f"| Consent reservation | {gs['consent_reservation'] or 'none'} |",
             f"| Current guardian | {sname(g_now)} ({g_now['office']}) |", f"| Means status | {gs['means_status']} |",
             f"| Status | {gs['status']}{' – ' + gs['end_reason'] + ', ' + fdate(gs['end_date']) if gs['end_date'] else ''} |",
             f"| Emergency contact | {rel['name'] + ' (' + rel['relation'] + ')' if rel else '–'} |", "",
             "**Communication notes:** " + w["communication_notes"], "", "**Wishes of the ward (§ 1821 BGB):** " + w["wishes"]]
    write_doc(f"{f}/00_case_cover_sheet.md", "\n".join(cover), title="Case cover sheet", doc_type="Cover sheet", d=TODAY, direction="internal",
              sender=VEREIN["name"], **meta)

    # 01 court decision: appointment
    expert = f"Dr. med. {fake.first_name()} {fake.last_name()}, specialist in {'psychiatry' if c.p['psych'] else 'neurology'}"
    hearing = c.start - timedelta(days=r.randint(5, 25))
    body = f"""In the guardianship matter concerning {w['salutation']} {ward_name(w)}, born {fdate(w['birth_date'])}, residing at {w['street']}, {w['postcode']} {w['city']},

the court has decided:

1. {sname(g_first)}, employee of {VEREIN['name']}, {VEREIN['hq']['street']}, {VEREIN['hq']['plz']} Köln, is appointed as guardian (Vereinsbetreuer:in, § 1819 Abs. 3 BGB). The guardianship is exercised professionally.
2. The guardian's duties comprise:
{chr(10).join('   - ' + s for s in gs['scope'])}
3. {gs['consent_reservation'] + ' is ordered.' if gs['consent_reservation'] else 'No consent reservation is ordered.'}
4. The court will decide on lifting or extending the guardianship by {fdate(add_months(c.start, 24 if gs['against_declared_will'] else 84))} at the latest.
5. This decision takes effect immediately.

**Reasons**

According to the expert opinion of {expert}, dated {fdate(hearing - timedelta(days=r.randint(10, 40)))}, the person concerned suffers from {primary['description'].lower()} (ICD-10 {primary['icd10']}). As a result, {'she' if w['gender'] == 'female' else 'he'} is unable to manage the matters listed above, in whole or in part. Other assistance (§ 1814 Abs. 3 BGB) – in particular a lasting power of attorney – is not available. The court heard the person concerned personally on {fdate(hearing)} {'at the facility' if c.res in ('home', 'supported') else 'in the home environment'}.{' The guardianship is ordered against the declared will of the person concerned, because the person lacks the capacity to form a free will in this respect.' if gs['against_declared_will'] else ' The person concerned agreed to the appointment of a guardian.'} The Betreuungsbehörde was involved and recommended an association guardian.

**Information on legal remedies:** This decision may be challenged by appeal (Beschwerde) within one month of notification (§§ 58 ff. FamFG)."""
    write_doc(f"{f}/01_court_decision_appointment_{c.start}.md",
              letter(court_lines, ["To the guardian and the person concerned"], c.start, gs["case_number"], "Decision (Beschluss) – appointment of a guardian",
                     body, f"{gs['judge']}  \nJudge at the Amtsgericht"),
              title="Court decision: appointment of guardian", doc_type="Court decision", d=c.start, direction="incoming", sender=court["name"], **meta)
    ld = date.fromisoformat(gs["last_decision"])
    if ld != c.start:
        body = f"""The guardianship for {w['salutation']} {ward_name(w)} is extended with unchanged scope. The court will decide on lifting or extending it by {fdate(gs['review_due'])} at the latest.

**Reasons:** The guardian's report and the updated medical certificate show that the conditions for the guardianship still exist. The person concerned was heard on {fdate(ld - timedelta(days=r.randint(5, 20)))}."""
        write_doc(f"{f}/01_court_decision_extension_{ld}.md", letter(court_lines, ["To the guardian"], ld, gs["case_number"], "Decision (Beschluss) – extension of guardianship", body, gs["judge"]),
                  title="Court decision: extension", doc_type="Court decision", d=ld, direction="incoming", sender=court["name"], **meta)
    if len(c.assign) > 1:
        a2 = c.assign[1]
        dd = date.fromisoformat(a2["court_decision"])
        body = f"""Upon application of {VEREIN['name']} of {fdate(dd - timedelta(days=r.randint(14, 30)))}, the previous guardian {sname(g_first)}, who is leaving the association, is dismissed (§ 1868 Abs. 2 BGB) and {sname(staff_get(a2['staff_id']))}, association guardian, is appointed as new guardian with effect from {fdate(a2['from'])}. The scope of duties remains unchanged."""
        write_doc(f"{f}/01_court_decision_change_of_guardian_{dd}.md", letter(court_lines, ["To the association guardians"], dd, gs["case_number"],
                                                                                   "Decision (Beschluss) – change of guardian", body, gs["judge"]),
                  title="Court decision: change of guardian", doc_type="Court decision", d=dd, direction="incoming", sender=court["name"], **meta)

    # 02 guardian certificate
    a_last = c.assign[-1]
    cd = date.fromisoformat(a_last["court_decision"]) + timedelta(days=r.randint(2, 10))
    body = f"""**Certificate of appointment (Betreuerausweis, § 290 FamFG)**

{sname(staff_get(a_last['staff_id']))}, {VEREIN['name']}, has been appointed guardian for

**{w['salutation']} {ward_name(w)}**, born {fdate(w['birth_date'])}

with the following scope of duties:

{chr(10).join('- ' + s for s in gs['scope'])}

{('Consent reservation: ' + gs['consent_reservation']) if gs['consent_reservation'] else ''}

This certificate must be returned to the court when the guardianship ends."""
    write_doc(f"{f}/02_guardian_certificate_{cd}.md", letter(court_lines, [], cd, gs["case_number"], "Betreuerausweis", body, gs["rechtspfleger"] + "  \nRechtspfleger:in"),
              title="Guardian certificate (Betreuerausweis)", doc_type="Certificate", d=cd, direction="incoming", sender=court["name"], **meta)

    # 03 Meldebescheinigung
    reg = by_name(f"Stadt {c.city} – Bürgeramt")
    md_date = workday(rdate(max(c.start, LEDGER_START), ctx["win"][1]))
    body = f"""**Meldebescheinigung (simple certificate of residence registration, § 18 Abs. 1 BMG)**

| | |
|---|---|
| Surname | {w['last_name']} |
| Birth name | {w['birth_name'] or w['last_name']} |
| First names | {w['first_name']} |
| Date of birth | {fdate(w['birth_date'])} |
| Place of birth | {w['place_of_birth']} |
| Nationality | {w['nationality']} |
| Current address | {w['street']}, {w['postcode']} {w['city']} |
| Type of residence | Main residence (Hauptwohnung) |
| Moved in | {fdate(w['registered_since'])} |

Issued at the request of the guardian ({sname(guardian_at(c, md_date))}) for submission to authorities. Fee: EUR 5.00."""
    write_doc(f"{f}/03_meldebescheinigung_{md_date}.md", letter([f"**{reg['name']}**", f"{reg['street']} · {reg['postcode']} {reg['city']}"], [], md_date,
                                                               f"Reg. {r.randint(1000000, 9999999)}", "Meldebescheinigung", body, "On behalf of the registration office"),
              title="Meldebescheinigung", doc_type="Registration certificate", d=md_date, direction="incoming", sender=reg["name"], **meta)

    reports = [x for x in DB["court_reports"] if x["guardianship_id"] == gs["id"]]
    assets = [x for x in DB["assets"] if x["ward_id"] == w["id"]]
    accounts = [x for x in DB["accounts"] if x["ward_id"] == w["id"]]
    debts = [x for x in DB["debts"] if x["ward_id"] == w["id"]]
    diagnoses = [x for x in DB["diagnoses"] if x["ward_id"] == w["id"]]
    meds = [x for x in DB["medications"] if x["ward_id"] == w["id"]]
    acts = sorted([x for x in DB["activities"] if x["ward_id"] == w["id"]], key=lambda x: x["date"])
    stays = ctx["stays"]

    def find(kind_prefix):
        return [x for x in reports if x["type"].startswith(kind_prefix)]

    # 04 asset inventory and initial report
    for rep in find("Asset inventory"):
        if not rep["submitted"]:
            continue
        sd = date.fromisoformat(rep["submitted"])
        rows = "\n".join(f"| {a['type']} | {a['description']} | {money(a['value_at_start'])} |" for a in assets)
        drows = "\n".join(f"| {d['creditor']} | {d['kind']} | {money(d['open_amount'])} | {d['status']} |" for d in debts) or "| – | – | – | – |"
        inc = "\n".join(f"| {lab} | {money(amt * (pension_factor(add_months(c.start, 1)) if k == 'pension' else 1))} |" for lab, _, amt, k in ctx["incomes"]) or "| – | – |"
        body = f"""Asset inventory as of the date of appointment, {fdate(c.start)}, for {ward_name(w)}.

**Assets**

| Type | Description | Value |
|---|---|---|
{rows}
| **Total** | | **{money(sum(a['value_at_start'] for a in assets))}** |

**Liabilities**

| Creditor | Type | Open amount | Status |
|---|---|---|---|
{drows}

**Regular monthly income**

| Source | Amount |
|---|---|
{inc}

I confirm that this inventory is complete and correct to the best of my knowledge (§ 1835 BGB)."""
        g = guardian_at(c, sd)
        write_doc(f"{f}/04_asset_inventory_{c.start}.md", letter(verein_lines(g), court_lines[:2], sd, gs["case_number"], "Asset inventory (Vermögensverzeichnis)", body, signature(g)),
                  title="Asset inventory (Vermögensverzeichnis)", doc_type="Court report", d=sd, direction="outgoing", sender=sname(g), recipient=court["name"], **meta)
    for rep in find("Initial report"):
        if not rep["submitted"]:
            continue
        sd = date.fromisoformat(rep["submitted"])
        g = guardian_at(c, sd)
        visits = [a for a in acts if a["type"] == "Home visit" and a["date"] <= str(sd)]
        body = f"""**1. Personal contact.** I first met {w['first_name']} {w['last_name']} on {fdate(visits[0]['date']) if visits else fdate(c.start + timedelta(days=5))}{' at ' + c.facility['name'] if c.facility else ' at home'}. {len(visits)} personal visit(s) have taken place so far.

**2. Situation at the start of the guardianship.** {w['first_name']} lives in: {w['residence_type'].lower()}. Main diagnosis: {primary['description']} ({primary['icd10']}). {w['communication_notes']}

**3. Wishes of the ward.** {w['wishes']} I discussed the goals of the guardianship with {w['first_name']}.

**4. Goals and planned measures (§ 1863 Abs. 1 BGB).**
{chr(10).join('- ' + x for x in initial_goals(c))}

**5. Finances.** The asset inventory {'is enclosed' if find('Asset inventory') else 'is not required (no asset management)'}. Monthly income: {money(sum(x[2] for x in ctx['incomes']))}."""
        write_doc(f"{f}/05_initial_report_{sd}.md", letter(verein_lines(g), court_lines[:2], sd, gs["case_number"], "Initial report (Anfangsbericht)", body, signature(g)),
                  title="Initial report (Anfangsbericht)", doc_type="Court report", d=sd, direction="outgoing", sender=sname(g), recipient=court["name"], **meta)

    # 06 annual reports and accounts (2025) / final
    for rep in find("Annual report") + find("Final report"):
        if not rep["submitted"] or rep["period_to"] < str(LEDGER_START):
            continue
        frm, to, sd = date.fromisoformat(rep["period_from"]), date.fromisoformat(rep["period_to"]), date.fromisoformat(rep["submitted"])
        g = guardian_at(c, min(to, sd))
        pa = [a for a in acts if str(frm) <= a["date"] <= str(to)]
        visits = [a for a in pa if a["type"] == "Home visit"]
        st = [s for s in stays if str(frm) <= s["admission"] <= str(to)]
        final = rep["type"].startswith("Final")
        body = f"""Report for the period {fdate(frm)} – {fdate(to)} concerning {ward_name(w)}.

**1. Personal contact (§ 1863 Abs. 3 Nr. 1 BGB).** {len(visits)} personal visits, {sum(1 for a in pa if a['channel'] == 'phone')} phone calls and {len(pa)} documented activities in total. Last personal visit: {fdate(visits[-1]['date']) if visits else 'none – visits replaced by phone contact'}.

**2. Living situation.** {w['first_name']} lives in: {w['residence_type'].lower()}{' (' + c.facility['name'] + ')' if c.facility else ''}, address {w['street']}, {w['city']}.

**3. Health.** Diagnoses: {'; '.join(d['description'] + ' (' + d['icd10'] + ')' for d in diagnoses)}. Current medication: {', '.join(m['drug'] + ' ' + m['dose'] for m in meds) or 'none'}. {('Hospital stays in the period: ' + '; '.join(s['clinic'] + ' ' + fdate(s['admission']) + ' – ' + (fdate(s['discharge']) if s['discharge'] else 'ongoing') + ' (' + s['reason'].lower() + ', ' + s['legal_basis'] + ')' for s in st) + '.') if st else 'No hospital stays in the period.'}

**4. Wishes and views of the ward (§ 1821 BGB).** {w['wishes']} {'The ward was able to express views on the main decisions.' if c.arch not in ('senior_dementia',) else 'The ward can only express wishes to a limited extent; presumed wishes were determined with relatives and care staff.'}

**5. Finances.** {'See the ' + ('final' if final else 'annual') + ' accounts submitted at the same time.' if 'V' in c.p['scope'] else 'Asset management is not part of my duties.'} {('Debts: ' + '; '.join(d['creditor'] + ' ' + money(d['open_amount']) + ' (' + d['status'].lower() + ')' for d in debts) + '.') if debts else ''}

**6. {'End of guardianship' if final else 'Need for the guardianship'}.** {c.end_reason + ' on ' + fdate(c.end) + '.' if final else ('The guardianship remains necessary in its current scope. Next review due by ' + fdate(gs['review_due']) + '.')}"""
        name = f"06_{'final_report' if final else 'annual_report_' + str(frm.year)}.md"
        write_doc(f"{f}/{name}", letter(verein_lines(g), court_lines[:2], sd, gs["case_number"], rep["type"].split(" (")[0] + f" {frm.year if not final else ''}".rstrip(), body, signature(g)),
                  title=rep["type"], doc_type="Court report", d=sd, direction="outgoing", sender=sname(g), recipient=court["name"], **meta)
    for rep in find("Annual accounts") + find("Final accounts"):
        if not rep["submitted"] or rep["period_to"] < str(LEDGER_START):
            continue
        frm, to, sd = date.fromisoformat(rep["period_from"]), date.fromisoformat(rep["period_to"]), date.fromisoformat(rep["submitted"])
        g = guardian_at(c, min(to, sd))
        parts = []
        grand_open = grand_close = 0.0
        for a in accounts:
            s = acct_summary(a, frm, to)
            grand_open += s["opening"]
            grand_close += s["closing"]
            inc = "\n".join(f"| {k} | {money(v)} |" for k, v in sorted(s["income"].items())) or "| – | – |"
            exp = "\n".join(f"| {k} | {money(-v)} |" for k, v in sorted(s["expenses"].items(), key=lambda x: x[1])) or "| – | – |"
            parts.append(f"""### {a['type']} – {a['bank']}, IBAN {a['iban']}

Opening balance {fdate(frm)}: **{money(s['opening'])}**

| Income by category | Amount |
|---|---|
{inc}
| **Total income** | **{money(sum(s['income'].values()))}** |

| Expenses by category | Amount |
|---|---|
{exp}
| **Total expenses** | **{money(-sum(s['expenses'].values()))}** |

Closing balance {fdate(to)}: **{money(s['closing'])}** ({s['count']} bookings; statements enclosed)""")
        other = [a for a in assets if not a["account_id"]]
        body = f"""Accounts for the period {fdate(frm)} – {fdate(to)} (§ 1865 BGB) for {ward_name(w)}.

{chr(10).join(parts)}

### Other assets

| Type | Description | Value |
|---|---|---|
{chr(10).join(f"| {a['type']} | {a['description']} | {money(a['value_current'])} |" for a in other) or '| – | – | – |'}

### Summary

| | Amount |
|---|---|
| Bank balances at start | {money(grand_open)} |
| Bank balances at end | {money(grand_close)} |
| Change | {money(grand_close - grand_open)} |

Internal transfers between the ward's own accounts appear on both accounts and cancel each other out. I confirm the correctness and completeness of these accounts."""
        name = f"06_{'final_accounts' if rep['type'].startswith('Final') else 'annual_accounts_' + str(frm.year)}.md"
        write_doc(f"{f}/{name}", letter(verein_lines(g), court_lines[:2], sd, gs["case_number"], rep["type"].split(" (")[0], body, signature(g)),
                  title=rep["type"], doc_type="Court report", d=sd, direction="outgoing", sender=sname(g), recipient=court["name"], **meta)

    # 10 benefit decisions (Bescheide)
    for b, frm, amt in ctx["benefit_decisions"]:
        bd = workday(frm - timedelta(days=r.randint(5, 25)))
        if bd < ctx["win"][0] - timedelta(days=40) or bd > TODAY:
            continue
        g = guardian_at(c, max(bd, c.start))
        prov = b["provider"]
        if "income" in b["type"].lower() and "SGB" in b["type"]:
            counted = eur(REGELSATZ + ctx["housing"] - amt)
            calc = f"""| Item | Monthly amount |
|---|---|
| Standard needs rate (Regelbedarf level 1) | {money(REGELSATZ)} |
| Housing and heating costs (Kosten der Unterkunft) | {money(ctx['housing'])} |
| **Total need** | **{money(REGELSATZ + ctx['housing'])}** |
| Income taken into account | {money(-counted)} |
| **Monthly entitlement** | **{money(amt)}** |"""
        elif amt:
            calc = f"Monthly amount: **{money(amt)}**."
        else:
            calc = ""
        body = f"""**Notice (Bescheid)** concerning {ward_name(w)}, born {fdate(w['birth_date'])}, represented by the guardian {sname(g)}.

We hereby grant: **{b['type']}**{' for the period ' + fdate(b['approved_from']) + ' – ' + fdate(b['approved_until']) if b['approved_until'] else ' from ' + fdate(b['approved_from'])}.

{calc}

{b['notes'].capitalize() + '.' if b['notes'] else ''} Payments are made to the account {fmt_short(ctx['giro']['iban'])}. You are obliged to report any changes in personal or financial circumstances immediately (§ 60 SGB I).

**Information on legal remedies:** An objection (Widerspruch) may be lodged within one month of notification with {prov}."""
        write_doc(f"{f}/10_notice_{fslug(b['type'].split(' (')[0])[:40]}_{bd}.md", letter([f"**{prov}**", f"File no. {b['file_number']}"], ["c/o " + sname(g), VEREIN["name"]] + ([VEREIN["branch"]["street"], VEREIN["branch"]["plz"] + " Bonn"] if g["office"] == "Bonn" else [VEREIN["hq"]["street"], VEREIN["hq"]["plz"] + " Köln"]),
                                                                                                        bd, b["file_number"], "Notice (Bescheid) – " + b["type"], body, "On behalf of the authority"),
                  title=f"Notice: {b['type']}", doc_type="Benefit notice", d=bd, direction="incoming", sender=prov, recipient=sname(g), **meta)
        if b["approved_until"] and b["approved_from"] > str(ctx["win"][0]) and chance(0.85):
            ad = workday(date.fromisoformat(b["approved_from"]) - timedelta(days=r.randint(30, 55)))
            if c.start <= ad < TODAY:
                ga = guardian_at(c, ad)
                write_doc(f"{f}/30_application_continued_{fslug(b['type'].split(' (')[0])[:30]}_{ad}.md",
                          letter(verein_lines(ga), [prov], ad, b["file_number"], f"Application for continued payment – {b['type'].split(' (')[0]}",
                                 f"""As guardian of {ward_name(w)} (court decision enclosed), I apply for continued payment of {b['type']} from {fdate(b['approved_from'])}.

There have been no changes in the personal circumstances. Enclosed: account statements of the last three months, current rent certificate, pension notice. Please send all correspondence to my office address.""", signature(ga)),
                          title=f"Application for continued payment: {b['type']}", doc_type="Application", d=ad, direction="outgoing", sender=sname(ga), recipient=prov, **meta)

    # 11 pension adjustment notices
    for lab, cp, base, k in ctx["incomes"]:
        if k != "pension":
            continue
        for d0, factor in PENSION_STEPS:
            nd = date(d0.year, 6, r.randint(3, 20))
            if not (ctx["win"][0] <= nd <= ctx["win"][1]):
                continue
            old, new = eur(base * pension_factor(d0 - timedelta(days=1))), eur(base * pension_factor(d0))
            write_doc(f"{f}/11_pension_adjustment_{d0.year}_{fslug(lab.split(' (')[0])}.md",
                      letter(["**Deutsche Rentenversicherung Rheinland**", "Königsallee 71 · 40215 Düsseldorf"], ward_lines(w), nd, w["pension_insurance_number"],
                             f"Pension adjustment as of {fdate(d0)} (Rentenanpassungsmitteilung)",
                             f"""Your {lab} will be adjusted as of {fdate(d0)} by {round((factor - 1) * 100, 2)} %.

| | Monthly payment |
|---|---|
| Previous amount | {money(old)} |
| New amount from {fdate(d0)} | {money(new)} |

The pension is paid at the end of the month for the following month. Please inform other benefit agencies (e.g. social welfare office) of this change.""", "Deutsche Rentenversicherung Rheinland"),
                      title=f"Pension adjustment {d0.year}", doc_type="Pension notice", d=nd, direction="incoming", sender=cp, recipient=ward_name(w), **meta)

    # 12 discharge letters
    for s in stays:
        if not s["discharge"]:
            continue
        dd = date.fromisoformat(s["discharge"])
        doc_ = f"Dr. med. {fake.first_name()} {fake.last_name()}"
        write_doc(f"{f}/12_discharge_letter_{fslug(s['clinic'])[:30]}_{dd}.md",
                  letter([f"**{s['clinic']}**", f"Department of {s['department']}"], [next(iter(ctx['doctors'].values()))["name"], f"cc: guardian {sname(guardian_at(c, dd))}"], dd,
                         f"Case {r.randint(10000000, 99999999)}", "Discharge letter (Entlassungsbericht)",
                         f"""We report on {ward_name(w)}, born {fdate(w['birth_date'])}, treated as an inpatient from {fdate(s['admission'])} to {fdate(s['discharge'])}.

**Reason for admission:** {s['reason']}. **Legal basis:** {s['legal_basis']}.

**Diagnoses:** {'; '.join(d['icd10'] + ' ' + d['description'] for d in diagnoses)}

**Course:** The patient was treated according to guidelines; the condition stabilised. The legal guardian was informed and consented to the treatment where required.

**Medication at discharge:** {', '.join(m['drug'] + ' ' + m['dose'] + ' ' + m['schedule'] for m in meds) or 'no regular medication'}

**Recommendation:** Follow-up with the GP within 1–2 weeks; continue current medication.""", f"{doc_}  \nSenior physician"),
                  title=f"Discharge letter {s['clinic']}", doc_type="Medical report", d=dd, direction="incoming", sender=s["clinic"], recipient="GP / guardian", **meta)
        adm = date.fromisoformat(s["admission"])
        g = guardian_at(c, adm)
        sd_name = f"{fake.first_name()} {fake.last_name()}"
        e1 = datetime.combine(adm + timedelta(days=1), datetime.min.time()).replace(hour=r.randint(8, 15), minute=r.randint(0, 59))
        subj = f"Admission of {w['first_name'][0]}. {w['last_name']} – {s['department']}"
        email(e1, f"{sd_name} <sozialdienst@{fslug(s['clinic']).lower()[:20]}.example>", f"{sname(g)} <{g['email']}>", subj,
              f"Dear {g['salutation'] if 'salutation' in g else ''}{sname(g)},\n\nwe would like to inform you that {ward_name(w)} (born {fdate(w['birth_date'])}) was admitted to our {s['department']} department on {fdate(adm)}.\nReason: {s['reason']}.\n{'The admission is based on ' + s['legal_basis'] + '.' if s['legal_basis'] != 'voluntary' else 'The admission is voluntary.'}\n\nPlease contact us regarding consent to treatment and discharge planning.\n\nKind regards\n{sd_name}\nHospital social services, {s['clinic']}", w["id"])
        email(e1 + timedelta(hours=r.randint(1, 26)), f"{sname(g)} <{g['email']}>", f"{sd_name} <sozialdienst@{fslug(s['clinic']).lower()[:20]}.example>", "Re: " + subj,
              f"Dear {sd_name},\n\nthank you for the information. I am the legal guardian with the scope '{gs['scope'][0]}'{' and health care' if 'G' in c.p['scope'] else ''}. Please send me the discharge letter and inform me before discharge so that I can organise {'the return to the care home' if c.res == 'home' else 'aftercare'}.\n\n{signature(g).replace('  ', '')}", w["id"])

    # 13 medication plan
    if meds:
        mp = workday(rdate(max(TODAY - timedelta(days=120), c.start), min(TODAY, ctx["win"][1])))
        rows = "\n".join(f"| {m['drug']} | {m['dose']} | {m['schedule']} | {ICD[m['indication_icd10']][0]} | {m['notes']} |" for m in meds)
        write_doc(f"{f}/13_medication_plan_{mp}.md", f"""# Federal standard medication plan (bundeseinheitlicher Medikationsplan)

**Patient:** {ward_name(w)}, born {fdate(w['birth_date'])}
**Issued by:** {next(iter(ctx['doctors'].values()))['name']} on {fdate(mp)}
**Administered by:** {meds[0]['administered_by']}

| Active ingredient | Strength | Morning-noon-evening | Reason | Notes |
|---|---|---|---|---|
{rows}""", title="Medication plan", doc_type="Medical document", d=mp, direction="incoming", sender=next(iter(ctx['doctors'].values()))["name"], **meta)

    # 14 court approvals
    for a in [x for x in DB["court_approvals"] if x["ward_id"] == w["id"]]:
        ad = date.fromisoformat(a["decided"])
        g = guardian_at(c, ad)
        write_doc(f"{f}/14_court_approval_{ad}_{a['id']}.md", letter(court_lines, ["To the guardian " + sname(g)], ad, gs["case_number"], "Decision (Beschluss) – court approval",
                                                                     f"""In the guardianship matter concerning {ward_name(w)}, the court grants the following: **{a['type']}**.

{'The approval is valid until ' + fdate(a['valid_until']) + '.' if a['valid_until'] else ''} The guardian must end the measure as soon as its conditions no longer exist and inform the court.

**Reasons:** Based on the medical statement and the personal hearing of the person concerned, the measure is necessary to avert a significant risk to health; less restrictive alternatives were examined and are not sufficient.""", gs["judge"]),
                  title=a["type"], doc_type="Court decision", d=ad, direction="incoming", sender=court["name"], **meta)

    # 15 service charge statements / contracts
    for year, (d_, amt) in ctx.get("service_charge", {}).items():
        sd = d_ - timedelta(days=r.randint(20, 40))
        write_doc(f"{f}/15_service_charge_statement_{year}.md", letter([f"**{ctx['landlord']}**"], ["c/o " + sname(guardian_at(c, sd)), VEREIN["name"]], sd,
                                                                         f"Flat {w['street']}", f"Service charge statement {year} (Betriebskostenabrechnung)",
                                                                         f"""Statement of operating costs for {year} for the flat of {ward_name(w)}, {w['street']}, {w['city']}.

| | Amount |
|---|---|
| Advance payments made | {money(eur(ctx['housing'] * 0.22 * 12))} |
| Actual costs (heating, water, waste, caretaker, insurance) | {money(eur(ctx['housing'] * 0.22 * 12 - amt))} |
| **{'Arrears to be paid' if amt < 0 else 'Credit in your favour'}** | **{money(abs(amt))}** |

{'Please transfer the amount within 30 days.' if amt < 0 else 'The credit will be transferred to your account.'}""", "Property management"),
                  title=f"Service charge statement {year}", doc_type="Invoice", d=sd, direction="incoming", sender=ctx["landlord"], **meta)
    if c.facility:
        cd2 = workday(rdate(max(c.start - timedelta(days=200), date(2015, 1, 1)), max(c.start, LEDGER_START)))
        write_doc(f"{f}/16_contract_{fslug(c.facility['name'])[:30]}.md", f"""# Residential and care contract (Wohn- und Betreuungsvertrag, WBVG) – summary

**Facility:** {c.facility['name']}, {c.facility['street']}, {c.facility['postcode']} {c.facility['city']}
**Resident:** {ward_name(w)}, represented by the guardian
**Contract date:** {fdate(cd2)} · **Moved in:** {fdate(w['registered_since'])}

- Single room with bathroom, furnished.
- {'Monthly own contribution (Eigenanteil) currently ' + money(ctx['eigenanteil']) + ', of which ' + money(ctx['heim_payment']) + ' is paid from the resident account' + (' and the rest by the social welfare office (Hilfe zur Pflege).' if ctx['hzp'] else '.') if c.res == 'home' else 'Monthly accommodation and living costs ' + money(ctx['housing']) + '; support services paid by the LVR.'}
- Personal allowance (Barbetrag) of {money(152.01)} per month is administered by the facility in a resident account (Verwahrgeld).
- Notice period for the resident: end of the month following receipt of notice; fee increases require 4 weeks' written notice with reasons (§ 9 WBVG).""",
                  title="Residential and care contract", doc_type="Contract", d=cd2, direction="incoming", sender=c.facility["name"], **meta)

    # 20 case notes
    notes = [f"# Case notes (Aktenvermerke) – {ward_name(w)}, {gs['case_number']}", ""]
    if len(c.assign) > 1:
        notes += [f"**{fdate(c.assign[1]['from'])} – handover.** Case taken over from {sname(g_first)} (leaving the association). Handover meeting held; open issues: "
                  + ("; ".join(t["title"] for t in DB["tasks"] if t["ward_id"] == w["id"])[:200] or "none") + ".", ""]
    for a in acts:
        notes.append(f"**{fdate(a['date'])} · {a['type']} · {a['duration_min']} min · {sname(staff_get(a['staff_id']))}** – {a['description']}" + (f" ({a['travel_km']} km)" if a["travel_km"] else ""))
    write_doc(f"{f}/20_case_notes.md", "\n\n".join(notes), title="Case notes", doc_type="Case notes", d=TODAY, direction="internal", sender=VEREIN["name"], **meta)

    # 31 debts: creditor letters and guardian replies
    for d in debts:
        since = max(date.fromisoformat(d["since"]), ctx["win"][0])
        if d["status"] == "Instalment plan":
            ld_ = workday(rdate(ctx["win"][0], min(ctx["win"][0] + timedelta(days=60), TODAY)))
            g = guardian_at(c, ld_)
            write_doc(f"{f}/31_instalment_agreement_{fslug(d['creditor'])[:25]}_{ld_}.md",
                      letter([f"**{d['creditor']}**"], ["c/o " + sname(g), VEREIN["name"]], ld_, d["file_reference"], "Confirmation of instalment agreement",
                             f"We confirm the instalment agreement for the open claim against {ward_name(w)} of {money(d['open_amount'])}: monthly instalments of {money(d['monthly_rate'])} on the 10th of each month. As long as the instalments are paid on time, we will refrain from further collection measures.", "Receivables management"),
                      title=f"Instalment agreement {d['creditor']}", doc_type="Creditor letter", d=ld_, direction="incoming", sender=d["creditor"], **meta)
        elif d["status"] in ("With debt collector", "Enforceable title", "Unclear – being checked"):
            ld_ = workday(rdate(max(since, TODAY - timedelta(days=150)), TODAY - timedelta(days=3)))
            g = guardian_at(c, ld_)
            final = d["status"] == "Enforceable title"
            write_doc(f"{f}/31_reminder_{fslug(d['creditor'])[:25]}_{ld_}.md",
                      letter([f"**{d['creditor']}**"], ward_lines(w), ld_, d["file_reference"], "Announcement of enforcement" if final else "Final reminder before court proceedings",
                             f"""Despite several reminders, the claim of {money(d['open_amount'])} ({d['kind'].lower()}) is still outstanding. Please pay the amount by {fdate(ld_ + timedelta(days=14))} or contact us to agree on instalments. {'Otherwise we will instruct a bailiff (Gerichtsvollzieher) on the basis of the enforceable title.' if final else 'Otherwise we will apply for a court order for payment (Mahnbescheid).'}""", "Collections department"),
                      title=f"Reminder {d['creditor']}", doc_type="Creditor letter", d=ld_, direction="incoming", sender=d["creditor"], **meta)
            if chance(0.7) and ld_ + timedelta(days=5) < TODAY:
                rd = workday(ld_ + timedelta(days=r.randint(2, 6)))
                write_doc(f"{f}/31_reply_{fslug(d['creditor'])[:25]}_{rd}.md",
                          letter(verein_lines(g), [d["creditor"]], rd, d["file_reference"], "Your claim – request for statement of account",
                                 f"""I am the legal guardian of {ward_name(w)} (copy of certificate enclosed). Please send me a full statement of the claim showing principal, interest and costs. My ward receives {('social benefits' if ctx['social_kind'] else 'a low income')} and has no seizable income (§ 850c ZPO). I will check whether an instalment plan or a referral to debt counselling is possible. Until then, I ask you to suspend collection measures.""", signature(g)),
                          title=f"Reply to {d['creditor']}", doc_type="Letter", d=rd, direction="outgoing", sender=sname(g), recipient=d["creditor"], **meta)

    # 32 court letters: annual report request, hearing on review
    for rep in find("Annual report"):
        if rep["period_from"].startswith("2025"):
            rd = workday(date(2026, 1, r.randint(8, 25)))
            if rd >= c.start:
                g = guardian_at(c, rd)
                write_doc(f"{f}/32_court_request_annual_report_2025.md", letter(court_lines, ["To the guardian " + sname(g)], rd, gs["case_number"], "Request for annual report and accounts 2025",
                                                                                 f"Please submit by {fdate(rep['due_date'])} the annual report on the personal circumstances of {ward_name(w)}{' and the annual accounts with account statements' if 'V' in c.p['scope'] else ''} for 2025. Please use the enclosed forms.", gs["rechtspfleger"]),
                          title="Court request: annual report 2025", doc_type="Court letter", d=rd, direction="incoming", sender=court["name"], **meta)
            if rep["status"] == "overdue":
                rm = workday(date.fromisoformat(rep["due_date"]) + timedelta(days=r.randint(21, 45)))
                if rm < TODAY:
                    g = guardian_at(c, rm)
                    write_doc(f"{f}/32_court_reminder_annual_report_2025.md", letter(court_lines, ["To the guardian " + sname(g)], rm, gs["case_number"], "Reminder – annual report 2025",
                                                                                      f"The annual report for 2025, due on {fdate(rep['due_date'])}, has not yet been received. Please submit it within two weeks. The court may impose a coercive fine (Zwangsgeld, § 35 FamFG) if the report is not submitted.", gs["rechtspfleger"]),
                              title="Court reminder: annual report 2025", doc_type="Court letter", d=rm, direction="incoming", sender=court["name"], **meta)
    if not c.end and date.fromisoformat(gs["review_due"]) < TODAY + timedelta(days=150):
        rd = workday(TODAY - timedelta(days=r.randint(5, 40)))
        g = staff_get(gs["current_guardian_id"])
        write_doc(f"{f}/32_court_review_of_guardianship.md", letter(court_lines, ["To the guardian " + sname(g)], rd, gs["case_number"], "Review of the guardianship",
                                                                     f"The period for reviewing the guardianship for {ward_name(w)} ends on {fdate(gs['review_due'])}. Please state by {fdate(rd + timedelta(days=21))} whether and to what extent the guardianship should continue. An expert has been instructed; the personal hearing will be scheduled separately.", gs["judge"]),
                  title="Court letter: review of guardianship", doc_type="Court letter", d=rd, direction="incoming", sender=court["name"], **meta)

    case_emails(c)


def fmt_short(iban: str) -> str:
    return f"{iban[:4]} **** **** {iban[-4:]}"


def initial_goals(c: Case) -> list[str]:
    ctx = c.ctx
    goals = []
    if ctx["social_kind"]:
        goals.append(f"Secure ongoing {ctx['social_kind'].split(' (')[0].lower()} and check entitlement to additional benefits.")
    if ctx["debts"]:
        goals.append("Obtain an overview of debts, stop further enforcement, agree on instalments or refer to debt counselling.")
    if c.res in ("homeless",):
        goals.append("Find permanent housing together with the municipal housing service.")
    if c.ward["pflegegrad"] >= 2:
        goals.append("Ensure adequate care and check whether the care level is still appropriate.")
    if c.p["psych"]:
        goals.append("Stabilise treatment in cooperation with the treating psychiatrist and the social psychiatric service.")
    goals.append(f"Respect the ward's wish: {c.ward['wishes'].lower()}")
    return goals


def case_emails(c: Case) -> None:
    w, ctx = c.ward, c.ctx
    win_start, win_end = ctx["win"]
    g_now = staff_get(c.gs["current_guardian_id"])
    rel = ctx.get("relative")
    if rel and chance(0.35):
        d = datetime.combine(workday(rdate(win_start, win_end)), datetime.min.time()).replace(hour=r.randint(7, 21), minute=r.randint(0, 59))
        g = guardian_at(c, d.date())
        addr = f"{rel['name'].split()[0].lower()}.{rel['name'].split()[-1].lower()}@example.org"
        q = r.choice([("Christmas visit", f"I would like to take {w['first_name']} to our home for Christmas. Is that possible, and can the travel costs be paid from {'his' if w['gender'] == 'male' else 'her'} account?"),
                      ("Question about the care home bill", f"I saw that the home fee for {w['first_name']} went up. Who checks this?"),
                      ("Birthday", f"{w['first_name']} has a birthday soon. Could you release EUR 50 for a small party?"),
                      ("Worried", f"When I visited {w['first_name']} last week {'he' if w['gender'] == 'male' else 'she'} seemed confused and had lost weight. Has a doctor seen {'him' if w['gender'] == 'male' else 'her'}?")])
        e = email(d, f"{rel['name']} <{addr}>", f"{sname(g)} <{g['email']}>", q[0], f"Hello {sname(g)},\n\n{q[1]}\n\nBest regards\n{rel['name']} ({rel['relation'].lower()} of {w['first_name']})", w["id"])
        email(d + timedelta(hours=r.randint(2, 50)), f"{sname(g)} <{g['email']}>", f"{rel['name']} <{addr}>", "Re: " + q[0],
              f"Dear {rel['name']},\n\nthank you for your message. I will discuss this with {w['first_name']} at my next visit and get back to you. Please note that I can only share details with {w['first_name']}'s consent.\n\n{signature(g).replace('  ', '')}", w["id"])
    if ctx["social_kind"] and "Bürgergeld" in ctx["social_kind"] and ctx.get("caseworker") and chance(0.45):
        d = datetime.combine(workday(rdate(max(win_start, TODAY - timedelta(days=200)), TODAY - timedelta(days=2))), datetime.min.time()).replace(hour=r.randint(8, 15))
        g = guardian_at(c, d.date())
        cw = ctx["caseworker"]
        jc = by_name(ctx["social_payer"])
        email(d, f"{cw} <{cw.split()[0][0].lower()}.{cw.split()[-1].lower()}@{jc['email'].split('@')[1]}>", f"{sname(g)} <{g['email']}>", f"Missing documents – {w['last_name']}, {w['first_name']}",
              f"Dear {sname(g)},\n\nfor the continued payment of citizen's income for {ward_name(w)} we still need the complete account statements for the last three months and the current rent certificate.\nPlease send them by {fdate(d.date() + timedelta(days=14))}. Otherwise payments may be refused under § 66 SGB I.\n\nKind regards\n{cw}\n{jc['name']}", w["id"])
        if chance(0.8):
            email(d + timedelta(days=r.randint(1, 6)), f"{sname(g)} <{g['email']}>", f"{cw} <{cw.split()[0][0].lower()}.{cw.split()[-1].lower()}@{jc['email'].split('@')[1]}>", f"Re: Missing documents – {w['last_name']}, {w['first_name']}",
                  f"Dear {cw},\n\nplease find attached the account statements and the rent certificate for {ward_name(w)}.\n\n{signature(g).replace('  ', '')}", w["id"])
    if c.res == "home" and not c.end and chance(0.3):
        d = datetime.combine(workday(rdate(max(win_start, TODAY - timedelta(days=300)), TODAY - timedelta(days=2))), datetime.min.time()).replace(hour=r.randint(6, 20))
        g = guardian_at(c, d.date())
        nurse = f"{fake.first_name()} {fake.last_name()}"
        email(d, f"{nurse} <wohnbereich@{fslug(c.facility['name']).lower()[:20]}.example>", f"{sname(g)} <{g['email']}>", f"Fall of {w['salutation']} {w['last_name']}",
              f"Dear {sname(g)},\n\n{w['salutation']} {w['last_name']} fell in {'his' if w['gender'] == 'male' else 'her'} room this morning. The GP examined {'him' if w['gender'] == 'male' else 'her'}; no fracture, a bruise on the hip. We recommend a sensor mat at night. Do you agree?\n\nKind regards\n{nurse}\nNursing team, {c.facility['name']}", w["id"])
        email(d + timedelta(hours=r.randint(1, 30)), f"{sname(g)} <{g['email']}>", f"{nurse} <wohnbereich@{fslug(c.facility['name']).lower()[:20]}.example>", f"Re: Fall of {w['salutation']} {w['last_name']}",
              f"Dear {nurse},\n\nthank you. A sensor mat without bed rails does not require court approval as long as it only alerts staff. I agree. Please document the falls; if bed rails become necessary, I will apply for approval under § 1831 Abs. 4 BGB.\n\n{signature(g).replace('  ', '')}", w["id"])
    if "returned_debit" in ctx.get("anomalies", []):
        t = next(t for t in DB["transactions"] if t["ward_id"] == w["id"] and t["anomaly"] == "returned_debit" and t["type"] == "Returned direct debit")
        fc = staff_by_role("finance_clerk")[0]
        d = datetime.combine(date.fromisoformat(t["date"]) + timedelta(days=1), datetime.min.time()).replace(hour=9, minute=r.randint(0, 59))
        g = guardian_at(c, d.date())
        email(d, f"{sname(fc)} <{fc['email']}>", f"{sname(g)} <{g['email']}>", f"Returned direct debit – {w['last_name']}",
              f"Hi {g['first_name']},\n\nthe direct debit '{t['purpose'].removeprefix('Returned direct debit: ')}' from {t['counterparty']} was returned on {fdate(t['date'])} ({money(abs(t['amount']))}) and the bank charged a fee of EUR 3.50. Can you check whether the creditor needs to be paid manually?\n\nThanks\n{fc['first_name']}", w["id"])
    if len(c.assign) > 1 and chance(0.25):
        old, new = staff_get(c.assign[0]["staff_id"]), staff_get(c.assign[1]["staff_id"])
        d = datetime(2025, 9, r.randint(8, 26), r.randint(9, 17), r.randint(0, 59))
        email(d, f"{sname(old)} <{old['email']}>", f"{sname(new)} <{new['email']}>", f"Handover {w['last_name']}, {w['first_name']} ({c.gs['case_number']})",
              f"Hi {new['first_name']},\n\nhere are the most important points for {ward_name(w)}:\n- Lives in: {w['residence_type'].lower()}\n- {w['communication_notes']}\n- Wish: {w['wishes']}\n- Income: {', '.join(x[0].split(' (')[0] for x in ctx['incomes']) or 'none'}\n- Debts: {len(ctx['debts'])}\n\nThe file in CuraDesk is up to date. Good luck!\n{old['first_name']}", w["id"])


# ----------------------------------------------------------------------------- internal e-mails not tied to a single case
def internal_emails() -> None:
    tl = staff_by_role("team_lead")[0]
    md = staff_by_role("managing_director")[0]
    for rep in DB["court_reports"]:
        if rep["status"] == "overdue" and rep["type"].startswith("Annual report"):
            g = staff_get(rep["prepared_by"])
            if g["end_date"]:
                continue
            w = next(x for x in DB["wards"] if x["id"] == rep["ward_id"])
            d = datetime.combine(workday(date.fromisoformat(rep["due_date"]) + timedelta(days=r.randint(7, 20))), datetime.min.time()).replace(hour=8, minute=r.randint(5, 55))
            if d.date() < TODAY:
                email(d, f"{sname(tl)} <{tl['email']}>", f"{sname(g)} <{g['email']}>", f"Overdue annual report {w['last_name']}",
                      f"Hi {g['first_name']},\n\nCuraDesk shows the annual report {rep['period_from'][:4]} for {ward_name(w)} as overdue since {fdate(rep['due_date'])}. Can you submit it this week or let me know if you need support?\n\nThanks\n{tl['first_name']}", w["id"])
    dep, succ = departed_guardian(), successor_guardian()
    email(datetime(2025, 6, 2, 10, 14), f"{sname(md)} <{md['email']}>", "team@rhein-hilfe.example", f"Staff news: {dep['first_name']} is leaving us",
          f"Dear all,\n\n{sname(dep)} has resigned to take up a position with the city administration; {dep['first_name']}'s last working day will be {fdate(dep['end_date'])}.\nWe have started recruiting and hope to fill the position by September so that there is a handover period.\n\nBest regards\n{md['first_name']}")
    email(datetime(2025, 8, 18, 9, 2), f"{sname(md)} <{md['email']}>", "team@rhein-hilfe.example", f"Welcome {succ['first_name']} {succ['last_name']}",
          f"Dear all,\n\nI am pleased to announce that {sname(succ)} ({succ['qualification']}) will join us on {fdate(succ['start_date'])} as association guardian and will take over {dep['first_name']}'s cases after the court has changed the appointments.\n\nBest regards\n{md['first_name']}")
    for a in DB["absences"]:
        s = staff_get(a["staff_id"])
        if a["type"] != "Annual leave" or s["role"] not in ("guardian", "team_lead") or not chance(0.5):
            continue
        dep_ = staff_get(a["deputy_staff_id"])
        d = datetime.combine(workday(date.fromisoformat(a["from"]) - timedelta(days=r.randint(1, 4))), datetime.min.time()).replace(hour=16, minute=r.randint(0, 59))
        if d.date() >= TODAY:
            continue
        mine = [g for g in DB["guardianships"] if g["current_guardian_id"] == s["id"] and g["status"] == "active"]
        urgent = r.sample(mine, min(3, len(mine)))
        lines = []
        for g_ in urgent:
            w = next(x for x in DB["wards"] if x["id"] == g_["ward_id"])
            lines.append(f"- {ward_name(w)} ({g_['case_number']}): {r.choice(['weekly allowance is on standing order, nothing to do', 'waiting for decision of the Jobcenter', 'care home may call about fee increase', 'hospital discharge possible, please organise aftercare', 'court hearing scheduled – no action needed'])}")
        email(d, f"{sname(s)} <{s['email']}>", f"{sname(dep_)} <{dep_['email']}>", f"Deputy cover {fdate(a['from'])} – {fdate(a['to'])}",
              f"Hi {dep_['first_name']},\n\nthank you for covering for me while I am on leave ({fdate(a['from'])} – {fdate(a['to'])}). Things to watch:\n" + "\n".join(lines) + f"\n\nEverything else is documented in CuraDesk.\n{s['first_name']}")
