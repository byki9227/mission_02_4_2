"use client";

import { ArrowUp, Bookmark, Home, Search } from "lucide-react";

interface MobileBottomNavProps {
  bookmarksOnly: boolean;
  bookmarkCount: number;
  searchOpen: boolean;
  onGoHome: () => void;
  onToggleSearch: () => void;
  onToggleBookmarks: () => void;
  onScrollTop: () => void;
}

/**
 * Sticky thumb-zone navigation bar shown ONLY on mobile portrait viewports.
 * Hidden on mobile landscape (to maximize vertical reading height) and sm+ tablets/desktops.
 */
export function MobileBottomNav({
  bookmarksOnly,
  bookmarkCount,
  searchOpen,
  onGoHome,
  onToggleSearch,
  onToggleBookmarks,
  onScrollTop,
}: MobileBottomNavProps) {
  return (
    <nav
      aria-label="모바일 하단 탐색"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200/90 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md dark:border-slate-800/90 dark:bg-slate-950/95 sm:hidden mobile-landscape:hidden"
    >
      <div className="grid grid-cols-4">
        <button
          type="button"
          onClick={onGoHome}
          className={`flex min-h-[54px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition active:scale-95 ${
            !bookmarksOnly && !searchOpen
              ? "text-indigo-600 dark:text-indigo-400"
              : "text-slate-500 dark:text-slate-400"
          }`}
        >
          <Home className="h-5 w-5" />
          <span>브리핑</span>
        </button>

        <button
          type="button"
          onClick={onToggleSearch}
          className={`flex min-h-[54px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition active:scale-95 ${
            searchOpen
              ? "text-indigo-600 dark:text-indigo-400"
              : "text-slate-500 dark:text-slate-400"
          }`}
        >
          <Search className="h-5 w-5" />
          <span>검색</span>
        </button>

        <button
          type="button"
          onClick={onToggleBookmarks}
          className={`relative flex min-h-[54px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition active:scale-95 ${
            bookmarksOnly
              ? "text-amber-600 dark:text-amber-400"
              : "text-slate-500 dark:text-slate-400"
          }`}
        >
          <span className="relative">
            <Bookmark className={`h-5 w-5 ${bookmarksOnly ? "fill-current" : ""}`} />
            {bookmarkCount > 0 && (
              <span className="absolute -right-2.5 -top-1.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-amber-500 px-1 text-[10px] font-bold text-white">
                {bookmarkCount}
              </span>
            )}
          </span>
          <span>북마크</span>
        </button>

        <button
          type="button"
          onClick={onScrollTop}
          className="flex min-h-[54px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-slate-500 transition active:scale-95 dark:text-slate-400"
        >
          <ArrowUp className="h-5 w-5" />
          <span>맨 위로</span>
        </button>
      </div>
    </nav>
  );
}
