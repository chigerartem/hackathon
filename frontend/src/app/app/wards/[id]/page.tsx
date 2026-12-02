import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import Graph from "@/components/graph";
import { DocList, EventList, Heading } from "@/components/lists";
import { UploadButton } from "@/components/uploader";
import { addEvent, deleteWard } from "@/app/actions/data";
import { wardGraph } from "@/lib/graph";
import { EXAMPLE_GUARDIAN } from "@/lib/example";
import { age, fmtDate, isoInDays, today } from "@/lib/format";
import { FOLDERS, folderOf, type DocumentRow, type EmailRow, type EventRow, type Ward } from "@/lib/types";

export const instant = false;

const TABS = [
  ["letters", "Folders"],
  ["graph", "Connections"],
  ["dates", "Dates"],
  ["emails", "E-mails"],
  ["details", "Details"],
] as const;

export default async function WardPage({ params, searchParams }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const sp = await searchParams;
  const tab = String(sp.tab ?? "letters");
  const folder = String(sp.folder ?? "all");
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
  const soon = open.filter((e) => e.due_date >= t && e.due_date <= isoInDays(14));
  const later = open.filter((e) => e.due_date > isoInDays(14));
  const openDocIds = new Set(open.map((e) => e.document_id).filter(Boolean));
  const needAction = D.filter((d) => d.action_required && openDocIds.has(d.id));
  const byFolder = new Map(FOLDERS.map((f) => [f.key, D.filter((d) => folderOf(d.doc_type) === f.key)]));
  const shownFolders = FOLDERS.filter((f) => (folder === "all" ? byFolder.get(f.key)!.length > 0 : f.key === folder));
  const tiles: [string, number, string][] = [
    ["Overdue", overdue.length, "text-danger"],
    ["Due in 14 days", soon.length, "text-accent"],
    ["Letters needing action", needAction.length, "text-accent"],
    ["Open later", later.length, "text-fg"],
  ];

  return (
    <main className="flex-1 flex flex-col min-w-0">
      <header className="shrink-0 flex flex-wrap items-end justify-between gap-3 px-8 pt-8 pb-5">
        <div className="min-w-0">
          <h1 className="font-serif text-[28px] tracking-tight leading-tight">
            {ward.first_name} {ward.last_name}
          </h1>
          <p className="mt-1 text-[13px] text-faint truncate">
            {[a !== null ? `${a} years` : null, ward.residence?.split(" (")[0], ward.court?.split(" – ")[0], ward.case_number].filter(Boolean).join(" · ")}
          </p>
        </div>
        <UploadButton label="Upload for this person" />
      </header>

      <section className="px-8 pb-8" aria-label="Status">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-2 max-w-4xl">
          {tiles.map(([label, n, tone]) => (
            <div key={label} className="rounded-xl border border-line px-3.5 py-3">
              <span className={`block text-[22px] leading-none ${n ? tone : "text-faint"}`}>{n}</span>
              <span className="block mt-1.5 text-[12px] text-faint">{label}</span>
            </div>
          ))}
        </div>
        <div className="mt-6 max-w-4xl">
          <Heading>What needs doing</Heading>
          {overdue.length + soon.length > 0 ? (
            <EventList events={[...overdue, ...soon]} />
          ) : (
            <p className="py-3 text-[14px] text-ok">Nothing to do in the next two weeks.</p>
          )}
        </div>
      </section>

      <nav className="px-8 flex gap-6 border-b border-line" aria-label="Sections">
        {TABS.map(([key, label]) => (
          <Link
            key={key}
            href={`/app/wards/${id}?tab=${key}`}
            aria-current={tab === key ? "page" : undefined}
            className={`h-10 inline-flex items-center gap-1.5 text-[14px] border-b-2 -mb-px transition-colors ${
              tab === key ? "border-fg text-fg" : "border-transparent text-muted hover:text-fg"
            }`}
          >
            {label}
            {counts[key] ? <span className="text-[12px] text-faint">{counts[key]}</span> : null}
          </Link>
        ))}
      </nav>

      <div className={`px-8 py-6 ${tab === "graph" ? "" : "max-w-4xl"}`}>
        {tab === "letters" && (
          <>
            <div className="flex flex-wrap gap-1.5 pb-6">
              {[{ key: "all", label: "All" }, ...FOLDERS].map((f) => {
                const n = f.key === "all" ? D.length : byFolder.get(f.key as (typeof FOLDERS)[number]["key"])!.length;
                const active = folder === f.key;
                return (
                  <Link
                    key={f.key}
                    href={`/app/wards/${id}?tab=letters&folder=${f.key}`}
                    className={`h-8 px-3 inline-flex items-center gap-1.5 rounded-full text-[13px] border transition-colors ${
                      active ? "bg-fg text-bg border-fg" : n ? "border-line text-muted hover:text-fg hover:border-line-strong" : "border-line/50 text-faint"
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
                {shownFolders.map((f) => (
                  <section key={f.key}>
                    <Heading>
                      {f.label} · {byFolder.get(f.key)!.length}
                    </Heading>
                    <DocList docs={byFolder.get(f.key)!} empty="Nothing in this folder" />
                  </section>
                ))}
              </div>
            )}
          </>
        )}

        {tab === "graph" && (
          <div className="rounded-2xl border border-line overflow-hidden -mx-2">
            <Graph nodes={nodes} links={links} height={620} />
          </div>
        )}

        {tab === "dates" && (
          <>
            <form action={addEvent} className="flex flex-wrap items-center gap-2 pb-4">
              <input type="hidden" name="ward_id" value={id} />
              <input name="title" required placeholder="add a date by hand" className="flex-1 min-w-52 h-8 rounded-lg border border-line bg-transparent px-2.5 text-[13px] placeholder:text-faint outline-none focus:border-line-strong" />
              <input name="due_date" type="date" required className="h-8 rounded-lg border border-line bg-transparent px-2 text-[12px] outline-none focus:border-line-strong" />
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
            <p className="text-[12px] text-faint">no e-mails · drop .eml files to file them here</p>
          ) : (
            <ul>
              {M.map((m) => (
                <li key={m.id} className="border-b border-line">
                  <details className="group py-2">
                    <summary className="cursor-pointer list-none grid grid-cols-[64px_minmax(0,1fr)] gap-3">
                      <span className="text-[12px] text-faint leading-5">{fmtDate(m.sent_at, { day: "2-digit", month: "short", year: "2-digit" })}</span>
                      <span className="min-w-0 leading-5">
                        <span className="block text-[13px] truncate group-open:whitespace-normal">{m.subject ?? "(no subject)"}</span>
                        <span className="block text-[12px] text-faint truncate">{m.direction === "out" ? `→ ${m.to_address}` : `← ${m.from_address}`}</span>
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
                  <dt className="py-2 border-b border-line text-[12px] text-faint">{k}</dt>
                  <dd className="py-2 border-b border-line text-[13px] whitespace-pre-wrap">{v || "–"}</dd>
                </div>
              ))}
            </dl>
            <form action={deleteWard} className="mt-8">
              <input type="hidden" name="ward_id" value={id} />
              <button className="text-[12px] text-faint hover:text-danger cursor-pointer">delete this person and all their letters</button>
            </form>
          </>
        )}
      </div>
    </main>
  );
}

function FolderIcon() {
  return (
    <svg viewBox="0 0 20 20" className="size-[15px]" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" aria-hidden>
      <path d="M3 6a1 1 0 0 1 1-1h4l1.5 2H16a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" />
    </svg>
  );
}

export async function generateMetadata({ params }: PageProps<"/app/wards/[id]">) {
  const { id } = await params;
  const { supabase } = await requireUser();
  const { data } = await supabase.from("wards").select("first_name, last_name").eq("id", id).single();
  return { title: data ? `${data.first_name} ${data.last_name} · Rhein-Hilfe Desk` : "Rhein-Hilfe Desk" };
}
