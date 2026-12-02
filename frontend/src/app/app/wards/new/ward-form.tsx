"use client";

import { useActionState } from "react";
import { createWard, type WardState } from "@/app/actions/data";

const SCOPES = [
  "Asset management (Vermögenssorge)",
  "Health care (Gesundheitssorge)",
  "Determination of residence (Aufenthaltsbestimmung)",
  "Representation before authorities (Behördenangelegenheiten)",
  "Housing matters (Wohnungsangelegenheiten)",
  "Dealings with care facilities (Heimangelegenheiten)",
  "Receiving and opening mail (Postangelegenheiten)",
];

export default function WardForm() {
  const [state, action, pending] = useActionState<WardState, FormData>(createWard, undefined);
  return (
    <form action={action} className="mt-8 space-y-8">
      <Group title="Person">
        <div className="grid sm:grid-cols-2 gap-4">
          <F label="First name" name="first_name" required />
          <F label="Last name" name="last_name" required />
          <F label="Date of birth" name="birth_date" type="date" />
          <F label="Phone" name="phone" />
        </div>
        <F label="Address" name="address" placeholder="Street, postcode, city" />
        <div className="grid sm:grid-cols-2 gap-4">
          <label className="block">
            <span className="block text-[13px] font-medium mb-1.5">Lives in</span>
            <select name="residence" className="w-full h-10 rounded-md border border-rule-strong bg-sheet px-2.5 text-[15px]">
              <option value="">–</option>
              <option>Own flat</option>
              <option>Assisted living</option>
              <option>Nursing home</option>
              <option>Supported housing</option>
              <option>With relatives</option>
              <option>Homeless / shelter</option>
            </select>
          </label>
          <F label="Health insurance" name="health_insurance" placeholder="e.g. AOK Rheinland/Hamburg" />
        </div>
      </Group>
      <Group title="Guardianship">
        <div className="grid sm:grid-cols-2 gap-4">
          <F label="Court" name="court" placeholder="Amtsgericht Köln" />
          <F label="Case number" name="case_number" placeholder="56 XVII 1234/24" />
          <F label="Guardian since" name="guardianship_since" type="date" />
          <F label="Court review due" name="review_due" type="date" />
        </div>
        <fieldset>
          <legend className="text-[13px] font-medium mb-2">Scope of duties</legend>
          <div className="grid sm:grid-cols-2 gap-x-6 gap-y-2">
            {SCOPES.map((s) => (
              <label key={s} className="flex items-start gap-2 text-sm cursor-pointer">
                <input type="checkbox" name="scope" value={s} className="mt-0.5 accent-[var(--color-brick)]" />
                {s}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="block">
          <span className="block text-[13px] font-medium mb-1.5">Notes</span>
          <textarea name="notes" rows={3} className="w-full rounded-md border border-rule-strong bg-sheet px-3 py-2 text-[15px] outline-none focus:border-brick" />
        </label>
      </Group>
      {state?.error && <p role="alert" className="text-sm text-alert bg-alert-wash rounded-md px-3 py-2.5">{state.error}</p>}
      <button disabled={pending} className="h-11 px-6 rounded-md bg-brick text-sheet text-sm font-medium hover:bg-brick-deep disabled:opacity-60 cursor-pointer">
        {pending ? "Saving…" : "Add person"}
      </button>
    </form>
  );
}

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-4">
      <h2 className="text-[13px] font-semibold border-b border-rule pb-2">{title}</h2>
      {children}
    </section>
  );
}

function F({ label, ...p }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      <span className="block text-[13px] font-medium mb-1.5">
        {label}
        {p.required && <span className="text-brick"> *</span>}
      </span>
      <input {...p} className="w-full h-10 rounded-md border border-rule-strong bg-sheet px-3 text-[15px] outline-none focus:border-brick focus:ring-3 focus:ring-brick/15" />
    </label>
  );
}
