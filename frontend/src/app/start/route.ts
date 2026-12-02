import { NextResponse, type NextRequest } from "next/server";
import { createAdminClient, createClient } from "@/lib/supabase/server";
import { seedExample } from "@/lib/example";

export const maxDuration = 60;

/** Demo entry: creates a private sandbox account with the example caseload and signs the visitor in. */
export async function GET(req: NextRequest) {
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  if (data.user) return NextResponse.redirect(new URL("/app", req.url));

  const id = crypto.randomUUID().slice(0, 8);
  const email = `sandbox-${id}@demo.rhein-hilfe.example`;
  const password = `${crypto.randomUUID()}${crypto.randomUUID()}`;
  const admin = createAdminClient();
  const { error } = await admin.auth.admin.createUser({
    email,
    password,
    email_confirm: true,
    user_metadata: { full_name: "Demo guardian", organization: "Rhein-Hilfe Betreuungsverein e.V.", sandbox: true },
  });
  if (error) return new NextResponse(`Could not create sandbox: ${error.message}`, { status: 500 });
  const { error: signInError } = await supabase.auth.signInWithPassword({ email, password });
  if (signInError) return new NextResponse(`Could not sign in: ${signInError.message}`, { status: 500 });
  await seedExample(supabase);
  return NextResponse.redirect(new URL("/app", req.url));
}
