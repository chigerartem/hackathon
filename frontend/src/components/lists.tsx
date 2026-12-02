import Link from "next/link";
import { DOC_TYPE_LABEL, KIND_LABEL, type DocumentRow, type EventRow } from "@/lib/types";
import { daysFrom, fmtDate, relative } from "@/lib/format";
import { Glyph } from "./brand";
import EventToggle from "./event-toggle";

export function EventList({ events, wardNames, empty = "nothing due" }: { events: EventRow[]; wardNames?: Record<string, string>; empty?: string }) {
  if (!events.length) return <p className="py-3 font-mono text-[12px] text-faint">{empty}</p>;
  return (
    <ul>
      {events.map((e) => {
        const n = daysFrom(e.due_date);
        const overdue = e.status === "open" && n < 0;
        const soon = e.status === "open" && n >= 0 && n <= 14;
        const tone = overdue ? "text-danger" : soon ? "text-accent" : "text-faint";
        return (
          <li key={e.id} className={`group grid grid-cols-[16px_64px_minmax(0,1fr)] gap-3 items-start py-2 border-b border-line ${e.status === "done" ? "opacity-45" : ""}`}>
            <EventToggle id={e.id} done={e.status === "done"} />
            <span className={`font-mono text-[12px] leading-5 ${tone}`}>
              {fmtDate(e.due_date, { day: "2-digit", month: "short" })}
              <span className="block text-[11px] text-faint">{e.status === "open" ? relative(e.due_date) : "done"}</span>
            </span>
            <span className="min-w-0 leading-5">
              <span className={`block text-[13px] ${e.status === "done" ? "line-through" : ""}`}>{e.title}</span>
              <span className="block font-mono text-[11px] text-faint truncate">
                {KIND_LABEL[e.kind].toLowerCase()}
                {e.due_time ? ` ${e.due_time.slice(0, 5)}` : ""}
                {wardNames && (
                  <>
                    {" · "}
                    <Link href={`/app/wards/${e.ward_id}`} className="hover:text-fg">
                      {wardNames[e.ward_id]}
                    </Link>
                  </>
                )}
                {e.document_id && (
                  <>
                    {" · "}
                    <Link href={`/app/documents/${e.document_id}`} className="hover:text-accent">
                      ↗ letter
                    </Link>
                  </>
                )}
              </span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function DocList({ docs, wardNames, empty = "no letters yet" }: { docs: DocumentRow[]; wardNames?: Record<string, string>; empty?: string }) {
  if (!docs.length) return <p className="py-3 font-mono text-[12px] text-faint">{empty}</p>;
  return (
    <ul>
      {docs.map((d) => (
        <li key={d.id}>
          <Link href={`/app/documents/${d.id}`} className="group grid grid-cols-[16px_64px_minmax(0,1fr)] gap-3 items-start py-2 border-b border-line">
            <Glyph kind="doc" className="size-3 mt-1" color={d.status === "failed" ? "var(--color-danger)" : d.action_required ? "var(--color-accent)" : "var(--color-faint)"} />
            <span className="font-mono text-[12px] leading-5 text-faint">{fmtDate(d.document_date ?? d.created_at, { day: "2-digit", month: "short", year: "2-digit" })}</span>
            <span className="min-w-0 leading-5">
              <span className="block text-[13px] truncate group-hover:text-accent transition-colors">
                {d.status === "processing" ? `reading ${d.file_name}…` : d.status === "failed" ? `${d.file_name} · failed` : d.title ?? d.file_name}
              </span>
              <span className="block font-mono text-[11px] text-faint truncate">
                {d.doc_type ? (DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type).toLowerCase() : "document"}
                {d.sender ? ` · ${d.sender}` : ""}
                {wardNames && d.ward_id ? ` · ${wardNames[d.ward_id]}` : ""}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function Heading({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between pb-2 border-b border-line">
      <h2 className="font-mono text-[11px] uppercase tracking-wider text-faint">{children}</h2>
      {action}
    </div>
  );
}
