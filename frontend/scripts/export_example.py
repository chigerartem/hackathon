"""Builds src/data/example-caseload.json: 15 wards of one guardian from the synthetic dataset,
with their documents (text), open dates and e-mails, linked to each other.

    python3 frontend/scripts/export_example.py
"""
import email
import json
import re
import sqlite3
from email import policy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "output"
DB = OUT_DIR / "structured" / "rhein_hilfe.sqlite"
DEST = ROOT / "frontend" / "src" / "data" / "example-caseload.json"
TODAY = "2026-12-02"
N_WARDS, MAX_DOCS, MAX_EVENTS = 15, 14, 9

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
q = lambda sql, *a: [dict(r) for r in con.execute(sql, a)]

TYPE = {"Court decision": "court_decision", "Court letter": "court_letter", "Certificate": "court_letter", "Benefit notice": "benefit_notice",
        "Pension notice": "pension_notice", "Medical report": "medical_report", "Medical document": "medical_report",
        "Registration certificate": "registration_certificate", "Court report": "report_to_court", "Application": "application",
        "Creditor letter": "reminder_or_collection", "Letter": "other", "Invoice": "invoice", "Contract": "contract", "Case notes": "case_notes"}


def body_and_summary(path: str) -> tuple[str, str]:
    text = (OUT_DIR / path).read_text(encoding="utf-8")
    after = text.split("\n## ", 1)[1].split("\n", 1)[1] if "\n## " in text else text
    paras = [p.strip() for p in after.split("\n\n") if p.strip() and not p.strip().startswith(("|", "#", "**Reasons", "Kind regards"))]
    summary = re.sub(r"\*\*|\s+", " ", " ".join(paras[:2])).strip()
    if len(summary) > 340:
        summary = summary[:340].rsplit(" ", 1)[0] + "…"
    return text, summary


guardian = q("""select s.* from staff s join guardianships g on g.current_guardian_id = s.id
                where g.status = 'active' and s.role = 'guardian' group by s.id order by count(*) desc limit 1""")[0]
gss = q("""select g.*, w.*, g.id gs_id, c.name court_name from guardianships g join wards w on w.id = g.ward_id join courts c on c.id = g.court_id
           where g.current_guardian_id = ? and g.status = 'active' order by g.start_date""", guardian["id"])
# prefer wards with something going on (open tasks, letters), but keep a mix of profiles
gss.sort(key=lambda g: -len(q("select 1 from tasks where ward_id = ? and status = 'open' and due_date < '2027-03-01'", g["ward_id"])))
picked, seen = [], {}
for g in gss:
    if seen.get(g["profile"], 0) < 4:
        picked.append(g)
        seen[g["profile"]] = seen.get(g["profile"], 0) + 1
    if len(picked) == N_WARDS:
        break

