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

  return (
    <div className="flex-1 flex min-h-screen">
      <aside className="hidden md:flex w-60 shrink-0 flex-col border-r border-line sticky top-0 h-screen">
        <div className="px-4 h-12 flex items-center border-b border-line">
          <Link href="/app">
            <Wordmark />
          </Link>
        </div>
        <NavLinks inbox={inbox ?? 0} overdue={(open ?? []).length} />
        <div className="mt-5 px-4 flex items-baseline justify-between">
          <span className="font-mono text-[11px] text-faint">people · {wards?.length ?? 0}</span>
          <Link href="/app/wards/new" className="font-mono text-[11px] text-faint hover:text-fg">
            + add
          </Link>
        </div>
        <WardNav wards={(wards ?? []).map((w) => ({ id: w.id, name: `${w.last_name}, ${w.first_name}`, overdue: overdue[w.id] ?? 0 }))} />
        <div className="mt-auto border-t border-line px-4 py-3 flex items-center justify-between">
          <span className="font-mono text-[11px] text-faint">{sandbox ? "demo sandbox" : user.email}</span>
          <form action="/reset" method="post">
            <button className="font-mono text-[11px] text-faint hover:text-fg cursor-pointer" title="Start again with fresh example data">
              reset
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
