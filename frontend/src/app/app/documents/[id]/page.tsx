import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import { EventList, Section, Tag } from "@/components/lists";
import { assignDocument, deleteDocument } from "@/app/actions/data";
import { DOC_TYPE_LABEL, type DocumentRow, type EventRow } from "@/lib/types";
import { fileSize, fmtDate } from "@/lib/format";

export const instant = false;
export const metadata = { title: "Document · Rhein-Hilfe Desk" };

export default async function DocumentPage({ params }: PageProps<"/app/documents/[id]">) {
  const { id } = await params;
  const { supabase } = await requireUser();
  const { data: doc } = await supabase.from("documents").select("*").eq("id", id).single<DocumentRow>();
  if (!doc) notFound();
  const [{ data: events }, { data: wards }] = await Promise.all([
    supabase.from("events").select("*").eq("document_id", id).order("due_date"),
    supabase.from("wards").select("id, first_name, last_name").order("last_name"),
  ]);
  const ward = wards?.find((w) => w.id === doc.ward_id);
  let url: string | null = null;
  if (doc.file_path) {
    const { data } = await supabase.storage.from("documents").createSignedUrl(doc.file_path, 600);
    url = data?.signedUrl ?? null;
  }
  const isImage = doc.mime_type?.startsWith("image/");
  const isPdf = doc.mime_type === "application/pdf";

  return (
    <main className="px-6 sm:px-12 py-10 max-w-6xl w-full">
      <nav className="text-[13px] text-ink-faint">
        {ward ? (
          <Link href={`/app/wards/${ward.id}?tab=documents`} className="hover:text-brick">
            {ward.first_name} {ward.last_name}
          </Link>
        ) : (
          <Link href="/app/inbox" className="hover:text-brick">Unassigned post</Link>
        )}{" "}
        / document
      </nav>

      <div className="mt-4 grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-10">
        <div className="min-w-0 rise">
          <h1 className="font-display text-[2rem] leading-tight tracking-tight">{doc.title ?? doc.file_name}</h1>
          <p className="mt-2 text-sm text-ink-soft">
            {[doc.doc_type && (DOC_TYPE_LABEL[doc.doc_type] ?? doc.doc_type), doc.sender, doc.document_date && fmtDate(doc.document_date), doc.sender_reference && `Ref. ${doc.sender_reference}`]
              .filter(Boolean)
              .join(" · ")}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {doc.status === "processing" && <Tag tone="brick">being read…</Tag>}
            {doc.status === "failed" && <Tag tone="alert">analysis failed</Tag>}
            {doc.urgency === "high" && <Tag tone="alert">urgent</Tag>}
            {doc.action_required && <Tag tone="brick">action required</Tag>}
            {doc.source === "example" && <Tag tone="ink">example data</Tag>}
          </div>

          {doc.status === "failed" && <p className="mt-6 text-sm text-alert bg-alert-wash rounded-md px-3 py-2.5">{doc.error}</p>}

          {!ward && doc.status !== "processing" && (
            <form action={assignDocument} className="mt-6 rounded-lg border border-brick/40 bg-brick-wash p-4">
              <input type="hidden" name="document_id" value={doc.id} />
              <p className="text-sm font-medium text-brick-deep">Whose letter is this?</p>
              {doc.ward_match_reason && <p className="text-[13px] text-ink-soft mt-1">{doc.ward_match_reason}</p>}
              <div className="mt-3 flex gap-2">
                <select name="ward_id" className="flex-1 h-9 rounded-md border border-rule-strong bg-sheet px-2 text-sm">
                  {(wards ?? []).map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.last_name}, {w.first_name}
                    </option>
                  ))}
                </select>
                <button className="h-9 px-4 rounded-md bg-brick text-sheet text-sm font-medium cursor-pointer">File it</button>
              </div>
            </form>
          )}

          {doc.summary && (
            <Section title="Summary">
              <p className="py-3 text-[15px] leading-relaxed">{doc.summary}</p>
              {doc.recommended_action && (
                <p className="text-[15px] leading-relaxed">
                  <span className="font-medium text-brick-deep">Next step: </span>
                  {doc.recommended_action}
                </p>
              )}
            </Section>
          )}

          {doc.key_points.length > 0 && (
            <Section title="Key points">
              <ul className="py-3 space-y-2 text-[15px]">
                {doc.key_points.map((k, i) => (
                  <li key={i} className="grid grid-cols-[16px_minmax(0,1fr)] gap-2">
                    <span className="text-brick" aria-hidden>
                      –
                    </span>
                    {k}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {doc.amounts.length > 0 && (
            <Section title="Amounts">
              <dl className="py-2">
                {doc.amounts.map((a, i) => (
                  <div key={i} className="flex justify-between py-1.5 text-[15px]">
                    <dt className="text-ink-soft">{a.label}</dt>
                    <dd className="tabular-nums">
                      {a.amount.toLocaleString("en-GB", { minimumFractionDigits: 2 })} {a.currency}
                    </dd>
                  </div>
                ))}
              </dl>
            </Section>
          )}

          <Section title="Dates from this document">
            <EventList events={(events ?? []) as EventRow[]} empty={ward ? "No dates found in this document." : "Dates are added once the letter is filed under a person."} />
          </Section>

          <form action={deleteDocument} className="mt-10">
            <input type="hidden" name="document_id" value={doc.id} />
            <button className="text-[13px] text-alert hover:underline underline-offset-4 cursor-pointer">Delete document</button>
          </form>
        </div>

        <aside className="min-w-0 lg:sticky lg:top-6 self-start">
          <div className="rounded-lg border border-rule bg-sheet overflow-hidden">
            <div className="px-4 py-2.5 border-b border-rule flex items-center justify-between text-[13px]">
              <span className="truncate text-ink-soft">{doc.file_name}</span>
              <span className="flex items-center gap-3 shrink-0">
                <span className="text-ink-faint">{fileSize(doc.size_bytes)}</span>
                {url && (
                  <a href={url} target="_blank" rel="noreferrer" className="text-brick">
                    Open original
                  </a>
                )}
              </span>
            </div>
            {url && isPdf ? (
              <iframe src={url} title={doc.file_name} className="w-full h-[75vh] bg-paper" />
            ) : url && isImage ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={url} alt={doc.title ?? doc.file_name} className="w-full" />
            ) : (
              <pre className="p-5 max-h-[75vh] overflow-auto whitespace-pre-wrap font-sans text-[14px] leading-relaxed text-ink-soft">
                {doc.full_text ?? "No preview available."}
              </pre>
            )}
          </div>
          {doc.full_text && (url && (isPdf || isImage)) && (
            <details className="mt-4">
              <summary className="cursor-pointer text-[13px] text-ink-soft">Transcribed text</summary>
              <pre className="mt-2 whitespace-pre-wrap font-sans text-[14px] leading-relaxed text-ink-soft">{doc.full_text}</pre>
            </details>
          )}
        </aside>
      </div>
    </main>
  );
}
