import Link from "next/link";
import { requireUser } from "@/lib/supabase/server";
import { signOut } from "@/app/actions/auth";
import { Avatar, Wordmark } from "@/components/brand";
import { today } from "@/lib/format";
import WardNav from "./ward-nav";

// Reads the session on every request.
export const instant = false;

export default async function AppLayout({ children }: LayoutProps<"/app">) {
  const { supabase, user } = await requireUser();
  const [{ data: profile }, { data: wards }, { data: open }] = await Promise.all([
    supabase.from("profiles").select("full_name, organization").eq("id", user.id).single(),
    supabase.from("wards").select("id, first_name, last_name").order("last_name"),
    supabase.from("events").select("ward_id, due_date").eq("status", "open").lte("due_date", today()),
  ]);
  const overdue: Record<string, number> = {};
  (open ?? []).forEach((e) => (overdue[e.ward_id] = (overdue[e.ward_id] ?? 0) + 1));
  const name = profile?.full_name || user.email || "";
  const [first, ...rest] = name.split(" ");

  return (
    <div className="flex-1 flex min-h-screen">
      <aside className="hidden md:flex w-72 shrink-0 flex-col border-r border-rule bg-sheet/60 sticky top-0 h-screen">
        <div className="px-5 pt-5 pb-4">
          <Link href="/app">
            <Wordmark />
          </Link>
        </div>
        <nav className="px-3 space-y-0.5 text-sm">
          <NavLink href="/app">Overview</NavLink>
          <NavLink href="/app/deadlines">Deadlines &amp; calendar</NavLink>
          <NavLink href="/app/inbox">Unassigned post</NavLink>
        </nav>
        <div className="mt-6 px-5 flex items-baseline justify-between">
          <h2 className="text-[12px] font-semibold text-ink-soft uppercase tracking-wide">People</h2>
          <Link href="/app/wards/new" className="text-[13px] text-brick hover:text-brick-deep">
            + Add
          </Link>
        </div>
        <WardNav wards={(wards ?? []).map((w) => ({ id: w.id, name: `${w.last_name}, ${w.first_name}`, first: w.first_name, last: w.last_name, overdue: overdue[w.id] ?? 0 }))} />
        <div className="mt-auto border-t border-rule px-5 py-4 flex items-center gap-3">
          <Avatar first={first ?? ""} last={rest.at(-1) ?? ""} size="sm" />
          <span className="flex-1 min-w-0 leading-tight">
            <span className="block text-sm truncate">{name}</span>
            <span className="block text-[12px] text-ink-faint truncate">{profile?.organization || user.email}</span>
          </span>
          <form action={signOut}>
            <button className="text-[12px] text-ink-soft hover:text-ink cursor-pointer">Sign out</button>
          </form>
        </div>
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="md:hidden flex items-center justify-between px-5 py-3 border-b border-rule">
          <Link href="/app">
            <Wordmark />
          </Link>
          <form action={signOut}>
            <button className="text-[13px] text-ink-soft">Sign out</button>
          </form>
        </header>
        {children}
      </div>
    </div>
  );
}

function NavLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className="block rounded-md px-2.5 py-1.5 text-ink-soft hover:text-ink hover:bg-paper transition-colors">
      {children}
    </Link>
  );
}
