import "server-only";
import type { SupabaseClient } from "@supabase/supabase-js";
import example from "@/data/example-caseload.json";

type ExampleDoc = { key: string; title: string; doc_type: string; sender: string; document_date: string; file_name: string; summary: string; full_text: string; action_required: boolean; urgency: string };
type ExampleEvent = { title: string; due_date: string; due_time?: string; kind: string; description: string; is_hard_deadline: boolean; doc_key: string | null };
type ExampleContact = { role: string; name: string; relation: string | null; phone: string | null; email: string | null; emergency: boolean; notes: string | null };
type ExampleMail = { from: string; to: string; subject: string; sent_at: string; direction: "in" | "out"; body: string };

/** Inserts the 15-person example caseload for the signed-in user (RLS applies). */
export async function seedExample(supabase: SupabaseClient) {
  const wards = [], docs = [], events = [], emails = [], contacts = [];
  for (const w of example.wards) {
    const wardId = crypto.randomUUID();
    wards.push({
      id: wardId, first_name: w.first_name, last_name: w.last_name, birth_date: w.birth_date, address: w.address, residence: w.residence,
      phone: w.phone, health_insurance: w.health_insurance, court: w.court, case_number: w.case_number,
      guardianship_since: w.guardianship_since, review_due: w.review_due, scope: w.scope, notes: w.notes,
      gender: w.gender, marital_status: w.marital_status, nationality: w.nationality, languages: w.languages, religion: w.religion,
      place_of_birth: w.place_of_birth, care_level: w.care_level, disability_degree: w.disability_degree, aids: w.aids,
      id_card_valid_until: w.id_card_valid_until, communication_notes: w.communication_notes, wishes: w.wishes, profile: w.profile,
    });
    for (const c of w.contacts as ExampleContact[]) contacts.push({ ward_id: wardId, ...c });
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
  const steps: [string, object[]][] = [["wards", wards], ["documents", docs], ["events", events], ["emails", emails], ["contacts", contacts]];
  for (const [table, rows] of steps) {
    for (let i = 0; i < rows.length; i += 200) {
      const { error } = await supabase.from(table).insert(rows.slice(i, i + 200));
      if (error) throw new Error(`Loading example ${table} failed: ${error.message}`);
    }
  }
}

export const EXAMPLE_GUARDIAN = example.guardian;
