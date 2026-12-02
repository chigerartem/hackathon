"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ICONS = {
  home: <path d="M3 8.5 10 3l7 5.5V16a1 1 0 0 1-1 1h-3.5v-5h-5v5H4a1 1 0 0 1-1-1z" />,
  dates: <path d="M4 5h12a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM3 9h14M7 3v4M13 3v4" />,
  inbox: <path d="M3 11h4l1.5 2.5h3L13 11h4M5 4h10l2 7v5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-5z" />,
  upload: <path d="M10 4v12M4 10h12" />,
};

export function NavIcon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg viewBox="0 0 20 20" className="size-[18px] shrink-0" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {ICONS[name]}
    </svg>
  );
}

export default function NavLinks({ inbox, overdue }: { inbox: number; overdue: number }) {
  const path = usePathname();
  const items: [string, string, keyof typeof ICONS, React.ReactNode][] = [
    ["/app", "Home", "home", null],
    ["/app/deadlines", "Dates", "dates", overdue ? <span className="text-[12px] text-danger">{overdue} overdue</span> : null],
    ["/app/inbox", "Unassigned", "inbox", inbox ? <span className="text-[12px] text-accent">{inbox}</span> : null],
  ];
  return (
    <nav className="px-2 space-y-0.5">
      <button
        type="button"
        onClick={() => window.dispatchEvent(new Event("rh:pick-files"))}
        className="w-full flex items-center gap-3 rounded-lg px-2.5 h-9 text-[14px] text-fg hover:bg-raise/60 transition-colors cursor-pointer"
      >
        <NavIcon name="upload" />
        Upload post
      </button>
      {items.map(([href, label, icon, badge]) => {
        const active = href === "/app" ? path === "/app" : path.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            className={`flex items-center gap-3 rounded-lg px-2.5 h-9 text-[14px] transition-colors ${active ? "bg-raise text-fg" : "text-fg/90 hover:bg-raise/60"}`}
          >
            <NavIcon name={icon} />
            <span className="flex-1">{label}</span>
            {badge}
          </Link>
        );
      })}
    </nav>
  );
}
