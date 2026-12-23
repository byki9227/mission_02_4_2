"use client";

import { Bookmark } from "lucide-react";

import type { SentimentFilter, SourceFilter } from "@/types/article";

const SENTIMENTS: SentimentFilter[] = ["전체", "긍정", "중립", "부정"];
const SOURCES: SourceFilter[] = ["전체 출처", "GeekNews", "TechCrunch AI"];

interface FilterBarProps {
  sentiment: SentimentFilter;
  onSentimentChange: (value: SentimentFilter) => void;
  sourceName: SourceFilter;
  onSourceChange: (value: SourceFilter) => void;
  bookmarksOnly: boolean;
  onToggleBookmarksOnly: () => void;
  visibleCount: number;
}

function sentimentPillClasses(value: SentimentFilter, active: boolean): string {
  if (!active) {
    return "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800";
  }
  switch (value) {
    case "긍정":
      return "bg-emerald-600 text-white shadow-sm dark:bg-emerald-500";
    case "부정":
      return "bg-rose-600 text-white shadow-sm dark:bg-rose-500";
    case "중립":
      return "bg-slate-700 text-white shadow-sm dark:bg-slate-600";
    default:
      return "bg-slate-900 text-white shadow-sm dark:bg-indigo-500";
  }
}

export function FilterBar({
  sentiment,
  onSentimentChange,
  sourceName,
  onSourceChange,
  bookmarksOnly,
  onToggleBookmarksOnly,
  visibleCount,
}: FilterBarProps) {
  return (
    <section
      aria-label="필터"
      className="mb-4 rounded-2xl border border-slate-200/80 bg-white/85 p-2.5 shadow-xs dark:border-slate-800 dark:bg-slate-900/75 mobile-landscape:mb-3 mobile-landscape:p-2 sm:mb-6 sm:p-3.5"
    >
      {/* Mobile Portrait: clean 2-row grid (Row 1 = Sentiment 4 cols, Row 2 = Source 3 cols) so nothing is clipped.
          Mobile Landscape & Tablet/Desktop (sm+): single horizontal row. */}
      <div className="flex flex-col gap-2 mobile-landscape:flex-row mobile-landscape:items-center mobile-landscape:justify-between sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-col gap-2 mobile-landscape:flex-row mobile-landscape:items-center mobile-landscape:gap-1.5 sm:flex-row sm:flex-wrap sm:items-center sm:gap-2">
          {/* Row 1 on Mobile Portrait: 4 sentiment pills */}
          <div
            className="grid grid-cols-4 gap-1.5 mobile-landscape:flex mobile-landscape:items-center sm:flex sm:items-center"
            role="group"
            aria-label="감성 필터"
          >
            {SENTIMENTS.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => onSentimentChange(item)}
                className={`rounded-full px-2.5 py-2 text-center text-xs font-semibold transition active:scale-95 mobile-landscape:px-3 mobile-landscape:py-1 sm:px-3 sm:py-1.5 ${sentimentPillClasses(
                  item,
                  sentiment === item
                )}`}
              >
                {item}
              </button>
            ))}
          </div>

          <span className="hidden h-4 w-px shrink-0 bg-slate-200 dark:bg-slate-700 mobile-landscape:inline-block sm:inline-block" />

          {/* Row 2 on Mobile Portrait: 3 source chips */}
          <div
            className="grid grid-cols-3 gap-1.5 border-t border-slate-100 pt-2 dark:border-slate-800/80 mobile-landscape:flex mobile-landscape:items-center mobile-landscape:border-t-0 mobile-landscape:pt-0 sm:flex sm:items-center sm:border-t-0 sm:pt-0"
            role="group"
            aria-label="출처 필터"
          >
            {SOURCES.map((src) => {
              const active = sourceName === src;
              return (
                <button
                  key={src}
                  type="button"
                  onClick={() => onSourceChange(src)}
                  className={`truncate rounded-full px-2.5 py-2 text-center text-xs font-medium transition active:scale-95 mobile-landscape:px-3 mobile-landscape:py-1 sm:px-3 sm:py-1.5 ${
                    active
                      ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-300 dark:bg-indigo-950/80 dark:text-indigo-300 dark:ring-indigo-700"
                      : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  {src}
                </button>
              );
            })}
          </div>
        </div>

        <div className="hidden shrink-0 items-center gap-3 sm:flex mobile-landscape:flex">
          <button
            type="button"
            onClick={onToggleBookmarksOnly}
            aria-pressed={bookmarksOnly}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition mobile-landscape:py-1 ${
              bookmarksOnly
                ? "bg-amber-100 text-amber-900 ring-1 ring-amber-300 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-700"
                : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            <Bookmark className={`h-3.5 w-3.5 ${bookmarksOnly ? "fill-current" : ""}`} />
            <span className="mobile-landscape:hidden md:inline">북마크만 보기</span>
          </button>

          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            <strong className="text-slate-900 dark:text-slate-100">{visibleCount}</strong>건
          </span>
        </div>
      </div>
    </section>
  );
}
