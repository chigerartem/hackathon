import Link from "next/link";
import { deleteContact, saveContact, updateWard } from "@/app/actions/data";
import type { ContactRow, Ward } from "@/lib/types";

/** Small "Edit" / "Add" link in a card header; opens the card's form in place (?edit=…). */
export function EditLink({ wardId, edit, children = "Edit" }: { wardId: string; edit: string; children?: React.ReactNode }) {
  return (
    <Link
      href={`/app/wards/${wardId}?tab=overview&edit=${edit}`}
      scroll={false}
      className="inline-flex items-center gap-1 h-7 px-2.5 rounded-lg text-[12px] text-muted border border-line hover:text-fg hover:border-line-strong hover:bg-raise"
    >
      {children}
    </Link>
  );
}

const input = "w-full h-9 rounded-lg bg-bg/60 border border-line px-3 text-[13px] text-fg placeholder:text-faint outline-none focus:border-line-strong focus:bg-bg";

function Field({
  label,
  name,
  value,
  type = "text",
  wide = false,
  placeholder,
  list,
}: {
  label: string;
  name: string;
  value: string | number | null | undefined;
  type?: string;
  wide?: boolean;
  placeholder?: string;
  list?: string;
}) {
  return (
    <label className={`block ${wide ? "col-span-2" : ""}`}>
      <span className="block mb-1 text-[12px] text-faint">{label}</span>
      <input name={name} type={type} defaultValue={value ?? ""} placeholder={placeholder} list={list} className={input} />
    </label>
  );
}

function Area({ label, name, value, placeholder }: { label: string; name: string; value: string | null; placeholder?: string }) {
  return (
    <label className="block col-span-2">
      <span className="block mb-1 text-[12px] text-faint">{label}</span>
      <textarea name={name} defaultValue={value ?? ""} placeholder={placeholder} rows={3} className={`${input} h-auto py-2 leading-relaxed`} />
    </label>
  );
}

