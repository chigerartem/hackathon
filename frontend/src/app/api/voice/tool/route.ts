import { NextResponse, type NextRequest } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { runVoiceTool } from "@/lib/voice";

/** Executes a function call from the voice model against the guardian's own data (RLS applies). */
export async function POST(req: NextRequest) {
  const supabase = await createClient();
  const { data: auth } = await supabase.auth.getUser();
  if (!auth.user) return NextResponse.json({ error: "Not signed in" }, { status: 401 });

  const body = (await req.json().catch(() => ({}))) as { name?: string; arguments?: string };
  let args: Record<string, unknown> = {};
  try {
    args = body.arguments ? JSON.parse(body.arguments) : {};
  } catch {
    return NextResponse.json({ result: { error: "Arguments are not valid JSON" } });
  }
  try {
    return NextResponse.json({ result: await runVoiceTool(supabase, String(body.name ?? ""), args) });
  } catch (err) {
    console.error("voice tool failed", body.name, err);
    return NextResponse.json({ result: { error: "Lookup failed" } });
  }
}
