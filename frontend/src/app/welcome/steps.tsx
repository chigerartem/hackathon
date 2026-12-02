"use client";

import { useState } from "react";
import { useFormStatus } from "react-dom";
import { completeOnboarding } from "@/app/actions/auth";
import { Avatar } from "@/components/brand";

type Task = { title: string; due_date: string; priority: string; ward: string; case_number: string };
type Appt = { date: string; time: string; type: string; ward: string };
type Props = {
  today: string;
  staff: {
    firstName: string; lastName: string; email: string; jobTitle: string; roleLabel: string; office: string; fte: number; phone: string; startDate: string;
    caseCapacity: number; activeCases: number; openTasks: number; overdueTasks: number; deputyId: string | null; casework: boolean;
    upcomingTasks: Task[]; upcomingAppointments: Appt[];
  };
  colleagues: { id: string; name: string; role: string; office: string }[];
  officeManager: string;
};

const STEPS = ["Your details", "Your caseload", "How you work"];

export default function Steps({ today, staff, colleagues, officeManager }: Props) {
  const [step, setStep] = useState(0);
  const deputyDefault = staff.deputyId && colleagues.some((c) => c.id === staff.deputyId) ? staff.deputyId : colleagues[0]?.id ?? "";

  return (
    <div className="flex-1 grid lg:grid-cols-[260px_minmax(0,1fr)] max-w-6xl w-full mx-auto">
      <nav aria-label="Setup progress" className="px-6 sm:px-12 lg:px-0 lg:pl-12 pt-8 lg:pt-16">
        <ol className="flex lg:flex-col gap-6 lg:gap-0">
          {STEPS.map((label, i) => {
            const state = i < step ? "done" : i === step ? "current" : "todo";
            return (
              <li key={label} className="flex items-center gap-3 lg:py-3">
                <span
                  className={`size-7 shrink-0 rounded-full grid place-items-center text-[12px] font-semibold transition-colors duration-300 ${
                    state === "current" ? "bg-brick text-sheet" : state === "done" ? "bg-ink text-paper" : "border border-rule-strong text-ink-faint"
                  }`}
                >
                  {state === "done" ? "✓" : i + 1}
                </span>
                <span className={`text-sm hidden sm:block ${state === "todo" ? "text-ink-faint" : "text-ink"} ${state === "current" ? "font-medium" : ""}`}>{label}</span>
              </li>
            );
          })}
        </ol>
      </nav>

      <form action={completeOnboarding} className="px-6 sm:px-12 lg:px-16 py-10 lg:py-16 max-w-2xl">
        {/* Step panels stay mounted so the final submit carries every field. */}
        <section hidden={step !== 0} className="rise">
          <p className="text-[13px] text-brick font-medium">Welcome to Rhein-Hilfe Desk</p>
          <h1 className="font-display text-4xl tracking-tight mt-2">Hello, {staff.firstName}. Is this you?</h1>
          <p className="mt-3 text-ink-soft max-w-prose">
            These details come from the staff register. Courts, authorities and wards see them on your letters.
          </p>
          <div className="mt-8 flex items-center gap-4">
            <Avatar first={staff.firstName} last={staff.lastName} size="lg" />
            <div>
              <p className="text-lg font-medium">{staff.firstName} {staff.lastName}</p>
              <p className="text-sm text-ink-soft">{staff.jobTitle}</p>
            </div>
          </div>
          <dl className="mt-8 grid sm:grid-cols-2 gap-x-10 border-t border-rule">
            {[
              ["Email", staff.email],
              ["Phone", staff.phone],
              ["Office", staff.office === "Bonn" ? "Branch office Bonn" : "Head office Köln"],
              ["Working hours", `${Math.round(staff.fte * 100)} % (${(staff.fte * 39).toFixed(1).replace(".0", "")} h / week)`],
              ["With us since", new Date(staff.startDate).toLocaleDateString("en-GB", { month: "long", year: "numeric" })],
              ["Role", staff.roleLabel],
            ].map(([k, v]) => (
              <div key={k} className="py-3 border-b border-rule">
                <dt className="text-[12px] text-ink-faint">{k}</dt>
                <dd className="text-[15px] mt-0.5 break-words">{v}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-5 text-[13px] text-ink-faint">Something wrong? {officeManager} updates the staff register.</p>
          <Nav onNext={() => setStep(1)} nextLabel="Yes, that's me" />
        </section>

        <section hidden={step !== 1} className="rise">
          {staff.casework ? (
            <>
              <h1 className="font-display text-4xl tracking-tight">You look after {staff.activeCases} people.</h1>
              <p className="mt-3 text-ink-soft max-w-prose">
                That is {Math.round((staff.activeCases / Math.max(1, staff.caseCapacity)) * 100)} % of your planned caseload of {staff.caseCapacity}.{" "}
                {staff.overdueTasks > 0
                  ? `${staff.overdueTasks} of your ${staff.openTasks} open tasks are past their due date, so we put those first.`
                  : `You have ${staff.openTasks} open tasks and nothing overdue.`}
              </p>
              <div className="mt-6 h-1.5 rounded-full bg-rule overflow-hidden" aria-hidden>
                <div className="h-full bg-brick rounded-full" style={{ width: `${Math.min(100, (staff.activeCases / Math.max(1, staff.caseCapacity)) * 100)}%` }} />
              </div>

              <h2 className="mt-10 text-[13px] font-semibold border-b border-rule pb-2">Next deadlines</h2>
              <ul className="divide-y divide-rule">
                {staff.upcomingTasks.slice(0, 5).map((t, i) => {
                  const overdue = t.due_date < today;
                  return (
                    <li key={i} className="py-3 grid grid-cols-[84px_minmax(0,1fr)] gap-4">
                      <span className={`text-[13px] tabular-nums ${overdue ? "text-alert font-medium" : "text-ink-soft"}`}>
                        {overdue ? "Overdue" : fmt(t.due_date)}
                      </span>
                      <span className="min-w-0">
                        <span className="block text-[15px] truncate">{t.title.replace(/^OVERDUE:\s*/, "")}</span>
                        <span className="block text-[12px] text-ink-faint">{t.ward} · {t.case_number}</span>
                      </span>
                    </li>
                  );
                })}
              </ul>

              {staff.upcomingAppointments.length > 0 && (
                <>
                  <h2 className="mt-10 text-[13px] font-semibold border-b border-rule pb-2">Coming up in your calendar</h2>
                  <ul className="divide-y divide-rule">
                    {staff.upcomingAppointments.map((a, i) => (
                      <li key={i} className="py-3 grid grid-cols-[84px_minmax(0,1fr)] gap-4">
                        <span className="text-[13px] text-ink-soft tabular-nums">{fmt(a.date)}<br />{a.time}</span>
                        <span className="min-w-0">
                          <span className="block text-[15px] truncate">{a.type}</span>
                          <span className="block text-[12px] text-ink-faint">{a.ward}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </>
          ) : (
            <>
              <h1 className="font-display text-4xl tracking-tight">You keep the association running.</h1>
              <p className="mt-3 text-ink-soft max-w-prose">
                As {staff.roleLabel.toLowerCase()} you don&apos;t carry cases of your own. Your start page shows the whole association: caseloads per guardian,
                overdue court reports and the volunteer programme.
              </p>
            </>
          )}
          <Nav onBack={() => setStep(0)} onNext={() => setStep(2)} nextLabel="Continue" />
        </section>

        <section hidden={step !== 2} className="rise">
          <h1 className="font-display text-4xl tracking-tight">Two things before you start.</h1>
          <p className="mt-3 text-ink-soft max-w-prose">You can change both later in your profile.</p>

          <fieldset className="mt-9">
            <legend className="text-[15px] font-medium">Who covers for you when you are away?</legend>
            <p className="text-[13px] text-ink-faint mt-1">Your deputy gets your handover notes and urgent mail during leave.</p>
            <select
              name="deputyId"
              defaultValue={deputyDefault}
              className="mt-3 w-full h-11 rounded-md border border-rule-strong bg-sheet px-3 text-[15px] outline-none focus:border-brick focus:ring-3 focus:ring-brick/15"
            >
              {colleagues.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} · {c.role}, {c.office}
                </option>
              ))}
            </select>
          </fieldset>

          <fieldset className="mt-9">
            <legend className="text-[15px] font-medium">Deadline digest by email</legend>
            <div className="mt-3 grid sm:grid-cols-3 gap-2">
              {[
                ["daily", "Every morning", "07:00, workdays"],
                ["weekly", "Mondays", "the week ahead"],
                ["off", "Off", "only in the app"],
              ].map(([v, t, s]) => (
                <Choice key={v} name="digest" value={v} title={t} sub={s} defaultChecked={v === "daily"} />
              ))}
            </div>
          </fieldset>

          <fieldset className="mt-9">
            <legend className="text-[15px] font-medium">Open the app on</legend>
            <div className="mt-3 grid sm:grid-cols-3 gap-2">
              {[
                ["cases", "My cases", "list of wards"],
                ["deadlines", "Deadlines", "what is due first"],
                ["calendar", "Calendar", "visits and hearings"],
              ].map(([v, t, s]) => (
                <Choice key={v} name="startPage" value={v} title={t} sub={s} defaultChecked={v === (staff.casework ? "deadlines" : "cases")} />
              ))}
            </div>
          </fieldset>

          <div className="mt-12 flex items-center gap-4">
            <button type="button" onClick={() => setStep(1)} className="h-11 px-4 text-sm text-ink-soft hover:text-ink cursor-pointer">
              Back
            </button>
            <Submit />
          </div>
        </section>
      </form>
    </div>
  );
}

function fmt(d: string) {
  return new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

function Nav({ onBack, onNext, nextLabel }: { onBack?: () => void; onNext: () => void; nextLabel: string }) {
  return (
    <div className="mt-12 flex items-center gap-4">
      {onBack && (
        <button type="button" onClick={onBack} className="h-11 px-4 text-sm text-ink-soft hover:text-ink cursor-pointer">
          Back
        </button>
      )}
      <button type="button" onClick={onNext} className="h-11 px-6 rounded-md bg-brick text-sheet text-sm font-medium hover:bg-brick-deep transition-colors cursor-pointer">
        {nextLabel}
      </button>
    </div>
  );
}

function Choice({ name, value, title, sub, defaultChecked }: { name: string; value: string; title: string; sub: string; defaultChecked?: boolean }) {
  return (
    <label className="relative flex flex-col rounded-md border border-rule-strong bg-sheet px-3.5 py-3 cursor-pointer transition-colors hover:border-ink-faint has-[:checked]:border-brick has-[:checked]:bg-brick-wash has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-brick/20">
      <input type="radio" name={name} value={value} defaultChecked={defaultChecked} className="sr-only" />
      <span className="text-[14px] font-medium">{title}</span>
      <span className="text-[12px] text-ink-faint">{sub}</span>
    </label>
  );
}

function Submit() {
  const { pending } = useFormStatus();
  return (
    <button disabled={pending} className="h-11 px-6 rounded-md bg-brick text-sheet text-sm font-medium hover:bg-brick-deep transition-colors disabled:opacity-60 cursor-pointer">
      {pending ? "Saving…" : "Open my desk"}
    </button>
  );
}
