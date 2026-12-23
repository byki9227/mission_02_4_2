"""Gemini 연동: 6개 모델 순차 폴백으로 3줄 요약 + 감성 태그 + 이미지 프롬프트, 그리고 썸네일 생성."""
from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Literal, Sequence

from pydantic import BaseModel, Field

from .rss_fetcher import Article
from .utils import RetryExhaustedError, mask_secrets, retry

log = logging.getLogger("ai")

# 사용 가능 확인된 Gemini 6개 모델 (1순위 = 이전 단계 성공 모델)
DEFAULT_TEXT_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",  # 1순위(기본): 이전 단계 성공 모델, 빠르고 경량
    "gemini-3.1-flash-lite",  # 2순위: 실시간 프로브 200 OK 확인
    "gemini-3.6-flash",       # 3순위: 실시간 프로브 200 OK 확인
    "gemini-3.5-flash",       # 4순위: 3.5 세대 표준 Flash
    "gemini-3.7-flash",       # 5순위: 3.7 세대 Flash
    "gemini-4-hydrogen",      # 6순위: 실시간 프로브 200 OK 확인 (4세대 백업)
)
DEFAULT_TEXT_MODEL = DEFAULT_TEXT_MODELS[0]
DEFAULT_IMAGE_MODEL = "gemini-3.1-flash-lite-image"
VALID_SENTIMENTS = ("긍정", "부정", "중립")
MAX_SUMMARY_LINES = 3
MAX_INPUT_CHARS = 4000
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # Notion 무료 플랜 파일당 5MiB
REQUEST_TIMEOUT_MS = 30_000  # 모델 응답 지연 시 빠르게 다음 모델로 전환하기 위한 타임아웃


class SummarySchema(BaseModel):
    """Gemini Structured Output 스키마."""

    summary: list[str] = Field(description="한국어 요약 문장 정확히 3개 (각 문장은 한 줄, 불릿 기호 제외)")
    sentiment: Literal["긍정", "부정", "중립"] = Field(description="기사 논조의 감성")
    image_prompt: str = Field(description="썸네일용 영문 이미지 프롬프트 1문장 (텍스트/글자 없음)")


@dataclass
class SummaryResult:
    summary: str  # "- 줄1\n- 줄2\n- 줄3"
    sentiment: str
    image_prompt: str
    model: str = ""


