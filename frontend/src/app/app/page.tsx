import Link from "next/link";
import { requireUser } from "@/lib/supabase/server";
import DropBox from "@/components/drop-box";
import { Agenda, DocList, EventsByPerson, Heading } from "@/components/lists";
import { isoInDays, today } from "@/lib/format";
import type { DocumentRow, EventRow } from "@/lib/types";
import { loadExampleCaseload } from "@/app/actions/example";

export const instant = false;
export const metadata = { title: "Home · Rhein-Hilfe Desk" };

function greeting() {
  const h = Number(new Intl.DateTimeFormat("en-GB", { hour: "numeric", hour12: false, timeZone: "Europe/Berlin" }).format(new Date()));
  return h < 5 ? "Good evening" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

export default async function HomePage() {
  const { supabase, user } = await requireUser();
  const [{ data: wards }, { data: events }, { data: recent }, { count: inbox }, { count: docCount }, { data: openLinks }] = await Promise.all([
    supabase.from("wards").select("id, first_name, last_name").order("last_name"),
    supabase.from("events").select("*").eq("status", "open").lte("due_date", isoInDays(14)).order("due_date"),
    supabase.from("documents").select("*").order("created_at", { ascending: false }).limit(6),
    supabase.from("documents").select("id", { count: "exact", head: true }).is("ward_id", null),
    supabase.from("documents").select("id", { count: "exact", head: true }),
    supabase.from("events").select("document_id").eq("status", "open").not("document_id", "is", null),
  ]);
  const openDocIds = new Set((openLinks ?? []).map((e) => e.document_id as string));
  const name = user.user_metadata?.sandbox ? "" : String(user.user_metadata?.full_name ?? "").split(" ")[0];

  if (!wards?.length) {
    return (
      <main className="flex-1 grid place-items-center p-10">
        <div className="w-full max-w-2xl">
          <h1 className="font-serif text-[30px] text-center">{greeting()}{name ? `, ${name}` : ""}</h1>
          <p className="mt-2 text-center text-muted">Add the people you look after, or load an example caseload of 15 fictional people.</p>
          <div className="mt-6 flex justify-center gap-2">
            <Link href="/app/wards/new" className="h-9 px-4 grid place-items-center rounded-lg border border-line-strong text-[13px] hover:bg-raise">
              Add a person
            </Link>
            <form action={loadExampleCaseload}>
              <button className="h-9 px-4 rounded-lg bg-fg text-bg text-[13px] cursor-pointer">Load example</button>
            </form>
          </div>
        </div>
      </main>
    );
  }

  const E = (events ?? []) as EventRow[];
  const t = today();
  const overdue = E.filter((e) => e.due_date < t);
  const soon = E.filter((e) => e.due_date >= t);
  const names = Object.fromEntries(wards.map((w) => [w.id, `${w.first_name} ${w.last_name}`]));
  const tiles: [string, number, string, string, string][] = [
    ["Overdue", overdue.length, "text-danger", "/app/deadlines", "missed – act now"],
    ["Due in 14 days", soon.length, "text-accent", "/app/deadlines", "coming up"],
    ["Unassigned", inbox ?? 0, inbox ? "text-accent" : "text-fg", "/app/inbox", "letters without a person"],
    ["Letters on file", docCount ?? 0, "text-fg", "/app/deadlines", `for ${wards.length} people`],
  ];

  return (
    <main className="flex-1 overflow-y-auto">
      <div className="mx-auto w-full max-w-4xl px-6 pt-[9vh] pb-24">
        <h1 className="font-serif text-[32px] tracking-tight text-center">
          {greeting()}
          {name ? `, ${name}` : ""}
        </h1>
        <p className="mt-2 text-center text-muted">
          {overdue.length ? (
            <>
              <span className="text-danger">{overdue.length} overdue</span> and {soon.length} due in the next two weeks.
            </>
          ) : soon.length ? (
            `${soon.length} things due in the next two weeks.`
          ) : (
            "Nothing due in the next two weeks."
          )}
        </p>

        <div className="mt-8">
          <DropBox hint="The AI reads each one, finds the person, files it into their folders and adds the dates." />
        </div>

        <div className="mt-6 grid grid-cols-2 sm:grid-cols-4 gap-2">
          {tiles.map(([label, n, tone, href, hint]) => (
            <Link key={label} href={href} className="rounded-xl bg-panel border border-line px-4 py-3.5 hover:border-line-strong transition-colors">
              <span className={`block text-[26px] leading-none font-medium ${n ? tone : "text-faint"}`}>{n}</span>
              <span className="block mt-2 text-[13px] text-fg">{label}</span>
              <span className="block text-[12px] text-faint">{hint}</span>
            </Link>
          ))}
        </div>

        <div className="mt-12 space-y-10">
          {overdue.length > 0 && (
            <section>
              <Heading hint="Grouped by person. “Mark done” can be undone for 5 seconds.">Overdue · act now</Heading>
              <div className="mt-4">
                <EventsByPerson events={overdue} wardNames={names} />
              </div>
            </section>
          )}
          <section>
            <Heading
              hint="Deadlines, appointments and payments the AI found in the post."
              action={<Link href="/app/deadlines" className="text-[13px] text-muted hover:text-fg">All dates →</Link>}
            >
              Next two weeks
            </Heading>
            <div className="mt-4">
              <Agenda events={soon} wardNames={names} />
            </div>
          </section>
          <section>
            <Heading hint="The last letters you uploaded and where the AI filed them.">Recently filed</Heading>
            <DocList docs={(recent ?? []) as DocumentRow[]} wardNames={names} openDocIds={openDocIds} empty="Nothing uploaded yet" />
          </section>
        </div>
      </div>
    </main>
  );
}
