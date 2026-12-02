import { redirect } from "next/navigation";
import { ROLE_LABEL, TODAY, findStaff } from "@/lib/demo";
import { getPreferences, getSession } from "@/lib/session";
import { logout, restartOnboarding } from "@/app/actions/auth";
import { Avatar, Wordmark } from "@/components/brand";

// Reads the session cookie on every request.
export const instant = false;


export const metadata = { title: "Desk · Rhein-Hilfe" };

export default async function AppHome() {
  const session = await getSession();
  const staff = findStaff(session?.staffId);
  if (!staff) redirect("/login");
  const prefs = await getPreferences(staff.id);
  if (!prefs) redirect("/welcome");
  const deputy = findStaff(prefs.deputyId);

  return (
    <main className="flex-1 flex flex-col">
      <header className="px-6 sm:px-12 py-4 border-b border-rule flex items-center justify-between gap-4">
        <Wordmark />
        <div className="flex items-center gap-3">
          <span className="hidden sm:block text-right leading-tight">
            <span className="block text-sm">{staff.firstName} {staff.lastName}</span>
            <span className="block text-[12px] text-ink-faint">{ROLE_LABEL[staff.role]}</span>
          </span>
          <Avatar first={staff.firstName} last={staff.lastName} />
          <form action={logout}>
            <button className="text-[13px] text-ink-soft hover:text-ink px-2 h-9 cursor-pointer">Sign out</button>
          </form>
        </div>
      </header>

      <section className="px-6 sm:px-12 py-12 max-w-3xl rise">
        <h1 className="font-display text-4xl tracking-tight">You&apos;re set up, {staff.firstName}.</h1>
        <p className="mt-3 text-ink-soft max-w-prose">
          The desk opens on <strong className="font-medium text-ink">{{ cases: "My cases", deadlines: "Deadlines", calendar: "Calendar" }[prefs.startPage]}</strong>. Deadline digest:{" "}
          <strong className="font-medium text-ink">{{ daily: "every morning", weekly: "Mondays", off: "off" }[prefs.digest]}</strong>. Deputy:{" "}
          <strong className="font-medium text-ink">{deputy ? `${deputy.firstName} ${deputy.lastName}` : "none"}</strong>.
        </p>
        <p className="mt-8 text-[13px] text-ink-faint">
          Case list, deadlines and calendar are the next screens we build. Data as of{" "}
          {new Date(TODAY).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}.
        </p>
        <form action={restartOnboarding} className="mt-4">
          <button className="text-[13px] text-brick hover:text-brick-deep underline underline-offset-4 cursor-pointer">Run the welcome steps again</button>
        </form>
      </section>
    </main>
  );
}
