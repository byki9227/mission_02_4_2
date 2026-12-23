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
      className="mb-6 flex flex-col gap-3 rounded-2xl border border-slate-200/80 bg-white/80 p-3.5 shadow-xs dark:border-slate-800 dark:bg-slate-900/70 md:flex-row md:items-center md:justify-between"
    >
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="감성 필터">
          {SENTIMENTS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => onSentimentChange(item)}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${sentimentPillClasses(
                item,
                sentiment === item
              )}`}
            >
              {item}
            </button>
          ))}
        </div>

        <span className="hidden h-4 w-px bg-slate-200 dark:bg-slate-700 sm:inline-block" />

        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="출처 필터">
          {SOURCES.map((src) => {
            const active = sourceName === src;
            return (
              <button
                key={src}
                type="button"
                onClick={() => onSourceChange(src)}
                className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${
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

      <div className="flex items-center justify-between gap-3 md:justify-end">
        <button
          type="button"
          onClick={onToggleBookmarksOnly}
          aria-pressed={bookmarksOnly}
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition ${
            bookmarksOnly
              ? "bg-amber-100 text-amber-900 ring-1 ring-amber-300 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-700"
              : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
          }`}
        >
          <Bookmark className={`h-3.5 w-3.5 ${bookmarksOnly ? "fill-current" : ""}`} />
          북마크만 보기
        </button>

        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
          표시 중 <strong className="text-slate-900 dark:text-slate-100">{visibleCount}</strong>건
        </span>
      </div>
    </section>
  );
}
