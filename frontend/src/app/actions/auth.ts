"use server";

import { redirect } from "next/navigation";
import { findByEmail, findStaff, colleagues } from "@/lib/demo";
import { createSession, deleteSession, getSession, savePreferences, resetPreferences, getPreferences, type Preferences } from "@/lib/session";

export type LoginState = { error?: string; email?: string } | undefined;

export async function login(_: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "Enter your work email and password.", email };
  const staff = findByEmail(email);
  const expected = process.env.DEMO_PASSWORD;
  if (!staff || !expected || password !== expected) {
    return { error: "That email and password don't match an account. Check for typos, or use one of the demo accounts below.", email };
  }
  await createSession(staff.id);
  redirect((await getPreferences(staff.id)) ? "/app" : "/welcome");
}

export async function demoLogin(formData: FormData) {
  if (process.env.DEMO_MODE === "false") redirect("/login");
  const staff = findStaff(String(formData.get("staffId") ?? ""));
  if (!staff) redirect("/login");
  await createSession(staff.id);
  redirect((await getPreferences(staff.id)) ? "/app" : "/welcome");
}

export async function logout() {
  await deleteSession();
  redirect("/login");
}

export async function completeOnboarding(formData: FormData) {
  const session = await getSession();
  const staff = findStaff(session?.staffId);
  if (!staff) redirect("/login");
  const deputyId = String(formData.get("deputyId") ?? "");
  const digest = String(formData.get("digest") ?? "daily");
  const startPage = String(formData.get("startPage") ?? "cases");
  const prefs: Preferences = {
    deputyId: colleagues(staff).some((c) => c.id === deputyId) ? deputyId : staff.deputyId ?? "",
    digest: (["daily", "weekly", "off"].includes(digest) ? digest : "daily") as Preferences["digest"],
    startPage: (["cases", "deadlines", "calendar"].includes(startPage) ? startPage : "cases") as Preferences["startPage"],
    completedAt: new Date().toISOString(),
  };
  await savePreferences(staff.id, prefs);
  redirect("/app");
}

export async function restartOnboarding() {
  const session = await getSession();
  if (!session) redirect("/login");
  await resetPreferences(session.staffId);
  redirect("/welcome");
}
