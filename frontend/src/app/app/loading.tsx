/** Shown instantly on every click inside the desk while the server prepares the page. */
export default function Loading() {
  return (
    <main className="flex-1 px-8 pt-8" aria-busy="true" aria-label="Loading">
      <div className="h-8 w-64 rounded-lg bg-panel animate-pulse" />
      <div className="mt-3 h-4 w-96 max-w-full rounded bg-panel/70 animate-pulse" />
      <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-2">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="h-[86px] rounded-xl bg-panel animate-pulse" />
        ))}
      </div>
      <div className="mt-8 space-y-3">
        {[0, 1, 2, 3, 4].map((i) => (
          <div key={i} className="h-11 rounded-lg bg-panel/60 animate-pulse" />
        ))}
      </div>
    </main>
  );
}
