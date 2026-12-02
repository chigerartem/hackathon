import "server-only";
import Anthropic from "@anthropic-ai/sdk";
import { zodOutputFormat } from "@anthropic-ai/sdk/helpers/zod";
import OpenAI from "openai";
import { zodTextFormat } from "openai/helpers/zod";
import { z } from "zod";
import ExcelJS from "exceljs";
import mammoth from "mammoth";

const CLAUDE_MODEL = "claude-opus-5-5";
const OPENAI_MODEL = process.env.OPENAI_MODEL ?? "gpt-5";

const DocType = z.enum([
  "court_decision", "court_letter", "benefit_notice", "pension_notice", "medical_report", "invoice", "reminder_or_collection",
  "contract", "bank_statement", "insurance", "authority_letter", "care_facility_letter", "registration_certificate",
  "application", "report_to_court", "email", "case_notes", "other",
]);

export const Analysis = z.object({
  title: z.string().describe("Short English title, e.g. 'Jobcenter: request for missing bank statements'"),
  document_type: DocType,
  sender: z.string().nullable().describe("Organisation or person who wrote the document"),
  sender_reference: z.string().nullable().describe("File number / Aktenzeichen / customer number of the sender"),
  document_date: z.string().nullable().describe("Date of the document, YYYY-MM-DD"),
  language: z.string().describe("Language of the original, e.g. 'German'"),
  summary: z.string().describe("2-4 sentences in plain English: what it is, what it means for the ward, what the guardian must do"),
  key_points: z.array(z.string()).describe("Up to 6 short facts that matter: decisions, amounts, periods, conditions"),
  amounts: z.array(z.object({ label: z.string(), amount: z.number(), currency: z.string() })),
  deadlines: z.array(
    z.object({
      title: z.string().describe("What has to happen, phrased as a task for the guardian, e.g. 'Send bank statements to Jobcenter'"),
      date: z.string().describe("YYYY-MM-DD. Resolve relative periods ('within 14 days of this letter') from the document date"),
      time: z.string().nullable().describe("HH:MM if a time is given (appointments, hearings)"),
      kind: z.enum(["deadline", "appointment", "hearing", "payment", "renewal", "other"]),
      description: z.string().nullable(),
      is_hard_deadline: z.boolean().describe("true if missing it has legal or financial consequences"),
    }),
  ),
  action_required: z.boolean(),
  recommended_action: z.string().nullable().describe("The single next step for the guardian, if any"),
  urgency: z.enum(["low", "medium", "high"]),
  ward_id: z.string().nullable().describe("id of the ward from the provided list this document concerns, or null if unclear"),
  ward_match_reason: z.string().nullable().describe("Which name / birth date / case number matched"),
  email: z
    .object({ from: z.string().nullable(), to: z.string().nullable(), subject: z.string().nullable(), sent_at: z.string().nullable() })
    .nullable()
    .describe("Only if the document is an e-mail"),
  full_text: z.string().describe("Faithful transcription of the document text in the original language"),
});
export type AnalysisResult = z.infer<typeof Analysis>;

export type WardRef = { id: string; name: string; birth_date: string | null; case_number: string | null; address: string | null };

const SYSTEM = `You assist a professional legal guardian (rechtliche:r Betreuer:in) in Germany. The guardian scans or uploads the post and files of the people they look after (wards): letters from courts, Jobcenter, social welfare offices, pension insurance, health and care insurance, care homes, doctors, landlords, creditors and banks, plus e-mails and spreadsheets.

Read the document carefully and extract what the guardian needs. Write titles, summaries, key points and tasks in clear English; keep German names of authorities, legal terms and file numbers as they are (e.g. "Bescheid", "Widerspruch", "Aktenzeichen").

Deadlines: include every date the guardian has to act on or attend: reply or objection deadlines (a Widerspruch period is one month after notification; assume notification 3 days after the document date if no other date is given), payment due dates, appointments, court hearings, end of a benefit approval period (a renewal task about 4-6 weeks before it ends), validity ends of IDs or approvals. Do not invent deadlines that the document does not support. Past dates are allowed if the document states them.

Ward matching: compare names, birth dates, addresses and file numbers in the document with the ward list. Return the ward id only when the match is clear.`;

type Part = { kind: "pdf"; data: string } | { kind: "image"; mime: "image/jpeg" | "image/png" | "image/gif" | "image/webp"; data: string } | { kind: "text"; text: string };

