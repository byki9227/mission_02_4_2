"""Free-tier hybrid thumbnail resolver & 2x-supersampled Pillow tech illustration generator.

Order of resolution (100% free-tier safe, no web scraping):
1. Official image URL embedded in RSS XML (media:content, media:thumbnail, enclosure, <img>).
2. Best-effort free AI image endpoint (Pollinations, validated with Pillow) when enabled.
3. Deterministic 2x-supersampled editorial tech illustration (6 keyword themes x sentiment palettes).
"""
from __future__ import annotations

import hashlib
import io
import logging
import math
import random
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageFilter

log = logging.getLogger("thumbnail")

USER_AGENT = "Mozilla/5.0 (compatible; DailyNewsBot/1.0)"
MIN_VALID_WIDTH = 240
MIN_VALID_HEIGHT = 135

# Sentiment-driven background & accent RGB palettes
PALETTES: dict[str, dict[str, tuple[int, int, int]]] = {
    "긍정": {
        "bg_top": (10, 22, 40),
        "bg_bottom": (8, 47, 56),
        "glow": (16, 185, 129),
        "primary": (52, 211, 153),
        "secondary": (56, 189, 248),
        "accent": (167, 243, 208),
    },
    "부정": {
        "bg_top": (28, 14, 36),
        "bg_bottom": (54, 16, 32),
        "glow": (244, 63, 94),
        "primary": (251, 113, 133),
        "secondary": (251, 146, 60),
        "accent": (254, 205, 211),
    },
    "중립": {
        "bg_top": (12, 18, 38),
        "bg_bottom": (26, 24, 62),
        "glow": (99, 102, 241),
        "primary": (129, 140, 248),
        "secondary": (56, 189, 248),
        "accent": (199, 210, 254),
    },
}


def detect_visual_theme(title: str, keywords: list[str]) -> str:
    """Classify article into one of 6 tech visual motifs based on title & matched keywords."""
    text = f"{title} {' '.join(keywords)}".lower()
    if any(k in text for k in ("보안", "법안", "거부권", "크롤러", "규제", "감사", "xss", "cloudflare", "security", "audit", "policy")):
        return "security"
    if any(k in text for k in ("가속기", "칩", "하드웨어", "반도체", "cpu", "gpu", "npu", "chip", "nvidia")):
        return "chip"
    if any(k in text for k in ("rag", "검색", "데이터", "벡터", "그래프", "데이터베이스", "database")):
        return "rag"
    if any(k in text for k in ("에이전트", "agent", "ide", "코딩", "claude", "mcp", "자동화", "워크플로우")):
        return "agent"
    if any(k in text for k in ("llm", "gpt", "모델", "생성형", "학습", "추론", "openai", "anthropic")):
        return "neural"
    return "prism"


def fetch_valid_image_url(url: str, timeout: int = 12) -> bytes | None:
    """Download an image URL and verify it decodes as a sufficiently large raster image."""
    if not url or not url.startswith(("http://", "https://")):
        return None
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        if resp.status_code != 200:
            return None
        content_type = (resp.headers.get("content-type") or "").lower()
        if "svg" in content_type or "html" in content_type:
            return None
        with Image.open(io.BytesIO(resp.content)) as img:
            if img.width < MIN_VALID_WIDTH or img.height < MIN_VALID_HEIGHT:
                return None
            out = io.BytesIO()
            img.convert("RGB").save(out, format="PNG")
            return out.getvalue()
    except Exception as exc:
        log.debug("Image fetch skipped (%s): %s", url[:60], exc)
        return None


def try_pollinations_image(image_prompt: str, seed_key: str) -> bytes | None:
    """Best-effort free AI illustration via Pollinations (returns None immediately on 402/429/timeout)."""
    seed = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16) % 100_000
    clean_prompt = f"{image_prompt}, modern minimalist tech vector illustration, clean dark background, no text, no watermark"
    url = (
        f"https://image.pollinations.ai/prompt/{quote(clean_prompt)}"
        f"?width=1200&height=675&nologo=true&seed={seed}"
    )
    return fetch_valid_image_url(url, timeout=12)


