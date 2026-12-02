import "server-only";
import { createServerClient } from "@supabase/ssr";
import { createClient as createAdmin } from "@supabase/supabase-js";
import { cookies } from "next/headers";
import { connection } from "next/server";
import { redirect } from "next/navigation";
import { SUPABASE_PUBLIC_KEY, SUPABASE_URL, supabaseSecretKey } from "./env";

/** Supabase client acting as the signed-in guardian (RLS applies). */
export async function createClient() {
  await connection(); // always request-time: auth reads the clock and cookies
  const store = await cookies();
  return createServerClient(SUPABASE_URL, SUPABASE_PUBLIC_KEY, {
    cookies: {
      getAll: () => store.getAll(),
      setAll: (list) => {
        try {
          list.forEach(({ name, value, options }) => store.set(name, value, options));
        } catch {
          // Called from a Server Component: the proxy refreshes the session instead.
        }
      },
    },
  });
}

/** Service-role client. Bypasses RLS: only for account creation. */
export function createAdminClient() {
  return createAdmin(SUPABASE_URL, supabaseSecretKey(), { auth: { persistSession: false, autoRefreshToken: false } });
}

/** The signed-in guardian, or a redirect to /login. */
export async function requireUser() {
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  if (!data.user) redirect("/login");
  return { supabase, user: data.user };
}
