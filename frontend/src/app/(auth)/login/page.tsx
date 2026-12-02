import { SignInForm } from "@/components/auth-form";

export const metadata = { title: "Sign in · Rhein-Hilfe Desk" };

export default function LoginPage() {
  return (
    <>
      <h1 className="font-display text-[2.6rem] leading-[1.05] tracking-tight rise">Welcome back.</h1>
      <p className="mt-3 text-ink-soft rise">Sign in to your caseload.</p>
      <div className="mt-9 rise">
        <SignInForm />
      </div>
    </>
  );
}
