"use client";

import { useActionState } from "react";
import { login, type LoginState } from "@/app/actions/auth";

export default function LoginForm() {
  const [state, action, pending] = useActionState<LoginState, FormData>(login, undefined);

  return (
    <form action={action} className="space-y-5" noValidate>
      <Field label="Work email" name="email" type="email" autoComplete="username" placeholder="k.stoll@rhein-hilfe.example" defaultValue={state?.email} />
      <Field label="Password" name="password" type="password" autoComplete="current-password" />
      {state?.error && (
        <p role="alert" className="text-sm text-alert bg-alert-wash rounded-md px-3 py-2.5 leading-snug">
          {state.error}
        </p>
      )}
      <button
        disabled={pending}
        className="w-full h-11 rounded-md bg-brick text-sheet font-medium text-sm hover:bg-brick-deep active:translate-y-px transition-colors disabled:opacity-60 cursor-pointer"
      >
        {pending ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}

function Field({ label, ...props }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      <span className="block text-[13px] font-medium text-ink mb-1.5">{label}</span>
      <input
        {...props}
        className="w-full h-11 rounded-md border border-rule-strong bg-sheet px-3 text-[15px] text-ink placeholder:text-ink-faint/70 outline-none focus:border-brick focus:ring-3 focus:ring-brick/15 transition-shadow"
      />
    </label>
  );
}
