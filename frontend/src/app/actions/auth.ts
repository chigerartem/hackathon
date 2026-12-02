"use server";

import { redirect } from "next/navigation";
import { createAdminClient, createClient } from "@/lib/supabase/server";

export type AuthState = { error?: string; fields?: Record<string, string> } | undefined;

export async function signIn(_: AuthState, formData: FormData): Promise<AuthState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password.", fields: { email } };
  const supabase = await createClient();
  const { error } = await supabase.auth.signInWithPassword({ email, password });
  if (error) return { error: "That email and password don't match an account.", fields: { email } };
  redirect("/app");
}

export async function signUp(_: AuthState, formData: FormData): Promise<AuthState> {
  const fullName = String(formData.get("fullName") ?? "").trim();
  const organization = String(formData.get("organization") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim().toLowerCase();
  const password = String(formData.get("password") ?? "");
  const fields = { fullName, organization, email };
  if (fullName.length < 2) return { error: "Tell us your name.", fields };
  if (!/^\S+@\S+\.\S+$/.test(email)) return { error: "That email address doesn't look right.", fields };
  if (password.length < 8) return { error: "Use at least 8 characters for the password.", fields };

  // Accounts are confirmed immediately (no confirmation mail) so the guardian can start right away.
  const admin = createAdminClient();
  const { error } = await admin.auth.admin.createUser({
    email,
    password,
    email_confirm: true,
    user_metadata: { full_name: fullName, organization },
  });
  if (error) {
    const taken = /already|registered|exists/i.test(error.message);
    return { error: taken ? "An account with this email already exists. Sign in instead." : error.message, fields };
  }
  const supabase = await createClient();
  const { error: signInError } = await supabase.auth.signInWithPassword({ email, password });
  if (signInError) return { error: signInError.message, fields };
  redirect("/app");
}

export async function signOut() {
  const supabase = await createClient();
  await supabase.auth.signOut();
  redirect("/login");
}
