"use client";

import { useEffect, useRef } from "react";
import { Bookmark, Moon, Search, Sparkles, Sun, X } from "lucide-react";

import { formatKstDateTime } from "@/lib/format";
import type { ThemeMode } from "@/hooks/useLocalPreferences";

interface HeaderBarProps {
  latestPublishedAt: string | null;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  mobileSearchOpen: boolean;
  onToggleMobileSearch: () => void;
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
  mobileSearchOpen,
  onToggleMobileSearch,
  bookmarksOnly,
  bookmarkCount,
  onToggleBookmarksOnly,
  theme,
  onToggleTheme,
  isPreviewMode,
}: HeaderBarProps) {
  const mobileSearchInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (mobileSearchOpen) {
      mobileSearchInputRef.current?.focus();
    }
  }, [mobileSearchOpen]);

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-md dark:border-slate-800/80 dark:bg-slate-950/90">
      <div className="mx-auto flex max-w-7xl flex-col gap-2.5 px-4 py-2.5 mobile-landscape:flex-row mobile-landscape:items-center mobile-landscape:justify-between mobile-landscape:py-2 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:py-3.5 lg:px-8">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm dark:bg-indigo-500 sm:h-9 sm:w-9 mobile-landscape:h-8 mobile-landscape:w-8">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="truncate text-base font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-lg mobile-landscape:text-sm">
                  AI Daily Brief
                </h1>
                {latestPublishedAt && (
                  <span className="hidden items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-emerald-200/70 dark:bg-emerald-950/60 dark:text-emerald-300 dark:ring-emerald-800/70 sm:inline-flex mobile-landscape:inline-flex">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                    {isPreviewMode ? "샘플" : formatKstDateTime(latestPublishedAt)}
                  </span>
                )}
              </div>
              <p className="truncate text-[11px] text-slate-500 dark:text-slate-400 sm:text-xs mobile-landscape:hidden">
                매일 아침 3줄로 읽는 핵심 기술 뉴스
              </p>
            </div>
          </div>

          {/* Mobile Portrait compact action buttons (44px touch targets) */}
          <div className="flex items-center gap-1.5 sm:hidden mobile-landscape:hidden">
            <button
              type="button"
              onClick={onToggleMobileSearch}
              aria-label="검색 열기"
              aria-expanded={mobileSearchOpen}
              className={`inline-flex h-10 w-10 items-center justify-center rounded-xl transition ${
                mobileSearchOpen || searchQuery
                  ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-300 dark:bg-indigo-950/70 dark:text-indigo-300 dark:ring-indigo-700"
                  : "bg-slate-100 text-slate-700 active:scale-95 dark:bg-slate-900 dark:text-slate-300"
              }`}
            >
              <Search className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={onToggleTheme}
              aria-label="테마 전환"
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 transition active:scale-95 dark:bg-slate-900 dark:text-slate-300"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Mobile Portrait expandable search bar */}
        {mobileSearchOpen && (
          <div className="relative sm:hidden mobile-landscape:hidden">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              ref={mobileSearchInputRef}
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="제목, 요약, 키워드 검색 (예: LLM, Claude)"
              className="w-full rounded-xl border border-indigo-300 bg-white py-2.5 pl-9 pr-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-indigo-700 dark:bg-slate-900 dark:text-slate-100"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => onSearchChange("")}
                aria-label="검색어 지우기"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1 text-slate-400"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        )}

        {/* Tablet / Mobile Landscape / Desktop inline controls */}
        <div className="hidden items-center gap-2 sm:flex mobile-landscape:flex">
          <div className="relative w-56 mobile-landscape:w-52 lg:w-80">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="제목, 요약, 키워드 검색"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/80 py-1.5 pl-9 pr-8 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-800 dark:bg-slate-900/90 dark:text-slate-100 dark:placeholder:text-slate-500 lg:py-2"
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
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition lg:py-2 lg:text-sm ${
              bookmarksOnly
                ? "bg-amber-100 text-amber-900 ring-1 ring-amber-300 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-700"
                : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            }`}
          >
            <Bookmark className={`h-3.5 w-3.5 lg:h-4 lg:w-4 ${bookmarksOnly ? "fill-current" : ""}`} />
            <span className="mobile-landscape:hidden sm:inline">북마크</span>
            <span className="rounded-full bg-slate-900/10 px-1.5 py-0.5 text-[11px] font-semibold dark:bg-white/10">
              {bookmarkCount}
            </span>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label="테마 전환"
            className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 transition hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 lg:h-9 lg:w-9"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}
