import WardForm from "./ward-form";

export const metadata = { title: "Add a person · Rhein-Hilfe Desk" };

export default function NewWardPage() {
  return (
    <main className="px-6 sm:px-12 py-10 max-w-2xl w-full">
      <h1 className="text-[20px] font-medium">Add a person</h1>
      <p className="mt-2 text-muted">Only the name is required. Birth date and court file number help Claude file letters under the right person.</p>
      <WardForm />
    </main>
  );
}
