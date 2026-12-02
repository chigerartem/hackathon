"""Writers: structured (SQLite/CSV), semi-structured (JSON, CAMT.053 XML, EML, ICS)."""
from __future__ import annotations

import csv
import json
import sqlite3
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from pathlib import Path
from xml.sax.saxutils import escape

from common import DB, TODAY, add, add_months, fslug, month_end, nid, r
from organization import VEREIN, sname

SKIP = {"_cp_iban"}


# ----------------------------------------------------------------------------- structured
def write_structured(out: Path) -> dict:
    d = out / "structured"
    (d / "csv").mkdir(parents=True, exist_ok=True)
    db_path = d / "rhein_hilfe.sqlite"
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    counts = {}
    for name, rows in DB.items():
        if name in SKIP or not rows:
            continue
        cols = list(dict.fromkeys(k for row in rows for k in row))
        counts[name] = len(rows)
        with open(d / "csv" / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, cols)
            w.writeheader()
            for row in rows:
                w.writerow({k: ("; ".join(map(str, v)) if isinstance(v, list) else v) for k, v in row.items()})

        def sqltype(c):
            v = next((row.get(c) for row in rows if row.get(c) not in (None, "")), "")
            return "INTEGER" if isinstance(v, (bool, int)) else "REAL" if isinstance(v, float) else "TEXT"
        pk = "id" in cols
        db.execute(f'CREATE TABLE "{name}" ({", ".join(f'"{c}" {sqltype(c)}' + (" PRIMARY KEY" if c == "id" and pk else "") for c in cols)})')
        db.executemany(f'INSERT INTO "{name}" VALUES ({", ".join("?" for _ in cols)})',
                       [[json.dumps(row.get(c), ensure_ascii=False) if isinstance(row.get(c), (list, dict)) else row.get(c) for c in cols] for row in rows])
    db.commit()
    db.close()
    return counts


# ----------------------------------------------------------------------------- semi-structured: JSON
def write_case_json(out: Path, cases) -> None:
    d = out / "semi_structured" / "case_records"
    d.mkdir(parents=True, exist_ok=True)
    by_ward = {}
    for t in ["accounts", "assets", "benefits", "debts", "diagnoses", "medications", "hospital_stays", "court_approvals", "court_reports",
              "contacts", "appointments", "tasks", "vbvg_invoices"]:
        for row in DB[t]:
            by_ward.setdefault(row["ward_id"], {}).setdefault(t, []).append({k: v for k, v in row.items() if k != "ward_id"})
    for c in cases:
        w, gs = c.ward, c.gs
        rec = {
            "record_type": "guardianship_case", "schema_version": "1.2", "exported_from": VEREIN["case_management_software"], "exported_at": f"{TODAY}T07:30:00+01:00",
            "ward": w, "guardianship": {**gs, "assignments": [a for a in DB["guardianship_assignments"] if a["guardianship_id"] == gs["id"]]},
            **by_ward.get(w["id"], {}),
            "activity_summary": {"count": sum(1 for a in DB["activities"] if a["ward_id"] == w["id"]),
                                 "home_visits": sum(1 for a in DB["activities"] if a["ward_id"] == w["id"] and a["type"] == "Home visit")},
        }
        (d / f"{gs['case_number'].replace(' ', '_').replace('/', '-')}_{w['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")


