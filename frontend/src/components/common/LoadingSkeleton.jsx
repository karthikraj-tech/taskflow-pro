export function BoardsSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-label="Loading boards">
      {[1, 2, 3].map((idx) => (
        <div
          key={idx}
          className="animate-pulse rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="h-5 w-40 rounded-lg bg-slate-200" />
            <div className="h-5 w-14 rounded-full bg-slate-200" />
          </div>
          <div className="mt-4 flex gap-4">
            <div className="h-4 w-20 rounded bg-slate-100" />
            <div className="h-4 w-16 rounded bg-slate-100" />
          </div>
          <div className="mt-5 h-9 w-full rounded-xl bg-slate-100" />
        </div>
      ))}
    </div>
  );
}

export function KanbanSkeleton() {
  return (
    <div
      className="flex gap-4 overflow-x-auto pb-4 lg:grid lg:grid-cols-4 lg:overflow-x-visible"
      aria-label="Loading board tasks"
    >
      {[1, 2, 3, 4].map((col) => (
        <div
          key={col}
          className="w-[calc(100vw-2rem)] shrink-0 animate-pulse rounded-2xl border border-slate-200 bg-slate-100/80 p-3.5 sm:w-80 lg:w-auto"
        >
          <div className="mb-3 flex items-center justify-between">
            <div className="h-5 w-24 rounded bg-slate-200" />
            <div className="h-5 w-8 rounded-full bg-slate-200" />
          </div>
          <div className="space-y-3">
            {[1, 2].map((card) => (
              <div key={card} className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="h-4 w-3/4 rounded bg-slate-200" />
                <div className="mt-2 h-3 w-1/2 rounded bg-slate-100" />
                <div className="mt-4 h-9 w-full rounded-lg bg-slate-100" />
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
