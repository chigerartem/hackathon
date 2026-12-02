import Link from "next/link";
import { DOC_TYPE_LABEL, KIND_LABEL, type DocumentRow, type EventRow } from "@/lib/types";
import { daysFrom, fmtDate } from "@/lib/format";
import { Glyph } from "./brand";
import EventToggle from "./event-toggle";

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

export function EventList({ events, wardNames, empty = "Nothing due" }: { events: EventRow[]; wardNames?: Record<string, string>; empty?: string }) {
  if (!events.length) return <p className="py-3 text-[13px] text-faint">{empty}</p>;
  return (
    <ul>
      {events.map((e) => {
        const [tone, label] = due(e);
        return (
          <li key={e.id} className={`flex items-start gap-3 py-3 border-b border-line ${e.status === "done" ? "opacity-50" : ""}`}>
            <EventToggle id={e.id} done={e.status === "done"} />
            <div className="flex-1 min-w-0">
              <p className={`text-[14px] leading-5 ${e.status === "done" ? "line-through" : ""}`}>{e.title}</p>
              <p className="mt-0.5 text-[12px] text-faint truncate">
                {fmtDate(e.due_date, { weekday: "short", day: "numeric", month: "short" })}
                {e.due_time ? ` ${e.due_time.slice(0, 5)}` : ""} · {KIND_LABEL[e.kind].toLowerCase()}
                {wardNames && (
                  <>
                    {" · "}
                    <Link href={`/app/wards/${e.ward_id}`} className="text-muted hover:text-fg">
                      {wardNames[e.ward_id]}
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
          </li>
        );
      })}
    </ul>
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
