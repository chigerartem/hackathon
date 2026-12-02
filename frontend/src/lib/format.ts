export function today() {
  return new Date().toISOString().slice(0, 10);
}

export function fmtDate(d: string | null | undefined, opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" }) {
  if (!d) return "–";
  return new Date(d.length === 10 ? `${d}T12:00:00` : d).toLocaleDateString("en-GB", opts);
}

export function daysFrom(d: string, from = today()) {
  return Math.round((Date.parse(`${d}T12:00:00`) - Date.parse(`${from}T12:00:00`)) / 86_400_000);
}

export function relative(d: string) {
  const n = daysFrom(d);
  if (n === 0) return "today";
  if (n === 1) return "tomorrow";
  if (n === -1) return "yesterday";
  if (n < 0) return `${-n} days overdue`;
  if (n < 14) return `in ${n} days`;
  return fmtDate(d, { day: "numeric", month: "short" });
}

export function age(birth: string | null) {
  if (!birth) return null;
  const b = new Date(birth);
  const t = new Date();
  let a = t.getFullYear() - b.getFullYear();
  if (t.getMonth() < b.getMonth() || (t.getMonth() === b.getMonth() && t.getDate() < b.getDate())) a--;
  return a;
}

export function fileSize(n: number | null) {
  if (!n) return "";
  return n > 1_000_000 ? `${(n / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1000))} KB`;
}

/** ISO date n days from now (server time). */
export function isoInDays(n: number) {
  return new Date(new Date().getTime() + n * 86_400_000).toISOString().slice(0, 10);
}
