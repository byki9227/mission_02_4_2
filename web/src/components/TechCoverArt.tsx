"use client";

import type { Article, Sentiment } from "@/types/article";

type VisualTheme = "security" | "chip" | "rag" | "agent" | "neural" | "prism";

function detectTheme(title: string, keywords: string[]): VisualTheme {
  const text = `${title} ${keywords.join(" ")}`.toLowerCase();
  if (
    ["보안", "법안", "거부권", "크롤러", "규제", "감사", "xss", "cloudflare", "security", "policy"].some(
      (k) => text.includes(k)
    )
  ) {
    return "security";
  }
  if (
    ["가속기", "칩", "하드웨어", "반도체", "cpu", "gpu", "npu", "chip", "nvidia"].some((k) =>
      text.includes(k)
    )
  ) {
    return "chip";
  }
  if (["rag", "검색", "데이터", "벡터", "그래프", "데이터베이스", "database"].some((k) => text.includes(k))) {
    return "rag";
  }
  if (
    ["에이전트", "agent", "ide", "코딩", "claude", "mcp", "자동화", "워크플로우", "jetbrains"].some((k) =>
      text.includes(k)
    )
  ) {
    return "agent";
  }
  if (
    ["llm", "gpt", "모델", "생성형", "학습", "추론", "openai", "anthropic"].some((k) =>
      text.includes(k)
    )
  ) {
    return "neural";
  }
  return "prism";
}

function hashSeed(seed: string): number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i += 1) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function getPalette(sentiment: Sentiment) {
  switch (sentiment) {
    case "긍정":
      return {
        bgStart: "#091526",
        bgEnd: "#072f38",
        glow1: "#10b981",
        glow2: "#38bdf8",
        primary: "#34d399",
        secondary: "#38bdf8",
        accent: "#a7f3d0",
      };
    case "부정":
      return {
        bgStart: "#1b0e24",
        bgEnd: "#361020",
        glow1: "#f43f5e",
        glow2: "#fb923c",
        primary: "#fb7185",
        secondary: "#fb923c",
        accent: "#fecdd3",
      };
    default:
      return {
        bgStart: "#0b1228",
        bgEnd: "#1b1840",
        glow1: "#6366f1",
        glow2: "#38bdf8",
        primary: "#818cf8",
        secondary: "#38bdf8",
        accent: "#c7d2fe",
      };
  }
}

interface TechCoverArtProps {
  article: Pick<Article, "dedup_key" | "title" | "matched_keywords" | "sentiment" | "source_name">;
  variant?: "hero" | "card" | "modal";
}

/**
 * Deterministic keyword-themed SVG vector tech illustration for articles without a raster thumbnail_url.
 */
