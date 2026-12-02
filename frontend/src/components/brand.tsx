export function Mark({ className = "" }: { className?: string }) {
  // Two strokes: a river bend and a supporting hand, drawn as one line.
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <rect width="32" height="32" rx="7" fill="var(--color-brick)" />
      <path d="M8 21c3.5 0 4-4 8-4s4.5 4 8 4" fill="none" stroke="var(--color-sheet)" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M8 13.5c3.5 0 4-3.5 8-3.5s4.5 3.5 8 3.5" fill="none" stroke="var(--color-sheet)" strokeOpacity=".55" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <Mark className="size-7" />
      <span className="leading-none">
        <span className="block text-[15px] font-semibold tracking-tight text-ink">Rhein-Hilfe Desk</span>
        <span className="block text-[11px] text-ink-faint mt-1">Betreuungsverein e.V.</span>
      </span>
    </span>
  );
}

export function initials(first: string, last: string) {
  return `${first[0] ?? ""}${last[0] ?? ""}`.toUpperCase();
}

export function Avatar({ first, last, size = "md" }: { first: string; last: string; size?: "sm" | "md" | "lg" }) {
  const s = { sm: "size-7 text-[11px]", md: "size-9 text-xs", lg: "size-14 text-base" }[size];
  return (
    <span className={`${s} inline-grid place-items-center rounded-full bg-brick-wash text-brick-deep font-semibold shrink-0`} aria-hidden>
      {initials(first, last)}
    </span>
  );
}
