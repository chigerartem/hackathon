import { redirect } from "next/navigation";
import { getPreferences, getSession } from "@/lib/session";

// Reads the session cookie on every request.
export const instant = false;


export default async function Home() {
  const session = await getSession();
  if (!session) redirect("/login");
  redirect((await getPreferences(session.staffId)) ? "/app" : "/welcome");
}
