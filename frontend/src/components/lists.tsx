import Link from "next/link";
import { DOC_TYPE_LABEL, KIND_LABEL, type DocumentRow, type EventRow } from "@/lib/types";
import { daysFrom, fmtDate, relative } from "@/lib/format";
import EventToggle from "./event-toggle";

export function EventList({ events, wardNames, empty = "Nothing due." }: { events: EventRow[]; wardNames?: Record<string, string>; empty?: string }) {
  if (!events.length) return <p className="py-4 text-sm text-ink-faint">{empty}</p>;
  return (
    <ul className="divide-y divide-rule">
      {events.map((e) => {
        const n = daysFrom(e.due_date);
        const overdue = e.status === "open" && n < 0;
        const soon = e.status === "open" && n >= 0 && n <= 7;
        return (
          <li key={e.id} className={`py-3 grid grid-cols-[22px_92px_minmax(0,1fr)] gap-3 items-start ${e.status === "done" ? "opacity-55" : ""}`}>
            <EventToggle id={e.id} done={e.status === "done"} />
            <span className={`text-[13px] tabular-nums leading-snug ${overdue ? "text-alert font-medium" : soon ? "text-brick-deep font-medium" : "text-ink-soft"}`}>
              {fmtDate(e.due_date, { day: "numeric", month: "short" })}
              {e.due_time ? <span className="block text-ink-faint font-normal">{e.due_time.slice(0, 5)}</span> : null}
              <span className="block text-[11px] font-normal">{e.status === "open" ? relative(e.due_date) : "done"}</span>
            </span>
            <span className="min-w-0">
              <span className={`block text-[15px] ${e.status === "done" ? "line-through" : ""}`}>{e.title}</span>
              <span className="block text-[12px] text-ink-faint">
                {KIND_LABEL[e.kind]}
                {e.is_hard_deadline && e.kind === "deadline" ? " · legal deadline" : ""}
                {wardNames && <> · <Link href={`/app/wards/${e.ward_id}`} className="hover:text-brick">{wardNames[e.ward_id]}</Link></>}
                {e.document_id && <> · <Link href={`/app/documents/${e.document_id}`} className="hover:text-brick">source letter</Link></>}
              </span>
              {e.description && <span className="block text-[13px] text-ink-soft mt-0.5">{e.description}</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function DocList({ docs, wardNames, empty = "No documents yet." }: { docs: DocumentRow[]; wardNames?: Record<string, string>; empty?: string }) {
  if (!docs.length) return <p className="py-4 text-sm text-ink-faint">{empty}</p>;
  return (
    <ul className="divide-y divide-rule">
      {docs.map((d) => (
        <li key={d.id}>
          <Link href={`/app/documents/${d.id}`} className="group py-3 grid grid-cols-[92px_minmax(0,1fr)] gap-3 items-start">
            <span className="text-[13px] text-ink-soft tabular-nums">{fmtDate(d.document_date ?? d.created_at, { day: "numeric", month: "short", year: "2-digit" })}</span>
            <span className="min-w-0">
              <span className="flex items-center gap-2">
                <span className="text-[15px] truncate group-hover:text-brick-deep transition-colors">
                  {d.status === "processing" ? `Reading ${d.file_name}…` : d.status === "failed" ? d.file_name : d.title ?? d.file_name}
                </span>
                {d.status === "failed" && <Tag tone="alert">failed</Tag>}
                {d.status === "ready" && d.action_required && <Tag tone={d.urgency === "high" ? "alert" : "brick"}>action</Tag>}
              </span>
              <span className="block text-[12px] text-ink-faint truncate">
                {d.doc_type ? DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type : "Document"}
                {d.sender ? ` · ${d.sender}` : ""}
                {wardNames && d.ward_id ? ` · ${wardNames[d.ward_id]}` : ""}
              </span>
              {d.summary && <span className="block text-[13px] text-ink-soft mt-1 line-clamp-2">{d.summary}</span>}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function Tag({ tone, children }: { tone: "alert" | "brick" | "moss" | "ink"; children: React.ReactNode }) {
  const c = { alert: "text-alert bg-alert-wash", brick: "text-brick-deep bg-brick-wash", moss: "text-moss bg-moss/10", ink: "text-ink-soft bg-rule/60" }[tone];
  return <span className={`shrink-0 text-[11px] font-semibold rounded px-1.5 py-0.5 ${c}`}>{children}</span>;
}

export function Section({ title, action, children }: { title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="mt-10 first:mt-0">
      <div className="flex items-baseline justify-between border-b border-rule pb-2">
        <h2 className="text-[13px] font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
