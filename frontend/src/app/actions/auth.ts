"use server";

import { redirect } from "next/navigation";
import { createAdminClient, createClient } from "@/lib/supabase/server";

/** Throws the current sandbox away and starts a fresh one with the example caseload. */
export async function resetSandbox() {
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  await supabase.auth.signOut();
  if (data.user?.user_metadata?.sandbox) {
    await createAdminClient().auth.admin.deleteUser(data.user.id);
  }
  redirect("/start");
}
