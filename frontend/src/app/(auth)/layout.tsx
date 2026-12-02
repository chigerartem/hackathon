import { Wordmark } from "@/components/brand";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <main className="flex-1 grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <section className="flex flex-col px-6 py-8 sm:px-12 lg:px-16">
        <Wordmark />
        <div className="flex-1 flex flex-col justify-center max-w-sm w-full mx-auto lg:mx-0 py-12">{children}</div>
      </section>
      <aside className="hidden lg:flex relative overflow-hidden bg-ink text-paper flex-col justify-end p-14">
        <svg className="absolute inset-0 h-full w-full" aria-hidden preserveAspectRatio="none">
          <defs>
            <pattern id="rules" width="100%" height="36" patternUnits="userSpaceOnUse">
              <line x1="0" y1="35.5" x2="100%" y2="35.5" stroke="oklch(0.975 0.008 80 / 0.07)" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#rules)" />
          <line x1="72" y1="0" x2="72" y2="100%" stroke="oklch(0.5 0.13 35 / 0.55)" />
        </svg>
        <div className="relative max-w-md">
          <p className="font-display text-[2.1rem] leading-[1.15] tracking-tight">
            Drop in the post. Get the summary, the deadline and the next step for every person you look after.
          </p>
          <ol className="mt-10 space-y-4 text-[15px] text-paper/80">
            {[
              ["Scan or drag a letter, photo, PDF, spreadsheet or e-mail.", "1"],
              ["Claude reads it and files it under the right person.", "2"],
              ["Deadlines and appointments land in one calendar.", "3"],
            ].map(([t, n]) => (
              <li key={n} className="flex gap-4">
                <span className="font-display text-brick-wash/70 tabular-nums">{n}</span>
                <span>{t}</span>
              </li>
            ))}
          </ol>
        </div>
      </aside>
    </main>
  );
}
