"""✨ Reklama kartochkalari: tovar rasmi + Gemini matni -> sotuvchi infografika va Uzum matni.

Natija (1 ta Gemini so'rovi):
  1) asosiy kartochka 1080×1440 — katta sarlavha, tovar, 3 ta afzallik;
  2) afzalliklar 1080×1440 — 4 ta raqamli plitka;
  3) xususiyatlar 1080×1440 — jadval;
  4) e'lon/banner 1080×1080 — Telegram/Instagram uchun, chaqiriq tugmasi bilan;
  + matn: o'zbekcha/ruscha sarlavha va tavsif, qidiruv so'zlari, tekshirish kerak bo'lgan faktlar.
Ranglar tovarning o'z rangidan olinadi. Rasmlarda narx, telefon, link yo'q (marketplace qoidalari).
"""
from __future__ import annotations

import colorsys
import io
import json
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from html import escape
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

CARD = (1080, 1440)
BANNER = (1080, 1080)
FONT_DIRS = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
             "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF", "/Library/Fonts"]
FONTS = {True: ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"],
         False: ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "Arial.ttf"]}
DEFAULT_HUE = 0.70          # rangsiz (oq/qora/kulrang) tovar uchun — to'q ko'k-binafsha
LIMITS = {"headline": 40, "banner_cta": 30, "title_uz": 120, "title_ru": 120, "audience": 200,
          "desc_uz": 1500, "desc_ru": 1500}


# ---------------------------------------------------------------- matn (Gemini JSON)

@dataclass
class PromoInfo:
    headline: str
    benefits: list[tuple[str, str]] = field(default_factory=list)
    specs: list[tuple[str, str]] = field(default_factory=list)
    banner_cta: str = "Uzum'da buyurtma bering"
    title_uz: str = ""
    title_ru: str = ""
    desc_uz: str = ""
    desc_ru: str = ""
    audience: str = ""
    keywords: list[str] = field(default_factory=list)
    check: list[str] = field(default_factory=list)


