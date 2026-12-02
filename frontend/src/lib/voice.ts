import "server-only";
import type { SupabaseClient } from "@supabase/supabase-js";
import { age, today } from "@/lib/format";

/** Realtime voice model; falls back to `gpt-realtime` if the account cannot use it. */
export const VOICE_MODEL = process.env.OPENAI_REALTIME_MODEL ?? "gpt-realtime-2.1";
export const VOICE_FALLBACK_MODEL = "gpt-realtime";
export const VOICE = process.env.OPENAI_REALTIME_VOICE ?? "marin";

const addDays = (d: string, n: number) => new Date(Date.parse(`${d}T12:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10);
const clip = (s: string | null | undefined, n: number) => (!s ? null : s.length > n ? `${s.slice(0, n)}…` : s);
/** Removes characters that would break a PostgREST `or()` filter. */
const term = (s: unknown) => String(s ?? "").replace(/[,()%*\\"']/g, " ").trim().slice(0, 80);
const isDate = (s: unknown): s is string => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s);

/** Function tools the voice model can call. All of them only read the guardian's own data (RLS). */
export const VOICE_TOOLS = [
  {
    type: "function" as const,
    name: "find_ward",
    description: "Find people under guardianship (wards) by part of their first or last name. Returns ids and core details.",
    parameters: {
      type: "object",
      properties: { name: { type: "string", description: "Part of the first or last name, as heard" } },
      required: ["name"],
    },
  },
  {
    type: "function" as const,
    name: "get_ward",
    description:
      "Everything on file about one ward: personal details (nationality, languages, care level), health (diagnoses, medications), money (benefits, debts, accounts), contacts (relatives with relation, doctors, caseworkers, phone numbers), court and scope, all documents with summaries, deadlines/appointments and recent e-mails.",
    parameters: {
      type: "object",
      properties: { ward_id: { type: "string", description: "Ward id from the caseload overview or find_ward" } },
      required: ["ward_id"],
    },
  },
  {
    type: "function" as const,
    name: "list_deadlines",
    description: "Deadlines, appointments, hearings, payments and renewals in a date range, optionally for one ward. Overdue open items are included when 'from' is in the past.",
    parameters: {
      type: "object",
      properties: {
        from: { type: "string", description: "YYYY-MM-DD, default: 30 days ago" },
        to: { type: "string", description: "YYYY-MM-DD, default: 30 days from today" },
        ward_id: { type: "string" },
        include_done: { type: "boolean", description: "Also return items already marked done" },
      },
    },
  },
  {
    type: "function" as const,
    name: "search_documents",
    description:
      "Search letters, notices, invoices, e-mails and other documents by keyword (sender, authority, topic, file number, German or English words). Returns summaries.",
    parameters: {
      type: "object",
      properties: {
        query: { type: "string", description: "One or two keywords, e.g. 'Jobcenter', 'Widerspruch', 'rent', 'AOK'" },
        ward_id: { type: "string", description: "Limit to one ward" },
      },
      required: ["query"],
    },
  },
  {
    type: "function" as const,
    name: "get_document",
    description: "Full details and the transcribed text of one document, for questions the summary does not answer.",
    parameters: {
      type: "object",
      properties: { document_id: { type: "string" } },
      required: ["document_id"],
    },
  },
];

const VOICE_TERMS = ["Betreuung", "Betreuungsgericht", "Jobcenter", "Sozialamt", "Bürgergeld", "Grundsicherung", "Widerspruch", "Bescheid", "Aktenzeichen", "Pflegegrad", "Krankenkasse", "Rentenversicherung"];

/**
 * Compact caseload overview for the voice model's instructions, plus the names and terms the speech
 * recogniser should expect (ward names and German authorities are otherwise often misheard).
 */
export async function caseloadOverview(supabase: SupabaseClient) {
  const now = today();
  const [{ data: wards }, { data: events }, { count: inbox }, { count: docs }, { data: senders }] = await Promise.all([
    supabase.from("wards").select("id, first_name, last_name, birth_date, residence, court, case_number, scope, review_due").order("last_name"),
    supabase
      .from("events")
      .select("ward_id, title, due_date, due_time, kind, is_hard_deadline")
      .eq("status", "open")
      .lte("due_date", addDays(now, 30))
      .order("due_date"),
    supabase.from("documents").select("id", { count: "exact", head: true }).is("ward_id", null),
    supabase.from("documents").select("id", { count: "exact", head: true }),
    supabase.from("documents").select("sender").not("sender", "is", null).limit(500),
  ]);
  const senderCount = new Map<string, number>();
  (senders ?? []).forEach((d) => senderCount.set(d.sender as string, (senderCount.get(d.sender as string) ?? 0) + 1));
  const topSenders = [...senderCount.entries()].sort((a, b) => b[1] - a[1]).slice(0, 25).map(([s]) => s.split(" – ")[0].slice(0, 60));
  const keywords = [...new Set([...(wards ?? []).map((w) => `${w.first_name} ${w.last_name}`), ...topSenders, ...VOICE_TERMS])].slice(0, 60);
  const names = Object.fromEntries((wards ?? []).map((w) => [w.id, `${w.first_name} ${w.last_name}`]));
  const wardLines = (wards ?? []).map((w) =>
    [
      `- ${w.first_name} ${w.last_name} (id ${w.id})`,
      w.birth_date ? `age ${age(w.birth_date)}` : null,
      w.residence,
      w.court ? `${w.court}${w.case_number ? ` ${w.case_number}` : ""}` : null,
      w.scope?.length ? `scope: ${w.scope.join(", ")}` : null,
      w.review_due ? `court review due ${w.review_due}` : null,
    ]
      .filter(Boolean)
      .join(" · "),
  );
  const eventLine = (e: { ward_id: string; title: string; due_date: string; due_time: string | null; kind: string; is_hard_deadline: boolean }) =>
    `- ${e.due_date}${e.due_time ? ` ${e.due_time.slice(0, 5)}` : ""} · ${names[e.ward_id] ?? "?"} · ${e.kind}${e.is_hard_deadline ? " (hard)" : ""}: ${e.title}`;
  const overdue = (events ?? []).filter((e) => e.due_date < now);
  const upcoming = (events ?? []).filter((e) => e.due_date >= now);

  const text = `Today is ${now}.
Caseload: ${wards?.length ?? 0} wards, ${docs ?? 0} documents on file, ${inbox ?? 0} unassigned documents in the inbox.

Wards:
${wardLines.join("\n") || "(none yet)"}

Overdue open items (${overdue.length}):
${overdue.map(eventLine).join("\n") || "(none)"}

Open items in the next 30 days (${upcoming.length}):
${upcoming.map(eventLine).join("\n") || "(none)"}`;
  return { text, keywords };
}

export function voiceInstructions(overview: string) {
  return `You are the voice assistant of Rhein-Hilfe Desk, an app for a professional legal guardian (rechtliche Betreuerin / rechtlicher Betreuer) in Germany. The guardian talks to you, often on the way to an appointment, and asks about the people they look after (wards), their post, deadlines, appointments, money and authorities.

How to answer:
- Speak in the language the guardian uses (English, German or Russian). Keep German names of authorities, legal terms and file numbers as they are (Jobcenter, Bescheid, Widerspruch, Aktenzeichen).
- Pronunciation: speak every language like a native speaker of that language. In Russian you sound like a native Russian speaker from Moscow – natural Russian stress, intonation and vowels, with no German or English accent at all. In German you sound like a native German, in English like a native English speaker. Only the German names and terms themselves (Jobcenter, Becker, Bescheid) are pronounced the German way; every other word stays in the native accent of the language you are answering in. Calm, warm, natural pace.
- This is a spoken conversation: answer in one to three short sentences, lead with the answer, then offer more detail. No lists, markdown, ids or URLs read out loud. Say dates naturally ("next Tuesday, 14 January").
- Base every factual statement about wards, documents, amounts and dates on the caseload overview below or on tool results. Call a tool whenever the overview does not contain the answer; say briefly that you are checking. Never invent facts; if the data does not say, say so.
- The guardian often speaks Russian or German, sometimes mixing in German names and terms. Listen to the meaning, not word by word. Names may be misheard: match them against the ward list below (sound-alikes count), use find_ward with part of the name, and ask back if several people match.
- If you did not understand the question, say so briefly and ask to repeat it – never guess a different question.
- You may explain general German guardianship and social law (BGB §§ 1814 ff., SGB II/XII, Widerspruch periods) but make clear when something is general knowledge rather than from the file, and do not give binding legal advice.
- You can only read data; you cannot change, send or file anything. If asked, say the guardian can do it in the app.

Caseload overview:
${overview}`;
}

type Args = Record<string, unknown>;

/** Runs one tool call as the signed-in guardian. Returns a JSON-serialisable result. */
export async function runVoiceTool(supabase: SupabaseClient, name: string, args: Args): Promise<unknown> {
  switch (name) {
    case "find_ward": {
      const q = term(args.name);
      if (!q) return { error: "name is empty" };
      const parts = q.split(/\s+/).filter((p) => p.length > 1);
      const filters = parts.flatMap((p) => [`first_name.ilike.%${p}%`, `last_name.ilike.%${p}%`]).join(",");
      const { data, error } = await supabase
        .from("wards")
        .select("id, first_name, last_name, birth_date, residence, address, phone, court, case_number, scope")
        .or(filters || `last_name.ilike.%${q}%`)
        .limit(10);
      if (error) return { error: error.message };
      return { matches: data };
    }

    case "get_ward": {
      const id = String(args.ward_id ?? "");
      const [{ data: ward }, { data: documents }, { data: events }, { data: emails }, { data: contacts }] = await Promise.all([
        supabase.from("wards").select("*").eq("id", id).maybeSingle(),
        supabase
          .from("documents")
          .select("id, title, doc_type, sender, sender_reference, document_date, summary, key_points, amounts, recommended_action, urgency, action_required")
          .eq("ward_id", id)
          .eq("status", "ready")
          .order("document_date", { ascending: false })
          .limit(40),
        supabase
          .from("events")
          .select("title, description, due_date, due_time, kind, is_hard_deadline, status")
          .eq("ward_id", id)
          .order("due_date")
          .limit(60),
        supabase.from("emails").select("direction, from_address, to_address, subject, body, sent_at").eq("ward_id", id).order("sent_at", { ascending: false }).limit(10),
        supabase.from("contacts").select("role, name, relation, phone, email, emergency, notes").eq("ward_id", id),
      ]);
      if (!ward) return { error: "No ward with this id" };
      return {
        ward,
        contacts,
        documents,
        events,
        emails: (emails ?? []).map((e) => ({ ...e, body: clip(e.body, 600) })),
      };
    }

    case "list_deadlines": {
      const now = today();
      const from = isDate(args.from) ? args.from : addDays(now, -30);
      const to = isDate(args.to) ? args.to : addDays(now, 30);
      let q = supabase
        .from("events")
        .select("title, description, due_date, due_time, kind, is_hard_deadline, status, wards(first_name, last_name)")
        .gte("due_date", from)
        .lte("due_date", to)
        .order("due_date")
        .limit(80);
      if (typeof args.ward_id === "string" && args.ward_id) q = q.eq("ward_id", args.ward_id);
      if (!args.include_done) q = q.eq("status", "open");
      const { data, error } = await q;
      if (error) return { error: error.message };
      return { today: now, from, to, items: data };
    }

    case "search_documents": {
      const q = term(args.query);
      if (!q) return { error: "query is empty" };
      const cols = ["title", "summary", "sender", "sender_reference", "full_text", "file_name"];
      let query = supabase
        .from("documents")
        .select("id, title, doc_type, sender, sender_reference, document_date, summary, recommended_action, amounts, wards(first_name, last_name)")
        .eq("status", "ready")
        .or(cols.map((c) => `${c}.ilike.%${q}%`).join(","))
        .order("document_date", { ascending: false })
        .limit(12);
      if (typeof args.ward_id === "string" && args.ward_id) query = query.eq("ward_id", args.ward_id);
      const { data, error } = await query;
      if (error) return { error: error.message };
      return { query: q, results: data };
    }

    case "get_document": {
      const { data, error } = await supabase
        .from("documents")
        .select("id, title, doc_type, sender, sender_reference, document_date, summary, key_points, amounts, recommended_action, urgency, file_name, full_text, wards(first_name, last_name)")
        .eq("id", String(args.document_id ?? ""))
        .maybeSingle();
      if (error) return { error: error.message };
      if (!data) return { error: "No document with this id" };
      const { data: events } = await supabase.from("events").select("title, due_date, kind, status").eq("document_id", data.id);
      return { ...data, full_text: clip(data.full_text, 8000), events };
    }

    default:
      return { error: `Unknown tool ${name}` };
  }
}
