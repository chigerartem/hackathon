import { NextResponse, type NextRequest } from "next/server";
import { createAdminClient, createClient } from "@/lib/supabase/server";

/** Throws the current sandbox away (full page navigation) and sends the visitor to a fresh one. */
export async function POST(req: NextRequest) {
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  await supabase.auth.signOut();
  if (data.user?.user_metadata?.sandbox) {
    await createAdminClient().auth.admin.deleteUser(data.user.id);
  }
  return NextResponse.redirect(new URL("/start", req.url), 303);
}
