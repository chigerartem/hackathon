import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import Graph from "@/components/graph";
import { DocList, EventList, Heading } from "@/components/lists";
import { UploadButton } from "@/components/uploader";
import { addEvent, deleteWard } from "@/app/actions/data";
import { wardGraph } from "@/lib/graph";
import { EXAMPLE_GUARDIAN } from "@/lib/example";
import { age, fmtDate, today } from "@/lib/format";
import type { DocumentRow, EmailRow, EventRow, Ward } from "@/lib/types";

export const instant = false;

const TABS = [
  ["letters", "Letters"],
  ["dates", "Dates"],
  ["emails", "E-mails"],
  ["details", "Details"],
] as const;

export default async function WardPage({ params, searchParams }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const tab = String((await searchParams).tab ?? "letters");
  const { supabase, user } = await requireUser();
  const { data: ward } = await supabase.from("wards").select("*").eq("id", id).single<Ward>();
  if (!ward) notFound();
  const [{ data: docs }, { data: events }, { data: emails }, { data: profile }] = await Promise.all([
    supabase.from("documents").select("*").eq("ward_id", id).order("document_date", { ascending: false, nullsFirst: true }).order("created_at", { ascending: false }),
    supabase.from("events").select("*").eq("ward_id", id).order("due_date"),
    supabase.from("emails").select("*").eq("ward_id", id).order("sent_at", { ascending: false }),
    supabase.from("profiles").select("full_name").eq("id", user.id).single(),
  ]);
  const D = (docs ?? []) as DocumentRow[];
  const E = (events ?? []) as EventRow[];
  const M = (emails ?? []) as EmailRow[];
  const t = today();
  const open = E.filter((e) => e.status === "open");
  const overdue = open.filter((e) => e.due_date < t);
  const { nodes, links } = wardGraph(ward, D, E, M, [EXAMPLE_GUARDIAN, profile?.full_name ?? ""]);
  const a = age(ward.birth_date);
  const counts: Record<string, number> = { letters: D.length, dates: open.length, emails: M.length };

  return (
    <main className="flex-1 flex flex-col min-w-0">
      <header className="min-h-12 shrink-0 flex flex-wrap items-center justify-between gap-3 px-5 py-2 border-b border-line">
        <div className="min-w-0">
          <h1 className="text-[15px] font-medium">
            {ward.first_name} {ward.last_name}
          </h1>
          <p className="font-mono text-[11px] text-faint truncate">
            {[a !== null ? `${a}y` : null, ward.residence?.split(" (")[0], ward.case_number, ward.court?.split(" – ")[0]].filter(Boolean).join(" · ")}
            {overdue.length ? <span className="text-danger"> · {overdue.length} overdue</span> : null}
          </p>
        </div>
        <UploadButton label="Upload for this person" />
      </header>

      <div className="grid xl:grid-cols-[minmax(0,1fr)_340px] border-b border-line">
        <div className="border-b xl:border-b-0 xl:border-r border-line">
          <Graph nodes={nodes} links={links} height={440} />
        </div>
        <aside className="px-5 py-4 space-y-6 xl:max-h-[440px] overflow-y-auto">
          {overdue.length > 0 && (
            <section>
              <Heading>overdue</Heading>
              <EventList events={overdue} />
            </section>
          )}
          <section>
            <Heading>next</Heading>
            <EventList events={open.filter((e) => e.due_date >= t).slice(0, 5)} empty="no open dates" />
          </section>
        </aside>
      </div>

      <nav className="px-5 flex gap-5 border-b border-line" aria-label="Sections">
        {TABS.map(([key, label]) => (
          <Link
            key={key}
            href={`/app/wards/${id}?tab=${key}`}
            aria-current={tab === key ? "page" : undefined}
            className={`h-10 inline-flex items-center gap-1.5 text-[13px] border-b -mb-px transition-colors ${
              tab === key ? "border-fg text-fg" : "border-transparent text-muted hover:text-fg"
            }`}
          >
            {label}
            {counts[key] ? <span className="font-mono text-[11px] text-faint">{counts[key]}</span> : null}
          </Link>
        ))}
      </nav>

      <div className="px-5 py-5 max-w-4xl">
        {tab === "letters" && <DocList docs={D} empty="no letters yet · drop one anywhere on this page" />}

        {tab === "dates" && (
          <>
            <form action={addEvent} className="flex flex-wrap items-center gap-2 pb-4">
              <input type="hidden" name="ward_id" value={id} />
              <input name="title" required placeholder="add a date by hand" className="flex-1 min-w-52 h-8 rounded-lg border border-line bg-transparent px-2.5 text-[13px] placeholder:text-faint outline-none focus:border-line-strong" />
              <input name="due_date" type="date" required className="h-8 rounded-lg border border-line bg-transparent px-2 font-mono text-[12px] outline-none focus:border-line-strong" />
              <select name="kind" className="h-8 rounded-lg border border-line bg-panel px-2 text-[12px]">
                <option value="deadline">deadline</option>
                <option value="appointment">appointment</option>
                <option value="hearing">hearing</option>
                <option value="payment">payment</option>
                <option value="renewal">renewal</option>
              </select>
              <button className="h-8 px-3 rounded-lg bg-fg text-bg text-[12px] cursor-pointer">Add</button>
            </form>
            <Heading>open · {open.length}</Heading>
            <EventList events={open} empty="no open dates" />
            <div className="mt-8">
              <Heading>done</Heading>
              <EventList events={E.filter((e) => e.status === "done").reverse()} empty="nothing ticked off yet" />
            </div>
          </>
        )}

        {tab === "emails" &&
          (M.length === 0 ? (
            <p className="font-mono text-[12px] text-faint">no e-mails · drop .eml files to file them here</p>
          ) : (
            <ul>
              {M.map((m) => (
                <li key={m.id} className="border-b border-line">
                  <details className="group py-2">
                    <summary className="cursor-pointer list-none grid grid-cols-[64px_minmax(0,1fr)] gap-3">
                      <span className="font-mono text-[12px] text-faint leading-5">{fmtDate(m.sent_at, { day: "2-digit", month: "short", year: "2-digit" })}</span>
                      <span className="min-w-0 leading-5">
                        <span className="block text-[13px] truncate group-open:whitespace-normal">{m.subject ?? "(no subject)"}</span>
                        <span className="block font-mono text-[11px] text-faint truncate">{m.direction === "out" ? `→ ${m.to_address}` : `← ${m.from_address}`}</span>
                      </span>
                    </summary>
                    <pre className="mt-3 ml-[76px] whitespace-pre-wrap font-sans text-[13px] text-muted leading-relaxed">{m.body}</pre>
                  </details>
                </li>
              ))}
            </ul>
          ))}

        {tab === "details" && (
          <>
            <dl className="grid sm:grid-cols-[160px_minmax(0,1fr)] gap-x-6">
              {[
                ["born", ward.birth_date ? `${fmtDate(ward.birth_date)}${a !== null ? ` (${a})` : ""}` : null],
                ["address", ward.address],
                ["lives in", ward.residence],
                ["phone", ward.phone],
                ["health insurance", ward.health_insurance],
                ["court", ward.court],
                ["case number", ward.case_number],
                ["guardian since", ward.guardianship_since ? fmtDate(ward.guardianship_since) : null],
                ["court review due", ward.review_due ? fmtDate(ward.review_due) : null],
                ["scope", ward.scope.length ? ward.scope.join("\n") : null],
                ["notes", ward.notes],
              ].map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="py-2 border-b border-line font-mono text-[11px] text-faint">{k}</dt>
                  <dd className="py-2 border-b border-line text-[13px] whitespace-pre-wrap">{v || "–"}</dd>
                </div>
              ))}
            </dl>
            <form action={deleteWard} className="mt-8">
              <input type="hidden" name="ward_id" value={id} />
              <button className="font-mono text-[11px] text-faint hover:text-danger cursor-pointer">delete this person and all their letters</button>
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
