import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import DropZone from "@/components/drop-zone";
import { Avatar } from "@/components/brand";
import { DocList, EventList, Section, Tag } from "@/components/lists";
import { addEvent, deleteWard } from "@/app/actions/data";
import { age, fmtDate, today, isoInDays } from "@/lib/format";
import type { DocumentRow, EmailRow, EventRow, Ward } from "@/lib/types";

export const instant = false;

const TABS = [
  ["overview", "Overview"],
  ["documents", "Documents"],
  ["dates", "Deadlines & dates"],
  ["emails", "E-mails"],
  ["details", "Details"],
] as const;

export default async function WardPage({ params, searchParams }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const tab = String((await searchParams).tab ?? "overview");
  const { supabase, user } = await requireUser();
  const { data: ward } = await supabase.from("wards").select("*").eq("id", id).single<Ward>();
  if (!ward) notFound();
  const [{ data: docs }, { data: events }, { data: emails }] = await Promise.all([
    supabase.from("documents").select("*").eq("ward_id", id).order("document_date", { ascending: false, nullsFirst: true }).order("created_at", { ascending: false }),
    supabase.from("events").select("*").eq("ward_id", id).order("due_date"),
    supabase.from("emails").select("*").eq("ward_id", id).order("sent_at", { ascending: false }),
  ]);
  const D = (docs ?? []) as DocumentRow[];
  const E = (events ?? []) as EventRow[];
  const M = (emails ?? []) as EmailRow[];
  const t = today();
  const open = E.filter((e) => e.status === "open");
  const overdue = open.filter((e) => e.due_date < t);
  const next = open.filter((e) => e.due_date >= t);
  const actionDocs = D.filter((d) => d.action_required && d.status === "ready" && open.some((e) => e.document_id === d.id));
  const counts: Record<string, number> = { documents: D.length, dates: open.length, emails: M.length };
  const a = age(ward.birth_date);

  return (
    <main className="px-6 sm:px-12 py-10 max-w-5xl w-full">
      <header className="flex flex-wrap items-start gap-5 rise">
        <Avatar first={ward.first_name} last={ward.last_name} size="lg" />
        <div className="flex-1 min-w-0">
          <h1 className="font-display text-4xl tracking-tight leading-tight">
            {ward.first_name} {ward.last_name}
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            {[a !== null ? `${a} years` : null, ward.residence, ward.case_number ? `${ward.court ?? "Court"} · ${ward.case_number}` : null].filter(Boolean).join(" · ")}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {overdue.length > 0 && <Tag tone="alert">{overdue.length} overdue</Tag>}
            {next[0] && <Tag tone="brick">next: {fmtDate(next[0].due_date, { day: "numeric", month: "short" })}</Tag>}
            {ward.review_due && ward.review_due < isoInDays(180) && (
              <Tag tone="ink">court review by {fmtDate(ward.review_due)}</Tag>
            )}
          </div>
        </div>
      </header>

      <nav className="mt-8 flex gap-1 border-b border-rule overflow-x-auto" aria-label="Sections">
        {TABS.map(([key, label]) => (
          <Link
            key={key}
            href={`/app/wards/${id}?tab=${key}`}
            aria-current={tab === key ? "page" : undefined}
            className={`px-3 py-2.5 text-sm whitespace-nowrap border-b-2 -mb-px transition-colors ${
              tab === key ? "border-brick text-ink font-medium" : "border-transparent text-ink-soft hover:text-ink"
            }`}
          >
            {label}
            {counts[key] ? <span className="ml-1.5 text-[12px] text-ink-faint tabular-nums">{counts[key]}</span> : null}
          </Link>
        ))}
      </nav>

      <div className="mt-8">
        {tab === "overview" && (
          <>
            <DropZone userId={user.id} wardId={id} compact />
            <div className="mt-10 grid lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] gap-x-12">
              <div>
                {overdue.length > 0 && (
                  <Section title="Overdue">
                    <EventList events={overdue} />
                  </Section>
                )}
                <Section title="Coming up" action={<Link href={`/app/wards/${id}?tab=dates`} className="text-[13px] text-brick">All dates</Link>}>
                  <EventList events={next.slice(0, 6)} empty="No open dates." />
                </Section>
              </div>
              <div>
                {actionDocs.length > 0 && (
                  <Section title="Letters waiting for action">
                    <DocList docs={actionDocs.slice(0, 4)} />
                  </Section>
                )}
                <Section title="Latest documents" action={<Link href={`/app/wards/${id}?tab=documents`} className="text-[13px] text-brick">All</Link>}>
                  <DocList docs={D.slice(0, 5)} empty="Drop the first letter above." />
                </Section>
              </div>
            </div>
          </>
        )}

        {tab === "documents" && (
          <>
            <DropZone userId={user.id} wardId={id} compact />
            <div className="mt-8">
              <DocList docs={D} empty="No documents yet." />
            </div>
          </>
        )}

        {tab === "dates" && (
          <>
            <form action={addEvent} className="flex flex-wrap items-end gap-2 rounded-lg border border-rule bg-sheet p-3">
              <input type="hidden" name="ward_id" value={id} />
              <label className="flex-1 min-w-48">
                <span className="block text-[12px] text-ink-faint mb-1">Add a date by hand</span>
                <input name="title" required placeholder="e.g. Visit at the care home" className="w-full h-9 rounded-md border border-rule-strong bg-paper px-2.5 text-sm outline-none focus:border-brick" />
              </label>
              <input name="due_date" type="date" required className="h-9 rounded-md border border-rule-strong bg-paper px-2 text-sm outline-none focus:border-brick" />
              <select name="kind" className="h-9 rounded-md border border-rule-strong bg-paper px-2 text-sm">
                <option value="deadline">Deadline</option>
                <option value="appointment">Appointment</option>
                <option value="hearing">Hearing</option>
                <option value="payment">Payment</option>
                <option value="renewal">Renewal</option>
              </select>
              <button className="h-9 px-4 rounded-md bg-brick text-sheet text-sm font-medium hover:bg-brick-deep cursor-pointer">Add</button>
            </form>
            <Section title={`Open (${open.length})`}>
              <EventList events={open} empty="No open dates." />
            </Section>
            <Section title="Done">
              <EventList events={E.filter((e) => e.status === "done").reverse()} empty="Nothing ticked off yet." />
            </Section>
          </>
        )}

        {tab === "emails" && (
          <>
            <p className="text-sm text-ink-soft mb-4">Drop .eml files into the documents area to file e-mails here.</p>
            {M.length === 0 ? (
              <p className="text-sm text-ink-faint">No e-mails yet.</p>
            ) : (
              <ul className="divide-y divide-rule border-y border-rule">
                {M.map((m) => (
                  <li key={m.id} className="py-4">
                    <details className="group">
                      <summary className="cursor-pointer list-none grid grid-cols-[92px_minmax(0,1fr)] gap-3">
                        <span className="text-[13px] text-ink-soft tabular-nums">{fmtDate(m.sent_at, { day: "numeric", month: "short", year: "2-digit" })}</span>
                        <span className="min-w-0">
                          <span className="block text-[15px] truncate group-open:whitespace-normal">{m.subject ?? "(no subject)"}</span>
                          <span className="block text-[12px] text-ink-faint truncate">
                            {m.direction === "out" ? `to ${m.to_address}` : `from ${m.from_address}`}
                          </span>
                        </span>
                      </summary>
                      <pre className="mt-3 ml-[104px] whitespace-pre-wrap font-sans text-[14px] text-ink-soft leading-relaxed">{m.body}</pre>
                      {m.document_id && (
                        <Link href={`/app/documents/${m.document_id}`} className="ml-[104px] text-[13px] text-brick">
                          Open as document
                        </Link>
                      )}
                    </details>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}

        {tab === "details" && (
          <>
            <dl className="grid sm:grid-cols-2 gap-x-10 border-t border-rule max-w-3xl">
              {[
                ["Born", ward.birth_date ? `${fmtDate(ward.birth_date)}${a !== null ? ` (${a})` : ""}` : null],
                ["Address", ward.address],
                ["Lives in", ward.residence],
                ["Phone", ward.phone],
                ["Health insurance", ward.health_insurance],
                ["Court", ward.court],
                ["Case number", ward.case_number],
                ["Guardian since", ward.guardianship_since ? fmtDate(ward.guardianship_since) : null],
                ["Court review due", ward.review_due ? fmtDate(ward.review_due) : null],
              ].map(([k, v]) => (
                <div key={k} className="py-3 border-b border-rule">
                  <dt className="text-[12px] text-ink-faint">{k}</dt>
                  <dd className="text-[15px] mt-0.5">{v || "–"}</dd>
                </div>
              ))}
            </dl>
            {ward.scope.length > 0 && (
              <Section title="Scope of guardianship">
                <ul className="py-3 space-y-1.5 text-[15px]">
                  {ward.scope.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </Section>
            )}
            {ward.notes && (
              <Section title="Notes">
                <p className="py-3 text-[15px] text-ink-soft whitespace-pre-wrap max-w-prose">{ward.notes}</p>
              </Section>
            )}
            <form action={deleteWard} className="mt-12">
              <input type="hidden" name="ward_id" value={id} />
              <button className="text-[13px] text-alert hover:underline underline-offset-4 cursor-pointer">Delete this person and all their documents</button>
            </form>
          </>
        )}
      </div>
    </main>
  );
}

export async function generateMetadata({ params }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const { supabase } = await requireUser();
  const { data } = await supabase.from("wards").select("first_name, last_name").eq("id", id).single();
  return { title: data ? `${data.first_name} ${data.last_name} · Rhein-Hilfe Desk` : "Rhein-Hilfe Desk" };
}
