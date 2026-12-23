"""Firebase Admin SDK writer: Cloud Firestore articles sync & WebP thumbnail storage."""
from __future__ import annotations

import io
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import quote
from uuid import uuid4

from .ai_service import SummaryResult
from .rss_fetcher import Article
from .utils import retry

log = logging.getLogger("firebase")

COLLECTION_ARTICLES = "articles"
DEFAULT_THUMBNAIL_MODE = "repo_static"
MAX_WEBP_WIDTH = 1200
WEBP_QUALITY = 80


def normalize_source_name(raw_source: str, link: str = "") -> str:
    """Normalize feed title or URL into canonical display source names."""
    combined = f"{raw_source} {link}".lower()
    if "geeknews" in combined or "hada.io" in combined:
        return "GeekNews"
    if "techcrunch" in combined:
        return "TechCrunch AI"
    return (raw_source or "Unknown").strip()


def extract_summary_lines(summary_text: str) -> list[str]:
    """Convert '- line1\\n- line2\\n- line3' into clean plain bullet strings."""
    lines: list[str] = []
    for raw in (summary_text or "").splitlines():
        cleaned = re.sub(r"^\s*(?:[-*•·]|\d+[.)])\s*", "", raw).strip()
        if cleaned:
            lines.append(cleaned)
    return lines[:3]


def compress_to_webp(image_bytes: bytes, max_width: int = MAX_WEBP_WIDTH, quality: int = WEBP_QUALITY) -> bytes:
    """Resize (max width 1200px) and compress image bytes into WebP."""
    from PIL import Image

    with Image.open(io.BytesIO(image_bytes)) as img:
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        if img.width > max_width:
            ratio = max_width / float(img.width)
            new_height = max(1, int(img.height * ratio))
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="WEBP", quality=quality, method=6)
        data = buf.getvalue()
        log.info("Compressed thumbnail to WebP (%.1f KB -> %.1f KB)", len(image_bytes) / 1024, len(data) / 1024)
        return data


def _load_service_account(raw_or_path: str) -> dict:
    raw = (raw_or_path or "").strip()
    if not raw:
        raise ValueError("FIREBASE_SERVICE_ACCOUNT_JSON is empty.")
    if raw.startswith("{"):
        return json.loads(raw)
    path = Path(raw)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    raise ValueError("FIREBASE_SERVICE_ACCOUNT_JSON must be valid JSON or an existing file path.")


