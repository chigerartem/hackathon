"use client";

import { useState } from "react";

/** The centre of the desk: one box to drop the post into, with the voice assistant next to it. */
export default function DropBox({ hint }: { hint: string }) {
  const [over, setOver] = useState(false);
  const pick = () => window.dispatchEvent(new Event("rh:pick-files"));
  return (
    <div
      onDragEnter={() => setOver(true)}
      onDragLeave={() => setOver(false)}
      onDrop={() => setOver(false)}
      className={`rounded-2xl border bg-box transition-colors shadow-[0_4px_24px_rgb(0_0_0/0.35)] ${over ? "border-muted" : "border-line-strong/70 hover:border-line-strong"}`}
    >
      <button type="button" onClick={pick} className="w-full text-left px-5 pt-5 pb-3 cursor-pointer">
        <span className="block text-[16px] text-fg/90">Drop scans, photos, PDFs or e-mails here</span>
        <span className="block mt-1.5 text-[13px] text-faint">{hint}</span>
      </button>
      <div className="flex items-center justify-between px-3 pb-3">
        <button
          type="button"
          onClick={pick}
          className="size-8 grid place-items-center rounded-lg text-muted hover:text-fg hover:bg-raise cursor-pointer"
          title="Choose files"
          aria-label="Choose files"
        >
          <svg viewBox="0 0 20 20" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" aria-hidden>
            <path d="M10 4v12M4 10h12" />
          </svg>
        </button>
        <div className="flex items-center gap-1">
          <span className="text-[12px] text-faint mr-1 hidden sm:inline">PDF · JPG · PNG · Word · Excel · .eml</span>
          <button
            type="button"
            onClick={() => window.dispatchEvent(new Event("rh:voice"))}
            className="h-8 pl-2 pr-3 flex items-center gap-1.5 rounded-lg text-muted hover:text-fg hover:bg-raise cursor-pointer text-[13px]"
            title="Ask about your caseload by voice"
          >
            <svg viewBox="0 0 24 24" className="size-[17px]" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
              <rect x="9" y="3" width="6" height="12" rx="3" />
              <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
            </svg>
            Ask
          </button>
        </div>
      </div>
    </div>
  );
}