def _s(x, limit: int = 200) -> str:
    s = re.sub(r"\s+", " ", str(x or "")).strip()
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def parse_promo(text: str) -> Optional[PromoInfo]:
    """Gemini javobidan PromoInfo. JSON topilmasa yoki bo'sh bo'lsa — None."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    raw = m.group(0)
    raw = re.sub(r"//[^\n\"]*\n", "\n", raw)              # model izoh qoldirsa
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(d, dict):
        return None
    benefits = []
    for b in d.get("benefits") or []:
        if isinstance(b, dict):
            t, x = _s(b.get("title"), 40), _s(b.get("text"), 80)
        else:
            t, x = _s(b, 40), ""
        if t:
            benefits.append((t, x))
    specs = []
    for row in d.get("specs") or []:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            k, v = _s(row[0], 30), _s(row[1], 60)
        elif isinstance(row, dict):
            k, v = _s(row.get("name") or row.get("key"), 30), _s(row.get("value"), 60)
        else:
            continue
        if k and v:
            specs.append((k, v))
    if isinstance(d.get("specs"), dict):
        specs = [(_s(k, 30), _s(v, 60)) for k, v in d["specs"].items() if k and v]
    info = PromoInfo(
        headline=_s(d.get("headline"), LIMITS["headline"]),
        benefits=benefits[:4], specs=specs[:7],
        banner_cta=_s(d.get("banner_cta"), LIMITS["banner_cta"]) or "Uzum'da buyurtma bering",
        title_uz=_s(d.get("title_uz"), LIMITS["title_uz"]), title_ru=_s(d.get("title_ru"), LIMITS["title_ru"]),
        desc_uz=str(d.get("desc_uz") or "").strip()[: LIMITS["desc_uz"]],
        desc_ru=str(d.get("desc_ru") or "").strip()[: LIMITS["desc_ru"]],
        audience=_s(d.get("audience"), LIMITS["audience"]),
        keywords=[_s(k, 40) for k in (d.get("keywords") or []) if _s(k)][:15],
        check=[_s(c, 150) for c in (d.get("check") or []) if _s(c)][:8],
    )
    if not info.headline and not info.benefits:
        return None
    if not info.headline:
        info.headline = info.benefits[0][0]
    return info


def promo_text(info: PromoInfo) -> str:
    """Kartochkaga nusxalash uchun matn (HTML)."""
    def e(s: str) -> str:
        return escape(s, quote=False)

    out = ["📝 <b>Uzum kartochka matni</b>"]
    if info.title_uz:
        out += ["", "<b>Sarlavha (UZ):</b>", f"<code>{e(info.title_uz)}</code>"]
    if info.title_ru:
        out += ["<b>Sarlavha (RU):</b>", f"<code>{e(info.title_ru)}</code>"]
    if info.desc_uz:
        out += ["", "<b>Tavsif (UZ):</b>", e(info.desc_uz)]
    if info.desc_ru:
        out += ["", "<b>Tavsif (RU):</b>", e(info.desc_ru)]
    if info.benefits:
        out += ["", "<b>Afzalliklar:</b>"] + [f"✅ {e(t)}" + (f" — {e(x)}" if x else "") for t, x in info.benefits]
    if info.specs:
        out += ["", "<b>Xususiyatlar:</b>"] + [f"• {e(k)}: {e(v)}" for k, v in info.specs]
    if info.audience:
        out += ["", f"👥 <b>Kimga mos:</b> {e(info.audience)}"]
    if info.keywords:
        out += ["", "<b>Qidiruv so'zlari:</b>", f"<code>{e(', '.join(info.keywords))}</code>"]
    if info.check:
        out += ["", "⚠️ <b>Sotuvchidan aniqlang (rasmdan bilinmadi):</b>"] + [f"• {e(c)}" for c in info.check]
    out += ["", "<i>AI matni — yuklashdan oldin faktlarni tekshiring. [TEKSHIRING] joylarini to'ldiring.</i>"]
    return "\n".join(out)


def gemini_jpeg(data: bytes, max_side: int = 1600) -> bytes:
    """Gemini'ga yuborish uchun: kichraytirilgan JSON-ga qulay JPEG (tez va limitni tejaydi)."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.getchannel("A"))
        img = bg
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side), Image.LANCZOS)
    b = io.BytesIO()
    img.save(b, "JPEG", quality=85)
    return b.getvalue()


# ---------------------------------------------------------------- dizayn yordamchilari

@lru_cache(maxsize=64)
def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for name in FONTS[bold]:
        for d in FONT_DIRS:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size)
    except TypeError:                                    # eski Pillow
        return ImageFont.load_default()


def _rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v)))
    return int(r * 255), int(g * 255), int(b * 255)


@dataclass
class Palette:
    accent: tuple            # to'q — sarlavha, raqamlar, banner foni
    accent2: tuple           # undan ham to'q — gradient
    mid: tuple               # o'rta — fon doirasi
    light: tuple             # och fon (tepa)
    light2: tuple            # och fon (past)
    text: tuple = (40, 40, 48)
    muted: tuple = (95, 98, 110)


def palette_for(obj: Image.Image) -> Palette:
    """Tovarning eng ko'p uchraydigan to'yingan rangidan palitra."""
    small = obj.convert("RGBA").resize((64, 64))
    hist = [0.0] * 12
    opaque = colored = 0
    px = small.load()
    for r, g, b, a in (px[x, y] for y in range(small.height) for x in range(small.width)):
        if a < 128:
            continue
        opaque += 1
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s < 0.25 or v < 0.2 or v > 0.97 and s < 0.35:
            continue
        colored += 1
        hist[int(h * 12) % 12] += s * v
    if opaque and colored >= opaque * 0.06 and max(hist) > 0:
        hue = (hist.index(max(hist)) + 0.5) / 12
    else:
        hue = DEFAULT_HUE
    return Palette(accent=_rgb(hue, 0.78, 0.42), accent2=_rgb(hue, 0.85, 0.26), mid=_rgb(hue, 0.45, 0.85),
                   light=_rgb(hue, 0.06, 0.995), light2=_rgb(hue, 0.20, 0.93))


