"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";

const str = (f: FormData, k: string) => {
  const v = String(f.get(k) ?? "").trim();
  return v || null;
};

export type WardState = { error?: string } | undefined;

export async function createWard(_: WardState, f: FormData): Promise<WardState> {
  const { supabase } = await requireUser();
  const first = str(f, "first_name");
  const last = str(f, "last_name");
  if (!first || !last) return { error: "First and last name are required." };
  const scope = f.getAll("scope").map(String).filter(Boolean);
  const { data, error } = await supabase
    .from("wards")
    .insert({
      first_name: first,
      last_name: last,
      birth_date: str(f, "birth_date"),
      address: str(f, "address"),
      residence: str(f, "residence"),
      phone: str(f, "phone"),
      health_insurance: str(f, "health_insurance"),
      court: str(f, "court"),
      case_number: str(f, "case_number"),
      guardianship_since: str(f, "guardianship_since"),
      review_due: str(f, "review_due"),
      scope,
      notes: str(f, "notes"),
    })
    .select("id")
    .single();
  if (error || !data) return { error: error?.message ?? "Could not save." };
  revalidatePath("/app", "layout");
  redirect(`/app/wards/${data.id}`);
}

export async function toggleEvent(id: string, done: boolean) {
  const { supabase } = await requireUser();
  await supabase.from("events").update({ status: done ? "done" : "open" }).eq("id", id);
  revalidatePath("/app", "layout");
}

export async function addEvent(f: FormData) {
  const { supabase } = await requireUser();
  const wardId = str(f, "ward_id");
  const title = str(f, "title");
  const due = str(f, "due_date");
  if (!wardId || !title || !due) return;
  await supabase.from("events").insert({ ward_id: wardId, title, due_date: due, kind: str(f, "kind") ?? "deadline", source: "manual" });
  revalidatePath("/app", "layout");
}

export async function assignDocument(f: FormData) {
  const { supabase } = await requireUser();
  const id = str(f, "document_id");
  const wardId = str(f, "ward_id");
  if (!id || !wardId) return;
  await supabase.from("documents").update({ ward_id: wardId, ward_match_reason: null }).eq("id", id);
  await supabase.from("events").update({ ward_id: wardId }).eq("document_id", id);
  await supabase.from("emails").update({ ward_id: wardId }).eq("document_id", id);
  revalidatePath("/app", "layout");
}

export async function deleteDocument(f: FormData) {
  const { supabase } = await requireUser();
  const id = str(f, "document_id");
  if (!id) return;
  const { data } = await supabase.from("documents").select("file_path, ward_id").eq("id", id).single();
  await supabase.from("events").delete().eq("document_id", id).eq("source", "ai");
  await supabase.from("documents").delete().eq("id", id);
  if (data?.file_path) await supabase.storage.from("documents").remove([data.file_path]);
  revalidatePath("/app", "layout");
  redirect(data?.ward_id ? `/app/wards/${data.ward_id}?tab=documents` : "/app");
}

export async function deleteWard(f: FormData) {
  const { supabase, user } = await requireUser();
  const id = str(f, "ward_id");
  if (!id) return;
  const { data: files } = await supabase.storage.from("documents").list(`${user.id}/${id}`);
  if (files?.length) await supabase.storage.from("documents").remove(files.map((x) => `${user.id}/${id}/${x.name}`));
  await supabase.from("wards").delete().eq("id", id);
  revalidatePath("/app", "layout");
  redirect("/app");
}
