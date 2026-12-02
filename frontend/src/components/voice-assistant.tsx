"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";

type Status = "idle" | "connecting" | "listening" | "hearing" | "thinking" | "speaking" | "error";
type Line = { id: string; role: "user" | "assistant"; text: string };
type FunctionCall = {
  type: "function_call";
  call_id: string;
  name: string;
  arguments: string;
};
// Events from the OpenAI Realtime data channel; only the fields we read.
type ServerEvent = {
  type: string;
  item_id?: string;
  audio_start_ms?: number;
  audio_end_ms?: number;
  delta?: string;
  transcript?: string;
  error?: { message?: string; code?: string };
  response?: {
    status?: string;
    output?: Array<{ type: string } & Partial<FunctionCall>>;
  };
};

type Vad = { prefixMs: number; silenceMs: number };
// Shorter sounds are noise ("a", a cough, a click) and are dropped without an answer.
const MIN_SPEECH_MS = 300;
// While the assistant is talking, only this much continuous speech interrupts it.
const BARGE_IN_MS = 700;
// Harmless races between cancelling and starting replies.
const QUIET_ERRORS = new Set(["response_cancel_not_active", "conversation_already_has_active_response"]);

const TOOL_LABEL: Record<string, string> = {
  find_ward: "looking up the person",
  get_ward: "reading the file",
  list_deadlines: "checking the calendar",
  search_documents: "searching the post",
  get_document: "reading the document",
};

const STATUS_LABEL: Record<Status, string> = {
  idle: "",
  connecting: "connecting…",
  listening: "listening",
  hearing: "hearing you",
  thinking: "thinking",
  speaking: "speaking",
  error: "error",
};