def gradient(size, top, bottom) -> Image.Image:
    mask = Image.linear_gradient("L").resize(size)
    return Image.composite(Image.new("RGBA", size, bottom + (255,)), Image.new("RGBA", size, top + (255,)), mask)


def wrap(draw: ImageDraw.ImageDraw, text: str, f, max_w: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=f) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit(draw, text: str, max_w: int, max_lines: int, start: int, min_size: int, bold: bool = True):
    """Matn sig'adigan eng katta shrift. Sig'masa — oxirgi qatorni «…» bilan qisqartiradi."""
    size = start
    while True:
        f = font(size, bold)
        lines = wrap(draw, text, f, max_w)
        widest = max((draw.textlength(ln, font=f) for ln in lines), default=0)
        if (len(lines) <= max_lines and widest <= max_w) or size <= min_size:
            break
        size -= 2
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,") + "…"
    for i, ln in enumerate(lines):                      # bitta juda uzun so'z
        while draw.textlength(ln, font=f) > max_w and len(ln) > 2:
            ln = ln[:-2] + "…"
        lines[i] = ln
    return f, lines


def draw_lines(draw, lines, f, x, y, fill, align="left", width=0, spacing=1.18) -> int:
    lh = int(f.size * spacing)
    for ln in lines:
        w = draw.textlength(ln, font=f)
        xx = x + (width - w) / 2 if align == "center" else x
        draw.text((xx, y), ln, font=f, fill=fill)
        y += lh
    return y


