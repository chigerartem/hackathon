import WardForm from "./ward-form";

export const metadata = { title: "Add a person · Rhein-Hilfe Desk" };

export default function NewWardPage() {
  return (
    <main className="px-6 sm:px-12 py-10 max-w-2xl w-full rise">
      <h1 className="font-display text-4xl tracking-tight">Add a person</h1>
      <p className="mt-2 text-ink-soft">Only the name is required. Birth date and court file number help Claude file letters under the right person.</p>
      <WardForm />
    </main>
  );
}