/** Turns an uploaded file into model-neutral parts: PDF and images go in as files, everything else as text. */
async function toParts(bytes: Buffer, mime: string, fileName: string): Promise<Part[]> {
  const lower = fileName.toLowerCase();
  if (mime === "application/pdf" || lower.endsWith(".pdf")) return [{ kind: "pdf", data: bytes.toString("base64") }];
  const imageTypes = ["image/jpeg", "image/png", "image/gif", "image/webp"] as const;
  const img = imageTypes.find((t) => t === mime);
  if (img) return [{ kind: "image", mime: img, data: bytes.toString("base64") }];
  if (lower.endsWith(".xlsx") || mime.includes("spreadsheetml")) {
    const wb = new ExcelJS.Workbook();
    await wb.xlsx.load(bytes as unknown as ArrayBuffer);
    const parts: string[] = [];
    wb.eachSheet((sheet) => {
      const rows: string[] = [];
      sheet.eachRow((row) => rows.push((row.values as unknown[]).slice(1).map((v) => cell(v)).join("\t")));
      parts.push(`## Sheet: ${sheet.name}\n${rows.join("\n")}`);
    });
    return [{ kind: "text", text: `Spreadsheet "${fileName}" (tab-separated):\n\n${parts.join("\n\n")}` }];
  }
  if (lower.endsWith(".docx") || mime.includes("wordprocessingml")) {
    const { value } = await mammoth.extractRawText({ buffer: bytes });
    return [{ kind: "text", text: `Word document "${fileName}":\n\n${value}` }];
  }
  if (mime.startsWith("text/") || /\.(eml|txt|md|csv|json|xml)$/.test(lower) || mime === "message/rfc822") {
    return [{ kind: "text", text: `File "${fileName}":\n\n${bytes.toString("utf8")}` }];
  }
  throw new UnsupportedFileError(`Files of type ${mime || lower.split(".").pop()} can't be read yet. Upload PDF, JPEG, PNG, WebP, Excel (.xlsx), Word (.docx), e-mail (.eml) or text.`);
}

function cell(v: unknown): string {
  if (v == null) return "";
  if (v instanceof Date) return v.toISOString().slice(0, 10);
  if (typeof v === "object") {
    const o = v as { text?: string; result?: unknown; richText?: { text: string }[] };
    if (o.richText) return o.richText.map((t) => t.text).join("");
    if (o.text) return o.text;
    if (o.result !== undefined) return String(o.result);
    return JSON.stringify(v);
  }
  return String(v);
}

export class UnsupportedFileError extends Error {}

/** Claude when ANTHROPIC_API_KEY is set, otherwise OpenAI (OPENAI_API_KEY). */
export function provider() {
  if (process.env.ANTHROPIC_API_KEY) return "anthropic" as const;
  if (process.env.OPENAI_API_KEY) return "openai" as const;
  throw new AiNotConfiguredError("No AI key configured: set ANTHROPIC_API_KEY or OPENAI_API_KEY in Vercel.");
}
export class AiNotConfiguredError extends Error {}

export async function analyzeDocument(opts: { bytes: Buffer; mime: string; fileName: string; wards: WardRef[]; wardId: string | null; today: string }) {
  const parts = await toParts(opts.bytes, opts.mime, opts.fileName);
  const wardList = opts.wards.map((w) => `- id ${w.id}: ${w.name}, born ${w.birth_date ?? "?"}, case ${w.case_number ?? "?"}, ${w.address ?? ""}`).join("\n");
  const context = opts.wardId
    ? `The guardian uploaded this into the file of ward id ${opts.wardId}. Use that id unless the document clearly belongs to someone else in the list.`
    : `The guardian dropped this into the general inbox. Decide which ward it belongs to.`;
  const instruction = `Today is ${opts.today}. File name: ${opts.fileName}.\n\nWards of this guardian:\n${wardList || "(none yet)"}\n\n${context}`;
  return provider() === "anthropic" ? viaClaude(parts, instruction, opts.fileName) : viaOpenAI(parts, instruction, opts.fileName);
}

async function viaClaude(parts: Part[], instruction: string, fileName: string) {
  const content: Anthropic.ContentBlockParam[] = parts.map((p) =>
    p.kind === "pdf"
      ? { type: "document", source: { type: "base64", media_type: "application/pdf", data: p.data }, title: fileName }
      : p.kind === "image"
        ? { type: "image", source: { type: "base64", media_type: p.mime, data: p.data } }
        : { type: "text", text: p.text },
  );
  const client = new Anthropic();
  const response = await client.messages.parse({
    model: CLAUDE_MODEL,
    max_tokens: 16000,
    system: SYSTEM,
    output_config: { effort: "medium", format: zodOutputFormat(Analysis) },
    messages: [{ role: "user", content: [...content, { type: "text", text: instruction }] }],
  });
  if (response.stop_reason === "refusal") throw new Error("The model declined to analyse this document.");
  if (response.stop_reason === "max_tokens") throw new Error("The document is too long to analyse in one pass.");
  if (!response.parsed_output) throw new Error("The analysis returned no result.");
  return { result: response.parsed_output, model: response.model };
}

async function viaOpenAI(parts: Part[], instruction: string, fileName: string) {
  const client = new OpenAI();
  const content: OpenAI.Responses.ResponseInputContent[] = parts.map((p) =>
    p.kind === "pdf"
      ? { type: "input_file", filename: fileName, file_data: `data:application/pdf;base64,${p.data}` }
      : p.kind === "image"
        ? { type: "input_image", image_url: `data:${p.mime};base64,${p.data}`, detail: "high" }
        : { type: "input_text", text: p.text },
  );
  const response = await client.responses.parse({
    model: OPENAI_MODEL,
    instructions: SYSTEM,
    input: [{ role: "user", content: [...content, { type: "input_text", text: instruction }] }],
    text: { format: zodTextFormat(Analysis, "document_analysis") },
  });
  if (!response.output_parsed) throw new Error("The analysis returned no result.");
  return { result: response.output_parsed, model: response.model };
}
