import { NextResponse } from "next/server";
import OpenAI from "openai";
import { createClient } from "@/lib/supabase/server";
import { caseloadOverview, VOICE, VOICE_FALLBACK_MODEL, VOICE_MODEL, VOICE_TOOLS, voiceInstructions } from "@/lib/voice";

// Turn detection. The browser needs the same numbers to tell real speech from short noises.
const VAD = { threshold: 0.65, prefixMs: 300, silenceMs: 800 };

/**
 * Starts a voice conversation: builds the guardian's caseload context and returns a short-lived
 * OpenAI Realtime client secret. The browser then connects to OpenAI directly over WebRTC.
 */
export async function POST() {
  const supabase = await createClient();
  const { data: auth } = await supabase.auth.getUser();
  if (!auth.user) return NextResponse.json({ error: "Not signed in" }, { status: 401 });
  if (!process.env.OPENAI_API_KEY) return NextResponse.json({ error: "Voice needs OPENAI_API_KEY on the server" }, { status: 503 });

  const overview = await caseloadOverview(supabase);
  const instructions = voiceInstructions(overview.text);
  const client = new OpenAI();
  // Speech recognition: the realtime-tuned recogniser with expected languages and names; older one as fallback.
  const transcribers = [
    { model: "gpt-live-transcribe", languages: ["ru", "de", "en"], keywords: overview.keywords },
    { model: "gpt-4o-transcribe", prompt: `Guardianship case work in Germany. Speech in Russian, German or English. Names: ${overview.keywords.join(", ")}` },
  ];
  const create = (model: string, transcription: (typeof transcribers)[number]) =>
    client.realtime.clientSecrets.create({
      expires_after: { anchor: "created_at", seconds: 120 },
      session: {
        type: "realtime",
        model,
        instructions,
        output_modalities: ["audio"],
        reasoning: { effort: "low" },
        audio: {
          input: {
            transcription,
            // Laptop microphones are far-field; near_field (headsets) distorts them.
            noise_reduction: { type: "far_field" },
            // A higher threshold ignores background noise. The browser decides when to answer and when
            // to stop talking (see voice-assistant.tsx), so a cough or a short "a" never cuts the reply off.
            turn_detection: {
              type: "server_vad",
              threshold: VAD.threshold,
              prefix_padding_ms: VAD.prefixMs,
              silence_duration_ms: VAD.silenceMs,
              create_response: false,
              interrupt_response: false,
            },
          },
          output: { voice: VOICE },
        },
        tools: VOICE_TOOLS,
        tool_choice: "auto",
      },
    });

  const attempts: [string, (typeof transcribers)[number]][] = [
    [VOICE_MODEL, transcribers[0]],
    [VOICE_MODEL, transcribers[1]],
    [VOICE_FALLBACK_MODEL, transcribers[1]],
  ];
  try {
    let secret;
    for (const [i, [model, transcription]] of attempts.entries()) {
      try {
        secret = await create(model, transcription);
        break;
      } catch (err) {
        const last = i === attempts.length - 1;
        if (last || !(err instanceof OpenAI.APIError) || err.status === 401) throw err;
        console.warn(`voice: ${model} + ${transcription.model} rejected (${err.message}), trying next`);
      }
    }
    if (!secret) throw new Error("Could not start voice session");
    const session = secret.session.type === "realtime" ? secret.session : null;
    return NextResponse.json({ value: secret.value, vad: VAD, model: session?.model ?? null, transcriber: session?.audio?.input?.transcription?.model ?? null });
  } catch (err) {
    console.error("voice session failed", err);
    return NextResponse.json({ error: err instanceof Error ? err.message : "Could not start voice session" }, { status: 502 });
  }
}