def write_org_json(out: Path) -> None:
    d = out / "semi_structured" / "organisation"
    d.mkdir(parents=True, exist_ok=True)
    staff = DB["staff"]

    def node(s):
        kids = [x for x in staff if x["reports_to"] == s["id"] and not x["end_date"]]
        return {"id": s["id"], "name": sname(s), "title": s["job_title"], "office": s["office"], "fte": s["fte"],
                "active_cases": sum(1 for g in DB["guardianships"] if g["current_guardian_id"] == s["id"] and g["status"] == "active"),
                "reports": [node(k) for k in kids]}

    md = next(s for s in staff if s["role"] == "managing_director")
    chart = {"organisation": VEREIN["name"], "as_of": str(TODAY),
             "board": [{"name": f"{b['first_name']} {b['last_name']}", "role": b["role"], "term_ends": b["term_ends"]} for b in DB["board"]],
             "management": node(md)}
    (d / "org_chart.json").write_text(json.dumps(chart, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "association.json").write_text(json.dumps(VEREIN, ensure_ascii=False, indent=2), encoding="utf-8")


# ----------------------------------------------------------------------------- CAMT.053 bank statements
def camt(acct: dict, bank_bic: str, y: int, m: int, txs: list[dict], opening: float) -> str:
    closing = opening + sum(t["amount"] for t in txs)
    msg = f"STMT{y}{m:02d}{acct['iban'][-6:]}"

    def bal(code, amt, d):
        return (f"      <Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy=\"EUR\">{abs(amt):.2f}</Amt>"
                f"<CdtDbtInd>{'CRDT' if amt >= 0 else 'DBIT'}</CdtDbtInd><Dt><Dt>{d}</Dt></Dt></Bal>\n")

    entries = []
    for t in txs:
        cd = "CRDT" if t["amount"] >= 0 else "DBIT"
        party = "Dbtr" if cd == "CRDT" else "Cdtr"
        acct_tag = f"<{party}Acct><Id><IBAN>{t['counterparty_iban']}</IBAN></Id></{party}Acct>" if t.get("counterparty_iban") else ""
        entries.append(
            f"      <Ntry><NtryRef>{t['id']}</NtryRef><Amt Ccy=\"EUR\">{abs(t['amount']):.2f}</Amt><CdtDbtInd>{cd}</CdtDbtInd><Sts><Cd>BOOK</Cd></Sts>"
            f"<BookgDt><Dt>{t['date']}</Dt></BookgDt><ValDt><Dt>{t['date']}</Dt></ValDt>"
            f"<BkTxCd><Prtry><Cd>{escape(t['type'])}</Cd></Prtry></BkTxCd>"
            f"<NtryDtls><TxDtls><RltdPties><{party}><Nm>{escape(t['counterparty'] or '')}</Nm></{party}>{acct_tag}</RltdPties>"
            f"<RmtInf><Ustrd>{escape(t['purpose'] or '')}</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>\n")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            "<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:camt.053.001.08\">\n <BkToCstmrStmt>\n"
            f"  <GrpHdr><MsgId>{msg}</MsgId><CreDtTm>{month_end(y, m) + timedelta(days=1)}T06:00:00</CreDtTm></GrpHdr>\n"
            f"  <Stmt>\n   <Id>{msg}</Id><ElctrncSeqNb>{m}</ElctrncSeqNb><CreDtTm>{month_end(y, m) + timedelta(days=1)}T06:00:00</CreDtTm>\n"
            f"   <FrToDt><FrDtTm>{y}-{m:02d}-01T00:00:00</FrDtTm><ToDtTm>{month_end(y, m)}T23:59:59</ToDtTm></FrToDt>\n"
            f"   <Acct><Id><IBAN>{acct['iban']}</IBAN></Id><Ccy>EUR</Ccy><Ownr><Nm>{escape(acct['holder'])}</Nm></Ownr>"
            f"<Svcr><FinInstnId><BICFI>{bank_bic}</BICFI><Nm>{escape(acct['bank'])}</Nm></FinInstnId></Svcr></Acct>\n"
            + bal("OPBD", opening, f"{y}-{m:02d}-01") + bal("CLBD", closing, month_end(y, m)) + "".join(entries) + "  </Stmt>\n </BkToCstmrStmt>\n</Document>\n")


def write_camt(out: Path, months: int = 6) -> int:
    d = out / "semi_structured" / "bank_statements"
    by_acct = {}
    for t in DB["transactions"]:
        by_acct.setdefault(t["account_id"], []).append(t)
    first = add_months(date(TODAY.year, TODAY.month, 1), -months)
    n = 0
    for a in DB["accounts"]:
        if not a["type"].startswith("Current account"):
            continue
        txs = by_acct.get(a["id"], [])
        bal = a["opening_balance"]
        ym = first
        prior = [t for t in txs if t["date"] < str(ym)]
        if prior:
            bal = prior[-1]["balance_after"]
        while ym < date(TODAY.year, TODAY.month, 1):
            mt = [t for t in txs if t["date"][:7] == f"{ym.year}-{ym.month:02d}"]
            if mt or (a["opening_balance_date"] <= str(month_end(ym.year, ym.month)) and (not a["closed"] or a["closed"] >= str(ym))):
                p = d / a["iban"]
                p.mkdir(parents=True, exist_ok=True)
                (p / f"{ym.year}-{ym.month:02d}_camt053.xml").write_text(camt(a, a["bic"], ym.year, ym.month, mt, bal), encoding="utf-8")
                n += 1
                if mt:
                    bal = mt[-1]["balance_after"]
            ym = add_months(ym, 1)
    # association's own account, last 2 months
    acct = {"iban": VEREIN["iban"], "holder": VEREIN["name"], "bank": VEREIN["bank"]}
    for ym in [add_months(date(TODAY.year, TODAY.month, 1), -k) for k in (2, 1)]:
        rows = [x for x in DB["ledger"] if x["date"][:7] == f"{ym.year}-{ym.month:02d}"]
        prior = [x for x in DB["ledger"] if x["date"] < str(ym)]
        opening = prior[-1]["bank_balance_after"] if prior else 0
        txs = [{"id": x["id"], "date": x["date"], "amount": x["amount"], "counterparty": x["counterparty"], "counterparty_iban": "",
                "purpose": x["description"], "type": "Credit transfer" if x["amount"] > 0 else "Debit"} for x in rows]
        p = d / VEREIN["iban"]
        p.mkdir(parents=True, exist_ok=True)
        (p / f"{ym.year}-{ym.month:02d}_camt053.xml").write_text(camt(acct, VEREIN["bic"], ym.year, ym.month, txs, opening), encoding="utf-8")
        n += 1
    return n


