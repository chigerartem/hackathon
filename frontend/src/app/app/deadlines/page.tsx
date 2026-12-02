import { requireUser } from "@/lib/supabase/server";
import { EventList, Section } from "@/components/lists";
import { today, isoInDays } from "@/lib/format";
import type { EventRow } from "@/lib/types";

export const instant = false;
export const metadata = { title: "Deadlines · Rhein-Hilfe Desk" };

export default async function DeadlinesPage() {
  const { supabase } = await requireUser();
  const [{ data: events }, { data: wards }] = await Promise.all([
    supabase.from("events").select("*").eq("status", "open").order("due_date").order("due_time", { nullsFirst: true }),
    supabase.from("wards").select("id, first_name, last_name"),
  ]);
  const names = Object.fromEntries((wards ?? []).map((w) => [w.id, `${w.first_name} ${w.last_name}`]));
  const E = (events ?? []) as EventRow[];
  const t = today();
  const week = isoInDays(7);
  const month = isoInDays(31);
  const groups: [string, EventRow[]][] = [
    ["Overdue", E.filter((e) => e.due_date < t)],
    ["This week", E.filter((e) => e.due_date >= t && e.due_date <= week)],
    ["Next 30 days", E.filter((e) => e.due_date > week && e.due_date <= month)],
    ["Later", E.filter((e) => e.due_date > month)],
  ];
  return (
    <main className="px-6 sm:px-12 py-10 max-w-3xl w-full">
      <h1 className="font-display text-4xl tracking-tight rise">Deadlines &amp; calendar</h1>
      <p className="mt-2 text-ink-soft">Every open date for everyone you look after. Calendar sync comes next.</p>
      <div className="mt-8">
        {groups.map(([title, list]) =>
          list.length ? (
            <Section key={title} title={`${title} (${list.length})`}>
              <EventList events={list} wardNames={names} />
            </Section>
          ) : null,
        )}
        {!E.length && <p className="text-ink-faint">No open dates.</p>}
      </div>
    </main>
  );
}
