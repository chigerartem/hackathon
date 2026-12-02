import Link from "next/link";
import { requireUser } from "@/lib/supabase/server";
import DropZone from "@/components/drop-zone";
import { DocList, EventList, Section } from "@/components/lists";
import { today, isoInDays } from "@/lib/format";
import type { DocumentRow, EventRow } from "@/lib/types";
import { loadExampleCaseload, removeExampleData } from "@/app/actions/example";

export const instant = false;
export const metadata = { title: "Overview · Rhein-Hilfe Desk" };

export default async function Overview() {
  const { supabase, user } = await requireUser();
  const horizon = isoInDays(21);
  const [{ data: wards }, { data: events }, { data: docs }, { count: unassigned }, { data: profile }] = await Promise.all([
    supabase.from("wards").select("id, first_name, last_name"),
    supabase.from("events").select("*").eq("status", "open").lte("due_date", horizon).order("due_date").limit(40),
    supabase.from("documents").select("*").order("created_at", { ascending: false }).order("document_date", { ascending: false, nullsFirst: false }).limit(8),
    supabase.from("documents").select("id", { count: "exact", head: true }).is("ward_id", null),
    supabase.from("profiles").select("full_name").eq("id", user.id).single(),
  ]);
  const { count: exampleDocs } = await supabase.from("documents").select("id", { count: "exact", head: true }).eq("source", "example");
  const names = Object.fromEntries((wards ?? []).map((w) => [w.id, `${w.first_name} ${w.last_name}`]));
  const t = today();
  const ev = (events ?? []) as EventRow[];
  const overdue = ev.filter((e) => e.due_date < t);
  const upcoming = ev.filter((e) => e.due_date >= t);
  const first = (profile?.full_name || "").split(" ")[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  if (!wards?.length) {
    return (
      <main className="px-6 sm:px-12 py-12 max-w-3xl rise">
        <h1 className="font-display text-4xl tracking-tight">{greeting}{first ? `, ${first}` : ""}.</h1>
        <p className="mt-3 text-ink-soft max-w-prose">
          Your desk is empty. Add the people you look after, then drop their post in. Each letter is read, summarised and filed, and its deadlines go into your calendar.
        </p>
        <div className="mt-10 grid sm:grid-cols-2 gap-px bg-rule rounded-lg overflow-hidden border border-rule">
          <Link href="/app/wards/new" className="bg-sheet p-6 hover:bg-paper transition-colors">
            <span className="block font-display text-2xl">Add a person</span>
            <span className="block mt-2 text-sm text-ink-soft">Name, birth date, court file number. Takes a minute.</span>
          </Link>
          <form action={loadExampleCaseload} className="bg-sheet">
            <button className="w-full h-full text-left p-6 hover:bg-paper transition-colors cursor-pointer">
              <span className="block font-display text-2xl">Load an example caseload</span>
              <span className="block mt-2 text-sm text-ink-soft">15 fictional people with letters, deadlines and e-mails, to see how it works.</span>
            </button>
          </form>
        </div>
      </main>
    );
  }

  return (
    <main className="px-6 sm:px-12 py-10 max-w-4xl w-full">
      <h1 className="font-display text-4xl tracking-tight rise">{greeting}{first ? `, ${first}` : ""}.</h1>
      <p className="mt-2 text-ink-soft rise">
        {overdue.length ? `${overdue.length} overdue, ` : ""}
        {upcoming.length} due in the next three weeks across {wards.length} people.
        {unassigned ? (
          <>
            {" "}
            <Link href="/app/inbox" className="text-brick underline underline-offset-4">
              {unassigned} letter{unassigned > 1 ? "s need" : " needs"} a person
            </Link>
            .
          </>
        ) : null}
      </p>
      <div className="mt-8 rise">
        <DropZone userId={user.id} />
      </div>
      <div className="mt-10 grid lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] gap-x-12">
        <div>
          {overdue.length > 0 && (
            <Section title={`Overdue (${overdue.length})`}>
              <EventList events={overdue} wardNames={names} />
            </Section>
          )}
          <Section title="Next three weeks" action={<Link href="/app/deadlines" className="text-[13px] text-brick">All dates</Link>}>
            <EventList events={upcoming} wardNames={names} empty="Nothing due in the next three weeks." />
          </Section>
        </div>
        <Section title="Recently filed">
          <DocList docs={(docs ?? []) as DocumentRow[]} wardNames={names} />
        </Section>
      </div>
      {exampleDocs ? (
        <form action={removeExampleData} className="mt-16 border-t border-rule pt-4 text-[13px] text-ink-faint">
          This desk contains example data from the synthetic dataset.{" "}
          <button className="text-brick hover:text-brick-deep underline underline-offset-4 cursor-pointer">Remove example data</button>
        </form>
      ) : null}
    </main>
  );
}
