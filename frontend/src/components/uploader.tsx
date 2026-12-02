"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { createClient } from "@/lib/supabase/client";

type Item = { key: string; name: string; state: "uploading" | "analysing" | "done" | "failed"; message?: string; docId?: string };

const ACCEPT = ".pdf,.jpg,.jpeg,.png,.webp,.gif,.xlsx,.docx,.eml,.txt,.csv,.md";

/** Drop files anywhere in the app. On a person's page they are filed there; elsewhere the AI finds the person. */
export default function Uploader({ userId, wardNames }: { userId: string; wardNames: Record<string, string> }) {
  const router = useRouter();
  const path = usePathname();
  const wardId = path.match(/^\/app\/wards\/([0-9a-f-]{36})/)?.[1];
  const input = useRef<HTMLInputElement>(null);
  const depth = useRef(0);
  const [over, setOver] = useState(false);
  const [items, setItems] = useState<Item[]>([]);
  const patch = (key: string, p: Partial<Item>) => setItems((l) => l.map((i) => (i.key === key ? { ...i, ...p } : i)));

  const handle = useCallback(
    async (files: File[]) => {
      const supabase = createClient();
      const batch = files.map((f) => ({ file: f, key: `${Date.now()}-${Math.random().toString(36).slice(2)}` }));
      setItems((l) => [...batch.map(({ file, key }) => ({ key, name: file.name, state: "uploading" as const })), ...l].slice(0, 8));
      await Promise.all(
        batch.map(async ({ file, key }) => {
          if (file.size > 25 * 1024 * 1024) return patch(key, { state: "failed", message: "larger than 25 MB" });
          const safe = file.name.normalize("NFKD").replace(/[^\w.\-]+/g, "_");
          const objectPath = `${userId}/${wardId ?? "inbox"}/${crypto.randomUUID()}-${safe}`;
          const { error } = await supabase.storage.from("documents").upload(objectPath, file, { contentType: file.type || undefined });
          if (error) return patch(key, { state: "failed", message: error.message });
          patch(key, { state: "analysing" });
          const res = await fetch("/api/documents", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ path: objectPath, fileName: file.name, mime: file.type, size: file.size, wardId: wardId ?? null }),
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok) return patch(key, { state: "failed", message: data.error ?? "analysis failed", docId: data.id });
          const who = data.wardId ? wardNames[data.wardId] : null;
          patch(key, {
            state: "done",
            docId: data.id,
            message: data.unassigned ? "no match · assign it" : `${who ? `${who} · ` : ""}${data.events ? `${data.events} date${data.events > 1 ? "s" : ""}` : "no dates"}`,
          });
          router.refresh();
        }),
      );
    },
    [userId, wardId, wardNames, router],
  );

  useEffect(() => {
    const hasFiles = (e: DragEvent) => Array.from(e.dataTransfer?.types ?? []).includes("Files");
    const enter = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      depth.current++;
      setOver(true);
    };
    const leave = () => {
      depth.current = Math.max(0, depth.current - 1);
      if (!depth.current) setOver(false);
    };
    const overFn = (e: DragEvent) => hasFiles(e) && e.preventDefault();
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth.current = 0;
      setOver(false);
      if (e.dataTransfer?.files.length) handle(Array.from(e.dataTransfer.files));
    };
    const pick = () => input.current?.click();
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragleave", leave);
    window.addEventListener("dragover", overFn);
    window.addEventListener("drop", drop);
    window.addEventListener("rh:pick-files", pick);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("dragover", overFn);
      window.removeEventListener("drop", drop);
      window.removeEventListener("rh:pick-files", pick);
    };
  }, [handle]);

  return (
    <>
      <input ref={input} type="file" multiple accept={ACCEPT} className="sr-only" onChange={(e) => e.target.files && handle(Array.from(e.target.files))} />
      {over && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-bg/85 pointer-events-none">
          <div className="text-center">
            <svg viewBox="0 0 120 80" className="mx-auto w-40" aria-hidden>
              <path d="M60 18 30 58M60 18l30 40M30 58h60" stroke="var(--color-line-strong)" strokeWidth="1.2" fill="none" strokeDasharray="3 3" />
              <circle cx="30" cy="58" r="5" fill="var(--color-fg)" />
              <circle cx="90" cy="58" r="5" fill="none" stroke="var(--color-muted)" strokeWidth="1.5" />
              <rect x="53" y="8" width="14" height="18" rx="1.5" fill="var(--color-bg)" stroke="var(--color-accent)" strokeWidth="1.5" />
            </svg>
            <p className="mt-4 text-[15px]">{wardId ? `File under ${wardNames[wardId] ?? "this person"}` : "Drop to file"}</p>
            <p className="mt-1 font-mono text-[12px] text-muted">{wardId ? "summary and dates are extracted" : "the AI finds the person, extracts the dates"}</p>
          </div>
        </div>
      )}
      {items.length > 0 && (
        <div className="fixed right-4 bottom-4 z-40 w-80 rounded-xl border border-line bg-panel shadow-[0_8px_30px_rgb(0_0_0/0.4)]" aria-live="polite">
          <div className="flex items-center justify-between px-3 py-2 border-b border-line">
            <span className="font-mono text-[11px] text-faint">uploads</span>
            <button onClick={() => setItems([])} className="font-mono text-[11px] text-faint hover:text-fg cursor-pointer">
              clear
            </button>
          </div>
          <ul className="max-h-72 overflow-y-auto">
            {items.map((i) => (
              <li key={i.key} className="flex items-center gap-2.5 px-3 py-2 border-b border-line last:border-0">
                <span
                  className={`size-1.5 rounded-full shrink-0 ${i.state === "failed" ? "bg-danger" : i.state === "done" ? "bg-ok" : "bg-accent animate-pulse"}`}
                  aria-label={i.state}
                />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px]">{i.name}</span>
                  <span className={`block truncate font-mono text-[11px] ${i.state === "failed" ? "text-danger" : "text-faint"}`}>
                    {i.state === "uploading" ? "uploading" : i.state === "analysing" ? "reading" : i.message}
                  </span>
                </span>
                {i.docId && i.state !== "uploading" && i.state !== "analysing" && (
                  <Link href={`/app/documents/${i.docId}`} className="font-mono text-[11px] text-accent">
                    open
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

export function UploadButton({ label = "Upload" }: { label?: string }) {
  return (
    <button
      type="button"
      onClick={() => window.dispatchEvent(new Event("rh:pick-files"))}
      className="h-9 px-3.5 rounded-lg border border-line-strong text-[13px] text-fg hover:bg-raise transition-colors cursor-pointer"
    >
      {label}
    </button>
  );
}
