import type { Sentiment } from "@/types/article";

export function formatKstDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("ko-KR", {
    timeZone: "Asia/Seoul",
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date);
}

export function formatRelativeTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "방금 전";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}분 전`;
  const diffHour = Math.floor(diffMin / 60);
  if (diffHour < 24) return `${diffHour}시간 전`;
  const diffDay = Math.floor(diffHour / 24);
  if (diffDay < 7) return `${diffDay}일 전`;
  return new Intl.DateTimeFormat("ko-KR", {
    timeZone: "Asia/Seoul",
    month: "short",
    day: "numeric",
  }).format(date);
}

export function getSentimentStyle(sentiment: Sentiment): {
  badge: string;
  dot: string;
} {
  switch (sentiment) {
    case "긍정":
      return {
        badge:
          "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/80 dark:bg-emerald-950/60 dark:text-emerald-300 dark:ring-emerald-800/70",
        dot: "bg-emerald-500",
      };
    case "부정":
      return {
        badge:
          "bg-rose-50 text-rose-700 ring-1 ring-rose-200/80 dark:bg-rose-950/60 dark:text-rose-300 dark:ring-rose-800/70",
        dot: "bg-rose-500",
      };
    default:
      return {
        badge:
          "bg-slate-100 text-slate-700 ring-1 ring-slate-200/80 dark:bg-slate-800/80 dark:text-slate-300 dark:ring-slate-700",
        dot: "bg-slate-400",
      };
  }
}

const FALLBACK_GRADIENTS = [
  "from-slate-900 via-indigo-950 to-sky-900",
  "from-zinc-900 via-emerald-950 to-teal-900",
  "from-slate-900 via-violet-950 to-fuchsia-950",
  "from-stone-900 via-amber-950 to-orange-950",
  "from-neutral-900 via-cyan-950 to-blue-950",
];

export function getFallbackGradient(seed: string): string {
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
  }
  return FALLBACK_GRADIENTS[hash % FALLBACK_GRADIENTS.length];
}
