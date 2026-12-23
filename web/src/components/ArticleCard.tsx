"use client";

import { Bookmark, CheckCircle2 } from "lucide-react";

import {
  formatRelativeTime,
  getFallbackGradient,
  getSentimentStyle,
} from "@/lib/format";
import type { Article } from "@/types/article";

interface ArticleCardProps {
  article: Article;
  isBookmarked: boolean;
  isRead: boolean;
  onOpenDetail: (article: Article) => void;
  onToggleBookmark: (id: string) => void;
}

export function ArticleCard({
  article,
  isBookmarked,
  isRead,
  onOpenDetail,
  onToggleBookmark,
}: ArticleCardProps) {
  const sentimentStyle = getSentimentStyle(article.sentiment);
  const gradient = getFallbackGradient(article.dedup_key);

  return (
    <article
      onClick={() => onOpenDetail(article)}
      className={`group flex cursor-pointer flex-col overflow-hidden rounded-2xl border bg-white transition active:scale-[0.99] hover:-translate-y-0.5 hover:shadow-md dark:bg-slate-900/90 ${
        isRead
          ? "border-slate-200/70 opacity-90 dark:border-slate-800/70"
          : "border-slate-200/90 dark:border-slate-800"
      }`}
    >
      {/* Shorter cover ratio on mobile-landscape so 2 cards fit comfortably above the fold */}
      <div className="relative aspect-video overflow-hidden mobile-landscape:aspect-[21/9]">
        {article.thumbnail_url ? (
          <img
            src={article.thumbnail_url}
            alt={article.title}
            loading="lazy"
            className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
          />
        ) : (
          <div
            className={`flex h-full w-full flex-col justify-between bg-gradient-to-br ${gradient} p-3.5 text-white mobile-landscape:p-3 sm:p-4`}
          >
            <span className="w-fit rounded-full bg-white/15 px-2.5 py-0.5 text-[11px] font-medium backdrop-blur-sm">
              {article.source_name}
            </span>
            <span className="truncate text-xs font-medium text-white/80">
              {article.matched_keywords.slice(0, 3).map((k) => `#${k}`).join(" ")}
            </span>
          </div>
        )}

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onToggleBookmark(article.id);
          }}
          aria-label={isBookmarked ? "북마크 해제" : "북마크 추가"}
          className={`absolute right-2.5 top-2.5 inline-flex h-10 w-10 items-center justify-center rounded-full backdrop-blur-md transition active:scale-90 sm:h-8 sm:w-8 ${
            isBookmarked
              ? "bg-amber-400/95 text-slate-950 shadow-sm"
              : "bg-slate-950/45 text-white hover:bg-slate-950/70"
          }`}
        >
          <Bookmark className={`h-4 w-4 ${isBookmarked ? "fill-current" : ""}`} />
        </button>
      </div>

      <div className="flex flex-1 flex-col justify-between p-4 mobile-landscape:p-3.5 sm:p-5">
        <div>
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${sentimentStyle.badge}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${sentimentStyle.dot}`} />
              {article.sentiment}
            </span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {article.source_name}
            </span>
            <span className="ml-auto text-slate-400 dark:text-slate-500">
              {formatRelativeTime(article.published_at)}
            </span>
          </div>

          <h3 className="mt-2 line-clamp-2 text-base font-bold leading-snug text-slate-900 transition group-hover:text-indigo-600 dark:text-slate-50 dark:group-hover:text-indigo-400 mobile-landscape:text-sm">
            {article.title}
          </h3>

          <ul className="mt-2.5 space-y-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300 mobile-landscape:mt-2 mobile-landscape:space-y-1">
            {article.summary_lines.slice(0, 3).map((line, index) => (
              <li key={index} className="flex gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-slate-400 dark:bg-slate-500" />
                <span className="line-clamp-2 mobile-landscape:line-clamp-1">{line}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="mt-3.5 flex items-center justify-between gap-2 border-t border-slate-100 pt-2.5 dark:border-slate-800 mobile-landscape:mt-2.5 mobile-landscape:pt-2">
          <div className="flex flex-wrap gap-1">
            {article.matched_keywords.slice(0, 3).map((kw) => (
              <span
                key={kw}
                className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-500 dark:bg-slate-800 dark:text-slate-400"
              >
                #{kw}
              </span>
            ))}
          </div>

          {isRead && (
            <span className="inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-slate-400 dark:text-slate-500">
              <CheckCircle2 className="h-3.5 w-3.5" />
              읽음
            </span>
          )}
        </div>
      </div>
    </article>
  );
}
