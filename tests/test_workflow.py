"""pytest 단위 테스트 (네트워크/실제 API 호출 없음)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from src.ai_service import AIService, DEFAULT_TEXT_MODELS, SummaryResult, parse_summary_response
from src.firebase_service import (
    FirebaseService,
    compress_to_webp,
    extract_summary_lines,
    normalize_source_name,
)
from src.notion_service import NotionService
from src.rss_fetcher import Article, extract_rss_image_url, filter_and_sort, make_dedup_key, matches_topic
from src.thumbnail_art import detect_visual_theme, generate_procedural_thumbnail
from src.utils import RetryExhaustedError, mask_secrets, retry

FAKE_DB_ID = "a1b2c3d4e5f60718293a4b5c6d7e8f90"


def make_article(title: str, link: str, guid: str | None = None, hour: int = 0, summary: str = "") -> Article:
    return Article(
        title=title, link=link, summary=summary,
        published=datetime(2026, 12, 22, hour, tzinfo=timezone.utc),
        guid=guid, source="test", dedup_key=make_dedup_key(guid, link),
    )


# 1. 영문 단어 경계 정규식 -----------------------------------------------------
class TestKeywordFilter:
    @pytest.mark.parametrize("text", [
        "New AI chip announced",
        "ai startups raise funding",
        "OpenAI releases a new model",
        "Gemini 3 vs Claude benchmark",
        "AI가 바꾸는 개발 문화",          # 한글 조사가 붙어도 매칭
        "LLM을 활용한 RAG 파이프라인",
        "생성형 인공지능 에이전트 동향",
    ])
    def test_matches(self, text):
        assert matches_topic(text)

    @pytest.mark.parametrize("text", [
        "Check your email inbox",
        "The bill was paid yesterday",
        "Said the maintainer",
        "Rust 1.90 released with faster compile times",
        "",
    ])
    def test_not_matches(self, text):
        assert not matches_topic(text)

    def test_filter_and_sort_latest_first(self):
        items = [
            make_article("Old AI news", "https://e.com/1", hour=1),
            make_article("Paid email tips", "https://e.com/2", hour=5),  # 필터 탈락
            make_article("New LLM news", "https://e.com/3", hour=9),
        ]
        result = filter_and_sort(items)
        assert [a.link for a in result] == ["https://e.com/3", "https://e.com/1"]


# 2. 중복 방지 키 + 저장된 기사 스킵 ---------------------------------------------
class TestDedup:
    def test_key_prefers_guid_and_is_sha256(self):
        k1 = make_dedup_key("guid-123", "https://e.com/a")
        k2 = make_dedup_key("guid-123", "https://e.com/b")
        k3 = make_dedup_key(None, "https://e.com/a")
        assert k1 == k2 and k1 != k3
        assert len(k1) == 64 and all(c in "0123456789abcdef" for c in k1)

    def test_key_requires_guid_or_link(self):
        with pytest.raises(ValueError):
            make_dedup_key(None, "")

    def test_skips_already_saved_article(self):
        saved = make_article("Saved AI article", "https://e.com/saved", hour=10)
        fresh = make_article("Fresh AI article", "https://e.com/fresh", hour=8)

        service = NotionService("ntn_fake_token_1234567890", FAKE_DB_ID, session=MagicMock())
        service.exists = MagicMock(side_effect=lambda key: key == saved.dedup_key)

        assert service.select_new_article([saved, fresh]) is fresh
        assert service.exists.call_count == 2

    def test_returns_none_when_all_saved(self):
        a = make_article("AI 1", "https://e.com/1")
        service = NotionService("ntn_fake_token_1234567890", FAKE_DB_ID, session=MagicMock())
        service.exists = MagicMock(return_value=True)
        assert service.select_new_article([a]) is None

    def test_exists_queries_dedup_property(self):
        session = MagicMock()
        db_resp = MagicMock(status_code=200, content=b"x")
        db_resp.json.return_value = {"data_sources": [{"id": "ds-1"}]}
        q_resp = MagicMock(status_code=200, content=b"x")
        q_resp.json.return_value = {"results": [{"id": "page"}]}
        session.request.side_effect = [db_resp, q_resp]

        service = NotionService("ntn_fake_token_1234567890", FAKE_DB_ID, session=session)
        assert service.exists("abc") is True
        method, url = session.request.call_args.args
        assert url.endswith("/data_sources/ds-1/query")
        assert session.request.call_args.kwargs["json"]["filter"] == {
            "property": "중복방지키", "rich_text": {"equals": "abc"}
        }


# 3. 재시도는 최대 2회까지만 -----------------------------------------------------
class TestRetry:
    def test_retries_exactly_twice_then_stops(self):
        calls, sleeps = [], []

        @retry(max_retries=2, base_delay=1, sleep=sleeps.append)
        def always_fail():
            calls.append(1)
            raise ConnectionError("temporary")

        with pytest.raises(RetryExhaustedError) as info:
            always_fail()
        assert len(calls) == 3            # 최초 1회 + 재시도 2회
        assert sleeps == [1, 2]           # 지수 백오프
        assert info.value.attempts == 3

    def test_succeeds_on_retry(self):
        calls = []

        @retry(sleep=lambda _: None)
        def flaky():
            calls.append(1)
            if len(calls) < 2:
                raise TimeoutError("once")
            return "ok"

        assert flaky() == "ok" and len(calls) == 2

    def test_gemini_fallback_switches_immediately_on_error(self):
        ok_resp = MagicMock()
        ok_resp.text = json.dumps({"summary": ["a", "b", "c"], "sentiment": "긍정", "image_prompt": "p"})
        client = MagicMock()
        client.models.generate_content.side_effect = [
            RuntimeError("503 UNAVAILABLE"),
            RuntimeError("504 DEADLINE_EXCEEDED"),
            ok_resp,
        ]
        ai = AIService("unused", client=client)

        assert len(ai.text_models) == 6
        assert ai.text_models[0] == "gemini-3.5-flash-lite"

        result = ai.summarize(make_article("AI news", "https://e.com/x"))
        called_models = [c.kwargs["model"] for c in client.models.generate_content.call_args_list]
        assert called_models == list(DEFAULT_TEXT_MODELS[:3])
        assert result.model == DEFAULT_TEXT_MODELS[2]
        assert ai.last_used_model == DEFAULT_TEXT_MODELS[2]

    def test_gemini_all_models_fail_stops_cleanly(self):
        client = MagicMock()
        client.models.generate_content.side_effect = RuntimeError("401 API key not valid")
        ai = AIService("unused", client=client)

        with pytest.raises(RetryExhaustedError) as info:
            ai.summarize(make_article("AI news", "https://e.com/x"))
        called_models = [c.kwargs["model"] for c in client.models.generate_content.call_args_list]
        assert called_models == list(DEFAULT_TEXT_MODELS)
        assert info.value.attempts == 6

    def test_thumbnail_failure_limited_to_two_retries(self, monkeypatch):
        monkeypatch.setattr("time.sleep", lambda _: None)
        client = MagicMock()
        client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
        ai = AIService("unused", client=client)

        with pytest.raises(RetryExhaustedError):
            ai.generate_thumbnail("tech illustration")
        assert client.models.generate_content.call_count == 3

    def test_secrets_are_masked(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyTESTKEY1234567890abcdefgh")
        masked = mask_secrets("key AIzaSyTESTKEY1234567890abcdefgh and ntn_abcdefghijklmnop123")
        assert "TESTKEY" not in masked and "abcdefghijklmnop" not in masked


# 4. 3줄 요약 포맷 + 감성 태그 파싱 ----------------------------------------------
class TestParseSummary:
    def test_list_summary_formatted_as_three_bullets(self):
        raw = json.dumps({"summary": ["첫째 문장", "둘째 문장", "셋째 문장"], "sentiment": "긍정",
                          "image_prompt": "robot"}, ensure_ascii=False)
        r = parse_summary_response(raw)
        assert r.summary.splitlines() == ["- 첫째 문장", "- 둘째 문장", "- 셋째 문장"]
        assert r.sentiment == "긍정" and r.image_prompt == "robot"

    def test_more_than_three_lines_truncated(self):
        raw = {"summary": "- a\n- b\n\n* c\n1. d", "sentiment": "부정", "image_prompt": "x"}
        r = parse_summary_response(raw)
        lines = r.summary.splitlines()
        assert len(lines) == 3 and all(l.startswith("- ") for l in lines)
        assert lines == ["- a", "- b", "- c"]

    @pytest.mark.parametrize("value,expected", [("긍정", "긍정"), ("부정", "부정"), ("중립", "중립"),
                                                ("positive", "중립"), ("", "중립")])
    def test_sentiment_normalized(self, value, expected):
        r = parse_summary_response({"summary": ["s"], "sentiment": value, "image_prompt": "x"})
        assert r.sentiment == expected

    def test_empty_summary_raises(self):
        with pytest.raises(ValueError):
            parse_summary_response({"summary": [], "sentiment": "중립"})

    def test_summarize_calls_api_once(self):
        response = MagicMock()
        response.text = json.dumps({"summary": ["a", "b", "c"], "sentiment": "중립", "image_prompt": "p"})
        client = MagicMock()
        client.models.generate_content.return_value = response
        r = AIService("unused", client=client).summarize(make_article("AI", "https://e.com/y"))
        assert client.models.generate_content.call_count == 1
        assert r.summary.count("\n") == 2


# 5. Firebase Admin writer + WebP thumbnail compression -------------------------
class TestFirebaseService:
    def test_compress_to_webp_resizes_large_image(self):
        import io
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (1600, 900), color=(30, 80, 180)).save(buf, format="PNG")
        webp_bytes = compress_to_webp(buf.getvalue(), max_width=1200, quality=80)
        with Image.open(io.BytesIO(webp_bytes)) as out:
            assert out.format == "WEBP"
            assert out.width == 1200
            assert out.height == 675

    def test_store_thumbnail_repo_static_mode(self, tmp_path):
        import io
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (400, 225), color=(10, 20, 30)).save(buf, format="PNG")
        svc = FirebaseService(thumbnail_mode="repo_static", static_dir=tmp_path, db=MagicMock())
        url = svc.store_thumbnail(buf.getvalue(), "abc123")
        assert url == "/thumbnails/abc123.webp"
        assert (tmp_path / "abc123.webp").is_file()

    def test_save_article_uses_dedup_key_as_document_id_and_schema(self):
        db = MagicMock()
        doc_ref = MagicMock()
        db.collection.return_value.document.return_value = doc_ref
        svc = FirebaseService(db=db)

        article = make_article("AI News", "https://news.hada.io/topic?id=1", guid="g-1")
        result = SummaryResult(
            summary="- 첫째\n- 둘째\n- 셋째",
            sentiment="긍정",
            image_prompt="tech",
            model="gemini-3.5-flash-lite",
        )
        doc_id = svc.save_article(article, result, ["AI", "LLM"], thumbnail_url="/thumbnails/x.webp")

        assert doc_id == article.dedup_key
        db.collection.assert_called_with("articles")
        db.collection.return_value.document.assert_called_with(article.dedup_key)
        saved_payload = doc_ref.set.call_args.args[0]
        assert saved_payload["dedup_key"] == article.dedup_key
        assert saved_payload["summary_lines"] == ["첫째", "둘째", "셋째"]
        assert saved_payload["source_name"] == "GeekNews"
        assert saved_payload["sentiment"] == "긍정"
        assert saved_payload["matched_keywords"] == ["AI", "LLM"]
        assert saved_payload["thumbnail_url"] == "/thumbnails/x.webp"
        assert saved_payload["ai_model"] == "gemini-3.5-flash-lite"

    def test_source_name_and_summary_lines_helpers(self):
        assert normalize_source_name("GeekNews - 개발", "https://news.hada.io/1") == "GeekNews"
        assert normalize_source_name("AI News | TechCrunch", "https://techcrunch.com/1") == "TechCrunch AI"
        assert extract_summary_lines("- one\n- two\n- three\n- four") == ["one", "two", "three"]

    def test_retention_deletes_articles_older_than_180_days_in_order(self, tmp_path):
        from datetime import timedelta

        now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
        deleted_order: list[str] = []

        def make_snap(doc_id: str, days_ago: int, thumb: str | None = None):
            snap = MagicMock()
            snap.id = doc_id
            snap.to_dict.return_value = {
                "dedup_key": doc_id,
                "title": f"Article {doc_id}",
                "created_at": now - timedelta(days=days_ago),
                "thumbnail_url": thumb,
            }
            snap.reference.delete.side_effect = lambda: deleted_order.append(doc_id)
            return snap

        # Create a static thumbnail file for an expired article to verify asset cleanup too
        expired_thumb = tmp_path / "old-200.webp"
        expired_thumb.write_bytes(b"fake-webp")

        db = MagicMock()
        db.collection.return_value.stream.return_value = [
            make_snap("fresh-10", 10),
            make_snap("old-185", 185),
            make_snap("old-200", 200, "/thumbnails/old-200.webp"),
            make_snap("edge-179", 179),
        ]

        svc = FirebaseService(static_dir=tmp_path, db=db)
        stats = svc.enforce_retention_and_quota(retention_days=180, free_limit_mb=1024, threshold_pct=80, now=now)

        assert deleted_order == ["old-200", "old-185"]  # Oldest deleted first
        assert not expired_thumb.exists()               # Static thumbnail deleted too
        assert stats["expired_deleted"] == 2
        assert stats["quota_deleted"] == 0
        assert stats["remaining_docs"] == 2

    def test_quota_80_percent_cap_purges_oldest_saved_articles_sequentially(self):
        from datetime import timedelta

        now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
        deleted_order: list[str] = []
        big_body = "A" * 6000  # ~6 KB per doc

        def make_snap(doc_id: str, hours_ago: int):
            snap = MagicMock()
            snap.id = doc_id
            snap.to_dict.return_value = {
                "dedup_key": doc_id,
                "title": f"Doc {doc_id}",
                "summary_text": big_body,
                "created_at": now - timedelta(hours=hours_ago),
            }
            snap.reference.delete.side_effect = lambda: deleted_order.append(doc_id)
            return snap

        # 4 docs * ~6.3 KB = ~25.2 KB. Set free limit to 0.02 MB (~20.9 KB) -> 80% threshold = ~16.7 KB.
        # Oldest 2 docs must be deleted sequentially so remaining 2 docs (~12.6 KB) fall under 80%.
        db = MagicMock()
        db.collection.return_value.stream.return_value = [
            make_snap("newest-1h", 1),
            make_snap("oldest-40h", 40),
            make_snap("mid-10h", 10),
            make_snap("older-30h", 30),
        ]

        svc = FirebaseService(db=db)
        stats = svc.enforce_retention_and_quota(
            retention_days=180, free_limit_mb=0.02, threshold_pct=80, now=now
        )

        assert deleted_order == ["oldest-40h", "older-30h"]
        assert stats["expired_deleted"] == 0
        assert stats["quota_deleted"] == 2
        assert stats["remaining_docs"] == 2
        assert stats["usage_pct"] <= 80.0

    def test_verify_crud_and_ttl_writes_reads_and_deletes_probe(self):
        store: dict[str, dict] = {}
        db = MagicMock()

        def get_doc(doc_id: str):
            doc_ref = MagicMock()
            doc_ref.set.side_effect = lambda payload: store.__setitem__(doc_id, payload)
            doc_ref.delete.side_effect = lambda: store.pop(doc_id, None)

            def _get():
                snap = MagicMock()
                snap.id = doc_id
                snap.exists = doc_id in store
                snap.to_dict.return_value = store.get(doc_id, {})
                return snap

            doc_ref.get.side_effect = _get
            return doc_ref

        def stream_docs():
            snaps = []
            for doc_id, data in list(store.items()):
                snap = MagicMock()
                snap.id = doc_id
                snap.to_dict.return_value = data
                snap.reference.delete.side_effect = lambda d=doc_id: store.pop(d, None)
                snaps.append(snap)
            return snaps

        db.collection.return_value.document.side_effect = get_doc
        db.collection.return_value.stream.side_effect = stream_docs

        svc = FirebaseService(db=db)
        assert svc.verify_crud_and_ttl() is True
        assert "ttl-verify-probe-temp" not in store


# 6. Free-tier hybrid thumbnail pipeline (RSS media + procedural tech artwork) --
class TestHybridThumbnails:
    def test_extracts_official_rss_embedded_images_and_ignores_trackers(self):
        assert extract_rss_image_url({"media_content": [{"url": "https://cdn.example.com/news.jpg"}]}) == "https://cdn.example.com/news.jpg"
        assert extract_rss_image_url({"summary": '<p><img src="https://feeds.feedburner.com/~r/1x1.gif"/></p>'}) is None
        assert extract_rss_image_url({"summary": '<p><img src="https://cdn.example.com/cover.png"/></p>'}) == "https://cdn.example.com/cover.png"

    @pytest.mark.parametrize("title,keywords,expected", [
        ("Cloudflare 보안 감사 이슈", ["AI"], "security"),
        ("SIHo-K200 AI 가속기 칩셋", ["AI", "LLM"], "chip"),
        ("하이브리드 RAG 벡터 검색", ["RAG"], "rag"),
        ("JetBrains 차세대 코딩 에이전트 IDE", ["Claude", "에이전트"], "agent"),
        ("27B LLM 추론 최적화", ["LLM", "모델"], "neural"),
        ("인공지능 산업 전망", ["AI"], "prism"),
    ])
    def test_detect_visual_theme(self, title, keywords, expected):
        assert detect_visual_theme(title, keywords) == expected

    def test_procedural_thumbnail_renders_valid_16_9_png(self):
        import io
        from PIL import Image

        png_bytes = generate_procedural_thumbnail(
            seed_key="abc123",
            title="JetBrains 코딩 에이전트",
            keywords=["AI", "Claude", "에이전트"],
            sentiment="긍정",
        )
        with Image.open(io.BytesIO(png_bytes)) as img:
            assert img.format == "PNG"
            assert img.size == (1200, 675)
