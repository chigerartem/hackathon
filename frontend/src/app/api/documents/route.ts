import { NextResponse, type NextRequest } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { createClient } from "@/lib/supabase/server";
import OpenAI from "openai";
import { AiNotConfiguredError, analyzeDocument, UnsupportedFileError } from "@/lib/analyze";

export const maxDuration = 300;

const isDate = (s: string | null | undefined) => !!s && /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s));
const isTime = (s: string | null | undefined) => !!s && /^\d{2}:\d{2}$/.test(s);

/** Registers an uploaded file, analyses it with Claude and files deadlines and e-mail data. */
export async function POST(req: NextRequest) {
  const supabase = await createClient();
  const { data: auth } = await supabase.auth.getUser();
  if (!auth.user) return NextResponse.json({ error: "Not signed in" }, { status: 401 });
  const user = auth.user;

  const body = (await req.json()) as { path?: string; fileName?: string; mime?: string; size?: number; wardId?: string | null };
  if (!body.path || !body.fileName || !body.path.startsWith(`${user.id}/`)) {
    return NextResponse.json({ error: "Invalid upload" }, { status: 400 });
  }

  const { data: wards } = await supabase.from("wards").select("id, first_name, last_name, birth_date, case_number, address");
  const wardIds = new Set((wards ?? []).map((w) => w.id));
  const requestedWard = body.wardId && wardIds.has(body.wardId) ? body.wardId : null;

  const { data: doc, error: insErr } = await supabase
    .from("documents")
    .insert({ ward_id: requestedWard, file_path: body.path, file_name: body.fileName, mime_type: body.mime ?? null, size_bytes: body.size ?? null, status: "processing" })
    .select("id")
    .single();
  if (insErr || !doc) return NextResponse.json({ error: insErr?.message ?? "Could not save document" }, { status: 500 });

  const fail = async (message: string, status = 500) => {
    await supabase.from("documents").update({ status: "failed", error: message }).eq("id", doc.id);
    return NextResponse.json({ id: doc.id, error: message }, { status });
  };

  const { data: file, error: dlErr } = await supabase.storage.from("documents").download(body.path);
  if (dlErr || !file) return fail("The uploaded file could not be read from storage.");

  try {
    const today = new Date().toISOString().slice(0, 10);
    const { result: a } = await analyzeDocument({
      bytes: Buffer.from(await file.arrayBuffer()),
      mime: body.mime ?? file.type,
      fileName: body.fileName,
      wardId: requestedWard,
      today,
      wards: (wards ?? []).map((w) => ({ id: w.id, name: `${w.first_name} ${w.last_name}`, birth_date: w.birth_date, case_number: w.case_number, address: w.address })),
    });
    const wardId = requestedWard ?? (a.ward_id && wardIds.has(a.ward_id) ? a.ward_id : null);

    await supabase
      .from("documents")
      .update({
        ward_id: wardId,
        status: "ready",
        title: a.title,
        doc_type: a.document_type,
        sender: a.sender,
        sender_reference: a.sender_reference,
        document_date: isDate(a.document_date) ? a.document_date : null,
        summary: a.summary,
        key_points: a.key_points,
        amounts: a.amounts,
        action_required: a.action_required,
        recommended_action: a.recommended_action,
        urgency: a.urgency,
        ward_match_reason: requestedWard ? null : a.ward_match_reason,
        full_text: a.full_text,
        analyzed_at: new Date().toISOString(),
      })
      .eq("id", doc.id);

    let events = 0;
    if (wardId) {
      const rows = a.deadlines
        .filter((d) => isDate(d.date))
        .map((d) => ({
          ward_id: wardId,
          document_id: doc.id,
          title: d.title,
          description: d.description,
          due_date: d.date,
          due_time: isTime(d.time) ? d.time : null,
          kind: d.kind,
          is_hard_deadline: d.is_hard_deadline,
          source: "ai" as const,
        }));
      if (rows.length) {
        const { error } = await supabase.from("events").insert(rows);
        if (!error) events = rows.length;
      }
      if (a.document_type === "email" && a.email) {
        await supabase.from("emails").insert({
          ward_id: wardId,
          document_id: doc.id,
          from_address: a.email.from,
          to_address: a.email.to,
          subject: a.email.subject ?? a.title,
          body: a.full_text,
          sent_at: a.email.sent_at && !Number.isNaN(Date.parse(a.email.sent_at)) ? new Date(a.email.sent_at).toISOString() : null,
        });
      }
    }
    return NextResponse.json({ id: doc.id, wardId, title: a.title, events, unassigned: !wardId });
  } catch (e) {
    if (e instanceof UnsupportedFileError) return fail(e.message, 415);
    if (e instanceof AiNotConfiguredError) return fail(e.message, 503);
    if (e instanceof OpenAI.RateLimitError) return fail("The AI service is busy or out of credit. Try again in a minute.", 429);
    if (e instanceof OpenAI.AuthenticationError) return fail("The AI service is not configured (API key).", 500);
    if (e instanceof OpenAI.BadRequestError) return fail(`The AI service rejected the file: ${e.message}`, 400);
    if (e instanceof OpenAI.APIError) return fail(`AI service error (${e.status}): ${e.message}`, 502);
    if (e instanceof Anthropic.RateLimitError) return fail("The AI service is busy. Try again in a minute.", 429);
    if (e instanceof Anthropic.AuthenticationError) return fail("The AI service is not configured (API key).", 500);
    if (e instanceof Anthropic.BadRequestError) return fail(`The AI service rejected the file: ${e.message}`, 400);
    if (e instanceof Anthropic.APIError) return fail(`AI service error (${e.status}).`, 502);
    return fail(e instanceof Error ? e.message : "Analysis failed.");
  }
}
