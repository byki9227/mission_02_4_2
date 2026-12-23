"""Firebase Admin SDK writer: Cloud Firestore articles sync & WebP thumbnail storage."""
from __future__ import annotations

import io
import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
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
DEFAULT_RETENTION_DAYS = 180
DEFAULT_FREE_LIMIT_MB = 1024.0        # Firebase Spark (Free) Firestore 1 GiB storage limit
DEFAULT_CLEANUP_THRESHOLD_PCT = 80.0  # Trigger oldest-first cleanup above 80% usage
INDEX_OVERHEAD_BYTES = 256            # Conservative Firestore per-document metadata + index overhead


def estimate_document_bytes(doc_id: str, data: dict) -> int:
    """Estimate Firestore storage size (bytes) including document name, fields, and index overhead."""
    def _default(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return str(obj)

    payload_bytes = len(json.dumps(data or {}, ensure_ascii=False, default=_default).encode("utf-8"))
    name_bytes = len(COLLECTION_ARTICLES) + 1 + len(doc_id) + 1 + 16
    return name_bytes + payload_bytes + INDEX_OVERHEAD_BYTES


def _to_utc_datetime(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if hasattr(value, "to_datetime"):
        dt = value.to_datetime()
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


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
        retention_days: int | None = None,
    ) -> dict:
        now_utc = datetime.now(timezone.utc)
        if server_timestamp is None:
            try:
                from firebase_admin import firestore as fb_firestore

                server_timestamp = fb_firestore.SERVER_TIMESTAMP
            except Exception:
                server_timestamp = now_utc

        days = retention_days if retention_days is not None else int(
            os.getenv("RETENTION_DAYS", str(DEFAULT_RETENTION_DAYS))
        )
        published_at = article.published or now_utc
        return {
            "dedup_key": article.dedup_key,
            "title": article.title,
            "summary_lines": extract_summary_lines(result.summary),
            "summary_text": result.summary,
            "source_name": normalize_source_name(article.source, article.link),
            "source_url": article.link,
            "published_at": published_at,
            "created_at": server_timestamp,
            "expires_at": now_utc + timedelta(days=days),
            "sentiment": result.sentiment,
            "matched_keywords": list(keywords),
            "thumbnail_url": thumbnail_url,
            "ai_model": result.model or "",
        }

    def _delete_thumbnail_asset(self, dedup_key: str, thumbnail_url: str | None) -> None:
        """Delete associated local static WebP or Firebase Storage blob when purging an article."""
        if not thumbnail_url:
            return
        if thumbnail_url.startswith("/thumbnails/"):
            target = self.static_dir / f"{dedup_key}.webp"
            try:
                if target.is_file():
                    target.unlink()
                    log.info("Deleted expired static thumbnail: %s", target.name)
            except OSError as exc:
                log.warning("Failed to delete static thumbnail %s: %s", target.name, exc)
        elif self._bucket is not None and "firebasestorage.googleapis.com" in thumbnail_url:
            try:
                blob = self._bucket.blob(f"thumbnails/{dedup_key}.webp")
                if blob.exists():
                    blob.delete()
                    log.info("Deleted expired Storage thumbnail: thumbnails/%s.webp", dedup_key)
            except Exception as exc:
                log.warning("Failed to delete Storage thumbnail for %s: %s", dedup_key[:12], exc)

    @retry()
    def enforce_retention_and_quota(
        self,
        retention_days: int | None = None,
        free_limit_mb: float | None = None,
        threshold_pct: float | None = None,
        now: datetime | None = None,
    ) -> dict:
        """Enforce 180-day TTL and Firebase Spark 80% storage cap by deleting oldest docs first.

        1. Delete any article whose saved timestamp (`created_at`, fallback `published_at`) is
           older than `retention_days` (default 180 days), in oldest-first order.
        2. Estimate remaining Firestore storage usage; if it exceeds `threshold_pct` (default 80%)
           of `free_limit_mb` (default 1024 MB), sequentially delete oldest articles by `created_at`
           until usage drops below the 80% threshold.
        """
        days = retention_days if retention_days is not None else int(
            os.getenv("RETENTION_DAYS", str(DEFAULT_RETENTION_DAYS))
        )
        limit_mb = free_limit_mb if free_limit_mb is not None else float(
            os.getenv("FIRESTORE_FREE_LIMIT_MB", str(DEFAULT_FREE_LIMIT_MB))
        )
        pct = threshold_pct if threshold_pct is not None else float(
            os.getenv("FIRESTORE_CLEANUP_THRESHOLD_PCT", str(DEFAULT_CLEANUP_THRESHOLD_PCT))
        )

        now_utc = now or datetime.now(timezone.utc)
        cutoff = now_utc - timedelta(days=days)
        limit_bytes = int(limit_mb * 1024 * 1024)
        threshold_bytes = int(limit_bytes * (pct / 100.0))

        # Stream all articles and sort chronologically by saved timestamp (created_at, fallback published_at)
        docs_info: list[tuple[datetime, str, dict, int, object]] = []
        for snap in self._db.collection(COLLECTION_ARTICLES).stream():
            data = snap.to_dict() or {}
            saved_at = (
                _to_utc_datetime(data.get("created_at"))
                or _to_utc_datetime(data.get("published_at"))
                or datetime.min.replace(tzinfo=timezone.utc)
            )
            size_bytes = estimate_document_bytes(snap.id, data)
            docs_info.append((saved_at, snap.id, data, size_bytes, snap.reference))

        docs_info.sort(key=lambda item: item[0])  # Oldest saved_at first

        expired_deleted = 0
        quota_deleted = 0
        remaining: list[tuple[datetime, str, dict, int, object]] = []

        # Phase 1: Delete articles older than retention_days (180 days) sequentially
        for item in docs_info:
            saved_at, doc_id, data, size_bytes, doc_ref = item
            if saved_at < cutoff:
                doc_ref.delete()
                self._delete_thumbnail_asset(doc_id, data.get("thumbnail_url"))
                expired_deleted += 1
                log.info("Purged expired article (>%dd, saved=%s): %s", days, saved_at.isoformat(), doc_id[:12])
            else:
                remaining.append(item)

        # Phase 2: If estimated storage exceeds 80% of free limit, sequentially delete oldest saved articles
        total_bytes = sum(item[3] for item in remaining)
        idx = 0
        while total_bytes > threshold_bytes and idx < len(remaining):
            saved_at, doc_id, data, size_bytes, doc_ref = remaining[idx]
            doc_ref.delete()
            self._delete_thumbnail_asset(doc_id, data.get("thumbnail_url"))
            total_bytes -= size_bytes
            quota_deleted += 1
            idx += 1
            log.warning(
                "Storage >%.0f%% cap → purged oldest article (saved=%s): %s",
                pct, saved_at.isoformat(), doc_id[:12],
            )

        remaining_count = len(remaining) - idx
        usage_pct = (total_bytes / limit_bytes * 100.0) if limit_bytes > 0 else 0.0
        summary = {
            "expired_deleted": expired_deleted,
            "quota_deleted": quota_deleted,
            "remaining_docs": remaining_count,
            "estimated_mb": round(total_bytes / (1024 * 1024), 4),
            "usage_pct": round(usage_pct, 4),
        }
        log.info(
            "Firestore retention/quota check: expired_deleted=%d, quota_deleted=%d, "
            "remaining=%d docs, est_storage=%.4f MB / %.0f MB (%.4f%%)",
            expired_deleted, quota_deleted, remaining_count,
            summary["estimated_mb"], limit_mb, summary["usage_pct"],
        )
        return summary

    def verify_crud_and_ttl(self) -> bool:
        """Live smoke test: write an expired probe doc, read it back, purge via 180d TTL, confirm gone."""
        probe_id = "ttl-verify-probe-temp"
        doc_ref = self._db.collection(COLLECTION_ARTICLES).document(probe_id)
        expired_time = datetime.now(timezone.utc) - timedelta(days=DEFAULT_RETENTION_DAYS + 1)
        doc_ref.set({
            "dedup_key": probe_id,
            "title": "[ Probe ] Firestore TTL Delete Verification",
            "summary_lines": ["probe"],
            "summary_text": "- probe",
            "source_name": "GeekNews",
            "source_url": "https://example.com/probe",
            "published_at": expired_time,
            "created_at": expired_time,
            "expires_at": datetime.now(timezone.utc) - timedelta(days=1),
            "sentiment": "중립",
            "matched_keywords": ["AI"],
            "thumbnail_url": None,
            "ai_model": "probe",
        })
        snap = doc_ref.get()
        if not snap.exists:
            raise RuntimeError("Firestore CRUD verify failed: probe doc not readable after write.")
        log.info("Firestore CRUD verify [1/3]: probe write & read OK (%s)", probe_id)

        stats = self.enforce_retention_and_quota()
        after = doc_ref.get()
        if after.exists or stats["expired_deleted"] < 1:
            doc_ref.delete()
            raise RuntimeError("Firestore CRUD verify failed: expired probe doc was not auto-deleted.")
        log.info("Firestore CRUD verify [2/3]: 180-day auto-delete confirmed (expired_deleted=%d)", stats["expired_deleted"])
        log.info("Firestore CRUD verify [3/3]: post-delete check exists=False OK")
        return True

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
