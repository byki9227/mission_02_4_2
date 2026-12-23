"use client";

import { useEffect } from "react";
import { Bookmark, Cpu, ExternalLink, Share2, X } from "lucide-react";

import {
  formatKstDateTime,
  getFallbackGradient,
  getSentimentStyle,
} from "@/lib/format";
import type { Article } from "@/types/article";

interface ArticleModalProps {
  article: Article | null;
  isBookmarked: boolean;
  onClose: () => void;
  onToggleBookmark: (id: string) => void;
  onShare: (article: Article) => void;
}

export function ArticleModal({
  article,
  isBookmarked,
  onClose,
  onToggleBookmark,
  onShare,
}: ArticleModalProps) {
  useEffect(() => {
    if (!article) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [article, onClose]);

  if (!article) return null;

  const sentimentStyle = getSentimentStyle(article.sentiment);
  const gradient = getFallbackGradient(article.dedup_key);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="article-modal-title"
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/60 p-0 backdrop-blur-xs mobile-landscape:items-center mobile-landscape:p-3 sm:items-center sm:p-4"
    >
      {/* Mobile Portrait: bottom sheet | Mobile Landscape: horizontal 2-column split modal | Desktop: centered modal */}
      <div
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[92dvh] w-full max-w-2xl flex-col overflow-hidden rounded-t-3xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900 mobile-landscape:grid mobile-landscape:max-h-[92dvh] mobile-landscape:max-w-3xl mobile-landscape:grid-cols-12 mobile-landscape:rounded-2xl sm:rounded-2xl"
      >
        {/* Mobile Portrait drag indicator */}
        <div className="flex justify-center pt-2.5 pb-1 sm:hidden mobile-landscape:hidden">
          <span className="h-1 w-10 rounded-full bg-slate-300 dark:bg-slate-700" />
        </div>

        {/* Cover pane (top on portrait/desktop, left 5 cols on mobile landscape) */}
        <div className="relative aspect-[16/9] w-full shrink-0 overflow-hidden mobile-landscape:col-span-5 mobile-landscape:aspect-auto mobile-landscape:h-full">
          {article.thumbnail_url ? (
            <img
              src={article.thumbnail_url}
              alt={article.title}
              className="h-full w-full object-cover"
            />
          ) : (
            <div
              className={`flex h-full w-full flex-col justify-between bg-gradient-to-br ${gradient} p-5 text-white sm:p-6`}
            >
              <span className="w-fit rounded-full bg-white/15 px-3 py-1 text-xs font-medium backdrop-blur-sm">
                {article.source_name}
              </span>
              <p className="text-xs font-medium text-white/80 sm:text-sm">
                {article.matched_keywords.map((k) => `#${k}`).join("  ")}
              </p>
            </div>
          )}

          <button
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="absolute right-3 top-3 inline-flex h-10 w-10 items-center justify-center rounded-full bg-slate-950/55 text-white backdrop-blur-md transition hover:bg-slate-950/80 sm:h-9 sm:w-9"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Scrollable body + sticky action footer */}
        <div className="flex min-h-0 flex-1 flex-col mobile-landscape:col-span-7">
          <div className="flex-1 overflow-y-auto p-4 mobile-landscape:p-4 sm:p-7">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-medium ${sentimentStyle.badge}`}>
                <span className={`h-1.5 w-1.5 rounded-full ${sentimentStyle.dot}`} />
                {article.sentiment}
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {article.source_name}
              </span>
              <span className="text-slate-500 dark:text-slate-400">
                {formatKstDateTime(article.published_at)} (KST)
              </span>
            </div>

            <h2
              id="article-modal-title"
              className="mt-2.5 text-lg font-bold leading-snug text-slate-900 dark:text-slate-50 mobile-landscape:text-base sm:mt-3 sm:text-2xl"
            >
              {article.title}
            </h2>

            <div className="mt-4 rounded-2xl bg-slate-50 p-3.5 dark:bg-slate-800/60 mobile-landscape:mt-3 mobile-landscape:p-3 sm:mt-5 sm:p-4">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400 sm:text-xs">
                AI 3줄 핵심 요약
              </p>
              <ul className="space-y-2 text-sm leading-relaxed text-slate-700 dark:text-slate-200 mobile-landscape:space-y-1.5 mobile-landscape:text-xs">
                {article.summary_lines.map((line, idx) => (
                  <li key={idx} className="flex gap-2">
                    <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500 dark:bg-indigo-400 mobile-landscape:mt-1.5" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5">
                {article.matched_keywords.map((kw) => (
                  <span
                    key={kw}
                    className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                  >
                    #{kw}
                  </span>
                ))}
              </div>
              {article.ai_model && (
                <span className="inline-flex items-center gap-1 text-xs text-slate-400 dark:text-slate-500">
                  <Cpu className="h-3.5 w-3.5" />
                  {article.ai_model}
                </span>
              )}
            </div>
          </div>

          {/* Sticky thumb-zone action bar */}
          <div className="flex items-center gap-2 border-t border-slate-100 bg-white px-4 py-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] dark:border-slate-800 dark:bg-slate-900 mobile-landscape:py-2.5 sm:px-7 sm:py-4">
            <a
              href={article.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition active:scale-[0.98] hover:bg-slate-700 dark:bg-indigo-500 dark:hover:bg-indigo-400 mobile-landscape:min-h-[36px] mobile-landscape:text-xs sm:flex-none"
            >
              원문 기사 보러가기
              <ExternalLink className="h-4 w-4" />
            </a>

            <button
              type="button"
              onClick={() => onToggleBookmark(article.id)}
              aria-label={isBookmarked ? "북마크 해제" : "북마크"}
              className={`inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-medium transition active:scale-95 mobile-landscape:min-h-[36px] mobile-landscape:text-xs ${
                isBookmarked
                  ? "bg-amber-100 text-amber-900 ring-1 ring-amber-300 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-700"
                  : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
              }`}
            >
              <Bookmark className={`h-4 w-4 ${isBookmarked ? "fill-current" : ""}`} />
              <span className="hidden sm:inline">{isBookmarked ? "북마크됨" : "북마크"}</span>
            </button>

            <button
              type="button"
              onClick={() => onShare(article)}
              aria-label="링크 복사"
              className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition active:scale-95 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 mobile-landscape:min-h-[36px] mobile-landscape:text-xs"
            >
              <Share2 className="h-4 w-4" />
              <span className="hidden sm:inline">링크 복사</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
