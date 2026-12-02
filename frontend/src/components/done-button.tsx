"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import { toggleEvent } from "@/app/actions/data";

const UNDO_SECONDS = 5;

/**
 * Marks a date as done – but only after a few seconds with an Undo, so a stray click never
 * makes a task disappear. Done items get a Reopen button instead.
 */
export default function DoneButton({ id, done }: { id: string; done: boolean }) {
  const [left, setLeft] = useState<number | null>(null);
  const [busy, start] = useTransition();
  const timer = useRef<number | null>(null);
  const commit = useRef<() => void>(() => {});

  useEffect(
    () => () => {
      // Leaving the page while the undo is still open keeps the decision.
      if (timer.current) {
        window.clearInterval(timer.current);
        commit.current();
      }
    },
    [],
  );

  if (done) {
    return (
      <button
        type="button"
        disabled={busy}
        onClick={() => start(() => toggleEvent(id, false))}
        className="shrink-0 h-7 px-2.5 rounded-lg text-[12px] text-muted border border-line hover:text-fg hover:border-line-strong cursor-pointer disabled:opacity-50"
      >
        Reopen
      </button>
    );
  }

  if (left !== null) {
    return (
      <span className="shrink-0 inline-flex items-center gap-2 h-7 pl-2.5 pr-1 rounded-lg bg-ok-dim text-[12px] text-ok">
        Done
        <button
          type="button"
          onClick={() => {
            if (timer.current) window.clearInterval(timer.current);
            timer.current = null;
            setLeft(null);
          }}
          className="h-5 px-2 rounded-md bg-bg/40 text-fg hover:bg-bg/70 cursor-pointer"
        >
          Undo {left}
        </button>
      </span>
    );
  }

  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => {
        commit.current = () => start(() => toggleEvent(id, true));
        setLeft(UNDO_SECONDS);
        timer.current = window.setInterval(() => {
          setLeft((s) => {
            if (s === null) return null;
            if (s <= 1) {
              if (timer.current) window.clearInterval(timer.current);
              timer.current = null;
              commit.current();
              return 0;
            }
            return s - 1;
          });
        }, 1000);
      }}
      className="shrink-0 h-7 px-2.5 rounded-lg text-[12px] text-muted border border-line hover:text-fg hover:border-line-strong hover:bg-raise cursor-pointer disabled:opacity-50"
      title="Mark as done (you can undo for 5 seconds)"
    >
      Mark done
    </button>
  );
}
