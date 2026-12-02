"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Avatar } from "@/components/brand";

type W = { id: string; name: string; first: string; last: string; overdue: number };

export default function WardNav({ wards }: { wards: W[] }) {
  const path = usePathname();
  const [q, setQ] = useState("");
  const list = q ? wards.filter((w) => w.name.toLowerCase().includes(q.toLowerCase())) : wards;
  return (
    <div className="flex-1 min-h-0 flex flex-col mt-2">
      {wards.length > 6 && (
        <div className="px-3 pb-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Find a person"
            aria-label="Find a person"
            className="w-full h-8 rounded-md border border-rule bg-paper px-2.5 text-[13px] outline-none focus:border-brick"
          />
        </div>
      )}
      <ul className="flex-1 overflow-y-auto px-3 pb-3 space-y-px">
        {list.map((w) => {
          const active = path.startsWith(`/app/wards/${w.id}`);
          return (
            <li key={w.id}>
              <Link
                href={`/app/wards/${w.id}`}
                className={`flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm transition-colors ${active ? "bg-brick-wash text-brick-deep" : "text-ink hover:bg-paper"}`}
              >
                <Avatar first={w.first} last={w.last} size="sm" />
                <span className="flex-1 truncate">{w.name}</span>
                {w.overdue > 0 && (
                  <span className="text-[11px] font-semibold tabular-nums text-alert bg-alert-wash rounded px-1.5 py-0.5" title={`${w.overdue} overdue`}>
                    {w.overdue}
                  </span>
                )}
              </Link>
            </li>
          );
        })}
        {wards.length === 0 && <li className="px-2 py-2 text-[13px] text-ink-faint">Nobody yet.</li>}
      </ul>
    </div>
  );
}
