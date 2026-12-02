"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import { createClient } from "@/lib/supabase/client";

type Item = {
  key: string;
  name: string;
  state: "uploading" | "analysing" | "done" | "failed";
  message?: string;
  docId?: string;
};

const ACCEPT = ".pdf,.jpg,.jpeg,.png,.webp,.gif,.xlsx,.docx,.eml,.txt,.csv,.md";

/** Drag files here: uploads to storage, then asks the server to analyse and file them. */
export default function DropZone({ userId, wardId, compact = false }: { userId: string; wardId?: string; compact?: boolean }) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [items, setItems] = useState<Item[]>([]);

  const patch = (key: string, p: Partial<Item>) => setItems((list) => list.map((i) => (i.key === key ? { ...i, ...p } : i)));

  const handle = useCallback(
    async (files: FileList | File[]) => {
      const supabase = createClient();
      const batch = Array.from(files).map((f) => ({ file: f, key: `${Date.now()}-${Math.random().toString(36).slice(2)}` }));
      setItems((list) => [...batch.map(({ file, key }) => ({ key, name: file.name, state: "uploading" as const })), ...list]);
      await Promise.all(
        batch.map(async ({ file, key }) => {
          if (file.size > 25 * 1024 * 1024) return patch(key, { state: "failed", message: "Larger than 25 MB" });
          const safe = file.name.normalize("NFKD").replace(/[^\w.\-]+/g, "_");
          const path = `${userId}/${wardId ?? "inbox"}/${crypto.randomUUID()}-${safe}`;
          const { error } = await supabase.storage.from("documents").upload(path, file, { contentType: file.type || undefined });
          if (error) return patch(key, { state: "failed", message: error.message });
          patch(key, { state: "analysing" });
          const res = await fetch("/api/documents", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ path, fileName: file.name, mime: file.type, size: file.size, wardId: wardId ?? null }),
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok) return patch(key, { state: "failed", message: data.error ?? "Analysis failed", docId: data.id });
          const msg = data.unassigned
            ? "Couldn't tell whose letter this is. Assign it."
            : `${data.title}${data.events ? ` · ${data.events} date${data.events > 1 ? "s" : ""} added` : ""}`;
          patch(key, { state: "done", message: msg, docId: data.id });
          router.refresh();
        }),
      );
    },
    [userId, wardId, router],
  );

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onClick={() => input.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          if (e.dataTransfer.files.length) handle(e.dataTransfer.files);
        }}
        className={`group relative rounded-lg border-[1.5px] border-dashed cursor-pointer transition-colors duration-200 ${
          over ? "border-brick bg-brick-wash" : "border-rule-strong bg-sheet hover:border-ink-faint"
        } ${compact ? "px-5 py-4" : "px-6 py-8"}`}
      >
        <div className={`flex ${compact ? "items-center gap-4" : "flex-col sm:flex-row sm:items-center gap-4"}`}>
          <svg viewBox="0 0 40 40" className={`${compact ? "size-8" : "size-11"} shrink-0`} aria-hidden>
            <rect x="9" y="5" width="22" height="29" rx="2" fill="var(--color-paper)" stroke="var(--color-rule-strong)" />
            <path d="M13 13h14M13 18h14M13 23h9" stroke="var(--color-rule-strong)" strokeLinecap="round" />
            <circle cx="30" cy="30" r="7" fill="var(--color-brick)" />
            <path d="M30 26.5v7M26.5 30h7" stroke="var(--color-sheet)" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
          <div className="flex-1">
            <p className="text-[15px] font-medium text-ink">
              {over ? "Let go to file it" : wardId ? "Drop letters, scans or e-mails for this person" : "Drop the post here"}
            </p>
            <p className="text-[13px] text-ink-faint mt-0.5">
              PDF, photo, Excel, Word or .eml · {wardId ? "Claude summarises it and adds every deadline" : "Claude works out whose it is and adds every deadline"}
            </p>
          </div>
          <span className="text-[13px] text-brick font-medium group-hover:text-brick-deep">or choose files</span>
        </div>
        <input ref={input} type="file" multiple accept={ACCEPT} className="sr-only" onChange={(e) => e.target.files && handle(e.target.files)} />
      </div>

      {items.length > 0 && (
        <ul className="mt-3 divide-y divide-rule border-y border-rule" aria-live="polite">
          {items.map((i) => (
            <li key={i.key} className="py-2.5 flex items-center gap-3 text-sm">
              <StateDot state={i.state} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-ink">{i.name}</span>
                <span className={`block text-[12px] truncate ${i.state === "failed" ? "text-alert" : "text-ink-faint"}`}>
                  {i.state === "uploading" ? "Uploading…" : i.state === "analysing" ? "Reading the document…" : i.message}
                </span>
              </span>
              {i.docId && i.state !== "uploading" && i.state !== "analysing" && (
                <Link href={`/app/documents/${i.docId}`} className="text-[13px] text-brick hover:text-brick-deep shrink-0">
                  Open
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function StateDot({ state }: { state: Item["state"] }) {
  if (state === "uploading" || state === "analysing")
    return <span className="size-2.5 rounded-full bg-brick animate-pulse shrink-0" aria-label={state} />;
  if (state === "failed") return <span className="size-2.5 rounded-full bg-alert shrink-0" aria-label="failed" />;
  return <span className="size-2.5 rounded-full bg-moss shrink-0" aria-label="done" />;
}