def _dedupe_models(models: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for m in models:
        name = (m or "").strip()
        if name and name not in seen:
            seen.add(name)
            ordered.append(name)
    return ordered


def resolve_text_models(
    text_model: str | None = None,
    text_models: Sequence[str] | None = None,
) -> list[str]:
    """호출 순서대로 중복 제거된 텍스트 모델 목록을 구성한다."""
    if text_models is not None:
        resolved = _dedupe_models(text_models)
        if resolved:
            return resolved

    env_list = os.getenv("GEMINI_TEXT_MODELS", "").strip()
    if env_list and not text_model:
        resolved = _dedupe_models(env_list.split(","))
        if resolved:
            return resolved

    primary = (text_model or os.getenv("GEMINI_TEXT_MODEL") or "").strip()
    if primary:
        return _dedupe_models([primary, *DEFAULT_TEXT_MODELS])
    return list(DEFAULT_TEXT_MODELS)


def build_prompt(article: Article) -> str:
    body = (article.summary or "")[:MAX_INPUT_CHARS]
    return (
        "너는 IT 뉴스 에디터다. 아래 RSS 기사 정보만 근거로 작업하라. 추측으로 사실을 추가하지 마라.\n\n"
        f"[제목]\n{article.title}\n\n[본문 발췌]\n{body or '(본문 없음: 제목만 근거로 요약)'}\n\n"
        "[작업]\n"
        "1) summary: 한국어 요약 문장을 정확히 3개 작성 (각 60자 이내, 머리말/불릿 기호 없이 문장만)\n"
        "2) sentiment: 기사 논조를 '긍정', '부정', '중립' 중 하나로 분류\n"
        "3) image_prompt: 기사 주제를 표현하는 영문 이미지 프롬프트 1문장. "
        "clean, modern tech illustration, flat vector style, no text, no letters, no logos"
    )


def parse_summary_response(raw: str | dict, model: str = "") -> SummaryResult:
    """모델 응답(JSON)을 검증·정규화한다. 요약은 항상 '- '로 시작하는 최대 3줄."""
    data = json.loads(raw) if isinstance(raw, str) else dict(raw)

    summary = data.get("summary", "")
    if isinstance(summary, str):
        lines = summary.splitlines()
    else:
        lines = [str(x) for x in summary]

    cleaned: list[str] = []
    for line in lines:
        text = re.sub(r"^\s*(?:[-*•·]|\d+[.)])\s*", "", line).strip()
        if text:
            cleaned.append(f"- {text}")
    if not cleaned:
        raise ValueError("요약문이 비어 있습니다.")
    if len(cleaned) > MAX_SUMMARY_LINES:
        log.warning("요약이 %d줄 → 3줄로 자름", len(cleaned))
        cleaned = cleaned[:MAX_SUMMARY_LINES]

    sentiment = str(data.get("sentiment", "")).strip()
    if sentiment not in VALID_SENTIMENTS:
        log.warning("알 수 없는 감성 태그(%r) → '중립'으로 대체", sentiment)
        sentiment = "중립"

    image_prompt = str(data.get("image_prompt", "")).strip() or "abstract technology concept illustration, no text"
    return SummaryResult(summary="\n".join(cleaned), sentiment=sentiment, image_prompt=image_prompt, model=model)


class AIService:
    def __init__(
        self,
        api_key: str,
        text_model: str | None = None,
        image_model: str | None = None,
        client=None,
        text_models: Sequence[str] | None = None,
    ):
        if client is None:
            if not api_key:
                raise ValueError("GEMINI_API_KEY 가 비어 있습니다.")
            from google import genai

            client = genai.Client(api_key=api_key, http_options={"timeout": REQUEST_TIMEOUT_MS})
        self.client = client
        self.text_models = resolve_text_models(text_model=text_model, text_models=text_models)
        self.text_model = self.text_models[0]
        self.image_model = image_model or os.getenv("GEMINI_IMAGE_MODEL") or DEFAULT_IMAGE_MODEL
        self.last_used_model: str | None = None

    def _call_summary_model(self, model_name: str, prompt: str) -> SummaryResult:
        from google.genai import types

        response = self.client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SummarySchema,
                temperature=0.3,
            ),
        )
        text = getattr(response, "text", None)
        if not text:
            raise ValueError("Gemini 응답이 비어 있습니다.")
        return parse_summary_response(text, model=model_name)

    def summarize(self, article: Article) -> SummaryResult:
        """우선순위 모델 목록을 순차 호출한다.

        - 정상 시 기본 모델(1순위) 1회 호출로 요약/감성/이미지 프롬프트를 동시에 얻는다.
        - 모델이 막히거나 오류가 나면 대기 없이 즉시 다음 모델로 넘어간다.
        - 모든 모델이 실패하면 RetryExhaustedError 를 발생시켜 안전 종료한다.
        """
        prompt = build_prompt(article)
        total = len(self.text_models)
        last_error: BaseException | None = None

        for idx, model_name in enumerate(self.text_models, start=1):
            log.info("요약 요청 (%d/%d, model=%s): %s", idx, total, model_name, article.title[:60])
            try:
                result = self._call_summary_model(model_name, prompt)
                self.last_used_model = model_name
                log.info("요약 완료 (model=%s, 감성=%s)", model_name, result.sentiment)
                return result
            except Exception as exc:
                last_error = exc
                err_preview = mask_secrets(str(exc)).splitlines()[0][:200] if str(exc) else ""
                if idx < total:
                    next_model = self.text_models[idx]
                    log.warning(
                        "모델 실패 (%d/%d, model=%s): %s: %s → 즉시 다음 모델(%s)로 전환",
                        idx, total, model_name, type(exc).__name__, err_preview, next_model,
                    )
                else:
                    log.error(
                        "마지막 모델까지 실패 (%d/%d, model=%s): %s: %s",
                        idx, total, model_name, type(exc).__name__, err_preview,
                    )

        assert last_error is not None
        raise RetryExhaustedError("summarize", total, last_error)

    @retry()
    def generate_thumbnail(self, image_prompt: str) -> bytes:
        """1K 썸네일 PNG 1장 생성. 실패 시 RetryExhaustedError."""
        from google.genai import types

        log.info("썸네일 생성 요청 (model=%s)", self.image_model)
        response = self.client.models.generate_content(
            model=self.image_model,
            contents=f"Create a news thumbnail image. {image_prompt}",
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="16:9", image_size="1K"),
            ),
        )
        for candidate in getattr(response, "candidates", None) or []:
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", None) or []:
                inline = getattr(part, "inline_data", None)
                if inline is not None and getattr(inline, "data", None):
                    data = inline.data
                    if len(data) > MAX_IMAGE_BYTES:
                        raise ValueError(f"이미지 용량 초과: {len(data)} bytes")
                    log.info("썸네일 생성 완료 (%.1f KB)", len(data) / 1024)
                    return data
        raise ValueError("이미지 데이터가 응답에 없습니다.")
