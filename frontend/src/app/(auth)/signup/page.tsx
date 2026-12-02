import { SignUpForm } from "@/components/auth-form";

export const metadata = { title: "Create account · Rhein-Hilfe Desk" };

export default function SignUpPage() {
  return (
    <>
      <h1 className="font-display text-[2.6rem] leading-[1.05] tracking-tight rise">Set up your desk.</h1>
      <p className="mt-3 text-ink-soft rise">One account per guardian. Only you see the people you look after.</p>
      <div className="mt-9 rise">
        <SignUpForm />
      </div>
    </>
  );
}
