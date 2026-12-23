"""RSS 수집 + 키워드 필터링 + 중복 방지 키 생성.

RSS XML에 포함된 title / link / summary(description) / published 만 사용한다.
원문 웹 페이지를 크롤링(스크래핑)하지 않는다.
"""
from __future__ import annotations

import hashlib
import html
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

import feedparser
import requests

from .utils import RetryExhaustedError, retry

log = logging.getLogger("rss")

RSS_FEEDS = [
    "https://feeds.feedburner.com/geeknews-feed",
    "https://techcrunch.com/category/artificial-intelligence/feed",
]

KO_KEYWORDS = ["인공지능", "생성형", "에이전트", "모델"]
EN_KEYWORDS = ["AI", "LLM", "OpenAI", "Gemini", "Claude", "Anthropic", "GPT", "RAG"]

# 영문 약어는 단어 경계(\b) 적용. re.ASCII 를 써서 한글을 '단어 문자'로 보지 않게 하여
# "AI가", "LLM을" 처럼 한글 조사가 붙은 경우도 매칭되도록 한다. (email, paid 는 불일치)
EN_PATTERN = re.compile(r"\b(?:" + "|".join(map(re.escape, EN_KEYWORDS)) + r")\b", re.IGNORECASE | re.ASCII)
KO_PATTERN = re.compile("|".join(map(re.escape, KO_KEYWORDS)))

USER_AGENT = "Mozilla/5.0 (compatible; DailyNewsBot/1.0; RSS reader)"
REQUEST_TIMEOUT = 20


@dataclass
class Article:
    title: str
    link: str
    summary: str
    published: datetime | None
    guid: str | None
    source: str
    dedup_key: str
    image_url: str | None = None

    @property
    def published_iso(self) -> str | None:
        return self.published.isoformat() if self.published else None


def matches_topic(text: str) -> bool:
    """주제 키워드(OR 조건, 대소문자 무시)에 하나라도 해당하는지."""
    if not text:
        return False
    return bool(EN_PATTERN.search(text) or KO_PATTERN.search(text))


def matched_keywords(text: str) -> list[str]:
    found = {m.group(0) for m in EN_PATTERN.finditer(text or "")}
    found |= {m.group(0) for m in KO_PATTERN.finditer(text or "")}
    return sorted(found)


def make_dedup_key(guid: str | None, link: str | None) -> str:
    """GUID 가 있으면 GUID, 없으면 link 를 SHA-256 해시한다."""
    base = (guid or "").strip() or (link or "").strip()
    if not base:
        raise ValueError("GUID 와 link 가 모두 비어 있어 중복 방지 키를 만들 수 없습니다.")
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def clean_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_published(entry) -> datetime | None:
    for attr in ("published_parsed", "updated_parsed"):
        value = entry.get(attr)
        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue
    return None


@retry()
def fetch_feed(url: str):
    """RSS XML 을 내려받아 파싱한다(일시 오류 시 최대 2회 재시도)."""
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    parsed = feedparser.parse(resp.content)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"RSS 파싱 실패: {parsed.bozo_exception}")
    return parsed


_IGNORED_IMG_TOKENS = ("feedburner", "1x1", "pixel", "tracker", "avatar", "gravatar", "emoji", ".svg")


def extract_rss_image_url(entry) -> str | None:
    """Extract an official image URL embedded in the RSS XML entry (no external web scraping)."""
    candidates: list[str] = []

    for key in ("media_content", "media_thumbnail"):
        for item in entry.get(key) or []:
            if isinstance(item, dict) and item.get("url"):
                candidates.append(str(item["url"]).strip())

    for enc in entry.get("enclosures") or entry.get("links") or []:
        if isinstance(enc, dict):
            mime = str(enc.get("type") or "").lower()
            href = str(enc.get("href") or enc.get("url") or "").strip()
            if href and (mime.startswith("image/") or href.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))):
                candidates.append(href)

    raw_html_parts = [str(entry.get("summary") or ""), str(entry.get("description") or "")]
    for block in entry.get("content") or []:
        if isinstance(block, dict) and block.get("value"):
            raw_html_parts.append(str(block["value"]))
    for match in re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', " ".join(raw_html_parts), flags=re.IGNORECASE):
        candidates.append(match.strip())

    for url in candidates:
        lower = url.lower()
        if url.startswith(("http://", "https://")) and not any(tok in lower for tok in _IGNORED_IMG_TOKENS):
            return html.unescape(url)
    return None


def entry_to_article(entry, source: str) -> Article | None:
    title = clean_html(entry.get("title", ""))
    link = (entry.get("link") or "").strip()
    if not title or not link:
        return None
    summary = clean_html(entry.get("summary") or entry.get("description") or "")
    guid = (entry.get("id") or entry.get("guid") or "").strip() or None
    return Article(
        title=title,
        link=link,
        summary=summary,
        published=_parse_published(entry),
        guid=guid,
        source=source,
        dedup_key=make_dedup_key(guid, link),
        image_url=extract_rss_image_url(entry),
    )


def filter_and_sort(articles: Iterable[Article]) -> list[Article]:
    """키워드 필터 통과 기사만 최신순으로 정렬해 반환한다."""
    matched = [a for a in articles if matches_topic(f"{a.title} {a.summary}")]
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    matched.sort(key=lambda a: a.published or epoch, reverse=True)
    return matched


def fetch_articles(feeds: Iterable[str] = RSS_FEEDS) -> list[Article]:
    """모든 피드를 수집하고 조건에 맞는 기사를 최신순으로 반환한다.

    한 피드가 실패해도 나머지 피드는 계속 처리한다.
    """
    collected: list[Article] = []
    for url in feeds:
        try:
            parsed = fetch_feed(url)
        except RetryExhaustedError as exc:
            log.warning("피드 수집 실패, 건너뜀: %s (%s)", url, exc)
            continue
        source = parsed.feed.get("title", url) if hasattr(parsed, "feed") else url
        entries = [entry_to_article(e, source) for e in parsed.entries]
        entries = [e for e in entries if e]
        log.info("피드 수집: %s → %d건", source, len(entries))
        collected.extend(entries)

    # 피드 간 동일 기사 제거
    unique: dict[str, Article] = {}
    for a in collected:
        unique.setdefault(a.dedup_key, a)

    result = filter_and_sort(unique.values())
    log.info("키워드 필터 통과: %d건 / 전체 %d건", len(result), len(unique))
    return result
