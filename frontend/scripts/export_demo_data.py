"""Export the demo staff accounts and their caseload snapshot from the dataset into the frontend.

    python3 frontend/scripts/export_demo_data.py
"""
import json
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "output" / "structured" / "rhein_hilfe.sqlite"
OUT = ROOT / "frontend" / "src" / "data" / "demo.json"
TODAY = "2026-12-02"

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
q = lambda sql, *a: [dict(r) for r in con.execute(sql, a)]

assoc = q("select name, short_name, hq, branch, phone, email from association")[0]
staff = q("select * from staff where end_date = '' or end_date is null order by role, last_name")
out = []
for s in staff:
    sid = s["id"]
    cases = q("select count(*) n from guardianships where current_guardian_id = ? and status = 'active'", sid)[0]["n"]
    deputies = Counter(r["deputy_staff_id"] for r in q("select deputy_staff_id from absences where staff_id = ? and deputy_staff_id <> ''", sid))
    tasks = q("""select t.title, t.due_date, t.priority, t.category, w.first_name || ' ' || w.last_name ward, g.case_number
                 from tasks t join wards w on w.id = t.ward_id join guardianships g on g.id = t.guardianship_id
                 where t.staff_id = ? and t.status = 'open' order by t.due_date limit 6""", sid)
    appts = q("""select a.date, a.time, a.type, a.location, w.first_name || ' ' || w.last_name ward
                 from appointments a join wards w on w.id = a.ward_id
                 where a.staff_id = ? and a.status = 'planned' and a.date >= ? order by a.date, a.time limit 4""", sid, TODAY)
    out.append({
        "id": sid, "firstName": s["first_name"], "lastName": s["last_name"], "email": s["email"], "role": s["role"],
        "jobTitle": s["job_title"], "office": s["office"], "fte": s["fte"], "phone": s["phone"], "startDate": s["start_date"],
        "caseCapacity": s["case_capacity"], "activeCases": cases,
        "deputyId": deputies.most_common(1)[0][0] if deputies else None,
        "openTasks": q("select count(*) n from tasks where staff_id = ? and status = 'open'", sid)[0]["n"],
        "overdueTasks": q("select count(*) n from tasks where staff_id = ? and status = 'open' and due_date < ?", sid, TODAY)[0]["n"],
        "upcomingTasks": tasks, "upcomingAppointments": appts,
    })

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"today": TODAY, "association": assoc, "staff": out}, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(out)} staff -> {OUT}")
