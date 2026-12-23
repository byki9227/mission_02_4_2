import {
  collection,
  getDocs,
  limit,
  orderBy,
  query,
  startAfter,
  where,
  type DocumentData,
  type QueryConstraint,
  type QueryDocumentSnapshot,
  type Timestamp,
} from "firebase/firestore";

import { getFirebaseDb } from "@/lib/firebase";
import type { Article, Sentiment, SentimentFilter, SourceFilter } from "@/types/article";

export const PAGE_SIZE = 12;

export interface FetchArticlesOptions {
  sentiment?: SentimentFilter;
  sourceName?: SourceFilter;
  cursor?: QueryDocumentSnapshot<DocumentData> | null;
  pageSize?: number;
}

export interface FetchArticlesResult {
  articles: Article[];
  lastDoc: QueryDocumentSnapshot<DocumentData> | null;
  hasMore: boolean;
}

interface CacheEntry {
  result: FetchArticlesResult;
  fetchedAt: number;
}

const CACHE_TTL_MS = 60_000; // 1-minute client-side cache to minimize Firestore reads
const firstPageCache = new Map<string, CacheEntry>();

function toIsoString(value: unknown): string {
  if (!value) return new Date().toISOString();
  if (typeof value === "string") return value;
  if (value instanceof Date) return value.toISOString();
  if (typeof value === "object" && value !== null && "toDate" in value) {
    return (value as Timestamp).toDate().toISOString();
  }
  return new Date().toISOString();
}

function normalizeSentiment(raw: unknown): Sentiment {
  if (raw === "긍정" || raw === "부정" || raw === "중립") return raw;
  return "중립";
}

function docToArticle(docSnap: QueryDocumentSnapshot<DocumentData>): Article {
  const data = docSnap.data();
  const summaryLines = Array.isArray(data.summary_lines)
    ? data.summary_lines.map(String).filter(Boolean).slice(0, 3)
    : String(data.summary_text ?? "")
        .split("\n")
        .map((line) => line.replace(/^\s*[-*•]\s*/, "").trim())
        .filter(Boolean)
        .slice(0, 3);

  return {
    id: docSnap.id,
    dedup_key: String(data.dedup_key ?? docSnap.id),
    title: String(data.title ?? "제목 없음"),
    summary_lines: summaryLines,
    summary_text: String(data.summary_text ?? summaryLines.map((l) => `- ${l}`).join("\n")),
    source_name: String(data.source_name ?? "GeekNews"),
    source_url: String(data.source_url ?? "#"),
    published_at: toIsoString(data.published_at),
    created_at: data.created_at ? toIsoString(data.created_at) : undefined,
    sentiment: normalizeSentiment(data.sentiment),
    matched_keywords: Array.isArray(data.matched_keywords)
      ? data.matched_keywords.map(String)
      : [],
    thumbnail_url: data.thumbnail_url ? String(data.thumbnail_url) : null,
    ai_model: String(data.ai_model ?? "gemini-3.5-flash-lite"),
  };
}

/**
 * Fetch a page of articles using getDocs + cursor pagination (no onSnapshot listeners).
 */