def check_icon(draw, cx, cy, r, fill, mark=(255, 255, 255)):
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
    w = max(3, r // 4)
    draw.line([(cx - r * 0.45, cy + r * 0.02), (cx - r * 0.1, cy + r * 0.38), (cx + r * 0.5, cy - r * 0.35)],
              fill=mark, width=w, joint="curve")


def paste_product(canvas: Image.Image, obj: Image.Image, box, cutout: bool, glow=None) -> None:
    """Tovarni box ichiga sig'diradi. Fon olingan bo'lsa — soya bilan, aks holda yumaloq oq panelda."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    if glow:
        ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        r = int(min(bw, bh) * 0.47)
        cx, cy = x0 + bw // 2, y0 + bh // 2
        ImageDraw.Draw(ov).ellipse((cx - r, cy - r, cx + r, cy + r), fill=glow + (70,))
        canvas.alpha_composite(ov.filter(ImageFilter.GaussianBlur(30)))
    img = obj.convert("RGBA")
    if not cutout:
        pad = 24
        scale = min((bw - 2 * pad) / img.width, (bh - 2 * pad) / img.height)
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
        pw, ph = img.width + 2 * pad, img.height + 2 * pad
        px, py = x0 + (bw - pw) // 2, y0 + (bh - ph) // 2
        ImageDraw.Draw(canvas).rounded_rectangle((px, py, px + pw, py + ph), 36, fill=(255, 255, 255, 255))
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width, img.height), 24, fill=255)
        canvas.paste(img, (px + pad, py + pad), mask)
        return
    scale = min(bw / img.width, bh / img.height)
    img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    px, py = x0 + (bw - img.width) // 2, y0 + (bh - img.height) // 2
    # soya: chetlari kesilmasligi uchun atrofida bo'sh joy bilan xiralashtiramiz
    m = 60
    alpha = Image.new("L", (img.width + 2 * m, img.height + 2 * m), 0)
    alpha.paste(img.getchannel("A").point(lambda a: int(a * 0.25)), (m, m))
    sh = Image.new("RGBA", alpha.size, (0, 0, 0, 0))
    sh.putalpha(alpha.filter(ImageFilter.GaussianBlur(20)))
    _composite_clipped(canvas, sh, px + 12 - m, py + 20 - m)
    canvas.alpha_composite(img, (px, py))


def _composite_clipped(canvas: Image.Image, layer: Image.Image, x: int, y: int) -> None:
    """alpha_composite manfiy koordinatani qabul qilmaydi — qatlamni kesib qo'yamiz."""
    cx, cy = max(0, -x), max(0, -y)
    canvas.alpha_composite(layer.crop((cx, cy, layer.width, layer.height)), (max(0, x), max(0, y)))


def _jpg(img: Image.Image) -> bytes:
    b = io.BytesIO()
    img.convert("RGB").save(b, "JPEG", quality=92, optimize=True, progressive=True)
    return b.getvalue()


# ---------------------------------------------------------------- kartochkalar

def render_main(obj, info: PromoInfo, pal: Palette, cutout: bool) -> bytes:
    W, H = CARD
    c = gradient(CARD, pal.light, pal.light2)
    d = ImageDraw.Draw(c)
    f, lines = fit(d, info.headline, W - 140, 2, 92, 54)
    y = draw_lines(d, lines, f, 70, 80, pal.accent, "center", W - 140)
    bens = [b[0] for b in info.benefits[:3]]
    chip_h, gap = 88, 18
    chips_top = H - 60 - len(bens) * chip_h - max(0, len(bens) - 1) * gap
    paste_product(c, obj, (90, y + 30, W - 90, chips_top - 40), cutout, glow=pal.mid)
    d = ImageDraw.Draw(c)
    for i, t in enumerate(bens):
        top = chips_top + i * (chip_h + gap)
        d.rounded_rectangle((70, top, W - 70, top + chip_h), chip_h // 2, fill=(255, 255, 255, 240))
        check_icon(d, 70 + chip_h // 2, top + chip_h // 2, 26, pal.accent)
        ft, tl = fit(d, t, W - 70 - 70 - chip_h - 40, 1, 42, 28)
        d.text((70 + chip_h + 10, top + chip_h // 2), tl[0], font=ft, fill=pal.text, anchor="lm")
    return _jpg(c)


def render_benefits(obj, info: PromoInfo, pal: Palette, cutout: bool) -> Optional[bytes]:
    bens = info.benefits[:4]
    if len(bens) < 2:
        return None
    W, H = CARD
    c = gradient(CARD, pal.light, pal.light2)
    d = ImageDraw.Draw(c)
    d.text((W // 2, 110), "Afzalliklari", font=font(76, True), fill=pal.accent, anchor="mm")
    paste_product(c, obj, (160, 190, W - 160, 690), cutout, glow=pal.mid)
    d = ImageDraw.Draw(c)
    cols, margin, gap = 2, 60, 30
    rows = (len(bens) + 1) // 2
    top0, bottom = 730, H - 60
    tw = (W - 2 * margin - gap) // cols
    th = (bottom - top0 - (rows - 1) * gap) // rows
    for i, (t, x) in enumerate(bens):
        cx = margin + (i % cols) * (tw + gap)
        cy = top0 + (i // cols) * (th + gap)
        d.rounded_rectangle((cx, cy, cx + tw, cy + th), 36, fill=(255, 255, 255, 245))
        d.ellipse((cx + 34, cy + 30, cx + 96, cy + 92), fill=pal.accent)
        d.text((cx + 65, cy + 61), str(i + 1), font=font(36, True), fill=(255, 255, 255), anchor="mm")
        ft, tl = fit(d, t, tw - 68, 2, 40, 30)
        yy = draw_lines(d, tl, ft, cx + 34, cy + 112, pal.text)
        if x:
            room = cy + th - 22 - (yy + 6)
            fx, xl = fit(d, x, tw - 68, max(1, room // int(30 * 1.18)), 30, 24, bold=False)
            draw_lines(d, xl, fx, cx + 34, yy + 6, pal.muted)
    return _jpg(c)


def render_specs(obj, info: PromoInfo, pal: Palette, cutout: bool) -> Optional[bytes]:
    specs = info.specs[:7]
    if len(specs) < 2:
        return None
    W, H = CARD
    c = gradient(CARD, pal.light, pal.light2)
    d = ImageDraw.Draw(c)
    d.text((W // 2, 110), "Xususiyatlari", font=font(76, True), fill=pal.accent, anchor="mm")
    row_h = 96
    table_top = H - 60 - len(specs) * row_h
    paste_product(c, obj, (200, 190, W - 200, table_top - 40), cutout, glow=pal.mid)
    d = ImageDraw.Draw(c)
    x0, x1 = 60, W - 60
    d.rounded_rectangle((x0, table_top, x1, table_top + len(specs) * row_h), 32, fill=(255, 255, 255, 245))
    key_w = int((x1 - x0) * 0.40)
    for i, (k, v) in enumerate(specs):
        top = table_top + i * row_h
        if i:
            d.line((x0 + 30, top, x1 - 30, top), fill=pal.light2, width=2)
        fk, kl = fit(d, k, key_w - 50, 1, 36, 24, bold=False)
        d.text((x0 + 36, top + row_h // 2), kl[0], font=fk, fill=pal.muted, anchor="lm")
        fv, vl = fit(d, v, (x1 - x0) - key_w - 50, 1, 36, 24)
        d.text((x0 + key_w, top + row_h // 2), vl[0], font=fv, fill=pal.text, anchor="lm")
    return _jpg(c)


def render_banner(obj, info: PromoInfo, pal: Palette, cutout: bool) -> bytes:
    W, H = BANNER
    c = gradient(BANNER, pal.accent, pal.accent2)
    paste_product(c, obj, (500, 120, W - 40, H - 200), cutout, glow=pal.mid)
    d = ImageDraw.Draw(c)
    f, lines = fit(d, info.headline, 470, 4, 80, 44)
    bens = info.benefits[:3]
    # matn bloki balandligini hisoblab, sarlavha + afzalliklarni tugmagacha bo'lgan joyda vertikal markazlaymiz
    bf = [fit(d, t, 400, 2, 38, 26, bold=False) for t, _ in bens]
    block = len(lines) * int(f.size * 1.18) + 40 + sum(len(tl) * int(ft.size * 1.18) + 18 for ft, tl in bf)
    y = max(70, (H - 190 - block) // 2)
    y = draw_lines(d, lines, f, 60, y, (255, 255, 255)) + 40
    for ft, tl in bf:
        check_icon(d, 80, y + int(ft.size * 0.62), 20, (255, 255, 255), mark=pal.accent)
        y = draw_lines(d, tl, ft, 116, y, (255, 255, 255)) + 18
    fc, cl = fit(d, info.banner_cta, W - 220, 1, 42, 28)
    tw = int(d.textlength(cl[0], font=fc))
    top = H - 150
    d.rounded_rectangle((60, top, 60 + tw + 90, top + 92), 46, fill=(255, 255, 255))
    d.text((60 + 45, top + 46), cl[0], font=fc, fill=pal.accent, anchor="lm")
    return _jpg(c)


def render_all(obj: Image.Image, info: PromoInfo, cutout: bool) -> list[tuple[str, bytes]]:
    """[(fayl_nomi, jpg), ...] — tartib: asosiy, afzalliklar, xususiyatlar, banner."""
    pal = palette_for(obj)
    out = [("1_asosiy.jpg", render_main(obj, info, pal, cutout))]
    for name, fn in (("2_afzalliklar.jpg", render_benefits), ("3_xususiyatlar.jpg", render_specs)):
        img = fn(obj, info, pal, cutout)
        if img:
            out.append((name, img))
    out.append(("4_banner_1x1.jpg", render_banner(obj, info, pal, cutout)))
    return out