def generate_procedural_thumbnail(
    seed_key: str,
    title: str = "",
    keywords: list[str] | None = None,
    sentiment: str = "중립",
    width: int = 1200,
    height: int = 675,
) -> bytes:
    """Render a crisp 2x-supersampled 16:9 tech editorial illustration as PNG bytes."""
    scale = 2
    w, h = width * scale, height * scale
    pal = PALETTES.get(sentiment, PALETTES["중립"])
    theme = detect_visual_theme(title, keywords or [])
    seed_int = int(hashlib.sha256((seed_key or title or "ai").encode("utf-8")).hexdigest()[:12], 16)
    rng = random.Random(seed_int)

    # 1. Vertical gradient base (fast 1px column resize)
    grad = Image.new("RGB", (1, h))
    top_r, top_g, top_b = pal["bg_top"]
    bot_r, bot_g, bot_b = pal["bg_bottom"]
    grad_pixels = [
        (
            int(top_r + (bot_r - top_r) * (y / h)),
            int(top_g + (bot_g - top_g) * (y / h)),
            int(top_b + (bot_b - top_b) * (y / h)),
        )
        for y in range(h)
    ]
    grad.putdata(grad_pixels)
    base = grad.resize((w, h), Image.Resampling.BILINEAR).convert("RGBA")

    # 2. Soft radial ambient glow spots
    glow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    gx1 = int(w * rng.uniform(0.52, 0.72))
    gy1 = int(h * rng.uniform(0.35, 0.58))
    gr1 = int(h * 0.55)
    gdraw.ellipse((gx1 - gr1, gy1 - gr1, gx1 + gr1, gy1 + gr1), fill=(*pal["glow"], 78))
    gx2 = int(w * rng.uniform(0.22, 0.40))
    gy2 = int(h * rng.uniform(0.45, 0.72))
    gr2 = int(h * 0.42)
    gdraw.ellipse((gx2 - gr2, gy2 - gr2, gx2 + gr2, gy2 + gr2), fill=(*pal["secondary"], 55))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=110 * scale))
    base = Image.alpha_composite(base, glow_layer)

    # 3. Subtle dot-grid tech backdrop
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    step = 48 * scale
    for x in range(step, w, step):
        for y in range(step, h, step):
            draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(255, 255, 255, 22))

    # Focal center shifted slightly right so left badges remain clean
    cx = int(w * rng.uniform(0.53, 0.60))
    cy = int(h * rng.uniform(0.47, 0.53))
    pri = pal["primary"]
    sec = pal["secondary"]
    acc = pal["accent"]

    # 4. Theme-specific crisp geometric vector illustration
    if theme == "neural":
        layers = [3, 5, 4, 3]
        span_x = int(w * 0.48)
        start_x = cx - span_x // 2
        layer_pts: list[list[tuple[int, int]]] = []
        for li, count in enumerate(layers):
            lx = start_x + int(span_x * li / (len(layers) - 1))
            span_y = int(h * (0.42 + 0.10 * (count / 5)))
            pts = []
            for ni in range(count):
                ny = cy - span_y // 2 + (int(span_y * ni / (count - 1)) if count > 1 else 0)
                ny += rng.randint(-12 * scale, 12 * scale)
                pts.append((lx, ny))
            layer_pts.append(pts)
        for l1, l2 in zip(layer_pts, layer_pts[1:]):
            for p1 in l1:
                for p2 in l2:
                    alpha = rng.choice((45, 75, 115))
                    draw.line((p1, p2), fill=(*sec, alpha), width=3 * scale)
        for li, pts in enumerate(layer_pts):
            color = pri if li % 2 == 0 else sec
            for px, py in pts:
                r_out = 18 * scale
                r_in = 9 * scale
                draw.ellipse((px - r_out, py - r_out, px + r_out, py + r_out), fill=(*color, 65), outline=(*color, 190), width=3 * scale)
                draw.ellipse((px - r_in, py - r_in, px + r_in, py + r_in), fill=(*acc, 240))

    elif theme == "agent":
        for idx, rad in enumerate((115, 195, 275)):
            r = rad * scale
            col = pri if idx % 2 == 0 else sec
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(*col, 95 - idx * 18), width=3 * scale)
        sat_count = 6
        for i in range(sat_count):
            ang = (2 * math.pi * i / sat_count) + rng.uniform(-0.2, 0.2)
            rad = rng.choice((195, 275)) * scale
            sx = cx + int(math.cos(ang) * rad)
            sy = cy + int(math.sin(ang) * rad)
            draw.line(((cx, cy), (sx, sy)), fill=(*sec, 95), width=3 * scale)
            sr = 18 * scale
            draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(*pri, 90), outline=(*acc, 220), width=3 * scale)
            draw.ellipse((sx - 7 * scale, sy - 7 * scale, sx + 7 * scale, sy + 7 * scale), fill=(255, 255, 255, 240))
        cr = 52 * scale
        draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=(*pri, 120), outline=(*acc, 240), width=4 * scale)
        draw.ellipse((cx - 22 * scale, cy - 22 * scale, cx + 22 * scale, cy + 22 * scale), fill=(255, 255, 255, 245))

    elif theme == "chip":
        box = 120 * scale
        pins = 6
        for i in range(pins):
            offset = int(-box * 0.72 + (box * 1.44) * i / (pins - 1))
            trace_len = rng.randint(130, 220) * scale
            for dx, dy, px1, py1, px2, py2 in (
                (-1, 0, cx - box, cy + offset, cx - box - trace_len, cy + offset),
                (1, 0, cx + box, cy + offset, cx + box + trace_len, cy + offset),
                (0, -1, cx + offset, cy - box, cx + offset, cy - box - int(trace_len * 0.65)),
                (0, 1, cx + offset, cy + box, cx + offset, cy + box + int(trace_len * 0.65)),
            ):
                col = pri if i % 2 == 0 else sec
                draw.line(((px1, py1), (px2, py2)), fill=(*col, 135), width=4 * scale)
                nr = 8 * scale
                draw.ellipse((px2 - nr, py2 - nr, px2 + nr, py2 + nr), fill=(*acc, 220))
        draw.rounded_rectangle(
            (cx - box, cy - box, cx + box, cy + box),
            radius=24 * scale,
            fill=(15, 23, 42, 220),
            outline=(*pri, 220),
            width=5 * scale,
        )
        inner = 72 * scale
        draw.rounded_rectangle(
            (cx - inner, cy - inner, cx + inner, cy + inner),
            radius=14 * scale,
            fill=(*pri, 75),
            outline=(*acc, 230),
            width=3 * scale,
        )
        core = 30 * scale
        draw.rounded_rectangle((cx - core, cy - core, cx + core, cy + core), radius=8 * scale, fill=(255, 255, 255, 235))

    elif theme == "security":
        for idx, rad in enumerate((95, 165, 235)):
            r = rad * scale
            draw.arc((cx - r, cy - r, cx + r, cy + r), start=200, end=340, fill=(*sec, 130 - idx * 25), width=4 * scale)
            draw.arc((cx - r, cy - r, cx + r, cy + r), start=20, end=160, fill=(*pri, 130 - idx * 25), width=4 * scale)
        sw, sh = 105 * scale, 125 * scale
        shield = [
            (cx, cy - sh),
            (cx + sw, cy - int(sh * 0.58)),
            (cx + int(sw * 0.85), cy + int(sh * 0.28)),
            (cx, cy + sh),
            (cx - int(sw * 0.85), cy + int(sh * 0.28)),
            (cx - sw, cy - int(sh * 0.58)),
        ]
        draw.polygon(shield, fill=(*pri, 65), outline=(*acc, 230))
        draw.line(shield + [shield[0]], fill=(*acc, 235), width=5 * scale)
        lr = 26 * scale
        draw.ellipse((cx - lr, cy - lr, cx + lr, cy + lr), fill=(255, 255, 255, 235))

    elif theme == "rag":
        for idx in range(3):
            dy = (idx - 1) * 68 * scale
            w_half, h_half = 175 * scale, 58 * scale
            diamond = [(cx, cy + dy - h_half), (cx + w_half, cy + dy), (cx, cy + dy + h_half), (cx - w_half, cy + dy)]
            col = pri if idx == 0 else sec
            draw.polygon(diamond, fill=(*col, 60 + idx * 20), outline=(*acc, 210))
            draw.line(diamond + [diamond[0]], fill=(*acc, 220), width=4 * scale)
        for i in range(5):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.randint(190, 270) * scale
            nx, ny = cx + int(math.cos(ang) * dist), cy + int(math.sin(ang) * dist * 0.75)
            draw.line(((cx, cy - 68 * scale), (nx, ny)), fill=(*sec, 110), width=3 * scale)
            nr = 12 * scale
            draw.ellipse((nx - nr, ny - nr, nx + nr, ny + nr), fill=(*acc, 230))

    else:  # "prism" — harmonic wave + 4-point AI sparkle star
        for wave_i in range(3):
            pts = []
            amp = (42 + wave_i * 22) * scale
            phase = rng.uniform(0, math.pi) + wave_i * 0.9
            for x in range(0, w + 20, 20):
                y = cy + int(math.sin((x / w) * math.pi * 2.5 + phase) * amp)
                pts.append((x, y))
            col = pri if wave_i % 2 == 0 else sec
            draw.line(pts, fill=(*col, 115 - wave_i * 20), width=4 * scale)
        outer = 115 * scale
        inner = 34 * scale
        star = [
            (cx, cy - outer),
            (cx + inner, cy - inner),
            (cx + outer, cy),
            (cx + inner, cy + inner),
            (cx, cy + outer),
            (cx - inner, cy + inner),
            (cx - outer, cy),
            (cx - inner, cy - inner),
        ]
        draw.polygon(star, fill=(*pri, 95))
        draw.line(star + [star[0]], fill=(255, 255, 255, 240), width=5 * scale)
        draw.ellipse((cx - 18 * scale, cy - 18 * scale, cx + 18 * scale, cy + 18 * scale), fill=(255, 255, 255, 250))

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    final = composed.resize((width, height), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    final.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