export function TechCoverArt({ article, variant = "card" }: TechCoverArtProps) {
  const theme = detectTheme(article.title, article.matched_keywords);
  const pal = getPalette(article.sentiment);
  const seed = hashSeed(article.dedup_key || article.title);
  const uid = `tc-${(seed % 999983).toString(36)}`;
  const shiftX = (seed % 40) - 20;
  const shiftY = ((seed >> 5) % 24) - 12;
  const cx = 440 + shiftX;
  const cy = 215 + shiftY;

  return (
    <div className="relative h-full w-full overflow-hidden select-none">
      <svg
        viewBox="0 0 800 450"
        preserveAspectRatio="xMidYMid slice"
        className="h-full w-full transition duration-500 group-hover:scale-[1.03]"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id={`${uid}-bg`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={pal.bgStart} />
            <stop offset="100%" stopColor={pal.bgEnd} />
          </linearGradient>
          <radialGradient id={`${uid}-g1`} cx="62%" cy="46%" r="52%">
            <stop offset="0%" stopColor={pal.glow1} stopOpacity="0.34" />
            <stop offset="100%" stopColor={pal.glow1} stopOpacity="0" />
          </radialGradient>
          <radialGradient id={`${uid}-g2`} cx="28%" cy="68%" r="45%">
            <stop offset="0%" stopColor={pal.glow2} stopOpacity="0.22" />
            <stop offset="100%" stopColor={pal.glow2} stopOpacity="0" />
          </radialGradient>
          <pattern id={`${uid}-grid`} width="36" height="36" patternUnits="userSpaceOnUse">
            <circle cx="18" cy="18" r="1.15" fill="#ffffff" fillOpacity="0.13" />
          </pattern>
        </defs>

        {/* Background + ambient aurora spotlights + dot matrix */}
        <rect width="800" height="450" fill={`url(#${uid}-bg)`} />
        <rect width="800" height="450" fill={`url(#${uid}-g1)`} />
        <rect width="800" height="450" fill={`url(#${uid}-g2)`} />
        <rect width="800" height="450" fill={`url(#${uid}-grid)`} />

        {/* Theme 1: Neural Network (LLM / Model) */}
        {theme === "neural" && (
          <g>
            {[
              [cx - 160, cy - 75, cx - 50, cy - 105],
              [cx - 160, cy - 75, cx - 50, cy - 35],
              [cx - 160, cy + 5, cx - 50, cy - 35],
              [cx - 160, cy + 5, cx - 50, cy + 35],
              [cx - 160, cy + 80, cx - 50, cy + 35],
              [cx - 160, cy + 80, cx - 50, cy + 105],
              [cx - 50, cy - 105, cx + 65, cy - 65],
              [cx - 50, cy - 35, cx + 65, cy - 65],
              [cx - 50, cy - 35, cx + 65, cy + 10],
              [cx - 50, cy + 35, cx + 65, cy + 10],
              [cx - 50, cy + 35, cx + 65, cy + 80],
              [cx - 50, cy + 105, cx + 65, cy + 80],
              [cx + 65, cy - 65, cx + 170, cy - 25],
              [cx + 65, cy + 10, cx + 170, cy - 25],
              [cx + 65, cy + 10, cx + 170, cy + 45],
              [cx + 65, cy + 80, cx + 170, cy + 45],
            ].map(([x1, y1, x2, y2], idx) => (
              <line
                key={idx}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={idx % 2 === 0 ? pal.secondary : pal.primary}
                strokeOpacity="0.42"
                strokeWidth="2.2"
              />
            ))}
            {[
              [cx - 160, cy - 75],
              [cx - 160, cy + 5],
              [cx - 160, cy + 80],
              [cx - 50, cy - 105],
              [cx - 50, cy - 35],
              [cx - 50, cy + 35],
              [cx - 50, cy + 105],
              [cx + 65, cy - 65],
              [cx + 65, cy + 10],
              [cx + 65, cy + 80],
              [cx + 170, cy - 25],
              [cx + 170, cy + 45],
            ].map(([nx, ny], idx) => (
              <g key={idx}>
                <circle
                  cx={nx}
                  cy={ny}
                  r="13"
                  fill={idx % 2 === 0 ? pal.primary : pal.secondary}
                  fillOpacity="0.24"
                  stroke={pal.accent}
                  strokeOpacity="0.8"
                  strokeWidth="2"
                />
                <circle cx={nx} cy={ny} r="5.5" fill="#ffffff" />
              </g>
            ))}
          </g>
        )}

        {/* Theme 2: Autonomous Agent / IDE Hub */}
        {theme === "agent" && (
          <g>
            <circle cx={cx} cy={cy} r="155" fill="none" stroke={pal.secondary} strokeOpacity="0.22" strokeWidth="1.8" strokeDasharray="6 6" />
            <circle cx={cx} cy={cy} r="108" fill="none" stroke={pal.primary} strokeOpacity="0.35" strokeWidth="2" />
            <circle cx={cx} cy={cy} r="62" fill={pal.primary} fillOpacity="0.16" stroke={pal.accent} strokeOpacity="0.7" strokeWidth="2.2" />
            {[0, 60, 120, 180, 240, 300].map((deg, idx) => {
              const rad = ((deg + (seed % 30)) * Math.PI) / 180;
              const dist = idx % 2 === 0 ? 108 : 155;
              const sx = cx + Math.cos(rad) * dist;
              const sy = cy + Math.sin(rad) * dist;
              return (
                <g key={deg}>
                  <line x1={cx} y1={cy} x2={sx} y2={sy} stroke={pal.secondary} strokeOpacity="0.38" strokeWidth="2" />
                  <circle cx={sx} cy={sy} r="12" fill={pal.bgStart} stroke={pal.primary} strokeWidth="2.5" />
                  <circle cx={sx} cy={sy} r="4.5" fill={pal.accent} />
                </g>
              );
            })}
            <circle cx={cx} cy={cy} r="28" fill={pal.primary} fillOpacity="0.35" stroke="#ffffff" strokeWidth="2.5" />
            <circle cx={cx} cy={cy} r="10" fill="#ffffff" />
          </g>
        )}

        {/* Theme 3: Silicon Chip / AI Accelerator */}
        {theme === "chip" && (
          <g>
            {[-60, -30, 0, 30, 60].map((off, idx) => (
              <g key={off} stroke={idx % 2 === 0 ? pal.primary : pal.secondary} strokeOpacity="0.55" strokeWidth="2.5">
                <line x1={cx - 82} y1={cy + off} x2={cx - 175} y2={cy + off} />
                <line x1={cx + 82} y1={cy + off} x2={cx + 175} y2={cy + off} />
                <line x1={cx + off} y1={cy - 82} x2={cx + off} y2={cy - 148} />
                <line x1={cx + off} y1={cy + 82} x2={cx + off} y2={cy + 148} />
                <circle cx={cx - 175} cy={cy + off} r="4.5" fill={pal.accent} stroke="none" />
                <circle cx={cx + 175} cy={cy + off} r="4.5" fill={pal.accent} stroke="none" />
              </g>
            ))}
            <rect
              x={cx - 82}
              y={cy - 82}
              width="164"
              height="164"
              rx="22"
              fill="#0f172a"
              fillOpacity="0.9"
              stroke={pal.primary}
              strokeWidth="3"
            />
            <rect
              x={cx - 50}
              y={cy - 50}
              width="100"
              height="100"
              rx="14"
              fill={pal.primary}
              fillOpacity="0.22"
              stroke={pal.accent}
              strokeWidth="2"
            />
            <rect x={cx - 20} y={cy - 20} width="40" height="40" rx="8" fill="#ffffff" fillOpacity="0.92" />
          </g>
        )}

        {/* Theme 4: Security / Policy / Shield */}
        {theme === "security" && (
          <g>
            <circle cx={cx} cy={cy} r="145" fill="none" stroke={pal.secondary} strokeOpacity="0.24" strokeWidth="2" strokeDasharray="10 8" />
            <circle cx={cx} cy={cy} r="105" fill="none" stroke={pal.primary} strokeOpacity="0.34" strokeWidth="2" />
            <path
              d={`M ${cx} ${cy - 86} L ${cx + 72} ${cy - 52} L ${cx + 60} ${cy + 22} L ${cx} ${cy + 88} L ${cx - 60} ${cy + 22} L ${cx - 72} ${cy - 52} Z`}
              fill={pal.primary}
              fillOpacity="0.22"
              stroke={pal.accent}
              strokeWidth="3"
              strokeLinejoin="round"
            />
            <rect x={cx - 22} y={cy - 8} width="44" height="36" rx="7" fill="#ffffff" fillOpacity="0.92" />
            <path
              d={`M ${cx - 12} ${cy - 8} V ${cy - 20} A 12 12 0 0 1 ${cx + 12} ${cy - 20} V ${cy - 8}`}
              fill="none"
              stroke="#ffffff"
              strokeWidth="4"
              strokeLinecap="round"
            />
          </g>
        )}

        {/* Theme 5: RAG / Vector Layers */}
        {theme === "rag" && (
          <g>
            {[-48, 0, 48].map((dy, idx) => (
              <polygon
                key={dy}
                points={`${cx},${cy + dy - 42} ${cx + 125},${cy + dy} ${cx},${cy + dy + 42} ${cx - 125},${cy + dy}`}
                fill={idx === 0 ? pal.primary : pal.secondary}
                fillOpacity={0.2 + idx * 0.08}
                stroke={pal.accent}
                strokeWidth="2.4"
              />
            ))}
            <circle cx={cx + 145} cy={cy - 68} r="10" fill={pal.accent} />
            <circle cx={cx - 140} cy={cy - 55} r="8" fill={pal.primary} />
            <line x1={cx} y1={cy - 48} x2={cx + 145} y2={cy - 68} stroke={pal.accent} strokeOpacity="0.6" strokeWidth="2" />
            <line x1={cx} y1={cy - 48} x2={cx - 140} y2={cy - 55} stroke={pal.primary} strokeOpacity="0.6" strokeWidth="2" />
          </g>
        )}

        {/* Theme 6: AI Sparkle Prism & Harmonic Waves */}
        {theme === "prism" && (
          <g>
            <path
              d={`M 0 ${cy + 30} Q 200 ${cy - 65}, 400 ${cy + 15} T 800 ${cy - 20}`}
              fill="none"
              stroke={pal.secondary}
              strokeOpacity="0.38"
              strokeWidth="2.5"
            />
            <path
              d={`M 0 ${cy - 20} Q 220 ${cy + 75}, 440 ${cy - 10} T 800 ${cy + 35}`}
              fill="none"
              stroke={pal.primary}
              strokeOpacity="0.45"
              strokeWidth="2.5"
            />
            <circle cx={cx} cy={cy} r="96" fill="none" stroke={pal.accent} strokeOpacity="0.25" strokeWidth="1.8" />
            <path
              d={`M ${cx} ${cy - 78} L ${cx + 22} ${cy - 22} L ${cx + 78} ${cy} L ${cx + 22} ${cy + 22} L ${cx} ${cy + 78} L ${cx - 22} ${cy + 22} L ${cx - 78} ${cy} L ${cx - 22} ${cy - 22} Z`}
              fill={pal.primary}
              fillOpacity="0.32"
              stroke="#ffffff"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            <circle cx={cx} cy={cy} r="11" fill="#ffffff" />
          </g>
        )}

        {/* Bottom subtle vignette for text legibility */}
        <linearGradient id={`${uid}-vig`} x1="0%" y1="55%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#020617" stopOpacity="0" />
          <stop offset="100%" stopColor="#020617" stopOpacity="0.62" />
        </linearGradient>
        <rect width="800" height="450" fill={`url(#${uid}-vig)`} />
      </svg>

      {/* Overlay source pill & keyword caption */}
      <div
        className={`pointer-events-none absolute inset-0 flex flex-col justify-between text-white ${
          variant === "hero" ? "p-4 sm:p-6" : "p-3.5 sm:p-4"
        }`}
      >
        <span className="w-fit rounded-full bg-white/15 px-2.5 py-0.5 text-[11px] font-medium backdrop-blur-md sm:px-3 sm:py-1 sm:text-xs">
          {article.source_name}
        </span>
        <div>
          {variant === "hero" && (
            <p className="text-[10px] font-semibold uppercase tracking-widest text-white/70 sm:text-xs">
              3-Line AI Briefing
            </p>
          )}
          <p
            className={`truncate font-medium ${
              variant === "hero"
                ? "mt-1 text-sm font-semibold text-white/95 sm:text-base"
                : "text-xs text-white/85"
            }`}
          >
            {variant === "hero"
              ? article.matched_keywords.slice(0, 4).join(" · ") || "AI Tech News"
              : article.matched_keywords.slice(0, 3).map((k) => `#${k}`).join(" ")}
          </p>
        </div>
      </div>
    </div>
  );
}
