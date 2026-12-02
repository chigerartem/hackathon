import "server-only";
import data from "@/data/demo.json";

export type Task = { title: string; due_date: string; priority: string; category: string; ward: string; case_number: string };
export type Appointment = { date: string; time: string; type: string; location: string; ward: string };
export type Staff = {
  id: string;
  firstName: string;
  lastName: string;
  email: string;
  role: string;
  jobTitle: string;
  office: string;
  fte: number;
  phone: string;
  startDate: string;
  caseCapacity: number;
  activeCases: number;
  deputyId: string | null;
  openTasks: number;
  overdueTasks: number;
  upcomingTasks: Task[];
  upcomingAppointments: Appointment[];
};

export const TODAY = data.today;
export const ASSOCIATION = data.association;
export const STAFF = data.staff as Staff[];

export const ROLE_LABEL: Record<string, string> = {
  guardian: "Association guardian",
  team_lead: "Team lead",
  managing_director: "Managing director",
  coordinator: "Volunteer coordinator",
  office_manager: "Office manager",
  finance_clerk: "Finance clerk",
  office_assistant: "Office assistant",
};

export const CASEWORK_ROLES = new Set(["guardian", "team_lead"]);

export function findStaff(id: string | undefined) {
  return STAFF.find((s) => s.id === id);
}

export function findByEmail(email: string) {
  const e = email.trim().toLowerCase();
  return STAFF.find((s) => s.email.toLowerCase() === e);
}

/** Accounts shown in the demo picker on the sign-in page. */
export function demoAccounts() {
  const pick = (role: string, n = 1) => STAFF.filter((s) => s.role === role).slice(0, n);
  return [...pick("guardian", 2), ...pick("team_lead"), ...pick("managing_director"), ...pick("coordinator")];
}

export function colleagues(s: Staff) {
  const group = CASEWORK_ROLES.has(s.role) ? CASEWORK_ROLES : new Set([s.role, "office_manager", "office_assistant", "finance_clerk", "managing_director"]);
  return STAFF.filter((c) => c.id !== s.id && group.has(c.role));
}
