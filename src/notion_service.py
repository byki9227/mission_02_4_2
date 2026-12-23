"""Notion API 연동: 중복 검사, 파일 업로드, 페이지(행) 생성.

- Notion-Version 2025-09-03 (data source 모델)을 우선 사용하고,
  data source 정보를 얻지 못하면 구 버전(2022-06-28) 방식으로 자동 대체한다.
"""
from __future__ import annotations

import logging
import re
from typing import Iterable

import requests

from .rss_fetcher import Article
from .utils import NonRetryableError, retry

log = logging.getLogger("notion")

API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2025-09-03"
LEGACY_NOTION_VERSION = "2022-06-28"
TIMEOUT = 30
RICH_TEXT_LIMIT = 2000

# Notion DB 속성명 (03 가이드와 정확히 동일해야 함)
PROP_TITLE = "제목"
PROP_SUMMARY = "요약문"
PROP_LINK = "원문 링크"
PROP_PUBLISHED = "발행일시"
PROP_DEDUP = "중복방지키"
PROP_SENTIMENT = "감성태그"
PROP_THUMBNAIL = "썸네일"

VALID_SENTIMENTS = ("긍정", "부정", "중립")


class NotionAPIError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        super().__init__(f"Notion API {status}: {message}")


class NotionClientError(NotionAPIError, NonRetryableError):
    """4xx (429 제외) — 요청 자체가 잘못되어 재시도 무의미."""


def normalize_database_id(raw: str) -> str:
    """URL, 하이픈 포함 ID 등 어떤 형태든 32자리 hex ID로 정규화."""
    raw = (raw or "").strip()
    candidate = raw.split("?")[0].replace("-", "")
    match = re.findall(r"[0-9a-fA-F]{32}", candidate)
    if not match:
        raise ValueError("NOTION_DATABASE_ID 형식이 올바르지 않습니다 (32자리 hex 필요).")
    return match[-1].lower()


def _rich_text(content: str) -> list[dict]:
    """Notion rich_text 는 요소당 2000자 제한 → 잘라서 여러 요소로 만든다."""
    if not content:
        return []
    return [
        {"type": "text", "text": {"content": content[i : i + RICH_TEXT_LIMIT]}}
        for i in range(0, len(content), RICH_TEXT_LIMIT)
    ][:100]