export async function fetchArticlesPage(
  options: FetchArticlesOptions = {}
): Promise<FetchArticlesResult> {
  const {
    sentiment = "전체",
    sourceName = "전체 출처",
    cursor = null,
    pageSize = PAGE_SIZE,
  } = options;

  const cacheKey = `${sentiment}|${sourceName}|${pageSize}`;
  if (!cursor) {
    const cached = firstPageCache.get(cacheKey);
    if (cached && Date.now() - cached.fetchedAt < CACHE_TTL_MS) {
      return cached.result;
    }
  }

  const db = getFirebaseDb();
  if (!db) {
    throw new Error("FIREBASE_NOT_CONFIGURED");
  }

  const hasFilter = sentiment !== "전체" || sourceName !== "전체 출처";
  const constraints: QueryConstraint[] = [];
  if (sentiment !== "전체") {
    constraints.push(where("sentiment", "==", sentiment));
  }
  if (sourceName !== "전체 출처") {
    constraints.push(where("source_name", "==", sourceName));
  }
  constraints.push(orderBy("published_at", "desc"));
  if (cursor) {
    constraints.push(startAfter(cursor));
  }
  constraints.push(limit(pageSize));

  let snapshot;
  let clientFilterFallback = false;
  try {
    snapshot = await getDocs(query(collection(db, "articles"), ...constraints));
  } catch (err) {
    // Graceful fallback when composite indexes (firestore.indexes.json) are not deployed yet
    const code = typeof err === "object" && err !== null && "code" in err ? String((err as { code?: unknown }).code) : "";
    const msg = err instanceof Error ? err.message : String(err);
    if (hasFilter && (code === "failed-precondition" || msg.toLowerCase().includes("index"))) {
      clientFilterFallback = true;
      const fallbackConstraints: QueryConstraint[] = [orderBy("published_at", "desc")];
      if (cursor) fallbackConstraints.push(startAfter(cursor));
      fallbackConstraints.push(limit(pageSize));
      snapshot = await getDocs(query(collection(db, "articles"), ...fallbackConstraints));
    } else {
      throw err;
    }
  }

  let articles = snapshot.docs.map(docToArticle);
  if (clientFilterFallback) {
    articles = articles.filter((a) => {
      if (sentiment !== "전체" && a.sentiment !== sentiment) return false;
      if (sourceName !== "전체 출처" && a.source_name !== sourceName) return false;
      return true;
    });
  }
  const lastDoc = snapshot.docs.length > 0 ? snapshot.docs[snapshot.docs.length - 1] : null;
  const result: FetchArticlesResult = {
    articles,
    lastDoc,
    hasMore: snapshot.docs.length === pageSize,
  };

  if (!cursor) {
    firstPageCache.set(cacheKey, { result, fetchedAt: Date.now() });
  }
  return result;
}

export function clearArticlesCache(): void {
  firstPageCache.clear();
}

/**
 * Built-in sample articles used ONLY when the user explicitly clicks
 * "샘플 브리핑 미리보기" before Firestore is populated.
 */
