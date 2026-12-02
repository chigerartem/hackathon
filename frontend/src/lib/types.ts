export type Ward = {
  id: string;
  first_name: string;
  last_name: string;
  birth_date: string | null;
  address: string | null;
  residence: string | null;
  phone: string | null;
  health_insurance: string | null;
  court: string | null;
  case_number: string | null;
  guardianship_since: string | null;
  review_due: string | null;
  scope: string[];
  notes: string | null;
  created_at: string;
  gender: string | null;
  marital_status: string | null;
  nationality: string | null;
  languages: string[];
  religion: string | null;
  place_of_birth: string | null;
  email: string | null;
  care_level: number | null;
  disability_degree: number | null;
  aids: string[];
  id_card_valid_until: string | null;
  communication_notes: string | null;
  wishes: string | null;
  occupation: string | null;
  workplace: string | null;
  profile: WardProfile;
};

export type WardProfile = {
  diagnoses?: { icd10: string; description: string; kind: string; since: string | null }[];
  medications?: { drug: string; dose: string; schedule: string; prescribed_by: string | null }[];
  benefits?: { type: string; provider: string; amount_monthly: number | null; approved_until: string | null; status: string }[];
  debts?: { creditor: string; kind: string; open_amount: number; monthly_rate: number | null; status: string }[];
  accounts?: { type: string; bank: string; balance: number | null; balance_date: string | null }[];
};

export type ContactRow = {
  id: string;
  ward_id: string;
  role: string;
  name: string;
  relation: string | null;
  phone: string | null;
  email: string | null;
  emergency: boolean;
  notes: string | null;
};

export type DocumentRow = {
  id: string;
  ward_id: string | null;
  status: "processing" | "ready" | "failed";
  error: string | null;
  source: "upload" | "example";
  file_path: string | null;
  file_name: string;
  mime_type: string | null;
  size_bytes: number | null;
  title: string | null;
  doc_type: string | null;
  sender: string | null;
  sender_reference: string | null;
  document_date: string | null;
  summary: string | null;
  key_points: string[];
  amounts: { label: string; amount: number; currency: string }[];
  action_required: boolean;
  recommended_action: string | null;
  urgency: "low" | "medium" | "high" | null;
  ward_match_reason: string | null;
  full_text: string | null;
  created_at: string;
  analyzed_at: string | null;
};

export type EventRow = {
  id: string;
  ward_id: string;
  document_id: string | null;
  title: string;
  description: string | null;
  due_date: string;
  due_time: string | null;
  kind: "deadline" | "appointment" | "hearing" | "payment" | "renewal" | "other";
  is_hard_deadline: boolean;
  status: "open" | "done";
  source: "ai" | "manual" | "example";
};

export type EmailRow = {
  id: string;
  ward_id: string | null;
  document_id: string | null;
  direction: "in" | "out";
  from_address: string | null;
  to_address: string | null;
  subject: string | null;
  body: string | null;
  sent_at: string | null;
};

export const DOC_TYPE_LABEL: Record<string, string> = {
  court_decision: "Court decision",
  court_letter: "Court letter",
  benefit_notice: "Benefit notice",
  pension_notice: "Pension notice",
  medical_report: "Medical report",
  invoice: "Invoice",
  reminder_or_collection: "Reminder / collection",
  contract: "Contract",
  bank_statement: "Bank statement",
  insurance: "Insurance",
  authority_letter: "Letter from authority",
  care_facility_letter: "Care facility",
  registration_certificate: "Registration certificate",
  application: "Application",
  report_to_court: "Report to court",
  email: "E-mail",
  case_notes: "Case notes",
  other: "Other",
};

export const KIND_LABEL: Record<EventRow["kind"], string> = {
  deadline: "Deadline",
  appointment: "Appointment",
  hearing: "Hearing",
  payment: "Payment",
  renewal: "Renewal",
  other: "Event",
};

/** Folders inside a person's file. Derived from the AI's document type, so new uploads are sorted automatically. */
export const FOLDERS = [
  { key: "finances", label: "Finances", types: ["invoice", "reminder_or_collection", "bank_statement"] },
  { key: "benefits", label: "Benefits & pension", types: ["benefit_notice", "pension_notice", "application"] },
  { key: "health", label: "Health & care", types: ["medical_report", "care_facility_letter", "insurance"] },
  { key: "court", label: "Court", types: ["court_decision", "court_letter", "report_to_court"] },
  { key: "authorities", label: "Authorities & ID", types: ["authority_letter", "registration_certificate"] },
  { key: "contracts", label: "Housing & contracts", types: ["contract"] },
  { key: "other", label: "Correspondence & notes", types: ["email", "case_notes", "other"] },
] as const;
export type FolderKey = (typeof FOLDERS)[number]["key"];

export function folderOf(docType: string | null): FolderKey {
  return FOLDERS.find((f) => (f.types as readonly string[]).includes(docType ?? ""))?.key ?? "other";
}
