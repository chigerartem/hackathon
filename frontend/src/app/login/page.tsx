import { redirect } from "next/navigation";
import { demoAccounts, ASSOCIATION, ROLE_LABEL, TODAY } from "@/lib/demo";
import { getPreferences, getSession } from "@/lib/session";
import { demoLogin } from "@/app/actions/auth";
import { Avatar, Wordmark } from "@/components/brand";
import LoginForm from "./login-form";

// Reads the session cookie on every request.
export const instant = false;


export const metadata = { title: "Sign in · Rhein-Hilfe Desk" };

export default async function LoginPage() {
  const session = await getSession();
  if (session) redirect((await getPreferences(session.staffId)) ? "/app" : "/welcome");
  const demo = process.env.DEMO_MODE !== "false" ? demoAccounts() : [];
  const today = new Date(TODAY).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  return (
    <main className="flex-1 grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <section className="flex flex-col px-6 py-8 sm:px-12 lg:px-16">
        <Wordmark />
        <div className="flex-1 flex flex-col justify-center max-w-sm w-full mx-auto lg:mx-0 py-12">
          <h1 className="font-display text-[2.6rem] leading-[1.05] tracking-tight text-ink rise">Good morning.</h1>
          <p className="mt-3 text-ink-soft rise" style={{ animationDelay: "60ms" }}>
            Sign in with your Rhein-Hilfe work account.
          </p>
          <div className="mt-9 rise" style={{ animationDelay: "120ms" }}>
            <LoginForm />
          </div>

          {demo.length > 0 && (
            <div className="mt-12 rise" style={{ animationDelay: "180ms" }}>
              <div className="flex items-baseline justify-between border-b border-rule pb-2">
                <h2 className="text-[13px] font-semibold text-ink">Demo accounts</h2>
                <span className="text-[12px] text-ink-faint">one click, no password</span>
              </div>
              <ul className="divide-y divide-rule">
                {demo.map((s) => (
                  <li key={s.id}>
                    <form action={demoLogin}>
                      <input type="hidden" name="staffId" value={s.id} />
                      <button className="group w-full flex items-center gap-3 py-2.5 text-left cursor-pointer">
                        <Avatar first={s.firstName} last={s.lastName} size="sm" />
                        <span className="flex-1 min-w-0">
                          <span className="block text-sm text-ink group-hover:text-brick-deep transition-colors">
                            {s.firstName} {s.lastName}
                          </span>
                          <span className="block text-[12px] text-ink-faint truncate">
                            {ROLE_LABEL[s.role]} · {s.office}
                            {s.activeCases ? ` · ${s.activeCases} cases` : ""}
                          </span>
                        </span>
                        <span className="text-ink-faint group-hover:text-brick group-hover:translate-x-0.5 transition-all duration-200" aria-hidden>
                          →
                        </span>
                      </button>
                    </form>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
        <p className="text-[12px] text-ink-faint">
          Trouble signing in? Call the office on {ASSOCIATION.phone}.
        </p>
      </section>

      <aside className="hidden lg:flex relative overflow-hidden bg-ink text-paper flex-col justify-between p-14">
        <Ledger />
        <p className="relative text-[13px] text-paper/60">{today}</p>
        <div className="relative max-w-md">
          <p className="font-display text-[2.1rem] leading-[1.15] tracking-tight">
            Every ward, every deadline and every letter in one place, so the time goes to the people.
          </p>
          <p className="mt-6 text-sm text-paper/60 leading-relaxed">
            {ASSOCIATION.name}
            <br />
            {ASSOCIATION.hq}
          </p>
        </div>
      </aside>
    </main>
  );
}

/** Quiet background: ruled lines like a case file register. */
function Ledger() {
  return (
    <svg className="absolute inset-0 h-full w-full" aria-hidden preserveAspectRatio="none">
      <defs>
        <pattern id="rules" width="100%" height="36" patternUnits="userSpaceOnUse">
          <line x1="0" y1="35.5" x2="100%" y2="35.5" stroke="oklch(0.975 0.008 80 / 0.07)" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#rules)" />
      <line x1="72" y1="0" x2="72" y2="100%" stroke="oklch(0.5 0.13 35 / 0.55)" />
    </svg>
  );
}
