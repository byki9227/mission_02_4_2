"use client";

import { Bookmark, CheckCircle2, ExternalLink, Share2 } from "lucide-react";

import {
  formatKstDateTime,
  formatRelativeTime,
  getFallbackGradient,
  getSentimentStyle,
} from "@/lib/format";
import type { Article } from "@/types/article";

interface HeroBriefProps {
  article: Article;
  isBookmarked: boolean;
  isRead: boolean;
  onOpenDetail: (article: Article) => void;
  onToggleBookmark: (id: string) => void;
  onShare: (article: Article) => void;
}

export function HeroBrief({
  article,
  isBookmarked,
  isRead,
  onOpenDetail,
  onToggleBookmark,
  onShare,
}: HeroBriefProps) {
  const sentimentStyle = getSentimentStyle(article.sentiment);
  const gradient = getFallbackGradient(article.dedup_key);

  return (
    <section aria-label="오늘의 핵심 브리핑" className="mb-6 mobile-landscape:mb-4 sm:mb-8">
      <div className="mb-2 flex items-center justify-between mobile-landscape:mb-1.5 sm:mb-3">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400 sm:text-xs">
          Today&apos;s Top Brief
        </span>
        <span className="text-[11px] text-slate-500 dark:text-slate-400 sm:text-xs">
          {formatKstDateTime(article.published_at)} (KST)
        </span>
      </div>

      <article className="group overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm transition hover:shadow-md dark:border-slate-800 dark:bg-slate-900/90">
        {/* Desktop (lg) and Mobile Landscape use horizontal split card; Mobile Portrait uses vertical card */}
        <div className="grid grid-cols-1 mobile-landscape:grid-cols-12 lg:grid-cols-12">
          <div
            onClick={() => onOpenDetail(article)}
            className="relative aspect-[16/9] cursor-pointer overflow-hidden mobile-landscape:col-span-4 mobile-landscape:aspect-auto mobile-landscape:min-h-[200px] lg:col-span-5 lg:aspect-auto lg:min-h-[300px]"
          >
            {article.thumbnail_url ? (
              <img
                src={article.thumbnail_url}
                alt={article.title}
                className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]"
              />
            ) : (
              <div
                className={`flex h-full w-full flex-col justify-between bg-gradient-to-br ${gradient} p-4 text-white mobile-landscape:p-4 sm:p-6`}
              >
                <span className="w-fit rounded-full bg-white/15 px-2.5 py-1 text-[11px] font-medium backdrop-blur-sm sm:px-3 sm:text-xs">
                  {article.source_name}
                </span>
                <div>
                  <p className="text-[10px] font-medium uppercase tracking-widest text-white/65 sm:text-xs">
                    3-Line AI Briefing
                  </p>
                  <p className="mt-1 line-clamp-2 text-base font-semibold leading-snug text-white/95 mobile-landscape:text-sm sm:text-lg">
                    {article.matched_keywords.slice(0, 4).join(" · ") || "AI Tech News"}
                  </p>
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-col justify-between p-4 mobile-landscape:col-span-8 mobile-landscape:p-4 sm:p-7 lg:col-span-7">
            <div>
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-medium ${sentimentStyle.badge}`}>
                  <span className={`h-1.5 w-1.5 rounded-full ${sentimentStyle.dot}`} />
                  {article.sentiment}
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  {article.source_name}
                </span>
                <span className="text-slate-500 dark:text-slate-400">
                  {formatRelativeTime(article.published_at)}
                </span>
                {isRead && (
                  <span className="inline-flex items-center gap-1 text-slate-400 dark:text-slate-500">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    읽음
                  </span>
                )}
              </div>

              <h2
                onClick={() => onOpenDetail(article)}
                className="mt-2.5 cursor-pointer text-lg font-bold leading-snug tracking-tight text-slate-900 transition group-hover:text-indigo-600 dark:text-slate-50 dark:group-hover:text-indigo-400 mobile-landscape:mt-1.5 mobile-landscape:line-clamp-2 mobile-landscape:text-base sm:mt-3 sm:text-2xl"
              >
                {article.title}
              </h2>

              <ul className="mt-3 space-y-1.5 text-sm leading-relaxed text-slate-700 dark:text-slate-300 mobile-landscape:mt-2 mobile-landscape:space-y-1 mobile-landscape:text-xs sm:mt-4 sm:space-y-2">
                {article.summary_lines.map((line, index) => (
                  <li key={index} className="flex gap-2">
                    <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500 dark:bg-indigo-400 mobile-landscape:mt-1.5" />
                    <span className="mobile-landscape:line-clamp-1">{line}</span>
                  </li>
                ))}
              </ul>

              {article.matched_keywords.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5 mobile-landscape:hidden sm:mt-4">
                  {article.matched_keywords.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800/90 dark:text-slate-300"
                    >
                      #{kw}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Responsive CTA bar: 44px touch targets on portrait, compact inline on landscape */}
            <div className="mt-4 flex items-center gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800 mobile-landscape:mt-2.5 mobile-landscape:pt-2.5 sm:mt-6 sm:flex-wrap sm:pt-4">
              <a
                href={article.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition active:scale-[0.98] hover:bg-slate-700 dark:bg-indigo-500 dark:hover:bg-indigo-400 mobile-landscape:min-h-[34px] mobile-landscape:flex-none mobile-landscape:px-3 mobile-landscape:py-1.5 mobile-landscape:text-xs sm:min-h-0 sm:flex-none"
              >
                원문 읽기
                <ExternalLink className="h-3.5 w-3.5" />
              </a>

              <button
                type="button"
                onClick={() => onOpenDetail(article)}
                className="hidden items-center rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 mobile-landscape:inline-flex mobile-landscape:px-3 mobile-landscape:py-1.5 mobile-landscape:text-xs sm:inline-flex"
              >
                상세 보기
              </button>

              <button
                type="button"
                onClick={() => onToggleBookmark(article.id)}
                aria-label={isBookmarked ? "북마크 해제" : "북마크"}
                className={`inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-medium transition active:scale-95 mobile-landscape:min-h-[34px] mobile-landscape:px-2.5 mobile-landscape:py-1.5 mobile-landscape:text-xs sm:min-h-0 ${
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
                aria-label="링크 공유"
                className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition active:scale-95 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 mobile-landscape:min-h-[34px] mobile-landscape:px-2.5 mobile-landscape:py-1.5 mobile-landscape:text-xs sm:min-h-0"
              >
                <Share2 className="h-4 w-4" />
                <span className="hidden sm:inline">공유</span>
              </button>
            </div>
          </div>
        </div>
      </article>
    </section>
  );
}
