"""엔트리포인트: python -m src.main

[RSS 수집] → [키워드 필터 + 중복 검사] → [Gemini 요약/감성] → [썸네일] → [Notion 저장]
종료 코드: 0 = 성공 또는 정상 스킵, 1 = 실패(재시도 상한 초과/설정 오류)
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from .ai_service import AIService
from .notion_service import NotionService
from .rss_fetcher import fetch_articles, matched_keywords
from .utils import RetryExhaustedError, mask_secrets, setup_logging

REQUIRED_ENV = ("GEMINI_API_KEY", "NOTION_API_KEY", "NOTION_DATABASE_ID")

log = logging.getLogger("main")


def report(status: str, started: float, **fields) -> None:
    """한눈에 보는 실행 결과 로그 + GitHub Actions Job Summary."""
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
    """환경 변수 로드 우선순위: 실제 환경 변수(GitHub Secrets) > .env.local > .env"""
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env.local", override=False)
    load_dotenv(root / ".env", override=False)


def run() -> int:
    load_env()
    setup_logging()
    started = time.time()
    log.info("뉴스 요약 워크플로우 시작")

    missing = [k for k in REQUIRED_ENV if not os.getenv(k)]
    if missing:
        report("FAILED", started, step="config", reason=f"환경 변수 누락: {', '.join(missing)}")
        return 1

    # [2] RSS 수집 + [3] 키워드 필터
    try:
        candidates = fetch_articles()
    except Exception as exc:  # 예상치 못한 오류
        report("FAILED", started, step="rss", reason=f"{type(exc).__name__}: {exc}")
        return 1
    if not candidates:
        report("SKIPPED", started, step="rss", reason="조건에 맞는 기사 0건")
        return 0

    # [3] 중복 검사
    try:
        notion = NotionService(os.environ["NOTION_API_KEY"], os.environ["NOTION_DATABASE_ID"])
        article = notion.select_new_article(candidates)
    except Exception as exc:
        report("FAILED", started, step="notion-dedup", reason=f"{type(exc).__name__}: {exc}")
        return 1
    if article is None:
        report("SKIPPED", started, step="dedup", reason=f"후보 {len(candidates)}건 모두 이미 저장됨")
        return 0
    log.info("선택된 기사: %s (%s) 키워드=%s", article.title, article.published_iso,
             matched_keywords(f"{article.title} {article.summary}"))

    # [4] 요약 + 감성 (1회 호출)
    try:
        ai = AIService(os.environ["GEMINI_API_KEY"])
        result = ai.summarize(article)
    except RetryExhaustedError as exc:
        report("FAILED", started, step="gemini-summary", title=article.title, reason=str(exc))
        return 1
    except Exception as exc:
        report("FAILED", started, step="gemini-summary", title=article.title, reason=f"{type(exc).__name__}: {exc}")
        return 1

    # [4-1] 썸네일 (보너스) — 실패해도 핵심 저장은 계속
    file_upload_id = None
    thumbnail_status = "skipped"
    if os.getenv("ENABLE_THUMBNAIL", "true").lower() != "false":
        try:
            image = ai.generate_thumbnail(result.image_prompt)
            file_upload_id = notion.upload_file(image, filename=f"thumb_{article.dedup_key[:12]}.png")
            thumbnail_status = "ok"
        except Exception as exc:
            thumbnail_status = "failed"
            log.warning("썸네일 단계 실패 → 텍스트만 저장 진행: %s", exc)

    # [5] Notion 저장
    try:
        page = notion.create_page(article, result.summary, result.sentiment, file_upload_id)
    except Exception as exc:
        report("FAILED", started, step="notion-save", title=article.title, reason=f"{type(exc).__name__}: {exc}")
        return 1

    report(
        "SUCCESS", started,
        title=article.title,
        model=result.model,
        sentiment=result.sentiment,
        thumbnail=thumbnail_status,
        published=article.published_iso,
        notion_page=page.get("url"),
    )
    return 0


if __name__ == "__main__":
    sys.exit(run())