wards = []
for g in picked:
    wid = g["ward_id"]
    docs = q("""select * from documents where ward_id = ? and doc_type not in ('Cover sheet') order by date desc""", wid)
    docs = [d for d in docs if d["doc_type"] != "Case notes"][:MAX_DOCS]
    out_docs = []
    for d in docs:
        text, summary = body_and_summary(d["path"])
        recent = d["date"] >= "2026-08-01"
        out_docs.append({
            "key": d["id"], "title": d["title"], "doc_type": TYPE.get(d["doc_type"], "other"), "sender": d["sender"], "document_date": d["date"],
            "file_name": Path(d["path"]).name, "summary": summary, "full_text": text,
            "action_required": d["direction"] == "incoming" and recent and d["doc_type"] in ("Court letter", "Creditor letter", "Benefit notice"),
            "urgency": "high" if d["doc_type"] == "Creditor letter" and recent else "medium" if recent else "low",
        })

    def link(title: str) -> str | None:
        t = title.lower()
        for d in out_docs:
            dt = d["title"].lower()
            if ("annual report" in t and "annual report" in dt and "court" in dt) or ("review" in t and "review" in dt) \
               or ("claim of" in t and d["sender"] and d["sender"].lower() in t) or ("renewal" in t and dt.startswith("notice") and t.split(": ", 1)[-1].lower()[:20] in dt):
                return d["key"]
        return None

    events = []
    for t in q("select * from tasks where ward_id = ? and status = 'open' and due_date >= '2026-06-01' order by due_date limit ?", wid, MAX_EVENTS):
        events.append({"title": t["title"].replace("OVERDUE: ", ""), "due_date": t["due_date"], "kind": "renewal" if t["category"] == "Benefits" else "deadline",
                       "description": f"{t['category']} · priority {t['priority']}", "is_hard_deadline": t["category"] in ("Court", "Benefits"), "doc_key": link(t["title"])})
    for a in q("select * from appointments where ward_id = ? and status = 'planned' order by date limit 4", wid):
        kind = "hearing" if "court" in a["type"].lower() else "appointment"
        events.append({"title": a["type"], "due_date": a["date"], "due_time": a["time"], "kind": kind, "description": a["location"], "is_hard_deadline": kind == "hearing", "doc_key": None})

    mails = []
    for e in q("select * from emails where ward_id = ? order by datetime", wid):
        msg = email.message_from_bytes((OUT_DIR / e["file"]).read_bytes(), policy=policy.default)
        mails.append({"from": e["from"], "to": e["to"], "subject": e["subject"], "sent_at": e["datetime"],
                      "direction": "out" if "rhein-hilfe.example" in e["from"] else "in", "body": msg.get_body(("plain",)).get_content().strip()})

    contacts = [{"role": c["role"], "name": c["name"], "relation": c["relation"] or None, "phone": c["phone"] or None, "email": c["email"] or None,
                 "emergency": bool(c["emergency_contact"]), "notes": c["notes"] or None}
                for c in q("select * from contacts where ward_id = ? order by role = 'Relative' desc, emergency_contact desc, role", wid)]
    profile = {
        "diagnoses": [{"icd10": d["icd10"], "description": d["description"], "kind": d["kind"], "since": d["since"]}
                      for d in q("select * from diagnoses where ward_id = ? order by kind, since", wid)],
        "medications": [{"drug": m["drug"], "dose": m["dose"], "schedule": m["schedule"], "prescribed_by": m["prescribed_by"]}
                        for m in q("select * from medications where ward_id = ?", wid)],
        "benefits": [{"type": b["type"], "provider": b["provider"], "amount_monthly": b["amount_monthly"], "approved_until": b["approved_until"] or None, "status": b["status"]}
                     for b in q("select * from benefits where ward_id = ? and status not like 'ended%'", wid)],
        "debts": [{"creditor": d["creditor"], "kind": d["kind"], "open_amount": d["open_amount"], "monthly_rate": d["monthly_rate"], "status": d["status"]}
                  for d in q("select * from debts where ward_id = ? and open_amount > 0", wid)],
        "accounts": [{"type": a["type"], "bank": a["bank"], "balance": a["balance"], "balance_date": a["balance_date"]}
                     for a in q("select * from accounts where ward_id = ? and (closed is null or closed = '')", wid)],
    }
    wards.append({
        "gender": g["gender"], "marital_status": g["marital_status"], "nationality": g["nationality"],
        "languages": [l.strip() for l in (g["languages"] or "").split(",") if l.strip()], "religion": g["religion"] or None,
        "place_of_birth": g["place_of_birth"], "care_level": g["pflegegrad"], "disability_degree": g["gdb"] or None,
        "aids": json.loads(g["aids"] or "[]"), "id_card_valid_until": g["id_card_valid_until"] or None,
        "communication_notes": g["communication_notes"], "wishes": g["wishes"], "contacts": contacts, "profile": profile,
        "first_name": g["first_name"], "last_name": g["last_name"], "birth_date": g["birth_date"],
        "address": f"{g['street']}, {g['postcode']} {g['city']}", "residence": g["residence_type"], "phone": g["phone"] or None,
        "health_insurance": g["health_insurance"], "court": g["court_name"], "case_number": g["case_number"],
        "guardianship_since": g["start_date"], "review_due": g["review_due"], "scope": json.loads(g["scope"]),
        "notes": f"{g['communication_notes']}\nWishes: {g['wishes']}", "documents": out_docs, "events": events, "emails": mails,
    })

DEST.parent.mkdir(parents=True, exist_ok=True)
DEST.write_text(json.dumps({"guardian": f"{guardian['first_name']} {guardian['last_name']}", "wards": wards}, ensure_ascii=False), encoding="utf-8")
print(f"{len(wards)} wards, {sum(len(w['documents']) for w in wards)} documents, {sum(len(w['events']) for w in wards)} dates, "
      f"{sum(len(w['emails']) for w in wards)} e-mails, {sum(1 for w in wards for e in w['events'] if e['doc_key'])} linked -> {DEST} ({DEST.stat().st_size // 1024} KB)")
