import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/supabase/server";
import { EventList, Heading } from "@/components/lists";
import { assignDocument, deleteDocument } from "@/app/actions/data";
import { DOC_TYPE_LABEL, type DocumentRow, type EventRow } from "@/lib/types";
import { fileSize, fmtDate } from "@/lib/format";

export const instant = false;
export const metadata = { title: "Letter · Rhein-Hilfe Desk" };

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
  const meta = [
    doc.doc_type && (DOC_TYPE_LABEL[doc.doc_type] ?? doc.doc_type).toLowerCase(),
    doc.sender,
    doc.document_date && fmtDate(doc.document_date),
    doc.sender_reference && `ref ${doc.sender_reference}`,
  ].filter(Boolean);

  return (
    <main className="flex-1 flex flex-col min-w-0">
      <header className="h-12 shrink-0 flex items-center gap-2 px-5 border-b border-line font-mono text-[12px] text-faint">
        {ward ? (
          <Link href={`/app/wards/${ward.id}`} className="hover:text-fg">
            {ward.first_name} {ward.last_name}
          </Link>
        ) : (
          <Link href="/app/inbox" className="hover:text-fg">unassigned</Link>
        )}
        <span>/</span>
        <span className="truncate text-muted">{doc.file_name}</span>
      </header>

      <div className="flex-1 grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="min-w-0 px-5 py-6 lg:border-r border-line">
          <h1 className="text-[20px] leading-snug font-medium max-w-prose">{doc.title ?? doc.file_name}</h1>
          <p className="mt-2 font-mono text-[11px] text-faint">{meta.join(" · ")}</p>
          {(doc.urgency === "high" || doc.action_required || doc.status !== "ready") && (
            <p className="mt-3 flex gap-3 font-mono text-[11px]">
              {doc.status === "processing" && <span className="text-accent">● reading</span>}
              {doc.status === "failed" && <span className="text-danger">● analysis failed</span>}
              {doc.urgency === "high" && <span className="text-danger">● urgent</span>}
              {doc.action_required && <span className="text-accent">● action required</span>}
            </p>
          )}

          {doc.status === "failed" && <p className="mt-4 text-[13px] text-danger">{doc.error}</p>}

          {!ward && doc.status !== "processing" && (
            <form action={assignDocument} className="mt-5 flex items-center gap-2">
              <input type="hidden" name="document_id" value={doc.id} />
              <span className="font-mono text-[11px] text-accent">file under</span>
              <select name="ward_id" className="flex-1 h-8 rounded-lg border border-line bg-panel px-2 text-[13px]">
                {(wards ?? []).map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.last_name}, {w.first_name}
                  </option>
                ))}
              </select>
              <button className="h-8 px-3 rounded-lg bg-fg text-bg text-[12px] cursor-pointer">File</button>
            </form>
          )}

          {doc.summary && (
            <section className="mt-7">
              <Heading>summary</Heading>
              <p className="pt-3 text-[14px] leading-relaxed max-w-prose">{doc.summary}</p>
              {doc.recommended_action && (
                <p className="mt-3 text-[14px] leading-relaxed max-w-prose">
                  <span className="font-mono text-[11px] text-accent mr-2">next step</span>
                  {doc.recommended_action}
                </p>
              )}
            </section>
          )}

          {doc.key_points.length > 0 && (
            <section className="mt-7">
              <Heading>key points</Heading>
              <ul className="pt-2">
                {doc.key_points.map((k, i) => (
                  <li key={i} className="py-1.5 text-[13px] text-muted border-b border-line last:border-0">
                    {k}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {doc.amounts.length > 0 && (
            <section className="mt-7">
              <Heading>amounts</Heading>
              <dl className="pt-1">
                {doc.amounts.map((a, i) => (
                  <div key={i} className="flex justify-between py-1.5 border-b border-line last:border-0 text-[13px]">
                    <dt className="text-muted">{a.label}</dt>
                    <dd className="font-mono">
                      {a.amount.toLocaleString("en-GB", { minimumFractionDigits: 2 })} {a.currency}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}

          <section className="mt-7">
            <Heading>dates from this letter</Heading>
            <EventList events={(events ?? []) as EventRow[]} empty={ward ? "no dates in this letter" : "dates are added once it is filed"} />
          </section>

          <form action={deleteDocument} className="mt-8">
            <input type="hidden" name="document_id" value={doc.id} />
            <button className="font-mono text-[11px] text-faint hover:text-danger cursor-pointer">delete letter</button>
          </form>
        </div>

        <aside className="min-w-0 flex flex-col">
          <div className="h-9 shrink-0 flex items-center justify-between px-4 border-b border-line font-mono text-[11px] text-faint">
            <span>original{doc.size_bytes ? ` · ${fileSize(doc.size_bytes)}` : ""}</span>
            {url && (
              <a href={url} target="_blank" rel="noreferrer" className="hover:text-fg">
                open ↗
              </a>
            )}
          </div>
          {url && isPdf ? (
            <iframe src={url} title={doc.file_name} className="flex-1 min-h-[70vh] w-full bg-panel" />
          ) : url && isImage ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={url} alt={doc.title ?? doc.file_name} className="w-full" />
          ) : (
            <pre className="flex-1 p-5 overflow-auto whitespace-pre-wrap font-mono text-[12px] leading-relaxed text-muted">{doc.full_text ?? "no preview"}</pre>
          )}
        </aside>
      </div>
    </main>
  );
}
