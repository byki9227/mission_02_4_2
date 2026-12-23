"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { DocumentData, QueryDocumentSnapshot } from "firebase/firestore";
import { AlertCircle, Inbox, Loader2, RefreshCw, Sparkles } from "lucide-react";

import { ArticleCard } from "@/components/ArticleCard";
import { ArticleModal } from "@/components/ArticleModal";
import { FilterBar } from "@/components/FilterBar";
import { HeaderBar } from "@/components/HeaderBar";
import { HeroBrief } from "@/components/HeroBrief";
import { MobileBottomNav } from "@/components/MobileBottomNav";
import { SkeletonFeed } from "@/components/SkeletonFeed";
import { useLocalPreferences } from "@/hooks/useLocalPreferences";
import {
  clearArticlesCache,
  fetchArticlesPage,
  PAGE_SIZE,
  SAMPLE_ARTICLES,
} from "@/lib/articles";
import type { Article, SentimentFilter, SourceFilter } from "@/types/article";

export function LobbyClient() {
  const { bookmarks, readIds, theme, toggleBookmark, markAsRead, toggleTheme } =
    useLocalPreferences();

  const [articles, setArticles] = useState<Article[]>([]);
  const [lastDoc, setLastDoc] = useState<QueryDocumentSnapshot<DocumentData> | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isPreviewMode, setIsPreviewMode] = useState(false);

  const [sentiment, setSentiment] = useState<SentimentFilter>("전체");
  const [sourceName, setSourceName] = useState<SourceFilter>("전체 출처");
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileSearchOpen, setMobileSearchOpen] = useState(false);
  const [bookmarksOnly, setBookmarksOnly] = useState(false);

  const [selectedArticle, setSelectedArticle] = useState<Article | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const showToast = useCallback((message: string) => {
    setToastMessage(message);
    window.setTimeout(() => {
      setToastMessage((prev) => (prev === message ? null : prev));
    }, 2400);
  }, []);

  const loadFirstPage = useCallback(
    async (nextSentiment: SentimentFilter, nextSource: SourceFilter) => {
      setLoading(true);
      setErrorMessage(null);
      setIsPreviewMode(false);
      try {
        const res = await fetchArticlesPage({
          sentiment: nextSentiment,
          sourceName: nextSource,
          pageSize: PAGE_SIZE,
        });
        setArticles(res.articles);
        setLastDoc(res.lastDoc);
        setHasMore(res.hasMore);
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        if (message === "FIREBASE_NOT_CONFIGURED") {
          setErrorMessage(
            "Firebase 환경 변수(NEXT_PUBLIC_FIREBASE_*)가 아직 설정되지 않았습니다."
          );
        } else {
          setErrorMessage(
            "Firestore에서 기사를 불러오지 못했습니다. Firebase 콘솔에서 Firestore 데이터베이스 생성 및 보안 규칙 배포 여부를 확인해 주세요."
          );
        }
        setArticles([]);
        setLastDoc(null);
        setHasMore(false);
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadFirstPage(sentiment, sourceName);
  }, [sentiment, sourceName, loadFirstPage]);

  const handleLoadMore = async () => {
    if (!lastDoc || loadingMore || isPreviewMode) return;
    setLoadingMore(true);
    try {
      const res = await fetchArticlesPage({
        sentiment,
        sourceName,
        cursor: lastDoc,
        pageSize: PAGE_SIZE,
      });
      setArticles((prev) => {
        const existing = new Set(prev.map((a) => a.id));
        const merged = [...prev];
        for (const item of res.articles) {
          if (!existing.has(item.id)) merged.push(item);
        }
        return merged;
      });
      setLastDoc(res.lastDoc);
      setHasMore(res.hasMore);
    } catch {
      showToast("추가 기사를 불러오는 중 오류가 발생했습니다.");
    } finally {
      setLoadingMore(false);
    }
  };

  const handleEnterPreview = () => {
    setIsPreviewMode(true);
    setErrorMessage(null);
    setArticles(SAMPLE_ARTICLES);
    setLastDoc(null);
    setHasMore(false);
    showToast("샘플 브리핑 미리보기 모드로 전환했습니다.");
  };

  const handleRefresh = () => {
    clearArticlesCache();
    void loadFirstPage(sentiment, sourceName);
  };

  const handleOpenDetail = useCallback(
    (article: Article) => {
      setSelectedArticle(article);
      markAsRead(article.id);
    },
    [markAsRead]
  );

  const handleShare = useCallback(
    async (article: Article) => {
      try {
        await navigator.clipboard.writeText(article.source_url);
        showToast("원문 링크를 클립보드에 복사했습니다.");
      } catch {
        showToast("링크 복사에 실패했습니다.");
      }
    },
    [showToast]
  );

  const filteredArticles = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return articles.filter((article) => {
      if (isPreviewMode) {
        if (sentiment !== "전체" && article.sentiment !== sentiment) return false;
        if (sourceName !== "전체 출처" && article.source_name !== sourceName) return false;
      }
      if (bookmarksOnly && !bookmarks.has(article.id)) return false;
      if (!q) return true;
      const haystack = [
        article.title,
        article.summary_text,
        article.source_name,
        ...article.matched_keywords,
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [articles, bookmarks, bookmarksOnly, isPreviewMode, searchQuery, sentiment, sourceName]);

  const isFiltered =
    sentiment !== "전체" ||
    sourceName !== "전체 출처" ||
    bookmarksOnly ||
    Boolean(searchQuery.trim());

  const showHero = !loading && filteredArticles.length > 0 && !isFiltered;

  const heroArticle = showHero ? filteredArticles[0] : null;
  const gridArticles = showHero ? filteredArticles.slice(1) : filteredArticles;
  const latestPublishedAt = articles[0]?.published_at ?? null;

  return (
    <div className="min-h-screen bg-slate-50 pb-16 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100 mobile-landscape:pb-0 sm:pb-0">
      <HeaderBar
        latestPublishedAt={latestPublishedAt}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        mobileSearchOpen={mobileSearchOpen}
        onToggleMobileSearch={() => setMobileSearchOpen((prev) => !prev)}
        bookmarksOnly={bookmarksOnly}
        bookmarkCount={bookmarks.size}
        onToggleBookmarksOnly={() => setBookmarksOnly((prev) => !prev)}
        theme={theme}
        onToggleTheme={toggleTheme}
        isPreviewMode={isPreviewMode}
      />

      <main className="mx-auto max-w-7xl px-4 py-4 mobile-landscape:px-[max(1rem,env(safe-area-inset-left))] mobile-landscape:py-3 sm:px-6 sm:py-8 lg:px-8">
        <FilterBar
          sentiment={sentiment}
          onSentimentChange={setSentiment}
          sourceName={sourceName}
          onSourceChange={setSourceName}
          bookmarksOnly={bookmarksOnly}
          onToggleBookmarksOnly={() => setBookmarksOnly((prev) => !prev)}
          visibleCount={filteredArticles.length}
        />

        {loading ? (
          <SkeletonFeed />
        ) : errorMessage ? (
          <div className="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-600 dark:bg-amber-950/70 dark:text-amber-400">
              <AlertCircle className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-lg font-bold text-slate-900 dark:text-slate-50">
              Firestore 데이터를 아직 불러올 수 없습니다
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
              {errorMessage}
            </p>
            <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
              <button
                type="button"
                onClick={handleEnterPreview}
                className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-700 dark:bg-indigo-500 dark:hover:bg-indigo-400"
              >
                <Sparkles className="h-4 w-4" />
                샘플 브리핑으로 UI 미리보기
              </button>
              <button
                type="button"
                onClick={handleRefresh}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <RefreshCw className="h-4 w-4" />
                다시 시도
              </button>
            </div>
          </div>
        ) : filteredArticles.length === 0 ? (
          <div className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-10 text-center shadow-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
              <Inbox className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-base font-bold text-slate-900 dark:text-slate-100">
              {!isFiltered && articles.length === 0
                ? "아직 수집된 뉴스가 없습니다"
                : "조건에 맞는 기사가 없습니다"}
            </h2>
            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
              {!isFiltered && articles.length === 0
                ? "GitHub Actions가 실행되면 매일 오전 9시(KST)에 최신 AI 기사가 자동으로 쌓입니다."
                : "선택한 필터(감성·출처·북마크)에 해당하는 기사가 아직 없습니다. 필터를 초기화해 전체 기사를 확인해 보세요."}
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              {!isFiltered && articles.length === 0 && !isPreviewMode ? (
                <button
                  type="button"
                  onClick={handleEnterPreview}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-700 dark:bg-indigo-500 dark:hover:bg-indigo-400"
                >
                  <Sparkles className="h-4 w-4" />
                  샘플 브리핑으로 UI 미리보기
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setSentiment("전체");
                    setSourceName("전체 출처");
                    setSearchQuery("");
                    setBookmarksOnly(false);
                  }}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 dark:bg-indigo-500 dark:hover:bg-indigo-400"
                >
                  필터 초기화
                </button>
              )}
            </div>
          </div>
        ) : (
          <>
            {heroArticle && (
              <HeroBrief
                article={heroArticle}
                isBookmarked={bookmarks.has(heroArticle.id)}
                isRead={readIds.has(heroArticle.id)}
                onOpenDetail={handleOpenDetail}
                onToggleBookmark={toggleBookmark}
                onShare={handleShare}
              />
            )}

            {gridArticles.length > 0 && (
              <section aria-label="최신 뉴스 피드">
                <div className="grid grid-cols-1 gap-4 mobile-landscape:grid-cols-2 mobile-landscape:gap-3.5 sm:grid-cols-2 sm:gap-5 lg:grid-cols-3">
                  {gridArticles.map((article) => (
                    <ArticleCard
                      key={article.id}
                      article={article}
                      isBookmarked={bookmarks.has(article.id)}
                      isRead={readIds.has(article.id)}
                      onOpenDetail={handleOpenDetail}
                      onToggleBookmark={toggleBookmark}
                    />
                  ))}
                </div>
              </section>
            )}

            {hasMore && !isPreviewMode && (
              <div className="mt-10 flex justify-center">
                <button
                  type="button"
                  onClick={handleLoadMore}
                  disabled={loadingMore}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-6 py-3 text-sm font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  {loadingMore && <Loader2 className="h-4 w-4 animate-spin" />}
                  {loadingMore ? "불러오는 중..." : "더 보기"}
                </button>
              </div>
            )}
          </>
        )}
      </main>

      <footer className="mt-12 border-t border-slate-200/80 py-6 text-center text-xs text-slate-400 dark:border-slate-800/80 dark:text-slate-500">
        AI Daily Brief · 매일 오전 09:00 KST 자동 업데이트 · 로그인 없이 바로 읽는 기술 뉴스 브리핑
      </footer>

      <ArticleModal
        article={selectedArticle}
        isBookmarked={selectedArticle ? bookmarks.has(selectedArticle.id) : false}
        onClose={() => setSelectedArticle(null)}
        onToggleBookmark={toggleBookmark}
        onShare={handleShare}
      />

      <MobileBottomNav
        bookmarksOnly={bookmarksOnly}
        bookmarkCount={bookmarks.size}
        searchOpen={mobileSearchOpen}
        onGoHome={() => {
          setBookmarksOnly(false);
          setMobileSearchOpen(false);
          setSentiment("전체");
          setSourceName("전체 출처");
          setSearchQuery("");
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
        onToggleSearch={() => {
          setMobileSearchOpen((prev) => !prev);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
        onToggleBookmarks={() => {
          setBookmarksOnly((prev) => !prev);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
        onScrollTop={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      />

      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-20 left-1/2 z-50 -translate-x-1/2 rounded-full bg-slate-900 px-4 py-2.5 text-xs font-medium text-white shadow-lg dark:bg-slate-100 dark:text-slate-950 mobile-landscape:bottom-4 sm:bottom-5"
        >
          {toastMessage}
        </div>
      )}
    </div>
  );
}
