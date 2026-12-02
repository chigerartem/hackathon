import { redirect } from "next/navigation";
import { CASEWORK_ROLES, ROLE_LABEL, STAFF, TODAY, colleagues, findStaff } from "@/lib/demo";
import { getPreferences, getSession } from "@/lib/session";
import { Wordmark } from "@/components/brand";
import Steps from "./steps";

// Reads the session cookie on every request.
export const instant = false;


export const metadata = { title: "Welcome · Rhein-Hilfe Desk" };

export default async function WelcomePage() {
  const session = await getSession();
  const staff = findStaff(session?.staffId);
  if (!staff) redirect("/login");
  if (await getPreferences(staff.id)) redirect("/app");
  const officeManager = STAFF.find((s) => s.role === "office_manager");

  return (
    <main className="flex-1 flex flex-col">
      <header className="px-6 sm:px-12 py-6 border-b border-rule">
        <Wordmark />
      </header>
      <Steps
        today={TODAY}
        staff={{ ...staff, roleLabel: ROLE_LABEL[staff.role], casework: CASEWORK_ROLES.has(staff.role) }}
        colleagues={colleagues(staff).map((c) => ({ id: c.id, name: `${c.firstName} ${c.lastName}`, role: ROLE_LABEL[c.role], office: c.office }))}
        officeManager={officeManager ? `${officeManager.firstName} ${officeManager.lastName}` : "the office"}
      />
    </main>
  );
}