function Choice({ label, name, value, options }: { label: string; name: string; value: string | null; options: [string, string][] }) {
  return (
    <label className="block">
      <span className="block mb-1 text-[12px] text-faint">{label}</span>
      <select name={name} defaultValue={value ?? ""} className={`${input} pr-2`}>
        <option value="">—</option>
        {options.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
    </label>
  );
}

function Buttons({ wardId, extra }: { wardId: string; extra?: React.ReactNode }) {
  return (
    <div className="col-span-2 flex items-center gap-2 pt-1">
      <button className="h-9 px-4 rounded-lg bg-fg text-bg text-[13px] font-medium hover:opacity-90 cursor-pointer">Save</button>
      <Link href={`/app/wards/${wardId}?tab=overview`} scroll={false} className="h-9 px-3 inline-flex items-center rounded-lg text-[13px] text-muted hover:text-fg">
        Cancel
      </Link>
      {extra}
    </div>
  );
}

const list = (xs: string[] | null | undefined) => (xs ?? []).join(", ");

export function PersonalForm({ ward }: { ward: Ward }) {
  return (
    <form action={updateWard} className="grid grid-cols-2 gap-3">
      <input type="hidden" name="ward_id" value={ward.id} />
      <Field label="First name" name="first_name" value={ward.first_name} />
      <Field label="Last name" name="last_name" value={ward.last_name} />
      <Field label="Date of birth" name="birth_date" value={ward.birth_date} type="date" />
      <Field label="Place of birth" name="place_of_birth" value={ward.place_of_birth} />
      <Choice
        label="Gender"
        name="gender"
        value={ward.gender}
        options={[
          ["female", "Female"],
          ["male", "Male"],
          ["diverse", "Diverse"],
        ]}
      />
      <Choice
        label="Marital status"
        name="marital_status"
        value={ward.marital_status}
        options={[
          ["single", "Single"],
          ["married", "Married"],
          ["partnership", "Registered partnership"],
          ["divorced", "Divorced"],
          ["widowed", "Widowed"],
        ]}
      />
      <Field label="Nationality" name="nationality" value={ward.nationality} placeholder="German" />
      <Field label="Religion" name="religion" value={ward.religion} />
      <Field label="Languages" name="languages" value={list(ward.languages)} wide placeholder="German, Turkish" />
      <Field label="Occupation" name="occupation" value={ward.occupation} placeholder="Packaging assistant" />
      <Field label="Workplace" name="workplace" value={ward.workplace} placeholder="Workshop, employer…" />
      <Field label="Lives in" name="residence" value={ward.residence} wide placeholder="Own flat, care home…" />
      <Field label="Address" name="address" value={ward.address} wide />
      <Field label="Phone" name="phone" value={ward.phone} type="tel" />
      <Field label="E-mail" name="email" value={ward.email} type="email" />
      <Field label="Health insurance" name="health_insurance" value={ward.health_insurance} wide />
      <Buttons wardId={ward.id} />
    </form>
  );
}

export function GuardianshipForm({ ward }: { ward: Ward }) {
  return (
    <form action={updateWard} className="grid grid-cols-2 gap-3">
      <input type="hidden" name="ward_id" value={ward.id} />
      <Field label="Court" name="court" value={ward.court} wide />
      <Field label="Case number" name="case_number" value={ward.case_number} wide />
      <Field label="Guardian since" name="guardianship_since" value={ward.guardianship_since} type="date" />
      <Field label="Court review" name="review_due" value={ward.review_due} type="date" />
      <Field label="ID card valid until" name="id_card_valid_until" value={ward.id_card_valid_until} type="date" wide />
      <Field label="Scope (comma-separated)" name="scope" value={list(ward.scope)} wide placeholder="Health care, Finances, Housing" />
      <Area label={`How to talk to ${ward.first_name}`} name="communication_notes" value={ward.communication_notes} />
      <Area label="Wishes" name="wishes" value={ward.wishes} />
      <Buttons wardId={ward.id} />
    </form>
  );
}

export function HealthForm({ ward }: { ward: Ward }) {
  return (
    <form action={updateWard} className="grid grid-cols-2 gap-3">
      <input type="hidden" name="ward_id" value={ward.id} />
      <Choice
        label="Care level"
        name="care_level"
        value={ward.care_level ? String(ward.care_level) : null}
        options={[1, 2, 3, 4, 5].map((n) => [String(n), `Pflegegrad ${n}`])}
      />
      <Field label="Disability (GdB)" name="disability_degree" value={ward.disability_degree} type="number" placeholder="50" />
      <Field label="Aids (comma-separated)" name="aids" value={list(ward.aids)} wide placeholder="Walker, hearing aid" />
      <Buttons wardId={ward.id} />
    </form>
  );
}

const ROLES = [
  "Relative",
  "Friend / neighbour",
  "GP",
  "Specialist",
  "Home care service",
  "Facility / key worker",
  "Benefits caseworker",
  "Social psychiatric service",
  "Workshop social services",
  "Employer",
  "Landlord",
  "Lawyer",
];

/** Add a new contact (contact = undefined) or edit one, with Delete for existing ones. */
export function ContactForm({ wardId, contact }: { wardId: string; contact?: ContactRow }) {
  return (
    <div>
      <form action={saveContact} className="grid grid-cols-2 gap-3">
        <input type="hidden" name="ward_id" value={wardId} />
        {contact && <input type="hidden" name="contact_id" value={contact.id} />}
        <Field label="Name" name="name" value={contact?.name} wide placeholder="Ayşe Becker" />
        <Field label="Role" name="role" value={contact?.role ?? "Relative"} list="contact-roles" />
        <Field label="Relation (for relatives)" name="relation" value={contact?.relation} placeholder="Sister, son…" />
        <datalist id="contact-roles">
          {ROLES.map((r) => (
            <option key={r} value={r} />
          ))}
        </datalist>
        <Field label="Phone" name="phone" value={contact?.phone} type="tel" />
        <Field label="E-mail" name="email" value={contact?.email} type="email" />
        <Field label="Notes" name="notes" value={contact?.notes} wide placeholder="Visits on Sundays, has a key…" />
        <label className="col-span-2 flex items-center gap-2 text-[13px] text-muted cursor-pointer">
          <input type="checkbox" name="emergency" defaultChecked={contact?.emergency} className="size-4 accent-[var(--color-danger)]" />
          Emergency contact
        </label>
        <Buttons wardId={wardId} />
      </form>
      {contact && (
        <form action={deleteContact} className="mt-3 pt-3 border-t border-line">
          <input type="hidden" name="ward_id" value={wardId} />
          <input type="hidden" name="contact_id" value={contact.id} />
          {/* Two steps, so a stray click never deletes anyone. */}
          <details className="group">
            <summary className="list-none text-[12px] text-faint hover:text-danger cursor-pointer">Remove this contact…</summary>
            <button className="mt-2 h-8 px-3 rounded-lg bg-danger-dim text-danger text-[12px] cursor-pointer">Yes, remove {contact.name}</button>
          </details>
        </form>
      )}
    </div>
  );
}
