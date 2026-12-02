import Link from "next/link";
import { requireUser } from "@/lib/supabase/server";
import Graph from "@/components/graph";
import { EventList, Heading } from "@/components/lists";
import { UploadButton } from "@/components/uploader";
import { caseloadGraph } from "@/lib/graph";
import { EXAMPLE_GUARDIAN } from "@/lib/example";
import { isoInDays, today } from "@/lib/format";
import type { EventRow } from "@/lib/types";
import { loadExampleCaseload } from "@/app/actions/example";

export const instant = false;
export const metadata = { title: "Map · Rhein-Hilfe Desk" };

export default async function MapPage() {
  const { supabase, user } = await requireUser();
  const [{ data: wards }, { data: docs }, { data: events }, { data: profile }] = await Promise.all([
    supabase.from("wards").select("id, first_name, last_name").order("last_name"),
    supabase.from("documents").select("ward_id, sender, doc_type"),
    supabase.from("events").select("*").order("due_date"),
    supabase.from("profiles").select("full_name").eq("id", user.id).single(),
  ]);

  if (!wards?.length) {
    return (
      <main className="flex-1 grid place-items-center p-10">
        <div className="max-w-sm text-center">
          <p className="text-[15px]">No people yet.</p>
          <p className="mt-2 text-muted">Add the people you look after, or load the example caseload of 15 fictional wards.</p>
          <div className="mt-6 flex justify-center gap-2">
            <Link href="/app/wards/new" className="h-8 px-3 grid place-items-center rounded-lg border border-line-strong text-[13px] hover:border-muted">
              Add a person
            </Link>
            <form action={loadExampleCaseload}>
              <button className="h-8 px-3 rounded-lg bg-fg text-bg text-[13px] cursor-pointer">Load example</button>
            </form>
          </div>
        </div>
      </main>
    );
  }

  const E = (events ?? []) as EventRow[];
  const t = today();
  const open = E.filter((e) => e.status === "open");
  const overdue = open.filter((e) => e.due_date < t);
  const soon = open.filter((e) => e.due_date >= t && e.due_date <= isoInDays(21));
  const names = Object.fromEntries(wards.map((w) => [w.id, `${w.first_name} ${w.last_name}`]));
  const { nodes, links, orgCount } = caseloadGraph(wards, docs ?? [], E, "You", [EXAMPLE_GUARDIAN, profile?.full_name ?? ""]);

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <header className="h-12 shrink-0 flex items-center justify-between px-5 border-b border-line">
        <p className="font-mono text-[12px] text-faint">
          <span className="text-fg">{wards.length}</span> people · <span className="text-fg">{orgCount}</span> authorities &amp; senders ·{" "}
          <span className="text-fg">{docs?.length ?? 0}</span> letters · <span className="text-danger">{overdue.length}</span> overdue
        </p>
        <UploadButton label="Upload letters" />
      </header>
      <div className="flex-1 min-h-0 grid xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-h-[520px] border-b xl:border-b-0 xl:border-r border-line">
          <Graph nodes={nodes} links={links} height={720} />
        </div>
        <aside className="overflow-y-auto px-5 py-4 space-y-8 xl:max-h-[calc(100vh-3rem)]">
          {overdue.length > 0 && (
            <section>
              <Heading>overdue · {overdue.length}</Heading>
              <EventList events={overdue} wardNames={names} />
            </section>
          )}
          <section>
            <Heading action={<Link href="/app/deadlines" className="font-mono text-[11px] text-faint hover:text-fg">all →</Link>}>
              next 3 weeks · {soon.length}
            </Heading>
            <EventList events={soon} wardNames={names} empty="nothing due in 3 weeks" />
          </section>
          <p className="font-mono text-[11px] text-faint leading-relaxed">Drop letters anywhere on this page. The AI reads them, finds the person and adds the dates.</p>
        </aside>
      </div>
    </main>
  );
}
