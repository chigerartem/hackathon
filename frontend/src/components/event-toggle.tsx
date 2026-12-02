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
      className={`mt-1 size-3.5 rounded-[3px] border grid place-items-center transition-colors cursor-pointer ${
        value ? "bg-ok border-ok text-bg" : "border-line-strong hover:border-accent"
      }`}
    >
      {value && (
        <svg viewBox="0 0 12 12" className="size-2.5" aria-hidden>
          <path d="M2.5 6.2 5 8.5l4.5-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  );
}
