import { requireUser } from "@/lib/supabase/server";
import DropZone from "@/components/drop-zone";
import { DocList } from "@/components/lists";
import type { DocumentRow } from "@/lib/types";

export const instant = false;
export const metadata = { title: "Unassigned post · Rhein-Hilfe Desk" };

export default async function InboxPage() {
  const { supabase, user } = await requireUser();
  const { data } = await supabase.from("documents").select("*").is("ward_id", null).order("created_at", { ascending: false });
  return (
    <main className="px-6 sm:px-12 py-10 max-w-3xl w-full">
      <h1 className="font-display text-4xl tracking-tight rise">Unassigned post</h1>
      <p className="mt-2 text-ink-soft">Letters Claude couldn&apos;t match to a person. Open one to file it.</p>
      <div className="mt-8">
        <DropZone userId={user.id} />
      </div>
      <div className="mt-8">
        <DocList docs={(data ?? []) as DocumentRow[]} empty="Everything is filed." />
      </div>
    </main>
  );
}
