import { Mark } from "@/components/brand";

export const metadata = { title: "Rhein-Hilfe Desk" };

/** Entry: a working guardian goes to their desk; trainee mode comes later. */
export default function Home() {
  return (
    <main className="flex-1 grid place-items-center px-6 py-16">
      <div className="w-full max-w-2xl">
        <div className="flex items-center gap-3 justify-center">
          <Mark className="size-8" />
          <h1 className="font-serif text-[34px] tracking-tight">Rhein-Hilfe Desk</h1>
        </div>
        <p className="mt-3 text-center text-muted text-[15px]">The post of everyone you look after, read and filed for you.</p>

        <div className="mt-12 grid sm:grid-cols-2 gap-3">
          {/* plain <a>: /start is a route handler that creates the sandbox and redirects */}
          <a
            href="/start"
            className="group rounded-2xl bg-panel border border-line p-5 hover:border-line-strong hover:bg-raise/40 transition-colors"
          >
            <p className="text-[15px] font-medium">I work as a guardian</p>
            <p className="mt-2 text-[13px] text-muted leading-relaxed">
              Upload scans, photos and e-mails. The AI files each letter to the right person, sorts it into folders and turns deadlines into dates.
            </p>
            <p className="mt-5 text-[13px] text-fg group-hover:translate-x-0.5 transition-transform">Open my desk →</p>
          </a>
          <div className="rounded-2xl border border-line border-dashed p-5" aria-disabled>
            <div className="flex items-center justify-between">
              <p className="text-[15px] font-medium text-muted">I’m learning to be a guardian</p>
              <span className="text-[11px] text-faint rounded-full border border-line px-2 py-0.5">soon</span>
            </div>
            <p className="mt-2 text-[13px] text-faint leading-relaxed">
              Practise on realistic example cases: real-looking letters, deadlines and decisions, with an AI mentor explaining each step.
            </p>
          </div>
        </div>

        <p className="mt-10 text-center text-[12px] text-faint">Demo: every visitor gets a private sandbox with 15 fictional people.</p>
      </div>
    </main>
  );
}
