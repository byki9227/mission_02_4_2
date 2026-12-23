"""공통 유틸리티: 로깅(민감정보 마스킹), 재시도 데코레이터, 예외 타입."""
from __future__ import annotations

import functools
import logging
import os
import re
import sys
import time
from typing import Callable, Iterable, Type, TypeVar

T = TypeVar("T")

# 과제 규칙: 재시도는 최대 2회 (= 총 최대 3회 시도)
MAX_RETRIES = 2

SENSITIVE_ENV_KEYS = ("GEMINI_API_KEY", "NOTION_API_KEY")
_TOKEN_PATTERNS = [
    re.compile(r"ntn_[A-Za-z0-9]{10,}"),          # Notion 신규 토큰
    re.compile(r"secret_[A-Za-z0-9]{10,}"),       # Notion 구 토큰
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),       # Google API Key
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{10,}"),
    re.compile(r"(?i)(key=)[A-Za-z0-9._\-]{10,}"),
]


class NonRetryableError(Exception):
    """재시도해도 결과가 바뀌지 않는 오류(예: 잘못된 요청 형식)."""


class RetryExhaustedError(Exception):
    """재시도 상한을 넘겨 최종 실패한 경우."""

    def __init__(self, func_name: str, attempts: int, last_error: BaseException):
        self.func_name = func_name
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(
            f"{func_name} 실패: 총 {attempts}회 시도 후 중단 "
            f"(마지막 오류: {type(last_error).__name__}: {mask_secrets(str(last_error))})"
        )


def mask_secrets(text: str) -> str:
    """문자열 안의 API 키/토큰을 마스킹한다."""
    if not text:
        return text
    for env_key in SENSITIVE_ENV_KEYS:
        value = os.getenv(env_key)
        if value and len(value) >= 6:
            text = text.replace(value, f"{value[:4]}****")
    for pattern in _TOKEN_PATTERNS:
        if pattern.groups:
            text = pattern.sub(lambda m: f"{m.group(1)}****", text)
        else:
            text = pattern.sub(lambda m: f"{m.group(0)[:4]}****", text)
    return text


class SecretMaskingFilter(logging.Filter):
    """모든 로그 레코드에서 민감정보를 제거하는 필터."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # pragma: no cover - 포맷 오류 방어
            return True
        record.msg = mask_secrets(message)
        record.args = ()
        return True


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """구조화된 콘솔 로그를 설정한다."""
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)-14s | %(message)s", "%Y-%m-%d %H:%M:%S")
    )
    handler.addFilter(SecretMaskingFilter())
    root.addHandler(handler)

    # 외부 라이브러리의 장황한 로그(요청 URL에 키가 포함될 수 있음)는 줄인다.
    for noisy in ("urllib3", "httpx", "httpx2", "httpcore", "google_genai", "google.genai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    return logging.getLogger("news")


def retry(
    max_retries: int = MAX_RETRIES,
    base_delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Iterable[Type[BaseException]] = (Exception,),
    sleep: Callable[[float], None] | None = None,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """지수 백오프 재시도 데코레이터.

    - 최초 1회 + 재시도 최대 `max_retries`회 (기본 2회 → 총 3회 시도)
    - `NonRetryableError`는 즉시 중단
    - 상한 초과 시 `RetryExhaustedError`를 던져 호출 측에서 안전하게 종료하도록 한다.
    """
    exceptions = tuple(exceptions)

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        log = logging.getLogger("retry")

        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            sleeper = sleep or time.sleep
            total_attempts = max_retries + 1
            last_error: BaseException | None = None
            for attempt in range(1, total_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except NonRetryableError:
                    raise
                except exceptions as exc:  # type: ignore[misc]
                    last_error = exc
                    if attempt >= total_attempts:
                        break
                    delay = base_delay * (backoff ** (attempt - 1))
                    log.warning(
                        "%s 오류 (시도 %d/%d): %s: %s → %.1f초 후 재시도 (%d/%d)",
                        func.__name__, attempt, total_attempts, type(exc).__name__,
                        mask_secrets(str(exc))[:300], delay, attempt, max_retries,
                    )
                    sleeper(delay)
            assert last_error is not None
            log.error("%s 재시도 상한(%d회) 초과 → 중단", func.__name__, max_retries)
            raise RetryExhaustedError(func.__name__, total_attempts, last_error)

        return wrapper

    return decorator