class NotionService:
    def __init__(self, api_key: str, database_id: str, session: requests.Session | None = None):
        if not api_key:
            raise ValueError("NOTION_API_KEY 가 비어 있습니다.")
        self.api_key = api_key
        self.database_id = normalize_database_id(database_id)
        self.session = session or requests.Session()
        self.version = NOTION_VERSION
        self._data_source_id: str | None = None
        self._resolved = False

    # ------------------------------------------------------------------ HTTP
    def _headers(self, json_body: bool = True) -> dict:
        headers = {"Authorization": f"Bearer {self.api_key}", "Notion-Version": self.version}
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    @retry()
    def _request(self, method: str, path: str, *, json: dict | None = None, files=None) -> dict:
        resp = self.session.request(
            method,
            f"{API_BASE}{path}",
            headers=self._headers(json_body=files is None),
            json=json,
            files=files,
            timeout=TIMEOUT,
        )
        if resp.status_code >= 400:
            try:
                message = resp.json().get("message", resp.text)
            except ValueError:
                message = resp.text
            if resp.status_code == 429 or resp.status_code >= 500:
                raise NotionAPIError(resp.status_code, message)  # 재시도 대상
            raise NotionClientError(resp.status_code, message)  # 즉시 중단
        return resp.json() if resp.content else {}

    # --------------------------------------------------------- DB 구조 확인
    def _resolve_parent(self) -> None:
        if self._resolved:
            return
        db = self._request("GET", f"/databases/{self.database_id}")
        sources = db.get("data_sources") or []
        if sources:
            self._data_source_id = sources[0]["id"]
            log.info("Notion data source 확인 완료 (API %s)", self.version)
        else:
            self.version = LEGACY_NOTION_VERSION
            log.info("data source 정보 없음 → 구 API(%s) 방식 사용", self.version)
        self._resolved = True

    @property
    def _query_path(self) -> str:
        self._resolve_parent()
        if self._data_source_id:
            return f"/data_sources/{self._data_source_id}/query"
        return f"/databases/{self.database_id}/query"

    @property
    def _parent(self) -> dict:
        self._resolve_parent()
        if self._data_source_id:
            return {"type": "data_source_id", "data_source_id": self._data_source_id}
        return {"type": "database_id", "database_id": self.database_id}

    # ------------------------------------------------------------- 중복 검사
    def exists(self, dedup_key: str) -> bool:
        body = {"filter": {"property": PROP_DEDUP, "rich_text": {"equals": dedup_key}}, "page_size": 1}
        data = self._request("POST", self._query_path, json=body)
        return bool(data.get("results"))

    def select_new_article(self, articles: Iterable[Article]) -> Article | None:
        """최신순 후보 중 아직 저장되지 않은 첫 기사 1건을 반환."""
        for article in articles:
            if self.exists(article.dedup_key):
                log.info("이미 저장된 기사 스킵: %s", article.title[:60])
                continue
            return article
        return None

    # ----------------------------------------------------------- 파일 업로드
    def upload_file(self, data: bytes, filename: str = "thumbnail.png", content_type: str = "image/png") -> str:
        """Notion File Upload API (single_part, 최대 20MB / 무료 플랜 5MiB)."""
        self._resolve_parent()
        created = self._request("POST", "/file_uploads", json={"filename": filename, "content_type": content_type})
        upload_id = created["id"]
        sent = self._request(
            "POST", f"/file_uploads/{upload_id}/send", files={"file": (filename, data, content_type)}
        )
        if sent.get("status") not in (None, "uploaded"):
            raise NotionAPIError(0, f"파일 업로드 상태 이상: {sent.get('status')}")
        log.info("썸네일 업로드 완료 (%.1f KB)", len(data) / 1024)
        return upload_id

    # ------------------------------------------------------------- 페이지 생성
    def build_properties(self, article: Article, summary: str, sentiment: str | None,
                         file_upload_id: str | None = None) -> dict:
        props: dict = {
            PROP_TITLE: {"title": _rich_text(article.title[:RICH_TEXT_LIMIT])},
            PROP_SUMMARY: {"rich_text": _rich_text(summary)},
            PROP_LINK: {"url": article.link},
            PROP_DEDUP: {"rich_text": _rich_text(article.dedup_key)},
        }
        if article.published_iso:
            props[PROP_PUBLISHED] = {"date": {"start": article.published_iso}}
        if sentiment in VALID_SENTIMENTS:
            props[PROP_SENTIMENT] = {"select": {"name": sentiment}}
        if file_upload_id:
            props[PROP_THUMBNAIL] = {
                "files": [{"type": "file_upload", "file_upload": {"id": file_upload_id}, "name": "thumbnail.png"}]
            }
        return props

    def create_page(self, article: Article, summary: str, sentiment: str | None,
                    file_upload_id: str | None = None) -> dict:
        body = {
            "parent": self._parent,
            "properties": self.build_properties(article, summary, sentiment, file_upload_id),
        }
        try:
            page = self._request("POST", "/pages", json=body)
        except NotionClientError as exc:
            if not file_upload_id:
                raise
            # 썸네일 첨부 때문에 실패한 경우에도 핵심 텍스트는 저장되도록 재시도
            log.warning("썸네일 포함 저장 실패(%s) → 썸네일 없이 다시 저장", exc)
            body["properties"] = self.build_properties(article, summary, sentiment, None)
            page = self._request("POST", "/pages", json=body)
        log.info("Notion 저장 완료: %s", page.get("url", page.get("id")))
        return page
