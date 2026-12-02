"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signIn, signUp, type AuthState } from "@/app/actions/auth";

export function SignInForm() {
  const [state, action, pending] = useActionState<AuthState, FormData>(signIn, undefined);
  return (
    <form action={action} className="space-y-5" noValidate>
      <Field label="Email" name="email" type="email" autoComplete="username" defaultValue={state?.fields?.email} />
      <Field label="Password" name="password" type="password" autoComplete="current-password" />
      <ErrorText text={state?.error} />
      <Submit pending={pending} label="Sign in" busy="Signing in…" />
      <p className="text-sm text-ink-soft">
        New here?{" "}
        <Link href="/signup" className="text-brick hover:text-brick-deep underline underline-offset-4">
          Create an account
        </Link>
      </p>
    </form>
  );
}

export function SignUpForm() {
  const [state, action, pending] = useActionState<AuthState, FormData>(signUp, undefined);
  return (
    <form action={action} className="space-y-5" noValidate>
      <Field label="Your name" name="fullName" autoComplete="name" defaultValue={state?.fields?.fullName} />
      <Field label="Organisation" name="organization" hint="optional, e.g. your Betreuungsverein" autoComplete="organization" defaultValue={state?.fields?.organization} />
      <Field label="Email" name="email" type="email" autoComplete="username" defaultValue={state?.fields?.email} />
      <Field label="Password" name="password" type="password" autoComplete="new-password" hint="at least 8 characters" />
      <ErrorText text={state?.error} />
      <Submit pending={pending} label="Create account" busy="Creating your account…" />
      <p className="text-sm text-ink-soft">
        Already registered?{" "}
        <Link href="/login" className="text-brick hover:text-brick-deep underline underline-offset-4">
          Sign in
        </Link>
      </p>
    </form>
  );
}

function Field({ label, hint, ...props }: { label: string; hint?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      <span className="flex items-baseline justify-between text-[13px] font-medium text-ink mb-1.5">
        {label}
        {hint && <span className="font-normal text-ink-faint">{hint}</span>}
      </span>
      <input
        {...props}
        className="w-full h-11 rounded-md border border-rule-strong bg-sheet px-3 text-[15px] text-ink placeholder:text-ink-faint/70 outline-none focus:border-brick focus:ring-3 focus:ring-brick/15 transition-shadow"
      />
    </label>
  );
}

function ErrorText({ text }: { text?: string }) {
  if (!text) return null;
  return (
    <p role="alert" className="text-sm text-alert bg-alert-wash rounded-md px-3 py-2.5 leading-snug">
      {text}
    </p>
  );
}

function Submit({ pending, label, busy }: { pending: boolean; label: string; busy: string }) {
  return (
    <button disabled={pending} className="w-full h-11 rounded-md bg-brick text-sheet font-medium text-sm hover:bg-brick-deep transition-colors disabled:opacity-60 cursor-pointer">
      {pending ? busy : label}
    </button>
  );
}
