"use client";

import { Bookmark, Moon, Search, Sparkles, Sun, X } from "lucide-react";

import { formatKstDateTime } from "@/lib/format";
import type { ThemeMode } from "@/hooks/useLocalPreferences";

interface HeaderBarProps {
  latestPublishedAt: string | null;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  bookmarksOnly: boolean;
  bookmarkCount: number;
  onToggleBookmarksOnly: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  isPreviewMode: boolean;
}

export function HeaderBar({
  latestPublishedAt,
  searchQuery,
  onSearchChange,
  bookmarksOnly,
  bookmarkCount,
  onToggleBookmarksOnly,
  theme,
  onToggleTheme,
  isPreviewMode,
}: HeaderBarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md dark:border-slate-800/80 dark:bg-slate-950/85">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3.5 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm dark:bg-indigo-500">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-lg">
                  AI Daily Brief
                </h1>
                {latestPublishedAt && (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-emerald-200/70 dark:bg-emerald-950/60 dark:text-emerald-300 dark:ring-emerald-800/70">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                    {isPreviewMode ? "샘플 미리보기" : `업데이트 ${formatKstDateTime(latestPublishedAt)}`}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                매일 아침 3줄로 읽는 핵심 기술 뉴스
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 lg:hidden">
            <button
              type="button"
              onClick={onToggleBookmarksOnly}
              aria-pressed={bookmarksOnly}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs font-medium transition ${
                bookmarksOnly
                  ? "bg-amber-100 text-amber-800 ring-1 ring-amber-300 dark:bg-amber-950/80 dark:text-amber-300 dark:ring-amber-700"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
              title="북마크만 보기"
            >
              <Bookmark className={`h-3.5 w-3.5 ${bookmarksOnly ? "fill-current" : ""}`} />
              <span>{bookmarkCount}</span>
            </button>
            <button
              type="button"
              onClick={onToggleTheme}
              aria-label="테마 전환"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-700 transition hover:bg-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="relative flex-1 lg:w-80">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="제목, 요약, 키워드 검색 (예: LLM, RAG, Claude)"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/80 py-2 pl-9 pr-8 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-800 dark:bg-slate-900/90 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-indigo-400"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => onSearchChange("")}
                aria-label="검색어 지우기"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={onToggleBookmarksOnly}
            aria-pressed={bookmarksOnly}
            className={`hidden items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-medium transition lg:inline-flex ${
              bookmarksOnly
                ? "bg-amber-100 text-amber-900 ring-1 ring-amber-300 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-700"
                : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            }`}
          >
            <Bookmark className={`h-4 w-4 ${bookmarksOnly ? "fill-current" : ""}`} />
            <span>북마크</span>
            <span className="rounded-full bg-slate-900/10 px-1.5 py-0.5 text-xs font-semibold dark:bg-white/10">
              {bookmarkCount}
            </span>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label="테마 전환"
            className="hidden h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 transition hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 lg:inline-flex"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}