# ----------------------------------------------------------------------------- emails
EMAILS: list[dict] = []


def email(d: datetime, frm: str, to: str, subject: str, body: str, ward_id: str = "", cc: str = "", thread: str = "", folder: str = "") -> dict:
    e = {"id": nid("MAIL", 5), "datetime": d, "from": frm, "to": to, "cc": cc, "subject": subject, "body": body, "ward_id": ward_id,
         "thread": thread or subject.removeprefix("Re: "), "folder": folder}
    EMAILS.append(e)
    return e


def write_emails(out: Path) -> None:
    d = out / "semi_structured" / "mailbox"
    d.mkdir(parents=True, exist_ok=True)
    msgids = {}
    for e in sorted(EMAILS, key=lambda x: x["datetime"]):
        m = EmailMessage()
        m["Message-ID"] = make_msgid(domain="rhein-hilfe.example")
        m["Date"] = format_datetime(e["datetime"])
        m["From"] = e["from"]
        m["To"] = e["to"]
        if e["cc"]:
            m["Cc"] = e["cc"]
        m["Subject"] = e["subject"]
        if e["thread"] in msgids:
            m["In-Reply-To"] = msgids[e["thread"]]
            m["References"] = msgids[e["thread"]]
        else:
            msgids[e["thread"]] = m["Message-ID"]
        if e["ward_id"]:
            m["X-RheinHilfe-Ward"] = e["ward_id"]
        m.set_content(e["body"])
        name = f"{e['datetime']:%Y-%m-%d_%H%M}_{e['id']}_{fslug(e['subject'])[:60]}.eml"
        (d / name).write_bytes(bytes(m))
        add("emails", {"id": e["id"], "datetime": e["datetime"].isoformat(), "from": e["from"], "to": e["to"], "cc": e["cc"],
                       "subject": e["subject"], "ward_id": e["ward_id"], "thread": e["thread"], "file": f"semi_structured/mailbox/{name}"})


# ----------------------------------------------------------------------------- calendars
def write_ics(out: Path) -> None:
    d = out / "semi_structured" / "calendars"
    d.mkdir(parents=True, exist_ok=True)
    from organization import meeting_dates
    md = meeting_dates()
    for s in DB["staff"]:
        if s["end_date"]:
            continue
        ev = []
        for a in DB["appointments"]:
            if a["staff_id"] == s["id"] and a["guardian_attends"]:
                ward = next(w for w in DB["wards"] if w["id"] == a["ward_id"])
                ev.append((a["date"], a["time"], 60, f"{a['type']} – {ward['first_name'][0]}. {ward['last_name']}", a["location"], a["id"], a["status"]))
        for t in md["team"]:
            ev.append((str(t), "09:30", 120, "Team meeting", VEREIN["hq"]["label"], f"TEAM-{t}", "done"))
        for e in DB["events"]:
            if e["speaker_staff_id"] == s["id"]:
                ev.append((e["date"], e["start_time"], 120, e["title"][:70], e["venue"], e["id"], e["status"]))
        for a in DB["absences"]:
            if a["staff_id"] == s["id"]:
                ev.append((a["from"], None, (date.fromisoformat(a["to"]) - date.fromisoformat(a["from"])).days + 1, a["type"], "", a["id"], "done"))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Rhein-Hilfe//CuraDesk 5//EN", f"X-WR-CALNAME:{sname(s)}", "X-WR-TIMEZONE:Europe/Berlin"]
        for day, time_, dur, title, loc, uid, st in sorted(ev, key=lambda e: (e[0], e[1] or "")):
            lines.append("BEGIN:VEVENT")
            lines.append(f"UID:{uid}@rhein-hilfe.example")
            if time_:
                start = datetime.fromisoformat(f"{day}T{time_}")
                lines += [f"DTSTART;TZID=Europe/Berlin:{start:%Y%m%dT%H%M%S}", f"DTEND;TZID=Europe/Berlin:{start + timedelta(minutes=dur):%Y%m%dT%H%M%S}"]
            else:
                lines += [f"DTSTART;VALUE=DATE:{day.replace('-', '')}", f"DTEND;VALUE=DATE:{(date.fromisoformat(day) + timedelta(days=dur)):%Y%m%d}"]
            lines += [f"SUMMARY:{title}", f"LOCATION:{loc}", f"STATUS:{'CANCELLED' if st == 'cancelled' else 'CONFIRMED'}", "END:VEVENT"]
        lines.append("END:VCALENDAR")
        (d / f"{s['id']}_{fslug(sname(s))}.ics").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
