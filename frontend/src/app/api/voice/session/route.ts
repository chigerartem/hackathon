import { NextResponse } from "next/server";
import OpenAI from "openai";
import { createClient } from "@/lib/supabase/server";
import { caseloadOverview, VOICE, VOICE_FALLBACK_MODEL, VOICE_MODEL, VOICE_TOOLS, voiceInstructions } from "@/lib/voice";

/**
 * Starts a voice conversation: builds the guardian's caseload context and returns a short-lived
 * OpenAI Realtime client secret. The browser then connects to OpenAI directly over WebRTC.
 */
export async function POST() {
  const supabase = await createClient();
  const { data: auth } = await supabase.auth.getUser();
  if (!auth.user) return NextResponse.json({ error: "Not signed in" }, { status: 401 });
  if (!process.env.OPENAI_API_KEY) return NextResponse.json({ error: "Voice needs OPENAI_API_KEY on the server" }, { status: 503 });

  const instructions = voiceInstructions(await caseloadOverview(supabase));
  const client = new OpenAI();
  const create = (model: string) =>
    client.realtime.clientSecrets.create({
      expires_after: { anchor: "created_at", seconds: 120 },
      session: {
        type: "realtime",
        model,
        instructions,
        output_modalities: ["audio"],
        audio: {
          input: {
            transcription: { model: "gpt-4o-mini-transcribe" },
            noise_reduction: { type: "near_field" },
            turn_detection: { type: "semantic_vad", eagerness: "auto", create_response: true, interrupt_response: true },
          },
          output: { voice: VOICE },
        },
        tools: VOICE_TOOLS,
        tool_choice: "auto",
      },
    });

  try {
    let secret;
    try {
      secret = await create(VOICE_MODEL);
    } catch (err) {
      if (VOICE_MODEL === VOICE_FALLBACK_MODEL || !(err instanceof OpenAI.APIError) || err.status === 401) throw err;
      console.warn(`voice: ${VOICE_MODEL} unavailable (${err.message}), falling back to ${VOICE_FALLBACK_MODEL}`);
      secret = await create(VOICE_FALLBACK_MODEL);
    }
    return NextResponse.json({ value: secret.value, model: secret.session.type === "realtime" ? secret.session.model : null });
  } catch (err) {
    console.error("voice session failed", err);
    return NextResponse.json({ error: err instanceof Error ? err.message : "Could not start voice session" }, { status: 502 });
  }
}
