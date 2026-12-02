import { requireUser } from "@/lib/supabase/server";
import { DocList } from "@/components/lists";
import { UploadButton } from "@/components/uploader";
import type { DocumentRow } from "@/lib/types";

export const instant = false;
export const metadata = { title: "Unassigned · Rhein-Hilfe Desk" };

export default async function InboxPage() {
  const { supabase } = await requireUser();
  const { data } = await supabase.from("documents").select("*").is("ward_id", null).order("created_at", { ascending: false });
  return (
    <main className="flex-1 flex flex-col">
      <header className="h-12 shrink-0 flex items-center justify-between px-5 border-b border-line">
        <p className="font-mono text-[12px] text-faint">letters the AI could not match to a person · open one to file it</p>
        <UploadButton />
      </header>
      <div className="px-5 py-5 max-w-3xl">
        <DocList docs={(data ?? []) as DocumentRow[]} empty="everything is filed" />
      </div>
    </main>
  );
}
