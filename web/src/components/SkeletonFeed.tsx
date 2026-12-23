export function SkeletonFeed() {
  return (
    <div className="animate-pulse space-y-8">
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="grid grid-cols-1 lg:grid-cols-12">
          <div className="aspect-video bg-slate-200 dark:bg-slate-800 lg:col-span-5 lg:aspect-auto lg:min-h-[280px]" />
          <div className="space-y-4 p-6 lg:col-span-7">
            <div className="flex gap-2">
              <div className="h-5 w-14 rounded-full bg-slate-200 dark:bg-slate-800" />
              <div className="h-5 w-24 rounded-full bg-slate-200 dark:bg-slate-800" />
            </div>
            <div className="h-7 w-4/5 rounded-lg bg-slate-200 dark:bg-slate-800" />
            <div className="space-y-2 pt-2">
              <div className="h-4 w-full rounded bg-slate-200 dark:bg-slate-800" />
              <div className="h-4 w-11/12 rounded bg-slate-200 dark:bg-slate-800" />
              <div className="h-4 w-4/5 rounded bg-slate-200 dark:bg-slate-800" />
            </div>
            <div className="flex gap-2 pt-4">
              <div className="h-9 w-24 rounded-xl bg-slate-200 dark:bg-slate-800" />
              <div className="h-9 w-24 rounded-xl bg-slate-200 dark:bg-slate-800" />
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div
            key={idx}
            className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="aspect-video bg-slate-200 dark:bg-slate-800" />
            <div className="space-y-3 p-5">
              <div className="flex gap-2">
                <div className="h-4 w-12 rounded-full bg-slate-200 dark:bg-slate-800" />
                <div className="h-4 w-20 rounded-full bg-slate-200 dark:bg-slate-800" />
              </div>
              <div className="h-5 w-full rounded bg-slate-200 dark:bg-slate-800" />
              <div className="h-5 w-3/4 rounded bg-slate-200 dark:bg-slate-800" />
              <div className="space-y-1.5 pt-1">
                <div className="h-3 w-full rounded bg-slate-200 dark:bg-slate-800" />
                <div className="h-3 w-10/12 rounded bg-slate-200 dark:bg-slate-800" />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
