"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import example from "@/data/example-caseload.json";

type ExampleDoc = { key: string; title: string; doc_type: string; sender: string; document_date: string; file_name: string; summary: string; full_text: string; action_required: boolean; urgency: string };
type ExampleEvent = { title: string; due_date: string; due_time?: string; kind: string; description: string; is_hard_deadline: boolean; doc_key: string | null };
type ExampleMail = { from: string; to: string; subject: string; sent_at: string; direction: "in" | "out"; body: string };

/** Fills the signed-in guardian's desk with 15 fictional people from the synthetic dataset. */
export async function loadExampleCaseload() {
  const { supabase } = await requireUser();
  const { count } = await supabase.from("wards").select("id", { count: "exact", head: true });
  if (count) redirect("/app");

  const wards = [], docs = [], events = [], emails = [];
  for (const w of example.wards) {
    const wardId = crypto.randomUUID();
    wards.push({
      id: wardId, first_name: w.first_name, last_name: w.last_name, birth_date: w.birth_date, address: w.address, residence: w.residence,
      phone: w.phone, health_insurance: w.health_insurance, court: w.court, case_number: w.case_number,
      guardianship_since: w.guardianship_since, review_due: w.review_due, scope: w.scope, notes: w.notes,
    });
    const docIds: Record<string, string> = {};
    for (const d of w.documents as ExampleDoc[]) {
      const id = crypto.randomUUID();
      docIds[d.key] = id;
      docs.push({
        id, ward_id: wardId, status: "ready", source: "example", file_name: d.file_name, mime_type: "text/markdown", title: d.title,
        doc_type: d.doc_type, sender: d.sender, document_date: d.document_date, summary: d.summary, full_text: d.full_text,
        action_required: d.action_required, urgency: d.urgency, analyzed_at: new Date().toISOString(),
      });
    }
    for (const e of w.events as ExampleEvent[]) {
      events.push({
        ward_id: wardId, document_id: e.doc_key ? docIds[e.doc_key] ?? null : null, title: e.title, description: e.description,
        due_date: e.due_date, due_time: e.due_time ?? null, kind: e.kind, is_hard_deadline: e.is_hard_deadline, source: "example",
      });
    }
    for (const m of w.emails as ExampleMail[]) {
      emails.push({ ward_id: wardId, direction: m.direction, from_address: m.from, to_address: m.to, subject: m.subject, body: m.body, sent_at: m.sent_at });
    }
  }
  const steps: [string, object[]][] = [["wards", wards], ["documents", docs], ["events", events], ["emails", emails]];
  for (const [table, rows] of steps) {
    for (let i = 0; i < rows.length; i += 100) {
      const { error } = await supabase.from(table).insert(rows.slice(i, i + 100));
      if (error) throw new Error(`Loading example ${table} failed: ${error.message}`);
    }
  }
  revalidatePath("/app", "layout");
  redirect("/app");
}

/** Deletes every person that came from the example caseload (their documents, dates and e-mails cascade). */
export async function removeExampleData() {
  const { supabase } = await requireUser();
  const { data } = await supabase.from("documents").select("ward_id").eq("source", "example");
  const ids = [...new Set((data ?? []).map((d) => d.ward_id).filter(Boolean))] as string[];
  for (let i = 0; i < ids.length; i += 50) await supabase.from("wards").delete().in("id", ids.slice(i, i + 50));
  revalidatePath("/app", "layout");
  redirect("/app");
}