/** Floating voice assistant: talk to the caseload via OpenAI Realtime over WebRTC. */
export default function VoiceAssistant() {
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [activity, setActivity] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [muted, setMuted] = useState(false);
  const [draft, setDraft] = useState("");
  const pc = useRef<RTCPeerConnection | null>(null);
  const dc = useRef<RTCDataChannel | null>(null);
  const mic = useRef<MediaStream | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const scroller = useRef<HTMLDivElement | null>(null);
  // Turn-taking state, read inside data-channel callbacks (so refs, not state).
  const vad = useRef<Vad>({ prefixMs: 300, silenceMs: 800 });
  const speaking = useRef(false); // assistant audio is playing
  const replying = useRef(false); // a response is being generated
  const wantReply = useRef(false); // answer as soon as the current response has ended
  const utterances = useRef(new Map<string, { start: number; end?: number; overReply: boolean; barged: boolean }>());
  const bargeTimer = useRef<number | null>(null);
  const dropped = useRef(new Set<string>());

  const path = usePathname();
  const startRef = useRef(start);
  startRef.current = start;
  useEffect(() => {
    const open = () => {
      if (!pc.current) void startRef.current();
    };
    window.addEventListener("rh:voice", open);
    return () => {
      window.removeEventListener("rh:voice", open);
      stop();
    };
  }, []);
  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [lines, activity]);

  function upsert(id: string, role: Line["role"], update: (prev: string) => string) {
    setLines((ls) => {
      const i = ls.findIndex((l) => l.id === id);
      if (i === -1) return [...ls, { id, role, text: update("") }];
      const next = ls.slice();
      next[i] = { ...next[i], text: update(next[i].text) };
      return next;
    });
  }

  function send(event: object) {
    if (dc.current?.readyState === "open") dc.current.send(JSON.stringify(event));
  }

  /** Stops the assistant mid-sentence because the guardian has started talking. */
  function interrupt() {
    if (replying.current) send({ type: "response.cancel" });
    if (speaking.current) send({ type: "output_audio_buffer.clear" });
    setStatus("hearing");
  }

  /** Starts a reply now, or right after the current one has been cancelled. */
  function reply() {
    if (replying.current) wantReply.current = true;
    else {
      replying.current = true;
      send({ type: "response.create" });
    }
  }

  function clearBarge() {
    if (bargeTimer.current) window.clearTimeout(bargeTimer.current);
    bargeTimer.current = null;
  }

  async function runTools(calls: FunctionCall[]) {
    setStatus("thinking");
    setActivity(calls.map((c) => TOOL_LABEL[c.name] ?? c.name).join(", "));
    const results = await Promise.all(
      calls.map(async (c) => {
        try {
          const res = await fetch("/api/voice/tool", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: c.name, arguments: c.arguments }),
          });
          const json = (await res.json()) as {
            result?: unknown;
            error?: string;
          };
          return {
            call: c,
            output: json.result ?? {
              error: json.error ?? `HTTP ${res.status}`,
            },
          };
        } catch {
          return { call: c, output: { error: "Network error" } };
        }
      }),
    );
    setActivity(null);
    for (const r of results) {
      send({
        type: "conversation.item.create",
        item: {
          type: "function_call_output",
          call_id: r.call.call_id,
          output: JSON.stringify(r.output),
        },
      });
    }
    reply();
  }

  function onEvent(ev: ServerEvent) {
    switch (ev.type) {
      case "input_audio_buffer.speech_started": {
        if (!ev.item_id) break;
        const id = ev.item_id;
        const overReply = speaking.current || replying.current;
        utterances.current.set(id, {
          start: ev.audio_start_ms ?? 0,
          overReply,
          barged: false,
        });
        if (!overReply) {
          setStatus("hearing");
          break;
        }
        // The assistant is talking: keep talking unless this turns out to be real speech.
        clearBarge();
        bargeTimer.current = window.setTimeout(() => {
          const u = utterances.current.get(id);
          if (u && u.end === undefined) {
            u.barged = true;
            interrupt();
          }
        }, BARGE_IN_MS);
        break;
      }
      case "input_audio_buffer.speech_stopped": {
        const u = ev.item_id ? utterances.current.get(ev.item_id) : undefined;
        if (u) u.end = ev.audio_end_ms;
        clearBarge();
        break;
      }
      case "input_audio_buffer.committed": {
        if (!ev.item_id) break;
        const u = utterances.current.get(ev.item_id);
        utterances.current.delete(ev.item_id);
        const ms = u && u.end !== undefined ? u.end - u.start - vad.current.prefixMs - vad.current.silenceMs : Infinity;
        const noise = u ? (u.overReply ? !u.barged && ms < BARGE_IN_MS : ms < MIN_SPEECH_MS) : false;
        if (noise) {
          dropped.current.add(ev.item_id);
          send({ type: "conversation.item.delete", item_id: ev.item_id });
          setStatus(speaking.current ? "speaking" : replying.current ? "thinking" : "listening");
          break;
        }
        if (u?.overReply && !u.barged) interrupt(); // long speech that ended before the barge-in timer
        upsert(ev.item_id, "user", (t) => t || "…");
        setStatus("thinking");
        reply();
        break;
      }
      case "conversation.item.input_audio_transcription.completed":
        if (ev.item_id && !dropped.current.has(ev.item_id)) upsert(ev.item_id, "user", () => (ev.transcript ?? "").trim() || "…");
        break;
      case "response.created":
        replying.current = true;
        setStatus((s) => (s === "speaking" ? s : "thinking"));
        break;
      case "response.output_audio_transcript.delta":
        if (ev.item_id && ev.delta) upsert(ev.item_id, "assistant", (t) => t + ev.delta);
        break;
      case "output_audio_buffer.started":
        speaking.current = true;
        setStatus("speaking");
        break;
      case "output_audio_buffer.stopped":
      case "output_audio_buffer.cleared":
        speaking.current = false;
        setStatus((s) => (s === "speaking" ? "listening" : s));
        break;
      case "response.done": {
        replying.current = false;
        const calls =
          ev.response?.status === "cancelled" ? [] : (ev.response?.output ?? []).filter((o): o is FunctionCall => o.type === "function_call" && !!o.call_id && !!o.name);
        if (calls.length) {
          wantReply.current = false; // the tool round-trip answers the newest question too
          void runTools(calls);
        } else if (wantReply.current) {
          wantReply.current = false;
          reply();
        } else setStatus((s) => (s === "thinking" ? "listening" : s));
        break;
      }
      case "error":
        // Also quiet: deleting a noise item the server had already dropped.
        if (QUIET_ERRORS.has(ev.error?.code ?? "") || [...dropped.current].some((id) => ev.error?.message?.includes(id))) break;
        setError(ev.error?.message ?? "Voice error");
        break;
    }
  }

  async function start() {
    setOpen(true);
    setError(null);
    setStatus("connecting");
    try {
      const session = await fetch("/api/voice/session", { method: "POST" });
      const sjson = (await session.json()) as {
        value?: string;
        vad?: Vad;
        error?: string;
      };
      if (!session.ok || !sjson.value) throw new Error(sjson.error ?? "Could not start voice session");
      if (sjson.vad) vad.current = sjson.vad;

      // Without a microphone the call still works: typed questions, spoken answers.
      let stream: MediaStream | null = null;
      try {
        // OpenAI does the noise reduction; the browser only removes our own voice output (echo).
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: false,
            autoGainControl: true,
          },
        });
      } catch {
        setError("No microphone access – type your questions below; answers are still spoken.");
      }
      mic.current = stream;
      const peer = new RTCPeerConnection();
      pc.current = peer;
      if (!audio.current) {
        audio.current = new Audio();
        audio.current.autoplay = true;
      }
      peer.ontrack = (e) => {
        if (audio.current) audio.current.srcObject = e.streams[0];
      };
      if (stream) peer.addTrack(stream.getAudioTracks()[0], stream);
      else peer.addTransceiver("audio", { direction: "recvonly" });
      peer.onconnectionstatechange = () => {
        if (peer.connectionState === "failed" || peer.connectionState === "disconnected") {
          setError("Connection lost");
          stop("error");
        }
      };

      const channel = peer.createDataChannel("oai-events");
      dc.current = channel;
      channel.onopen = () => setStatus("listening");
      channel.onmessage = (m) => {
        try {
          onEvent(JSON.parse(m.data) as ServerEvent);
        } catch {
          /* ignore malformed events */
        }
      };

      const offer = await peer.createOffer();
      await peer.setLocalDescription(offer);
      const answer = await fetch("https://api.openai.com/v1/realtime/calls", {
        method: "POST",
        body: offer.sdp,
        headers: {
          Authorization: `Bearer ${sjson.value}`,
          "Content-Type": "application/sdp",
        },
      });
      if (!answer.ok) throw new Error(`OpenAI refused the call (${answer.status}): ${(await answer.text()).slice(0, 200)}`);
      await peer.setRemoteDescription({
        type: "answer",
        sdp: await answer.text(),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start");
      stop("error");
    }
  }

  function stop(next: Status = "idle") {
    dc.current?.close();
    pc.current?.getSenders().forEach((s) => s.track?.stop());
    pc.current?.close();
    mic.current?.getTracks().forEach((t) => t.stop());
    dc.current = null;
    pc.current = null;
    mic.current = null;
    clearBarge();
    speaking.current = replying.current = wantReply.current = false;
    utterances.current.clear();
    if (audio.current) audio.current.srcObject = null;
    setActivity(null);
    setMuted(false);
    setStatus(next);
  }

  function toggleMute() {
    const next = !muted;
    mic.current?.getAudioTracks().forEach((t) => (t.enabled = !next));
    setMuted(next);
  }

  function ask(e: React.FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || dc.current?.readyState !== "open") return;
    interrupt();
    const id = `typed-${Date.now()}`;
    setLines((ls) => [...ls, { id, role: "user", text }]);
    send({
      type: "conversation.item.create",
      item: {
        type: "message",
        role: "user",
        content: [{ type: "input_text", text }],
      },
    });
    reply();
    setDraft("");
  }

  const live = status !== "idle" && status !== "error" && status !== "connecting";

  if (!open) {
    if (path === "/app") return null; // the home screen has its own "Ask" button in the drop box
    return (
      <button
        onClick={start}
        className="fixed z-30 bottom-4 right-4 flex items-center gap-2 h-10 pl-3 pr-4 rounded-full border border-line-strong bg-panel text-fg hover:bg-raise transition-colors cursor-pointer shadow-[0_8px_30px_rgb(0_0_0/0.6)]"
        title="Ask about your caseload by voice"
      >
        <MicIcon />
        <span className="text-[13px]">Ask by voice</span>
      </button>
    );
  }

  return (
    <div
      className="fixed z-30 bottom-4 left-1/2 -translate-x-1/2 md:left-[calc(50%+8rem)] w-[min(26rem,calc(100vw-2rem))] rounded-lg border border-line-strong bg-panel shadow-[0_8px_30px_rgb(0_0_0/0.6)] flex flex-col"
      role="dialog"
      aria-label="Voice assistant"
    >
      <div className="flex items-center justify-between h-10 px-3 border-b border-line">
        <div className="flex items-center gap-2">
          <Pulse status={status} />
          <span className="font-mono text-[11px] text-muted">{muted && live ? "muted" : STATUS_LABEL[status] || "voice assistant"}</span>
        </div>
        <div className="flex items-center gap-1">
          {live && (
            <button onClick={toggleMute} className="font-mono text-[11px] text-faint hover:text-fg px-2 h-7 cursor-pointer">
              {muted ? "unmute" : "mute"}
            </button>
          )}
          {status === "idle" || status === "error" ? (
            <button onClick={start} className="font-mono text-[11px] text-fg px-2 h-7 cursor-pointer hover:underline">
              start
            </button>
          ) : (
            <button onClick={() => stop()} className="font-mono text-[11px] text-faint hover:text-fg px-2 h-7 cursor-pointer">
              end
            </button>
          )}
          <button
            onClick={() => {
              stop();
              setOpen(false);
            }}
            className="text-faint hover:text-fg w-7 h-7 grid place-items-center cursor-pointer"
            aria-label="Close"
          >
            ×
          </button>
        </div>
      </div>

      <div ref={scroller} className="max-h-[45vh] min-h-24 overflow-y-auto px-3 py-3 space-y-3" aria-live="polite">
        {lines.length === 0 && !error && (
          <p className="text-muted text-[13px] leading-relaxed">
            {status === "connecting"
              ? "Starting…"
              : "Ask anything about your people, post and dates, e.g. “What’s due this week?” or “Was hat das Jobcenter Herrn Becker geschrieben?”"}
          </p>
        )}
        {lines.map((l) => (
          <div key={l.id} className={l.role === "user" ? "text-right" : ""}>
            <p
              className={
                l.role === "user"
                  ? "inline-block text-left text-[13px] leading-relaxed bg-raise rounded-lg px-2.5 py-1.5 max-w-[85%]"
                  : "text-[13px] leading-relaxed text-fg"
              }
            >
              {l.text}
            </p>
          </div>
        ))}
        {activity && <p className="font-mono text-[11px] text-faint">{activity}…</p>}
        {error && <p className="text-[13px] text-danger">{error}</p>}
      </div>

      <form onSubmit={ask} className="border-t border-line flex items-center gap-2 px-3 h-11">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={!live}
          placeholder={live ? "or type a question…" : "start to ask"}
          className="flex-1 bg-transparent text-[13px] outline-none placeholder:text-faint disabled:opacity-50"
        />
        <button disabled={!live || !draft.trim()} className="font-mono text-[11px] text-faint hover:text-fg disabled:opacity-40 cursor-pointer">
          send
        </button>
      </form>
    </div>
  );
}

function Pulse({ status }: { status: Status }) {
  const active = status === "hearing" || status === "speaking";
  const color = status === "error" ? "bg-danger" : status === "idle" || status === "connecting" ? "bg-faint" : "bg-fg";
  return (
    <span className="relative flex w-2 h-2">
      {active && <span className={`absolute inset-0 rounded-full ${color} opacity-60 animate-ping`} />}
      <span className={`relative w-2 h-2 rounded-full ${color} ${status === "thinking" || status === "connecting" ? "animate-pulse" : ""}`} />
    </span>
  );
}

function MicIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <rect x="9" y="3" width="6" height="12" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </svg>
  );
}
