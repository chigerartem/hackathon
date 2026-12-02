"use client";

import { useOptimistic, useTransition } from "react";
import { toggleEvent } from "@/app/actions/data";

export default function EventToggle({ id, done }: { id: string; done: boolean }) {
  const [value, setValue] = useOptimistic(done);
  const [, start] = useTransition();
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={value}
      aria-label={value ? "Mark as open" : "Mark as done"}
      onClick={() =>
        start(async () => {
          setValue(!value);
          await toggleEvent(id, !value);
        })
      }
      className={`mt-0.5 size-[18px] rounded border grid place-items-center transition-colors cursor-pointer ${
        value ? "bg-ink border-ink text-paper" : "border-rule-strong hover:border-brick bg-sheet"
      }`}
    >
      {value && (
        <svg viewBox="0 0 12 12" className="size-3" aria-hidden>
          <path d="M2.5 6.2 5 8.5l4.5-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  );
}
