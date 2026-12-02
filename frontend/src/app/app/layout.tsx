import Link from "next/link";
import { requireUser } from "@/lib/supabase/server";
import { Wordmark } from "@/components/brand";
import Uploader from "@/components/uploader";
import VoiceAssistant from "@/components/voice-assistant";
import { today } from "@/lib/format";
import WardNav from "./ward-nav";
import NavLinks from "./nav-links";

export const instant = false;

export default async function AppLayout({ children }: LayoutProps<"/app">) {
  const { supabase, user } = await requireUser();
  const [{ data: wards }, { data: open }, { count: inbox }] = await Promise.all([
    supabase.from("wards").select("id, first_name, last_name").order("last_name"),
    supabase.from("events").select("ward_id, due_date").eq("status", "open").lt("due_date", today()),
    supabase.from("documents").select("id", { count: "exact", head: true }).is("ward_id", null),
  ]);
  const overdue: Record<string, number> = {};
  (open ?? []).forEach((e) => (overdue[e.ward_id] = (overdue[e.ward_id] ?? 0) + 1));
  const names = Object.fromEntries((wards ?? []).map((w) => [w.id, `${w.first_name} ${w.last_name}`]));
  const sandbox = Boolean(user.user_metadata?.sandbox);

  const label = sandbox ? "Demo guardian" : (user.user_metadata?.full_name as string) || user.email || "Guardian";

  return (
    <div className="flex-1 flex min-h-screen">
      <aside className="hidden md:flex w-64 shrink-0 flex-col bg-side sticky top-0 h-screen">
        <div className="px-4 h-14 flex items-center">
          <Link href="/app">
            <Wordmark />
          </Link>
        </div>
        <NavLinks inbox={inbox ?? 0} overdue={(open ?? []).length} />
        <div className="mt-6 mb-1 px-4 flex items-center justify-between">
          <span className="text-[13px] text-faint">People · {wards?.length ?? 0}</span>
          <Link href="/app/wards/new" className="text-faint hover:text-fg text-[18px] leading-none" title="Add a person" aria-label="Add a person">
            +
          </Link>
        </div>
        <WardNav wards={(wards ?? []).map((w) => ({ id: w.id, name: `${w.first_name} ${w.last_name}`, overdue: overdue[w.id] ?? 0 }))} />
        <div className="mt-auto px-3 py-3 flex items-center gap-2.5">
          <span className="size-7 rounded-full bg-clay text-bg grid place-items-center text-[12px] font-medium shrink-0">{label.slice(0, 1).toUpperCase()}</span>
          <span className="flex-1 min-w-0">
            <span className="block text-[13px] truncate">{label}</span>
            <span className="block text-[11px] text-faint truncate">{sandbox ? "Sandbox with example data" : user.email}</span>
          </span>
          <form action="/reset" method="post">
            <button className="text-[12px] text-faint hover:text-fg cursor-pointer px-1.5 h-7 rounded-md hover:bg-raise" title="Start again with fresh example data">
              Reset
            </button>
          </form>
        </div>
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">{children}</div>
      <Uploader userId={user.id} wardNames={names} />
      <VoiceAssistant />
    </div>
  );
}
