"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import { seedExample } from "@/lib/example";

export async function loadExampleCaseload() {
  const { supabase } = await requireUser();
  const { count } = await supabase.from("wards").select("id", { count: "exact", head: true });
  if (!count) await seedExample(supabase);
  revalidatePath("/app", "layout");
  redirect("/app");
}
