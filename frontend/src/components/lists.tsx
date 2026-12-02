import Link from "next/link";
import { DOC_TYPE_LABEL, KIND_LABEL, type DocumentRow, type EventRow } from "@/lib/types";
import { daysFrom, fmtDate } from "@/lib/format";
import { Glyph } from "./brand";
import DoneButton from "./done-button";

type Tone = "danger" | "accent" | "ok" | "neutral";
const PILL: Record<Tone, string> = {
  danger: "bg-danger-dim text-danger",
  accent: "bg-accent-dim text-accent",
  ok: "bg-ok-dim text-ok",
  neutral: "bg-raise text-muted",
};

/** Small coloured status label – the one place where colour carries meaning. */
export function Pill({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return <span className={`shrink-0 inline-flex items-center h-6 px-2.5 rounded-full text-[12px] whitespace-nowrap ${PILL[tone]}`}>{children}</span>;
}

function due(e: EventRow): [Tone, string] {
  if (e.status === "done") return ["ok", "Done"];
  const n = daysFrom(e.due_date);
  if (n < 0) return ["danger", `${-n} ${n === -1 ? "day" : "days"} overdue`];
  if (n === 0) return ["danger", "Today"];
  if (n === 1) return ["accent", "Tomorrow"];
  if (n <= 14) return ["accent", `In ${n} days`];
  return ["neutral", `In ${n} days`];
}

const DOT: Record<Tone, string> = { danger: "bg-danger", accent: "bg-accent", ok: "bg-ok", neutral: "bg-line-strong" };

function EventRow({ e, wardName, showDate = true }: { e: EventRow; wardName?: string; showDate?: boolean }) {
  const [tone, label] = due(e);
  return (
    <li className={`flex items-center gap-3 py-2.5 border-b border-line last:border-0 ${e.status === "done" ? "opacity-55" : ""}`}>
      <span className={`size-2 rounded-full shrink-0 ${DOT[tone]}`} aria-hidden />
      <div className="flex-1 min-w-0">
        <p className={`text-[14px] leading-5 ${e.status === "done" ? "line-through" : ""}`}>{e.title}</p>
        <p className="mt-0.5 text-[12px] text-faint truncate">
          {[
            showDate ? fmtDate(e.due_date, { weekday: "short", day: "numeric", month: "short" }) : null,
            e.due_time ? e.due_time.slice(0, 5) : null,
            KIND_LABEL[e.kind].toLowerCase(),
          ]
            .filter(Boolean)
            .join(" · ")}
          {wardName && (
            <>
              {" · "}
              <Link href={`/app/wards/${e.ward_id}`} className="text-muted hover:text-fg">
                {wardName}
              </Link>
            </>
          )}
          {e.document_id && (
            <>
              {" · "}
              <Link href={`/app/documents/${e.document_id}`} className="text-muted hover:text-fg">
                open letter
              </Link>
            </>
          )}
        </p>
      </div>
      <Pill tone={tone}>{label}</Pill>
      <DoneButton id={e.id} done={e.status === "done"} />
    </li>
  );
}

export function EventList({ events, wardNames, empty = "Nothing due" }: { events: EventRow[]; wardNames?: Record<string, string>; empty?: string }) {
  if (!events.length) return <p className="py-3 text-[13px] text-faint">{empty}</p>;
  return (
    <ul>
      {events.map((e) => (
        <EventRow key={e.id} e={e} wardName={wardNames?.[e.ward_id]} />
      ))}
    </ul>
  );
}

/** Overdue items as one card per person, worst first – easier to work through than one long list. */
export function EventsByPerson({ events, wardNames }: { events: EventRow[]; wardNames: Record<string, string> }) {
  const groups = new Map<string, EventRow[]>();
  events.forEach((e) => groups.set(e.ward_id, [...(groups.get(e.ward_id) ?? []), e]));
  const sorted = [...groups.entries()].sort((a, b) => b[1].length - a[1].length || a[1][0].due_date.localeCompare(b[1][0].due_date));
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {sorted.map(([wardId, list]) => (
        <section key={wardId} className="rounded-2xl bg-panel border border-line px-4 pt-3 pb-1">
          <div className="flex items-center justify-between pb-1">
            <Link href={`/app/wards/${wardId}`} className="text-[14px] font-medium hover:underline underline-offset-2">
              {wardNames[wardId] ?? "Unknown"}
            </Link>
            <span className="text-[12px] text-danger">{list.length} overdue</span>
          </div>
          <ul>
            {list.map((e) => (
              <EventRow key={e.id} e={e} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

/** The next days as an agenda: one heading per day. */
export function Agenda({ events, wardNames }: { events: EventRow[]; wardNames: Record<string, string> }) {
  if (!events.length) return <p className="py-3 text-[13px] text-faint">Nothing due in the next two weeks</p>;
  const days = new Map<string, EventRow[]>();
  events.forEach((e) => days.set(e.due_date, [...(days.get(e.due_date) ?? []), e]));
  return (
    <div className="space-y-4">
      {[...days.entries()].map(([day, list]) => {
        const n = daysFrom(day);
        return (
          <section key={day} className="grid sm:grid-cols-[120px_minmax(0,1fr)] gap-x-4">
            <div className="pt-2.5">
              <p className={`text-[13px] font-medium ${n <= 1 ? "text-accent" : "text-fg"}`}>{n === 0 ? "Today" : n === 1 ? "Tomorrow" : fmtDate(day, { weekday: "long" })}</p>
              <p className="text-[12px] text-faint">{fmtDate(day, { day: "numeric", month: "long" })}</p>
            </div>
            <ul className="rounded-2xl bg-panel border border-line px-4">
              {list.map((e) => (
                <EventRow key={e.id} e={e} wardName={wardNames[e.ward_id]} showDate={false} />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

/** Letters. With `openDocIds`, each shows whether it still needs something from the guardian. */
export function DocList({
  docs,
  wardNames,
  openDocIds,
  empty = "No letters yet",
}: {
  docs: DocumentRow[];
  wardNames?: Record<string, string>;
  openDocIds?: Set<string>;
  empty?: string;
}) {
  if (!docs.length) return <p className="py-3 text-[13px] text-faint">{empty}</p>;
  return (
    <ul>
      {docs.map((d) => {
        const status: [Tone, string] | null =
          d.status === "processing"
            ? ["neutral", "Reading…"]
            : d.status === "failed"
              ? ["danger", "Failed"]
              : !d.ward_id
                ? ["accent", "Unassigned"]
                : d.action_required && (!openDocIds || openDocIds.has(d.id))
                  ? ["accent", "Action needed"]
                  : d.action_required
                    ? ["ok", "Handled"]
                    : openDocIds
                      ? ["neutral", "For info"]
                      : null;
        return (
          <li key={d.id}>
            <Link href={`/app/documents/${d.id}`} className="group flex items-start gap-3 py-3 border-b border-line">
              <Glyph kind="doc" className="size-3.5 mt-[3px]" color="var(--color-faint)" />
              <div className="flex-1 min-w-0">
                <p className="text-[14px] leading-5 truncate group-hover:underline underline-offset-2 decoration-line-strong">
                  {d.status === "processing" ? d.file_name : d.title ?? d.file_name}
                </p>
                <p className="mt-0.5 text-[12px] text-faint truncate">
                  {[
                    fmtDate(d.document_date ?? d.created_at),
                    d.doc_type ? DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type : null,
                    d.sender,
                    wardNames && d.ward_id ? wardNames[d.ward_id] : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </div>
              {status && <Pill tone={status[0]}>{status[1]}</Pill>}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

export function Heading({ children, action, hint }: { children: React.ReactNode; action?: React.ReactNode; hint?: string }) {
  return (
    <div className="pb-2 border-b border-line">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-[15px] font-medium text-fg">{children}</h2>
        {action}
      </div>
      {hint && <p className="mt-0.5 text-[12px] text-faint">{hint}</p>}
    </div>
  );
}
