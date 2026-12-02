import "server-only";
import type { GLink, GNode } from "@/components/graph";
import type { DocumentRow, EmailRow, EventRow, Ward } from "@/lib/types";
import { DOC_TYPE_LABEL } from "@/lib/types";
import { fmtDate, isoInDays, today } from "@/lib/format";

const OUTGOING = new Set(["application", "report_to_court", "case_notes"]);

export function eventStatus(e: Pick<EventRow, "status" | "due_date">): GNode["status"] {
  if (e.status === "done") return "done";
  if (e.due_date < today()) return "overdue";
  if (e.due_date <= isoInDays(14)) return "soon";
  return "open";
}

/** Sender as an organisation node, or null for the guardian's own letters and the ward's own papers. */
export function orgOf(d: Pick<DocumentRow, "sender" | "doc_type">, ward: { first_name: string; last_name: string }, selfNames: string[]) {
  const s = d.sender?.trim();
  if (!s || OUTGOING.has(d.doc_type ?? "")) return null;
  const lower = s.toLowerCase();
  if (lower.includes(ward.last_name.toLowerCase()) && lower.includes(ward.first_name.toLowerCase())) return null;
  if (selfNames.some((n) => n && lower.includes(n.toLowerCase()))) return null;
  return s;
}

/** Caseload map: you, your people, and the authorities and senders they share. */
export function caseloadGraph(
  wards: Pick<Ward, "id" | "first_name" | "last_name">[],
  docs: Pick<DocumentRow, "ward_id" | "sender" | "doc_type">[],
  events: Pick<EventRow, "ward_id" | "status" | "due_date">[],
  selfName: string,
  selfNames: string[],
) {
  const nodes: GNode[] = [{ id: "self", label: selfName || "You", kind: "self", sub: `${wards.length} people` }];
  const links: GLink[] = [];
  const overdue = new Set(events.filter((e) => eventStatus(e) === "overdue").map((e) => e.ward_id));
  const orgWards = new Map<string, Set<string>>();
  const byWard = new Map(wards.map((w) => [w.id, w]));
  for (const w of wards) {
    const open = events.filter((e) => e.ward_id === w.id && e.status === "open").length;
    nodes.push({
      id: w.id, label: `${w.first_name} ${w.last_name}`, kind: "ward", href: `/app/wards/${w.id}`,
      status: overdue.has(w.id) ? "overdue" : undefined, sub: `${open} open dates${overdue.has(w.id) ? " · overdue" : ""}`,
    });
    links.push({ source: "self", target: w.id });
  }
  for (const d of docs) {
    const w = d.ward_id ? byWard.get(d.ward_id) : null;
    if (!w) continue;
    const org = orgOf(d, w, selfNames);
    if (!org) continue;
    if (!orgWards.has(org)) orgWards.set(org, new Set());
    orgWards.get(org)!.add(w.id);
  }
  for (const [org, ws] of orgWards) {
    nodes.push({ id: `org:${org}`, label: org, kind: "org", sub: `${ws.size} ${ws.size === 1 ? "person" : "people"}` });
    ws.forEach((wid) => links.push({ source: `org:${org}`, target: wid }));
  }
  return { nodes, links, orgCount: orgWards.size };
}

/** One person: senders -> letters -> dates, plus e-mails. */
export function wardGraph(ward: Ward, docs: DocumentRow[], events: EventRow[], emails: EmailRow[], selfNames: string[]) {
  const nodes: GNode[] = [{ id: ward.id, label: `${ward.first_name} ${ward.last_name}`, kind: "ward", sub: ward.case_number ?? undefined }];
  const links: GLink[] = [];
  const orgs = new Set<string>();
  for (const d of docs) {
    const org = orgOf(d, ward, selfNames);
    nodes.push({
      id: d.id, label: d.title ?? d.file_name, kind: "doc", href: `/app/documents/${d.id}`,
      status: d.action_required && events.some((e) => e.document_id === d.id && e.status === "open") ? "action" : undefined,
      sub: [d.doc_type ? DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type : null, d.document_date ? fmtDate(d.document_date) : null].filter(Boolean).join(" · "),
    });
    if (org) {
      if (!orgs.has(org)) {
        orgs.add(org);
        nodes.push({ id: `org:${org}`, label: org, kind: "org" });
        links.push({ source: ward.id, target: `org:${org}` });
      }
      links.push({ source: `org:${org}`, target: d.id });
    } else links.push({ source: ward.id, target: d.id });
  }
  const docIds = new Set(docs.map((d) => d.id));
  for (const e of events) {
    nodes.push({
      id: e.id, label: e.title, kind: "event", status: eventStatus(e), href: e.document_id ? `/app/documents/${e.document_id}` : undefined,
      sub: `${fmtDate(e.due_date)}${e.due_time ? ` ${e.due_time.slice(0, 5)}` : ""} · ${e.status === "done" ? "done" : eventStatus(e)}`,
    });
    links.push({ source: e.document_id && docIds.has(e.document_id) ? e.document_id : ward.id, target: e.id });
  }
  for (const m of emails) {
    nodes.push({ id: m.id, label: m.subject ?? "(no subject)", kind: "email", sub: `${m.direction === "out" ? "to" : "from"} ${m.direction === "out" ? m.to_address : m.from_address}` });
    links.push({ source: ward.id, target: m.id });
  }
  return { nodes, links };
}
