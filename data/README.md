# Синтетический датасет: rechtliche Betreuung (опекунство, Германия)

Полностью выдуманные данные для системы опекунов (Betreuer:innen) и подопечных (Betreute).
Значения на немецком, поля на английском. «Сегодня» в данных — **2026-12-02**; банковские
операции охватывают 12 месяцев: **2025-12-01 … 2026-11-30**.

## Форматы

| Путь | Что |
|---|---|
| `output/betreuung.sqlite` | все таблицы в одной SQLite-базе. Списки хранятся как JSON-строки |
| `output/json/<table>.json` | массив объектов на таблицу, удобно для моков фронтенда |
| `output/csv/<table>.csv` | CSV (UTF-8, запятая). Списки склеены через `; ` |
| `output/meta.json` | seed, дата генерации, количество строк |

Перегенерировать (тот же seed даёт те же данные):

```bash
uv run data/generator/generate.py
```
```bash
uv run data/generator/generate.py --wards 400 --seed 7
```

## Объём (по умолчанию: 150 подопечных, seed 42)

~20 600 транзакций · ~3 900 записей о работе опекуна · ~1 800 документов · ~1 000 встреч ·
~800 отчётов в суд · ~600 писем · ~580 соцвыплат · ~470 диагнозов · ~440 препаратов · ~320 задач.
Опекунов 56: 3 профессиональных и 53 родственника-волонтёра.

## Таблицы и связи

Центр модели — `wards` (подопечные). Почти все таблицы ссылаются на неё через `ward_id`.

```
guardians 1─n guardianships n─1 wards ─┬─ accounts 1─n transactions
courts    1─n guardianships            ├─ assets, debts, benefits
                                       ├─ diagnoses, medications, hospital_stays
                                       ├─ court_approvals, court_reports
                                       ├─ contacts, appointments, documents
                                       └─ activities, mail, tasks  (+ guardian_id)
organizations: суды, ведомства, кассы, банки, врачи, дома престарелых, кредиторы
```

| Таблица | Содержание | Ключевые поля |
|---|---|---|
| `wards` | подопечные | `profile`, `residence_type`, `pflegegrad`, `gdb`, `merkzeichen`, `communication_notes`, `wishes` |
| `guardians` | опекуны: профессиональные (Berufs-/Vereinsbetreuer, 30–36 дел) и родственники-волонтёры | `type`, `relation_to_ward`, `vbvg_table` |
| `guardianships` | судебное назначение опеки | `case_number` (Az. XVII), `scope` (Aufgabenkreise), `consent_reservation` (Einwilligungsvorbehalt), `review_due`, `next_annual_report_due`, `compensation_payer` |
| `courts` | Amtsgerichte – Betreuungsgericht | судьи, Rechtspfleger |
| `accounts` | Girokonto + Sparbuch/Tagesgeld | `iban` (выдуманный, с правильной контрольной суммой), `balance` |
| `transactions` | банковские операции | `amount` (+ доход / − расход), `category`, `type`, `balance_after`, **`anomaly`** |
| `assets` | Vermögensverzeichnis: счета, Bestattungsvorsorge, недвижимость, страховки, авто | `type`, `value` |
| `debts` | долги | `status` (Ratenzahlung, Inkasso, Tituliert, Insolvenzverfahren…), `monthly_rate` |
| `benefits` | соцвыплаты и статусы: пенсия, Bürgergeld, Grundsicherung, Wohngeld, Pflegegrad, Hilfe zur Pflege, Eingliederungshilfe, Schwerbehindertenausweis, освобождения | `approved_until`, `status` |
| `diagnoses` | диагнозы ICD-10-GM | `icd10`, `kind` (Haupt-/Nebendiagnose) |
| `medications` | лекарства, связанные с диагнозами | `dose`, `schedule` (1-0-1), `administered_by` |
| `hospital_stays` | госпитализации, в т.ч. принудительные | `legal_basis` (freiwillig / § 1831 BGB / PsychKG NRW) |
| `court_approvals` | разрешения суда: § 1831 (Unterbringung, FEM), § 1832 (Zwangsmaßnahme), § 1833 (Kündigung Wohnung), § 1849 | `valid_until`, `status` |
| `court_reports` | Jahresbericht, Rechnungslegung, Anfangsbericht, Vermögensverzeichnis | `due_date`, `submitted`, `status` (вкл. *überfällig*) |
| `contacts` | родственники, врачи, учреждения, сотрудники ведомств | `role`, `relation`, `emergency_contact` |
| `appointments` | встречи за ±90 дней: врачи, Depotspritze, MD-Begutachtung, суд, Hilfeplangespräch | `status`, `guardian_attends` |
| `activities` | журнал работы опекуна (Tätigkeitsnachweis) | `type`, `channel`, `duration_min`, `description` |
| `mail` | входящая почта с текстом письма | `body`, `category`, `action_required`, `deadline`, `status` |
| `documents` | метаданные документов (Beschluss, Bescheide, Arztbriefe, Verträge, Kontoauszüge) | `doc_type`, `file_name` |
| `tasks` | задачи опекуна: автоматические (сроки, просрочки, долги, низкий баланс) и ручные | `category`, `due_date`, `priority` |

## Типы подопечных (`wards.profile`)

| profile | Описание | Типичное |
|---|---|---|
| `senior_dementia` | 74–96 лет, деменция | Pflegeheim, Pflegegrad 3–5, Rente, Barbetrag, FEM-Genehmigung |
| `senior_frail` | 68–90 лет, соматика / лёгкие когнитивные нарушения | своя квартира, Pflegedienst, Grundsicherung/Wohngeld |
| `psychiatric` | 21–62 года, шизофрения, биполярное расстройство, депрессия, Borderline | Bürgergeld/EM-Rente, Wochengeld, долги, Unterbringung |
| `intellectual_disability` | 18–60 лет, умственная отсталость | WfbM, Besondere Wohnform, опекуны — родители |
| `addiction` | 35–66 лет, алкогольная зависимость | долги, Einwilligungsvorbehalt, Entzug, Wohnungslosigkeit |
| `brain_injury` | 28–75 лет, последствия инсульта / ЧМТ | EM-Rente, Pflegegeld, афазия |

Связи внутри профиля согласованы между собой: например, диагноз определяет препараты и
врача, место проживания — расходы, наличие соцвыплаты — освобождение от Rundfunkbeitrag,
крупные накопления — вознаграждение опекуна со счёта подопечного.

## Для AI-функций

- **`transactions.anomaly`** — заложенная разметка подозрительных операций:
  `duplicate_payment`, `large_cash_withdrawal`, `unknown_transfer`, `subscription_trap`,
  `returned_debit`. Затронуто около 12 % подопечных. Подходит для детектора злоупотреблений и
  ошибок. Если делаете детектор, не показывайте ему эту колонку.
- **`mail.body`** — реалистичные тексты писем от Jobcenter, DRV, суда, кредиторов, клиник.
  Подходят для автоматической сортировки почты: определить категорию, срок, что нужно сделать
  и создать задачу.
- **`activities.description`** + `duration_min` — материал для автоматических Jahresbericht и
  Tätigkeitsnachweis.
- **`tasks`**, `court_reports.status = 'überfällig'`, `benefits.status` — данные для
  дашборда сроков.

Все имена, адреса, IBAN, номера дел и страховые номера выдуманы. Названия реальных
больничных касс, банков и сетей магазинов используются только как справочные значения.
