import "server-only";
import { SignJWT, jwtVerify } from "jose";
import { cookies } from "next/headers";

const SESSION_COOKIE = "rh_session";
const ONBOARDING_COOKIE = "rh_onboarding";
const WEEK = 7 * 24 * 60 * 60 * 1000;

function key() {
  const secret = process.env.SESSION_SECRET;
  if (!secret) throw new Error("SESSION_SECRET is not set");
  return new TextEncoder().encode(secret);
}

export type Session = { staffId: string };
export type Preferences = { deputyId: string; digest: "daily" | "weekly" | "off"; startPage: "cases" | "deadlines" | "calendar"; completedAt: string };

const cookieOpts = (expires: Date) => ({
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax" as const,
  path: "/",
  expires,
});

export async function createSession(staffId: string) {
  const expires = new Date(Date.now() + WEEK);
  const token = await new SignJWT({ staffId }).setProtectedHeader({ alg: "HS256" }).setIssuedAt().setExpirationTime("7d").sign(key());
  (await cookies()).set(SESSION_COOKIE, token, cookieOpts(expires));
}

export async function getSession(): Promise<Session | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return null;
  try {
    const { payload } = await jwtVerify(token, key(), { algorithms: ["HS256"] });
    return typeof payload.staffId === "string" ? { staffId: payload.staffId } : null;
  } catch {
    return null;
  }
}

export async function deleteSession() {
  (await cookies()).delete(SESSION_COOKIE);
}

/** Onboarding answers per staff member, kept in a signed long-lived cookie (no database yet). */
async function readAll(): Promise<Record<string, Preferences>> {
  const token = (await cookies()).get(ONBOARDING_COOKIE)?.value;
  if (!token) return {};
  try {
    const { payload } = await jwtVerify(token, key(), { algorithms: ["HS256"] });
    return (payload.prefs as Record<string, Preferences>) ?? {};
  } catch {
    return {};
  }
}

export async function getPreferences(staffId: string) {
  return (await readAll())[staffId] ?? null;
}

export async function savePreferences(staffId: string, prefs: Preferences) {
  const all = { ...(await readAll()), [staffId]: prefs };
  const token = await new SignJWT({ prefs: all }).setProtectedHeader({ alg: "HS256" }).setIssuedAt().sign(key());
  (await cookies()).set(ONBOARDING_COOKIE, token, cookieOpts(new Date(Date.now() + 52 * WEEK)));
}

export async function resetPreferences(staffId: string) {
  const all = await readAll();
  delete all[staffId];
  const token = await new SignJWT({ prefs: all }).setProtectedHeader({ alg: "HS256" }).setIssuedAt().sign(key());
  (await cookies()).set(ONBOARDING_COOKIE, token, cookieOpts(new Date(Date.now() + 52 * WEEK)));
}