class FirebaseService:
    """Handles Firestore article deduplication, document writes, and thumbnail storage."""

    def __init__(
        self,
        service_account_json: str | None = None,
        storage_bucket: str | None = None,
        thumbnail_mode: str | None = None,
        static_dir: Path | None = None,
        database_id: str | None = None,
        db=None,
        bucket=None,
    ):
        self.thumbnail_mode = (
            thumbnail_mode or os.getenv("THUMBNAIL_STORAGE_MODE") or DEFAULT_THUMBNAIL_MODE
        ).strip().lower()
        self.storage_bucket_name = (storage_bucket or os.getenv("FIREBASE_STORAGE_BUCKET") or "").strip()
        self.database_id = (database_id or os.getenv("FIREBASE_DATABASE_ID") or "(default)").strip()
        root = Path(__file__).resolve().parent.parent
        self.static_dir = static_dir or (root / "web" / "public" / "thumbnails")
        self._db = db
        self._bucket = bucket

        if self._db is None:
            import firebase_admin
            from firebase_admin import credentials, firestore

            sa_info = _load_service_account(
                service_account_json or os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "")
            )
            options = {"storageBucket": self.storage_bucket_name} if self.storage_bucket_name else None
            app_name = "daily-news-firebase"
            try:
                app = firebase_admin.get_app(app_name)
            except ValueError:
                cred = credentials.Certificate(sa_info)
                app = firebase_admin.initialize_app(cred, options=options, name=app_name)

            self._db = firestore.client(app=app, database_id=self.database_id)
            log.info("Connected to Firestore database: %s", self.database_id)
            if self.thumbnail_mode == "firebase_storage" and self.storage_bucket_name and self._bucket is None:
                from firebase_admin import storage

                self._bucket = storage.bucket(name=self.storage_bucket_name, app=app)

    @retry()
    def exists(self, dedup_key: str) -> bool:
        doc = self._db.collection(COLLECTION_ARTICLES).document(dedup_key).get()
        return bool(doc.exists)

    def select_new_article(self, articles: Iterable[Article]) -> Article | None:
        """Return the newest article not yet stored in Firestore."""
        for article in articles:
            if self.exists(article.dedup_key):
                log.info("Article already exists in Firestore, skipping: %s", article.title[:60])
                continue
            return article
        return None

    def store_thumbnail(self, image_bytes: bytes, dedup_key: str) -> str:
        """Compress image to WebP and store via configured THUMBNAIL_STORAGE_MODE."""
        webp_bytes = compress_to_webp(image_bytes)
        if self.thumbnail_mode == "firebase_storage":
            return self._upload_to_storage(webp_bytes, dedup_key)
        return self._save_to_repo_static(webp_bytes, dedup_key)

    @retry()
    def _upload_to_storage(self, webp_bytes: bytes, dedup_key: str) -> str:
        if self._bucket is None:
            raise ValueError("FIREBASE_STORAGE_BUCKET is required when THUMBNAIL_STORAGE_MODE=firebase_storage.")
        blob_path = f"thumbnails/{dedup_key}.webp"
        blob = self._bucket.blob(blob_path)
        token = str(uuid4())
        blob.metadata = {"firebaseStorageDownloadTokens": token}
        blob.upload_from_string(webp_bytes, content_type="image/webp")
        encoded_path = quote(blob_path, safe="")
        url = (
            f"https://firebasestorage.googleapis.com/v0/b/{self._bucket.name}/o/"
            f"{encoded_path}?alt=media&token={token}"
        )
        log.info("Uploaded WebP thumbnail to Firebase Storage: %s", blob_path)
        return url

    def _save_to_repo_static(self, webp_bytes: bytes, dedup_key: str) -> str:
        self.static_dir.mkdir(parents=True, exist_ok=True)
        target = self.static_dir / f"{dedup_key}.webp"
        target.write_bytes(webp_bytes)
        rel_url = f"/thumbnails/{dedup_key}.webp"
        log.info("Saved static WebP thumbnail: %s", target)
        return rel_url

    def build_document(
        self,
        article: Article,
        result: SummaryResult,
        keywords: list[str],
        thumbnail_url: str | None = None,
        server_timestamp=None,
    ) -> dict:
        if server_timestamp is None:
            try:
                from firebase_admin import firestore as fb_firestore

                server_timestamp = fb_firestore.SERVER_TIMESTAMP
            except Exception:
                server_timestamp = datetime.now(timezone.utc)

        published_at = article.published or datetime.now(timezone.utc)
        return {
            "dedup_key": article.dedup_key,
            "title": article.title,
            "summary_lines": extract_summary_lines(result.summary),
            "summary_text": result.summary,
            "source_name": normalize_source_name(article.source, article.link),
            "source_url": article.link,
            "published_at": published_at,
            "created_at": server_timestamp,
            "sentiment": result.sentiment,
            "matched_keywords": list(keywords),
            "thumbnail_url": thumbnail_url,
            "ai_model": result.model or "",
        }

    @retry()
    def save_article(
        self,
        article: Article,
        result: SummaryResult,
        keywords: list[str],
        thumbnail_url: str | None = None,
    ) -> str:
        """Write article document using dedup_key as deterministic Firestore document ID."""
        doc_ref = self._db.collection(COLLECTION_ARTICLES).document(article.dedup_key)
        payload = self.build_document(article, result, keywords, thumbnail_url=thumbnail_url)
        doc_ref.set(payload)
        log.info("Saved article to Firestore: %s/%s", COLLECTION_ARTICLES, article.dedup_key[:12])
        return article.dedup_key
