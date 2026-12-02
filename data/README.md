# Synthetic dataset: Rhein-Hilfe Betreuungsverein e.V.

A complete, internally consistent simulation of a **fictional German guardianship association**
(*Betreuungsverein*, legal guardianship under §§ 1814 ff. BGB and the BtOG) based in Köln with a
branch in Bonn. All content is in English; German legal terms and document names
(Meldebescheinigung, Bescheid, Beschluss, Jahresbericht, Rechnungslegung …) are kept.

- **Reference date ("today"):** 2 December 2026
- **Bank and bookkeeping period:** 1 January 2025 – 30 November 2026
- **Everything is fictional:** people, case numbers, IBANs, the association and its documents.
  Real public bodies (courts, Jobcenter, DRV, health insurers) appear only as names.

All three layers come from **one simulation**, so they agree with each other. For example, the
balances in an annual accounts document match the transactions table, the CAMT statements and
the asset inventory. A hospital stay appears in the table, the discharge letter, the e-mail from
hospital social services, the annual report and the team meeting minutes.

## Contents (`output/`)

| Layer | Path | What |
|---|---|---|
| Structured | `structured/rhein_hilfe.sqlite`, `structured/csv/` | 35 tables: the CuraDesk case-management export and the association's books |
| Semi-structured | `semi_structured/case_records/*.json` | one nested JSON record per case |
| | `semi_structured/bank_statements/<IBAN>/*_camt053.xml` | ISO 20022 CAMT.053 statements of ward accounts (last 6 months) and of the association |
| | `semi_structured/mailbox/*.eml` | ~530 e-mails (hospitals, care homes, Jobcenter, relatives, internal) with threading |
| | `semi_structured/calendars/*.ics` | staff calendars (appointments, team meetings, events, leave) |
| | `semi_structured/organisation/*.json` | org chart, association master data |
| Unstructured | `documents/` | ~4,400 Markdown documents, organised like the association's file server |

### Document tree (`documents/`)

```
01_Association/        statutes, register extract, § 14 BtOG recognition, tax exemption, org chart,
                       board minutes (quarterly), general assembly minutes, annual activity report 2025
02_Policies/           data protection, four-eyes payments, cash handling, case allocation & deputies,
                       complaints (+ log), home-visit safety, records retention  (YAML front matter)
03_Staff/              staff directory, job descriptions, training record
04_Cases/<case-no>_<Name>/   per ward: cover sheet, court decisions, Betreuerausweis, Meldebescheinigung,
                       asset inventory, initial/annual/final reports, annual accounts, benefit notices,
                       pension adjustment notices, discharge letters, medication plan, court approvals,
                       service-charge statements, care contracts, case notes, creditor letters & replies,
                       applications, court letters
05_Finance/            annual financial statement 2025, budget 2026, budget report 2026 YTD, grant usage report
06_Volunteer_Programme/ course curriculum, support agreement template, event programme
07_Team_Meetings/      monthly team meeting minutes with case reviews
08_Data_Protection/    record of processing activities, incident log
```

## Key tables

| Table | Content |
|---|---|
| `association`, `staff`, `board`, `members`, `volunteers` | the organisation: 13 employees (one left in 09/2025 and was replaced), honorary board, 92 members, 46 volunteer guardians |
| `wards`, `guardianships`, `guardianship_assignments` | ~270 cases (incl. closed ones), scope of duties, consent reservation, review dates, change of guardian |
| `accounts`, `transactions`, `assets`, `debts`, `benefits` | ward finances: ~57,000 bookings with running balances, savings, debts, benefit approvals |
| `diagnoses`, `medications`, `hospital_stays`, `court_approvals` | health (ICD-10-GM), placements under § 1831 BGB, approvals |
| `court_reports`, `activities`, `appointments`, `tasks` | reporting duties incl. overdue ones, ~15,600 work-log entries, calendar, to-dos |
| `vbvg_invoices`, `ledger`, `budget` | the association's compensation claims (VBVG), general ledger, budget 2026 |
| `events`, `consultations`, `staff_trainings`, `absences`, `complaints`, `data_protection_incidents` | cross-sectional work, HR and quality management |
| `documents`, `emails` | registry of every generated document / e-mail with its file path |

## Built-in ground truth for AI features

- `transactions.anomaly` marks injected irregularities: `duplicate_payment`, `large_cash_withdrawal`,
  `unknown_transfer`, `subscription_trap`, `returned_debit` (about 12 % of wards). Hide this
  column from a detector.
- Overdue court reports (`court_reports.status = 'overdue'`) are reflected in court reminders,
  internal e-mails, tasks and team minutes.
- Incoming letters and e-mails are suitable for triage, extraction and drafting replies; documents
  with known numbers (accounts, notices) are suitable for RAG and consistency checks.

## Regenerate

```bash
uv run data/generator/generate.py
```

The same seed gives identical output. Modules live in `data/generator/`: `organization.py`,
`cases.py`, `finance_verein.py`, `docs_case.py`, `docs_org.py`, `export.py`.

VBVG flat rates, salaries and grants are plausible approximations, not legally exact values.
