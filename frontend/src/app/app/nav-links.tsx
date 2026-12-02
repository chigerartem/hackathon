"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export default function NavLinks({ inbox, overdue }: { inbox: number; overdue: number }) {
  const path = usePathname();
  const items: [string, string, React.ReactNode][] = [
    ["/app", "Map", null],
    ["/app/deadlines", "Dates", overdue ? <span className="font-mono text-[11px] text-danger">{overdue}</span> : null],
    ["/app/inbox", "Unassigned", inbox ? <span className="font-mono text-[11px] text-accent">{inbox}</span> : null],
  ];
  return (
    <nav className="px-2 pt-3 space-y-px">
      {items.map(([href, label, badge]) => {
        const active = href === "/app" ? path === "/app" : path.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            className={`flex items-center justify-between rounded-lg px-2 h-7 text-[13px] transition-colors ${active ? "bg-raise text-fg" : "text-muted hover:text-fg"}`}
          >
            {label}
            {badge}
          </Link>
        );
      })}
    </nav>
  );
}