export const SAMPLE_ARTICLES: Article[] = [
  {
    id: "sample-1",
    dedup_key: "sample-1",
    title: "Show GN: SIHo-K200 - 알리에서 9만 원에 파는 AI 가속기로 CPU 연산 없이 27B LLM 구동하기",
    summary_lines: [
      "저비용 AI 가속기 보드만으로 27B 규모의 대형 언어 모델을 로컬에서 구동하는 실험이 공개되었습니다.",
      "CPU 병목을 최소화한 추론 파이프라인으로 개인 개발자의 온디바이스 AI 진입 장벽을 크게 낮췄습니다.",
      "커뮤니티에서는 엣지 AI 및 홈랩 환경에서의 실용적 활용 가능성에 높은 관심을 보이고 있습니다.",
    ],
    summary_text:
      "- 저비용 AI 가속기 보드만으로 27B 규모의 대형 언어 모델을 로컬에서 구동하는 실험이 공개되었습니다.\n- CPU 병목을 최소화한 추론 파이프라인으로 개인 개발자의 온디바이스 AI 진입 장벽을 크게 낮췄습니다.\n- 커뮤니티에서는 엣지 AI 및 홈랩 환경에서의 실용적 활용 가능성에 높은 관심을 보이고 있습니다.",
    source_name: "GeekNews",
    source_url: "https://news.hada.io",
    published_at: "2026-12-23T03:25:49.000Z",
    sentiment: "긍정",
    matched_keywords: ["AI", "LLM", "모델"],
    thumbnail_url: null,
    ai_model: "gemini-3.5-flash-lite",
  },
  {
    id: "sample-2",
    dedup_key: "sample-2",
    title: "뉴욕 주지사, 웹 크롤러 운영자의 신원 공개를 의무화하는 법안에 거부권 행사",
    summary_lines: [
      "뉴욕 주지사가 AI 학습용 웹 크롤러 운영자의 신원 공개를 의무화하려던 법안에 거부권을 행사했습니다.",
      "주 정부는 기술 혁신 위축과 현행 연방 규정과의 중복 가능성을 주요 반대 사유로 들었습니다.",
      "향후 AI 데이터 수집 투명성과 저작권 보호를 둘러싼 입법 논의가 다시 이어질 전망입니다.",
    ],
    summary_text:
      "- 뉴욕 주지사가 AI 학습용 웹 크롤러 운영자의 신원 공개를 의무화하려던 법안에 거부권을 행사했습니다.\n- 주 정부는 기술 혁신 위축과 현행 연방 규정과의 중복 가능성을 주요 반대 사유로 들었습니다.\n- 향후 AI 데이터 수집 투명성과 저작권 보호를 둘러싼 입법 논의가 다시 이어질 전망입니다.",
    source_name: "GeekNews",
    source_url: "https://news.hada.io",
    published_at: "2026-12-23T01:31:26.000Z",
    sentiment: "중립",
    matched_keywords: ["AI"],
    thumbnail_url: null,
    ai_model: "gemini-3.5-flash-lite",
  },
  {
    id: "sample-3",
    dedup_key: "sample-3",
    title: "Enterprise AI Agents Face New Security Audits Over Autonomous Tool Execution",
    summary_lines: [
      "기업용 AI 에이전트의 자율 도구 실행 권한이 확대되면서 보안 감사 기준이 대폭 강화되고 있습니다.",
      "프롬프트 인젝션과 과도한 API 권한 위임이 주요 리스크 요인으로 지목되었습니다.",
      "보안 업계는 최소 권한 원칙과 실행 승인 게이트웨이 도입을 필수 대책으로 권고하고 있습니다.",
    ],
    summary_text:
      "- 기업용 AI 에이전트의 자율 도구 실행 권한이 확대되면서 보안 감사 기준이 대폭 강화되고 있습니다.\n- 프롬프트 인젝션과 과도한 API 권한 위임이 주요 리스크 요인으로 지목되었습니다.\n- 보안 업계는 최소 권한 원칙과 실행 승인 게이트웨이 도입을 필수 대책으로 권고하고 있습니다.",
    source_name: "TechCrunch AI",
    source_url: "https://techcrunch.com/category/artificial-intelligence/",
    published_at: "2026-12-22T22:10:00.000Z",
    sentiment: "부정",
    matched_keywords: ["AI", "에이전트"],
    thumbnail_url: null,
    ai_model: "gemini-3.5-flash-lite",
  },
  {
    id: "sample-4",
    dedup_key: "sample-4",
    title: "RAG Pipelines Evolve Toward Hybrid Graph + Vector Retrieval in Production",
    summary_lines: [
      "프로덕션 RAG 시스템이 단순 벡터 검색을 넘어 지식 그래프와 결합한 하이브리드 구조로 진화하고 있습니다.",
      "복잡한 다중 문서 추론에서 환각률을 줄이고 출처 추적 정확도를 높이는 성과가 보고되었습니다.",
      "경량 임베딩 모델과 캐싱 전략을 조합해 응답 지연과 추론 비용을 함께 낮추는 추세입니다.",
    ],
    summary_text:
      "- 프로덕션 RAG 시스템이 단순 벡터 검색을 넘어 지식 그래프와 결합한 하이브리드 구조로 진화하고 있습니다.\n- 복잡한 다중 문서 추론에서 환각률을 줄이고 출처 추적 정확도를 높이는 성과가 보고되었습니다.\n- 경량 임베딩 모델과 캐싱 전략을 조합해 응답 지연과 추론 비용을 함께 낮추는 추세입니다.",
    source_name: "TechCrunch AI",
    source_url: "https://techcrunch.com/category/artificial-intelligence/",
    published_at: "2026-12-22T18:45:00.000Z",
    sentiment: "긍정",
    matched_keywords: ["RAG", "AI", "모델"],
    thumbnail_url: null,
    ai_model: "gemini-3.5-flash-lite",
  },
];
