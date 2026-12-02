#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["faker>=30"]
# ///
"""Synthetic dataset of a fictional German guardianship association (Betreuungsverein).

Generates structured (SQLite/CSV), semi-structured (JSON, CAMT.053 XML, EML, ICS) and unstructured
(Markdown documents) data from one consistent simulation. Same seed -> same data.

    uv run data/generator/generate.py
    uv run data/generator/generate.py --seed 7 --out /tmp/rhein-hilfe
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DB, TODAY, LEDGER_START, seed  # noqa: E402
import cases  # noqa: E402
import docs_case  # noqa: E402
import docs_org  # noqa: E402
import export  # noqa: E402
import finance_verein  # noqa: E402
import organization as org  # noqa: E402
import reference  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "output")
    a = ap.parse_args()
    seed(a.seed)
    out = a.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    reference.build_reference()
    org.build_identity()
    org.build_staff()
    org.build_board()
    org.build_members()
    org.build_volunteers()
    org.build_events()
    org.build_consultations()
    org.build_hr()
    org.build_internal_logs()
    cs = cases.build_cases()
    cases.build_all(cs)
    finance_verein.build_ledger()
    finance_verein.build_budget()

    docs_case.setup(out)
    for c in cs:
        docs_case.render_case(c)
    docs_case.internal_emails()
    docs_org.render_org()

    export.write_emails(out)
    export.write_case_json(out, cs)
    export.write_org_json(out)
    n_xml = export.write_camt(out)
    export.write_ics(out)
    counts = export.write_structured(out)

    files = {k: sum(1 for p in (out / k).rglob("*") if p.is_file()) for k in ("structured", "semi_structured", "documents")}
    meta = {"organisation": org.VEREIN["name"], "reference_date": str(TODAY), "ledger_period": [str(LEDGER_START), str(TODAY)], "seed": a.seed,
            "table_rows": counts, "files": files, "camt_statements": n_xml,
            "note": "Entirely fictional. All persons, organisations named as fictional, accounts and case numbers are invented."}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in counts.items():
        print(f"{k:28} {v:>7}")
    print(files, "->", out)


if __name__ == "__main__":
    main()
