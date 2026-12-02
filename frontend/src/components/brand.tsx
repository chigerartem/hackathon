/** Mark: three linked nodes. */
export function Mark({ className = "size-5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 20 20" className={className} aria-hidden>
      <path d="M5 14.5 10 5l5 9.5" fill="none" stroke="var(--color-line-strong)" strokeWidth="1.2" />
      <path d="M5 14.5h10" fill="none" stroke="var(--color-line-strong)" strokeWidth="1.2" />
      <circle cx="10" cy="5" r="2.4" fill="var(--color-accent)" />
      <circle cx="5" cy="14.5" r="2" fill="var(--color-fg)" />
      <circle cx="15" cy="14.5" r="2" fill="var(--color-muted)" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2">
      <Mark />
      <span className="text-[13px] font-medium tracking-tight">Rhein-Hilfe Desk</span>
    </span>
  );
}

/** Node glyphs shared by lists and the graph legend. */
export function Glyph({ kind, className = "size-3", color }: { kind: "ward" | "org" | "doc" | "event" | "email"; className?: string; color?: string }) {
  const c = color ?? "currentColor";
  return (
    <svg viewBox="0 0 12 12" className={`${className} shrink-0`} aria-hidden>
      {kind === "ward" && <circle cx="6" cy="6" r="4.5" fill={c} />}
      {kind === "org" && <circle cx="6" cy="6" r="4" fill="none" stroke={c} strokeWidth="1.4" />}
      {kind === "doc" && <rect x="2.5" y="1.5" width="7" height="9" rx="1" fill="none" stroke={c} strokeWidth="1.3" />}
      {kind === "event" && <path d="M6 1.5 10.5 6 6 10.5 1.5 6Z" fill={c} />}
      {kind === "email" && <path d="M1.5 3h9v6h-9zM1.5 3 6 6.5 10.5 3" fill="none" stroke={c} strokeWidth="1.2" />}
    </svg>
  );
}
