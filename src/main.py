"""Entrypoint: python -m src.main

[RSS Fetch] -> [Keyword Filter + Dedup] -> [Gemini Summary/Sentiment] -> [Thumbnail] -> [Notion / Firebase Sync]
Exit codes: 0 = success or clean skip, 1 = failure (config error or retries exhausted)
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from .ai_service import AIService
from .firebase_service import FirebaseService
from .notion_service import NotionService
from .rss_fetcher import fetch_articles, matched_keywords
from .thumbnail_art import (
    fetch_valid_image_url,
    generate_procedural_thumbnail,
    try_pollinations_image,
)
from .utils import RetryExhaustedError, mask_secrets, setup_logging

log = logging.getLogger("main")


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in ("false", "0", "no", "off")


def report(status: str, started: float, **fields) -> None:
    """Structured console summary + GitHub Actions Job Summary."""
    elapsed = time.time() - started
    detail = " | ".join(f"{k}={v}" for k, v in fields.items() if v is not None)
    line = f"RESULT status={status} | elapsed={elapsed:.1f}s" + (f" | {detail}" if detail else "")
    (log.error if status == "FAILED" else log.info)("=" * 70)
    (log.error if status == "FAILED" else log.info)(line)
    (log.error if status == "FAILED" else log.info)("=" * 70)

    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        icon = {"SUCCESS": "✅", "SKIPPED": "⏭️", "FAILED": "❌"}.get(status, "")
        rows = "\n".join(f"| {k} | {mask_secrets(str(v))} |" for k, v in fields.items() if v is not None)
        with open(summary_path, "a", encoding="utf-8") as fp:
            fp.write(f"## {icon} Daily News: {status}\n\n| 항목 | 값 |\n|---|---|\n{rows}\n")


def load_env() -> None:
    """Env precedence: process env (GitHub Secrets) > .env.local > .env"""
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env.local", override=False)
    load_dotenv(root / ".env", override=False)


def run() -> int:
    load_env()
    setup_logging()
    started = time.time()
    log.info("뉴스 요약 워크플로우 시작")

    enable_notion = _env_flag("ENABLE_NOTION_SYNC", default=True)
    enable_firebase = _env_flag(
        "ENABLE_FIREBASE_SYNC",
        default=bool(os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")),
    )

    if not enable_notion and not enable_firebase:
        report("FAILED", started, step="config", reason="Notion과 Firebase 동기화가 모두 비활성화됨")
        return 1

    missing: list[str] = []
    if not os.getenv("GEMINI_API_KEY"):
        missing.append("GEMINI_API_KEY")
    if enable_notion:
        if not os.getenv("NOTION_API_KEY"):
            missing.append("NOTION_API_KEY")
        if not os.getenv("NOTION_DATABASE_ID"):
            missing.append("NOTION_DATABASE_ID")
    if enable_firebase and not os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON"):
        missing.append("FIREBASE_SERVICE_ACCOUNT_JSON")
    if missing:
        report("FAILED", started, step="config", reason=f"환경 변수 누락: {', '.join(missing)}")
        return 1

    # [2] RSS fetch + [3] keyword filter
    try:
        candidates = fetch_articles()
    except Exception as exc:
        report("FAILED", started, step="rss", reason=f"{type(exc).__name__}: {exc}")
        return 1
    if not candidates:
        report("SKIPPED", started, step="rss", reason="조건에 맞는 기사 0건")
        return 0

    # [3] Deduplication against enabled target(s)
    notion: NotionService | None = None
    firebase: FirebaseService | None = None
    try:
        if enable_notion:
            notion = NotionService(os.environ["NOTION_API_KEY"], os.environ["NOTION_DATABASE_ID"])
        if enable_firebase:
            firebase = FirebaseService(os.environ["FIREBASE_SERVICE_ACCOUNT_JSON"])
    except Exception as exc:
        report("FAILED", started, step="init", reason=f"{type(exc).__name__}: {exc}")
        return 1

    if firebase and _env_flag("VERIFY_FIRESTORE_CRUD", default=False):
        try:
            firebase.verify_crud_and_ttl()
        except Exception as exc:
            report("FAILED", started, step="firebase-verify-crud", reason=f"{type(exc).__name__}: {exc}")
            return 1

    try:
        article = None
        for cand in candidates:
            in_notion = notion.exists(cand.dedup_key) if notion else True
            in_firebase = firebase.exists(cand.dedup_key) if firebase else True
            if in_notion and in_firebase:
                log.info("이미 저장된 기사 스킵: %s", cand.title[:60])
                continue
            article = cand
            break
    except Exception as exc:
        report("FAILED", started, step="dedup", reason=f"{type(exc).__name__}: {exc}")
        return 1

    if article is None:
        report("SKIPPED", started, step="dedup", reason=f"후보 {len(candidates)}건 모두 이미 저장됨")
        return 0

    keywords = matched_keywords(f"{article.title} {article.summary}")
    log.info("선택된 기사: %s (%s) 키워드=%s", article.title, article.published_iso, keywords)

    # [4] Gemini summary + sentiment (6-model sequential fallback)
    try:
        ai = AIService(os.environ["GEMINI_API_KEY"])
        result = ai.summarize(article)
    except RetryExhaustedError as exc:
        report("FAILED", started, step="gemini-summary", title=article.title, reason=str(exc))
        return 1
    except Exception as exc:
        report("FAILED", started, step="gemini-summary", title=article.title, reason=f"{type(exc).__name__}: {exc}")
        return 1

    # [4-1] Free-tier hybrid thumbnail pipeline:
    #       1) Official RSS embedded image -> 2) Gemini image model -> 3) Free AI image -> 4) Procedural tech artwork
    image_bytes: bytes | None = None
    notion_file_upload_id: str | None = None
    firebase_thumbnail_url: str | None = None
    thumbnail_status = "skipped"
    if _env_flag("ENABLE_THUMBNAIL", default=True):
        if article.image_url:
            image_bytes = fetch_valid_image_url(article.image_url)
            if image_bytes:
                thumbnail_status = "rss_image"
                log.info("RSS 내장 공식 이미지 사용: %s", article.image_url[:80])

        if image_bytes is None and _env_flag("ENABLE_GEMINI_IMAGE", default=False):
            try:
                image_bytes = ai.generate_thumbnail(result.image_prompt)
                thumbnail_status = "gemini_image"
            except Exception as exc:
                log.warning("Gemini 썸네일 생성 실패 → 무료 폴백 전환: %s", exc)

        if image_bytes is None and _env_flag("ENABLE_FREE_AI_IMAGE", default=False):
            image_bytes = try_pollinations_image(result.image_prompt, article.dedup_key)
            if image_bytes:
                thumbnail_status = "free_ai_image"
                log.info("무료 AI 이미지 폴백으로 썸네일 생성 완료")

        if image_bytes is None:
            try:
                image_bytes = generate_procedural_thumbnail(
                    seed_key=article.dedup_key,
                    title=article.title,
                    keywords=keywords,
                    sentiment=result.sentiment,
                )
                thumbnail_status = "procedural_art"
                log.info("키워드 맞춤형 테크 일러스트 썸네일 생성 완료")
            except Exception as exc:
                thumbnail_status = "failed"
                log.warning("썸네일 생성 실패 → 텍스트만 저장 진행: %s", exc)

    if image_bytes:
        if notion:
            try:
                notion_file_upload_id = notion.upload_file(
                    image_bytes, filename=f"thumb_{article.dedup_key[:12]}.png"
                )
                thumbnail_status = "ok"
            except Exception as exc:
                log.warning("Notion 썸네일 업로드 실패 → 텍스트만 저장: %s", exc)
        if firebase:
            try:
                firebase_thumbnail_url = firebase.store_thumbnail(image_bytes, article.dedup_key)
                thumbnail_status = "ok"
            except Exception as exc:
                log.warning("Firebase 썸네일 저장 실패 → 텍스트만 저장: %s", exc)

    # [5] Dual-Write: Notion & Firebase Firestore
    notion_url: str | None = None
    firebase_doc_id: str | None = None

    if notion:
        try:
            if not notion.exists(article.dedup_key):
                page = notion.create_page(article, result.summary, result.sentiment, notion_file_upload_id)
                notion_url = page.get("url")
            else:
                log.info("Notion에는 이미 저장되어 있어 쓰기 생략")
        except Exception as exc:
            report("FAILED", started, step="notion-save", title=article.title, reason=f"{type(exc).__name__}: {exc}")
            return 1

    if firebase:
        try:
            firebase_doc_id = firebase.save_article(
                article, result, keywords, thumbnail_url=firebase_thumbnail_url
            )
        except Exception as exc:
            report("FAILED", started, step="firebase-save", title=article.title, reason=f"{type(exc).__name__}: {exc}")
            return 1

    # [6] Retention (180 days) & Spark Free Tier 80% Storage Cap Cleanup
    cleanup_info: str | None = None
    if firebase:
        try:
            stats = firebase.enforce_retention_and_quota()
            cleanup_info = (
                f"expired={stats['expired_deleted']},quota={stats['quota_deleted']},"
                f"docs={stats['remaining_docs']},usage={stats['usage_pct']}%"
            )
        except Exception as exc:
            log.warning("Firestore 보관기간/용량 정리 중 오류 (기사 저장은 완료됨): %s", exc)

    report(
        "SUCCESS", started,
        title=article.title,
        model=result.model,
        sentiment=result.sentiment,
        thumbnail=thumbnail_status,
        published=article.published_iso,
        notion_page=notion_url,
        firestore_doc=firebase_doc_id[:12] if firebase_doc_id else None,
        firestore_cleanup=cleanup_info,
    )
    return 0


if __name__ == "__main__":
    sys.exit(run())
