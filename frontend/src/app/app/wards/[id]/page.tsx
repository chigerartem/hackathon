import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import Graph from "@/components/graph";
import { DocList, EventList, Heading, Pill } from "@/components/lists";
import { UploadButton } from "@/components/uploader";
import { addEvent, deleteWard } from "@/app/actions/data";
import { wardGraph } from "@/lib/graph";
import { EXAMPLE_GUARDIAN } from "@/lib/example";
import { age, daysFrom, fmtDate, isoInDays, today } from "@/lib/format";
import { ContactForm, EditLink, GuardianshipForm, HealthForm, PersonalForm } from "./edit-forms";
import { FOLDERS, folderOf, type ContactRow, type DocumentRow, type EmailRow, type EventRow, type Ward } from "@/lib/types";

export const instant = false;

const SECTIONS = [
  ["overview", "Overview"],
  ["documents", "Documents"],
  ["graph", "Connections"],
  ["dates", "Dates"],
  ["emails", "E-mails"],
] as const;

const eur = (n: number) => new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" }).format(n);
const cap = (s: string | null | undefined) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : null);

export default async function WardPage({ params, searchParams }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const sp = await searchParams;
  const tab = String(sp.tab ?? "overview");
  const folder = String(sp.folder ?? "all");
  const edit = String(sp.edit ?? "");
  const { supabase, user } = await requireUser();
  const { data: ward } = await supabase.from("wards").select("*").eq("id", id).single<Ward>();
  if (!ward) notFound();
  const [{ data: docs }, { data: events }, { data: emails }, { data: contacts }, { data: profile }] = await Promise.all([
    supabase.from("documents").select("*").eq("ward_id", id).order("document_date", { ascending: false, nullsFirst: true }).order("created_at", { ascending: false }),
    supabase.from("events").select("*").eq("ward_id", id).order("due_date"),
    supabase.from("emails").select("*").eq("ward_id", id).order("sent_at", { ascending: false }),
    supabase.from("contacts").select("*").eq("ward_id", id).order("created_at"),
    supabase.from("profiles").select("full_name").eq("id", user.id).single(),
  ]);
  const D = (docs ?? []) as DocumentRow[];
  const E = (events ?? []) as EventRow[];
  const M = (emails ?? []) as EmailRow[];
  const C = (contacts ?? []) as ContactRow[];
  const t = today();
  const open = E.filter((e) => e.status === "open");
  const overdue = open.filter((e) => e.due_date < t);
  const soon = open.filter((e) => e.due_date >= t && e.due_date <= isoInDays(14));
  const later = open.filter((e) => e.due_date > isoInDays(14));
  const openDocIds = new Set(open.map((e) => e.document_id).filter((x): x is string => !!x));
  const byFolder = new Map(FOLDERS.map((f) => [f.key, D.filter((d) => folderOf(d.doc_type) === f.key)]));
  const a = age(ward.birth_date);
  const name = `${ward.first_name} ${ward.last_name}`;
  const counts: Record<string, number> = {
    documents: D.length,
    dates: open.length,
    emails: M.length,
  };

  return (
    <main className="flex-1 flex flex-col min-w-0">
      <header className="shrink-0 flex flex-wrap items-center justify-between gap-4 px-8 pt-7 pb-4">
        <div className="flex items-center gap-4 min-w-0">
          <span className="size-12 rounded-full bg-raise grid place-items-center text-[17px] font-medium shrink-0">
            {ward.first_name[0]}
            {ward.last_name[0]}
          </span>
          <div className="min-w-0">
            <h1 className="font-serif text-[28px] tracking-tight leading-tight truncate">{name}</h1>
            <p className="mt-0.5 text-[13px] text-muted truncate">
              {[a !== null ? `${a} years` : null, ward.residence?.split(" (")[0], ward.court?.split(" – ")[0], ward.case_number].filter(Boolean).join(" · ")}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {overdue.length > 0 && <Pill tone="danger">{overdue.length} overdue</Pill>}
          {soon.length > 0 && <Pill tone="accent">{soon.length} due in 14 days</Pill>}
          <UploadButton label="Upload for this person" />
        </div>
      </header>

      <nav className="sticky top-0 z-20 bg-bg/90 backdrop-blur px-8 flex gap-6 border-b border-line" aria-label="Sections">
        {SECTIONS.map(([key, label]) => (
          <Link
            key={key}
            href={`/app/wards/${id}?tab=${key}`}
            scroll={false}
            aria-current={tab === key ? "page" : undefined}
            className={`h-11 inline-flex items-center gap-1.5 text-[14px] border-b-2 -mb-px transition-colors ${tab === key ? "border-fg text-fg" : "border-transparent text-muted hover:text-fg"}`}
          >
            {label}
            {counts[key] ? <span className="text-[12px] text-faint">{counts[key]}</span> : null}
          </Link>
        ))}
      </nav>

      <div className="px-8 py-6">
        {tab === "overview" && (
          <div className="grid gap-4 grid-cols-1 lg:grid-cols-12">
            <Card title="Personal & contact" className="lg:col-span-4" action={edit !== "personal" && <EditLink wardId={id} edit="personal" />}>
              {edit === "personal" ? (
                <PersonalForm ward={ward} />
              ) : (
                <Facts
                  rows={[
                    ["Age", a !== null ? `${a} years` : null],
                    ["Born", ward.birth_date ? `${fmtDate(ward.birth_date)}${ward.place_of_birth ? ` in ${ward.place_of_birth}` : ""}` : null],
                    ["Gender", cap(ward.gender)],
                    ["Nationality", ward.nationality],
                    ["Languages", ward.languages?.length ? ward.languages.join(", ") : null],
                    ["Marital status", cap(ward.marital_status)],
                    ["Religion", ward.religion],
                    ["Work", [ward.occupation, ward.workplace].filter(Boolean).join(" · ") || null],
                    ["Lives in", ward.residence],
                    ["Address", ward.address],
                    [
                      "Phone",
                      ward.phone ? (
                        <a href={`tel:${ward.phone.replace(/\s/g, "")}`} className="hover:underline">
                          {ward.phone}
                        </a>
                      ) : null,
                    ],
                    [
                      "E-mail",
                      ward.email ? (
                        <a href={`mailto:${ward.email}`} className="hover:underline">
                          {ward.email}
                        </a>
                      ) : null,
                    ],
                    ["Health insurance", ward.health_insurance],
                  ]}
                />
              )}
            </Card>

            <Card
              title="What needs doing"
              hint="Overdue first, then the next two weeks. “Mark done” can be undone for 5 seconds."
              className="lg:col-span-5"
              action={
                <Link href={`/app/wards/${id}?tab=dates`} scroll={false} className="text-[12px] text-muted hover:text-fg">
                  All dates →
                </Link>
              }
            >
              <div className="grid grid-cols-3 gap-2 pb-2">
                <Stat n={overdue.length} label="overdue" tone="text-danger" />
                <Stat n={soon.length} label="next 14 days" tone="text-accent" />
                <Stat n={later.length} label="later" tone="text-fg" />
              </div>
              {overdue.length + soon.length > 0 ? (
                <EventList events={[...overdue, ...soon]} />
              ) : (
                <p className="mt-2 rounded-xl bg-ok-dim text-ok px-4 py-3 text-[14px]">All clear – nothing due in the next two weeks.</p>
              )}
            </Card>

            <Card title="Guardianship" className="lg:col-span-3" action={edit !== "guardianship" && <EditLink wardId={id} edit="guardianship" />}>
              {edit === "guardianship" ? (
                <GuardianshipForm ward={ward} />
              ) : (
                <>
                  <Facts
                    rows={[
                      ["Court", ward.court?.split(" – ")[0] ?? null],
                      ["Case number", ward.case_number],
                      ["Guardian since", ward.guardianship_since ? fmtDate(ward.guardianship_since) : null],
                      ["Court review", ward.review_due ? fmtDate(ward.review_due) : null],
                      ["ID card valid", ward.id_card_valid_until ? <Expiry date={ward.id_card_valid_until} /> : null],
                    ]}
                  />
                  {ward.scope.length > 0 && (
                    <div className="mt-3">
                      <p className="text-[12px] text-faint">Scope</p>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {ward.scope.map((s) => (
                          <span key={s} className="rounded-md bg-raise px-2 py-0.5 text-[12px] text-fg/90">
                            {s.split(" (")[0]}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {(ward.communication_notes || ward.wishes) && (
                    <div className="mt-4 space-y-2.5 text-[13px] leading-relaxed">
                      {ward.communication_notes && (
                        <p>
                          <span className="block text-[12px] text-faint">How to talk to {ward.first_name}</span>
                          {ward.communication_notes}
                        </p>
                      )}
                      {ward.wishes && (
                        <p>
                          <span className="block text-[12px] text-faint">Wishes</span>
                          {ward.wishes}
                        </p>
                      )}
                    </div>
                  )}
                </>
              )}
            </Card>

            <Card
              title="Family & contacts"
              hint="Relatives first; the emergency contact is marked."
              className="lg:col-span-5"
              action={
                !edit.startsWith("contact") && (
                  <EditLink wardId={id} edit="contact-new">
                    + Add
                  </EditLink>
                )
              }
            >
              {edit === "contact-new" ? (
                <ContactForm wardId={id} />
              ) : edit.startsWith("contact-") && C.some((c) => `contact-${c.id}` === edit) ? (
                <ContactForm wardId={id} contact={C.find((c) => `contact-${c.id}` === edit)} />
              ) : (
                <Contacts contacts={C} wardId={id} />
              )}
            </Card>

            <Card
              title="Connections"
              hint="Family, doctors, authorities and letters around this person. Drag the dots."
              className="lg:col-span-7"
              action={
                <Link href={`/app/wards/${id}?tab=graph`} scroll={false} className="text-[12px] text-muted hover:text-fg">
                  Full screen →
                </Link>
              }
              flush
            >
              <GraphBlock ward={ward} D={D} E={E} M={M} C={C} selfName={profile?.full_name ?? ""} height={440} fill legend={false} />
            </Card>

            <Card
              title="Documents"
              hint="Sorted into folders automatically when uploaded."
              className="lg:col-span-6"
              action={
                <Link href={`/app/wards/${id}?tab=documents`} scroll={false} className="text-[12px] text-muted hover:text-fg">
                  All {D.length} →
                </Link>
              }
            >
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {FOLDERS.map((f) => {
                  const list = byFolder.get(f.key)!;
                  const todo = list.filter((d) => d.action_required && openDocIds.has(d.id)).length;
                  return (
                    <Link
                      key={f.key}
                      href={`/app/wards/${id}?tab=documents&folder=${f.key}`}
                      scroll={false}
                      className={`rounded-xl border px-3 py-2.5 transition-colors ${list.length ? "border-line bg-bg/40 hover:border-line-strong" : "border-line/50 opacity-50"}`}
                    >
                      <span className="flex items-center gap-1.5 text-[13px]">
                        <FolderIcon />
                        <span className="truncate">{f.label}</span>
                      </span>
                      <span className="mt-1 block text-[12px] text-faint">
                        {list.length} {list.length === 1 ? "letter" : "letters"}
                        {todo ? <span className="text-accent"> · {todo} to do</span> : null}
                      </span>
                    </Link>
                  );
                })}
              </div>
              <div className="mt-4">
                <p className="text-[12px] text-faint pb-1">Latest</p>
                <DocList docs={D.slice(0, 4)} openDocIds={openDocIds} empty="No letters yet · drop one anywhere on this page" />
              </div>
            </Card>

            <Card title="Health" className="lg:col-span-3" action={edit !== "health" && <EditLink wardId={id} edit="health" />}>
              {edit === "health" && <HealthForm ward={ward} />}
              {edit !== "health" && (
                <Facts
                  rows={[
                    ["Care level", ward.care_level ? `Pflegegrad ${ward.care_level}` : "none"],
                    ["Disability", ward.disability_degree ? `GdB ${ward.disability_degree}` : null],
                    ["Aids", ward.aids?.length ? ward.aids.join(", ") : null],
                  ]}
                />
              )}
              {(ward.profile?.diagnoses?.length ?? 0) > 0 && (
                <div className="mt-3">
                  <p className="text-[12px] text-faint">Diagnoses</p>
                  <ul className="mt-1 space-y-1">
                    {ward.profile.diagnoses!.map((d) => (
                      <li key={d.icd10 + d.description} className="text-[13px] leading-snug">
                        {d.description} <span className="text-faint">{d.icd10}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {(ward.profile?.medications?.length ?? 0) > 0 && (
                <div className="mt-3">
                  <p className="text-[12px] text-faint">Medication</p>
                  <ul className="mt-1 space-y-1">
                    {ward.profile.medications!.map((m) => (
                      <li key={m.drug} className="text-[13px] leading-snug">
                        {m.drug}{" "}
                        <span className="text-faint">
                          {m.dose} · {m.schedule}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>

            <Card title="Money" className="lg:col-span-3">
              <Money ward={ward} />
            </Card>

            <form action={deleteWard} className="lg:col-span-12 pt-2">
              <input type="hidden" name="ward_id" value={id} />
              <button className="text-[12px] text-faint hover:text-danger cursor-pointer">Delete this person and all their letters</button>
            </form>
          </div>
        )}

        {tab === "documents" && (
          <div className="max-w-5xl">
            <div className="flex flex-wrap gap-1.5 pb-6">
              {[{ key: "all", label: "All" }, ...FOLDERS].map((f) => {
                const n = f.key === "all" ? D.length : byFolder.get(f.key as (typeof FOLDERS)[number]["key"])!.length;
                const active = folder === f.key;
                return (
                  <Link
                    key={f.key}
                    href={`/app/wards/${id}?tab=documents&folder=${f.key}`}
                    scroll={false}
                    className={`h-8 px-3 inline-flex items-center gap-1.5 rounded-full text-[13px] border transition-colors ${
                      active ? "bg-fg text-bg border-fg" : n ? "bg-panel border-line text-fg/90 hover:border-line-strong" : "border-line/60 text-faint"
                    }`}
                  >
                    <FolderIcon />
                    {f.label}
                    <span className={active ? "text-bg/60" : "text-faint"}>{n}</span>
                  </Link>
                );
              })}
            </div>
            {D.length === 0 ? (
              <p className="py-3 text-[13px] text-faint">No letters yet · drop one anywhere on this page</p>
            ) : (
              <div className="space-y-8">
                {FOLDERS.filter((f) => (folder === "all" ? byFolder.get(f.key)!.length > 0 : f.key === folder)).map((f) => (
                  <section key={f.key}>
                    <Heading>
                      {f.label} · {byFolder.get(f.key)!.length}
                    </Heading>
                    <DocList docs={byFolder.get(f.key)!} openDocIds={openDocIds} empty="Nothing in this folder" />
                  </section>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === "graph" && (
          <div className="rounded-2xl border border-line overflow-hidden">
            <GraphBlock ward={ward} D={D} E={E} M={M} C={C} selfName={profile?.full_name ?? ""} height={720} legend wheelZoom />
          </div>
        )}

        {tab === "dates" && (
          <div className="max-w-4xl">
            <form action={addEvent} className="flex flex-wrap items-center gap-2 pb-5">
              <input type="hidden" name="ward_id" value={id} />
              <input
                name="title"
                required
                placeholder="Add a date by hand"
                className="flex-1 min-w-52 h-9 rounded-lg border border-line bg-panel px-3 text-[13px] placeholder:text-faint outline-none focus:border-line-strong"
              />
              <input name="due_date" type="date" required className="h-9 rounded-lg border border-line bg-panel px-2 text-[13px] outline-none focus:border-line-strong" />
              <select name="kind" className="h-9 rounded-lg border border-line bg-panel px-2 text-[13px]">
                <option value="deadline">deadline</option>
                <option value="appointment">appointment</option>
                <option value="hearing">hearing</option>
                <option value="payment">payment</option>
                <option value="renewal">renewal</option>
              </select>
              <button className="h-9 px-4 rounded-lg bg-fg text-bg text-[13px] cursor-pointer">Add</button>
            </form>
            <Heading>Open · {open.length}</Heading>
            <EventList events={open} empty="No open dates" />
            <div className="mt-10">
              <Heading hint="Reopen anything that was ticked off by mistake.">Done</Heading>
              <EventList events={E.filter((e) => e.status === "done").reverse()} empty="Nothing ticked off yet" />
            </div>
          </div>
        )}

        {tab === "emails" && (
          <div className="max-w-4xl">
            {M.length === 0 ? (
              <p className="text-[13px] text-faint">No e-mails · drop .eml files to file them here</p>
            ) : (
              <ul>
                {M.map((m) => (
                  <li key={m.id} className="border-b border-line">
                    <details className="group py-3">
                      <summary className="cursor-pointer list-none flex items-start gap-4">
                        <span className="w-20 shrink-0 text-[12px] text-faint leading-5">
                          {fmtDate(m.sent_at, {
                            day: "2-digit",
                            month: "short",
                            year: "2-digit",
                          })}
                        </span>
                        <span className="min-w-0 leading-5">
                          <span className="block text-[14px] truncate group-open:whitespace-normal">{m.subject ?? "(no subject)"}</span>
                          <span className="block text-[12px] text-faint truncate">{m.direction === "out" ? `to ${m.to_address}` : `from ${m.from_address}`}</span>
                        </span>
                      </summary>
                      <pre className="mt-3 ml-24 whitespace-pre-wrap font-sans text-[13px] text-muted leading-relaxed">{m.body}</pre>
                    </details>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </main>
  );
}

function GraphBlock({
  ward,
  D,
  E,
  M,
  C,
  selfName,
  ...rest
}: {
  ward: Ward;
  D: DocumentRow[];
  E: EventRow[];
  M: EmailRow[];
  C: ContactRow[];
  selfName: string;
  height: number;
  fill?: boolean;
  legend: boolean;
  wheelZoom?: boolean;
}) {
  const { nodes, links } = wardGraph(ward, D, E, M, C, [EXAMPLE_GUARDIAN, selfName]);
  return <Graph nodes={nodes} links={links} {...rest} />;
}

function Card({
  title,
  hint,
  action,
  className = "",
  flush = false,
  children,
}: {
  title: string;
  hint?: string;
  action?: React.ReactNode;
  className?: string;
  flush?: boolean;
  children: React.ReactNode;
}) {
  return (
    <section className={`rounded-2xl bg-panel border border-line overflow-hidden flex flex-col ${className}`}>
      <div className="px-5 pt-4 pb-3">
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="text-[15px] font-medium">{title}</h2>
          {action}
        </div>
        {hint && <p className="mt-0.5 text-[12px] text-faint">{hint}</p>}
      </div>
      <div className={flush ? "flex-1 flex flex-col border-t border-line" : "px-5 pb-5 flex-1"}>{children}</div>
    </section>
  );
}

function Facts({ rows }: { rows: [string, React.ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(96px,auto)_minmax(0,1fr)] gap-x-4 gap-y-2 text-[13px]">
      {rows.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-faint">{k}</dt>
          <dd className={v ? "text-fg" : "text-faint"}>{v || "not on file"}</dd>
        </div>
      ))}
    </dl>
  );
}

function Stat({ n, label, tone }: { n: number; label: string; tone: string }) {
  return (
    <div className="rounded-xl bg-bg/40 border border-line px-3 py-2">
      <span className={`block text-[20px] leading-none font-medium ${n ? tone : "text-faint"}`}>{n}</span>
      <span className="block mt-1 text-[12px] text-faint">{label}</span>
    </div>
  );
}

function Expiry({ date }: { date: string }) {
  const n = daysFrom(date);
  return (
    <span className="inline-flex items-center gap-2">
      {fmtDate(date)}
      {n < 0 ? <Pill tone="danger">expired</Pill> : n < 120 ? <Pill tone="accent">renew soon</Pill> : null}
    </span>
  );
}

function initials(name: string) {
  return name
    .replace(/^Praxis (Dr\. med\. )?/, "")
    .split(/\s+/)
    .map((p) => p[0])
    .slice(0, 2)
    .join("");
}

function Contacts({ contacts, wardId }: { contacts: ContactRow[]; wardId: string }) {
  if (!contacts.length) return <p className="text-[13px] text-faint">No contacts on file yet – add relatives, doctors or caseworkers with “+ Add”.</p>;
  const family = contacts.filter((c) => c.role === "Relative");
  const pros = contacts.filter((c) => c.role !== "Relative");
  const row = (c: ContactRow, isFamily: boolean) => (
    <li key={c.id} className="group flex items-start gap-3 py-2.5 border-b border-line last:border-0">
      <span
        className={`size-8 rounded-full grid place-items-center text-[12px] shrink-0 ${isFamily ? "bg-[#8fb4ff]/15 text-[#8fb4ff]" : "bg-[#6fd0c4]/15 text-[#6fd0c4]"}`}
      >
        {initials(c.name)}
      </span>
      <div className="flex-1 min-w-0">
        <p className="text-[14px] leading-5 truncate">
          {c.name}
          {c.emergency && (
            <span className="ml-2 align-middle">
              <Pill tone="danger">emergency</Pill>
            </span>
          )}
        </p>
        <p className="text-[12px] text-faint truncate">
          {isFamily ? (c.relation ?? "Relative") : c.role}
          {c.notes ? ` · ${c.notes}` : ""}
        </p>
        <p className="mt-0.5 text-[12px] text-muted truncate">
          {c.phone && (
            <a href={`tel:${c.phone.replace(/\s/g, "")}`} className="hover:text-fg">
              {c.phone}
            </a>
          )}
          {c.phone && c.email ? " · " : ""}
          {c.email && (
            <a href={`mailto:${c.email}`} className="hover:text-fg">
              {c.email}
            </a>
          )}
        </p>
      </div>
      <Link
        href={`/app/wards/${wardId}?tab=overview&edit=contact-${c.id}`}
        scroll={false}
        className="shrink-0 h-7 px-2 inline-flex items-center rounded-lg text-[12px] text-faint opacity-0 group-hover:opacity-100 focus:opacity-100 hover:text-fg hover:bg-raise transition-opacity"
      >
        Edit
      </Link>
    </li>
  );
  return (
    <div className="space-y-3">
      {family.length > 0 && (
        <div>
          <p className="text-[12px] text-faint">Family</p>
          <ul>{family.map((c) => row(c, true))}</ul>
        </div>
      )}
      {pros.length > 0 && (
        <div>
          <p className="text-[12px] text-faint">Doctors, services & authorities</p>
          <ul>{pros.map((c) => row(c, false))}</ul>
        </div>
      )}
    </div>
  );
}

function Money({ ward }: { ward: Ward }) {
  const p = ward.profile ?? {};
  if (!p.benefits && !p.accounts && !p.debts) return <p className="text-[13px] text-faint">No financial overview on file yet.</p>;
  const income = (p.benefits ?? []).reduce((s, b) => s + (b.amount_monthly ?? 0), 0);
  const balance = (p.accounts ?? []).reduce((s, a) => s + (a.balance ?? 0), 0);
  const debts = p.debts ?? [];
  const debtSum = debts.reduce((s, d) => s + (d.open_amount ?? 0), 0);
  const renewals = (p.benefits ?? []).filter((b) => b.approved_until && daysFrom(b.approved_until) < 60);
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2">
        <div className="rounded-xl bg-bg/40 border border-line px-3 py-2">
          <span className="block text-[12px] text-faint">Monthly income</span>
          <span className="block text-[17px]">{eur(income)}</span>
        </div>
        <div className="rounded-xl bg-bg/40 border border-line px-3 py-2">
          <span className="block text-[12px] text-faint">On accounts</span>
          <span className="block text-[17px]">{eur(balance)}</span>
        </div>
        <div className="rounded-xl bg-bg/40 border border-line px-3 py-2">
          <span className="block text-[12px] text-faint">Open debts{debts.length ? ` · ${debts.length}` : ""}</span>
          <span className={`block text-[17px] ${debtSum ? "text-danger" : "text-ok"}`}>{debtSum ? eur(debtSum) : "none"}</span>
        </div>
      </div>
      {(p.benefits ?? []).length > 0 && (
        <div>
          <p className="text-[12px] text-faint">Income from</p>
          <ul className="mt-1 space-y-1">
            {p.benefits!.map((b) => (
              <li key={b.type + b.provider} className="text-[13px] leading-snug">
                {b.type.split(" (")[0]}
                {b.amount_monthly ? <span className="text-faint"> · {eur(b.amount_monthly)}</span> : null}
              </li>
            ))}
          </ul>
        </div>
      )}
      {renewals.length > 0 && (
        <Pill tone="accent">
          {renewals.length} benefit approval{renewals.length > 1 ? "s" : ""} ending soon
        </Pill>
      )}
    </div>
  );
}

function FolderIcon() {
  return (
    <svg viewBox="0 0 20 20" className="size-[15px] shrink-0" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" aria-hidden>
      <path d="M3 6a1 1 0 0 1 1-1h4l1.5 2H16a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" />
    </svg>
  );
}

export async function generateMetadata({ params }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const { supabase } = await requireUser();
  const { data } = await supabase.from("wards").select("first_name, last_name").eq("id", id).single();
  return {
    title: data ? `${data.first_name} ${data.last_name} · Rhein-Hilfe Desk` : "Rhein-Hilfe Desk",
  };
}
