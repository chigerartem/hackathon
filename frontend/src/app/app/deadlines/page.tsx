import { requireUser } from "@/lib/supabase/server";
import { EventList, Heading } from "@/components/lists";
import { isoInDays, today } from "@/lib/format";
import type { EventRow } from "@/lib/types";

export const instant = false;
export const metadata = { title: "Dates · Rhein-Hilfe Desk" };

export default async function DatesPage() {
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
    ["overdue", E.filter((e) => e.due_date < t)],
    ["this week", E.filter((e) => e.due_date >= t && e.due_date <= week)],
    ["next 30 days", E.filter((e) => e.due_date > week && e.due_date <= month)],
    ["later", E.filter((e) => e.due_date > month)],
  ];
  return (
    <main className="flex-1 flex flex-col">
      <header className="h-12 shrink-0 flex items-center px-5 border-b border-line">
        <p className="font-mono text-[12px] text-faint">
          <span className="text-fg">{E.length}</span> open dates across {wards?.length ?? 0} people · calendar sync next
        </p>
      </header>
      <div className="px-5 py-5 max-w-3xl space-y-8">
        {groups.map(([title, list]) =>
          list.length ? (
            <section key={title}>
              <Heading>
                {title} · {list.length}
              </Heading>
              <EventList events={list} wardNames={names} />
            </section>
          ) : null,
        )}
        {!E.length && <p className="font-mono text-[12px] text-faint">no open dates</p>}
      </div>
    </main>
  );
}
