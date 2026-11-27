"""Отрисовка траурных лент.

Каждый дизайн рисуется как МАСКА КРАСКИ: белый фон (255) = лента без печати,
чёрный (0) = место, где принтер кладёт краску риббона. Так одна и та же
картинка печатается и золотом на чёрном сатине, и чёрным на белом.
Цвета ленты и риббона применяются только для превью (colorize).
"""
import math
import os
import sys
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont


def _root():
    if getattr(sys, "_MEIPASS", None):  # собранный .exe
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


FONT_DIR = os.path.join(_root(), "fonts")
INK, PAPER = 0, 255

# --- цвета для превью --------------------------------------------------------
RIBBON_COLORS = {          # цвет атласной ленты
    "Белая": (250, 250, 248),
    "Чёрная": (22, 22, 24),
    "Бордовая": (110, 20, 35),
    "Красная": (170, 25, 30),
    "Синяя": (25, 45, 110),
    "Зелёная": (25, 80, 45),
    "Черничная": (60, 30, 70),
    # полосатые ленты: список полос сверху вниз
    "Триколор": [(245, 245, 245), (0, 57, 166), (213, 43, 30)],
    "Георгиевская": [(20, 20, 20), (235, 130, 20), (20, 20, 20), (235, 130, 20), (20, 20, 20)],
}
INK_COLORS = {             # цвет риббона (краски)
    "Чёрный": (15, 15, 15),
    "Золото": (212, 175, 85),
    "Серебро": (200, 200, 205),
    "Белый": (245, 245, 245),
}


CLIPART_DIR = os.path.join(_root(), "clipart")
# свои картинки: папка «Картинки» рядом с TopaLent.exe (подпапки = категории, файлы PNG)
USER_CLIPART_DIR = os.path.join(
    os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else _root(), "Картинки")
NO_EMBLEM = "— как в дизайне —"
EMPTY_EMBLEM = "— без картинки —"


@dataclass
class Ribbon:
    left: str
    right: str
    length_mm: float = 2000
    width_mm: float = 100
    dpi: float = 203
    emblem: str = NO_EMBLEM      # "Категория/Название" из clipart/
    mirror: bool = True          # отзеркалить картинку справа


def list_clipart():
    """{'Категория': ['Название', ...]}"""
    out = {}
    for base in (CLIPART_DIR, USER_CLIPART_DIR):
        if not os.path.isdir(base):
            continue
        for cat in sorted(os.listdir(base)):
            p = os.path.join(base, cat)
            if os.path.isdir(p):
                names = out.setdefault(cat, [])
                for f in os.listdir(p):
                    if f.lower().endswith((".png", ".jpg", ".jpeg")) and f.rsplit(".", 1)[0] not in names:
                        names.append(f.rsplit(".", 1)[0])
                names.sort()
    return out


def _clip_path(key):
    for base in (USER_CLIPART_DIR, CLIPART_DIR):
        for ext in (".png", ".jpg", ".jpeg", ".PNG", ".JPG"):
            p = os.path.join(base, key + ext)
            if os.path.exists(p):
                return p
    raise FileNotFoundError(key)


_clip_cache = {}


def clipart_mask(key):
    if key not in _clip_cache:
        im = Image.open(_clip_path(key))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            im = bg
        g = im.convert("L").point(lambda v: 0 if v < 160 else 255)
        bb = Image.eval(g, lambda v: 255 - v).getbbox()
        _clip_cache[key] = g.crop(bb) if bb else g
    return _clip_cache[key]


def place_emblems(img, d, rb, xs, cy, h, default):
    """Нарисовать символы по краям: свой из дизайна или картинку из библиотеки."""
    if rb.emblem == EMPTY_EMBLEM:
        return
    if rb.emblem in (None, "", NO_EMBLEM):
        for x in xs:
            default(d, x, cy, h)
        return
    src = clipart_mask(rb.emblem)
    hh = int(h * 1.05)
    ww = max(1, int(src.width * hh / src.height))
    if ww > h * 1.6:  # широкие картинки (храмы) ограничиваем по ширине
        ww = int(h * 1.6)
        hh = max(1, int(src.height * ww / src.width))
    m = src.resize((ww, hh), Image.LANCZOS)
    ink = Image.new("L", m.size, INK)
    for i, x in enumerate(xs):
        mm = m.transpose(Image.FLIP_LEFT_RIGHT) if (rb.mirror and i == len(xs) - 1 and len(xs) > 1) else m
        alpha = Image.eval(mm, lambda v: 255 - v)
        img.paste(ink, (int(x - ww / 2), int(cy - hh / 2)), alpha)


# --- шрифты ------------------------------------------------------------------
_font_cache = {}


def font(name, size, wght=None):
    key = (name, int(size), wght)
    if key not in _font_cache:
        f = ImageFont.truetype(os.path.join(FONT_DIR, name), int(size))
        if wght:
            try:
                f.set_variation_by_axes([wght])
            except Exception:
                pass
        _font_cache[key] = f
    return _font_cache[key]


def _text_w(d, txt, fnt, spacing):
    if not txt:
        return 0
    if spacing:
        return sum(d.textlength(c, font=fnt) for c in txt) + spacing * (len(txt) - 1)
    return d.textlength(txt, font=fnt)


def fit(d, txt, name, maxw, maxh, wght=None, spacing=0):
    """Подобрать максимальный кегль, чтобы текст влез в maxw x maxh."""
    lo, hi = 6, max(8, int(maxh * 1.6))
    best = font(name, lo, wght)
    while lo <= hi:
        mid = (lo + hi) // 2
        f = font(name, mid, wght)
        bb = d.textbbox((0, 0), txt or " ", font=f)
        if _text_w(d, txt, f, spacing) <= maxw and (bb[3] - bb[1]) <= maxh:
            best, lo = f, mid + 1
        else:
            hi = mid - 1
    return best


def fit_pair(d, texts, name, maxw, maxh, wght=None, spacing=0):
    """Один кегль на обе половины ленты — по более длинной надписи."""
    fs = [fit(d, t, name, maxw, maxh, wght, spacing) for t in texts if t]
    if not fs:
        return font(name, 10, wght)
    return min(fs, key=lambda f: f.size)


def draw_text(d, cx, cy, txt, fnt, spacing=0):
    if not txt:
        return 0
    if spacing:
        total = _text_w(d, txt, fnt, spacing)
        x = cx - total / 2
        for c in txt:
            d.text((x, cy), c, font=fnt, fill=INK, anchor="lm")
            x += d.textlength(c, font=fnt) + spacing
        return total
    d.text((cx, cy), txt, font=fnt, fill=INK, anchor="mm")
    return d.textlength(txt, font=fnt)


# --- символы -----------------------------------------------------------------
def ortho_cross(d, cx, cy, h):
    t = h * 0.085
    d.rectangle([cx - t / 2, cy - h / 2, cx + t / 2, cy + h / 2], fill=INK)
    for y, half in ((cy - h * 0.34, h * 0.14), (cy - h * 0.18, h * 0.30)):
        d.rectangle([cx - half, y - t / 2, cx + half, y + t / 2], fill=INK)
    y, a, half = cy + h * 0.24, math.radians(22), h * 0.2
    dx, dy = math.cos(a) * half, math.sin(a) * half
    nx, ny = -math.sin(a) * t / 2, math.cos(a) * t / 2
    d.polygon([(cx - dx + nx, cy + h * 0.24 - dy + ny), (cx + dx + nx, y + dy + ny),
               (cx + dx - nx, y + dy - ny), (cx - dx - nx, y - dy - ny)], fill=INK)


def candle(d, cx, cy, h):
    w = h * 0.18
    top = cy - h * 0.1
    d.rectangle([cx - w / 2, top, cx + w / 2, cy + h / 2], fill=INK)
    d.rectangle([cx - w * 0.9, cy + h * 0.45, cx + w * 0.9, cy + h / 2], fill=INK)
    d.line([cx, top, cx, top - h * 0.06], fill=INK, width=max(1, int(h * 0.02)))
    fh, fy = h * 0.3, top - h * 0.07
    pts = []
    for i in range(41):
        a = math.pi * 2 * i / 40
        x = math.sin(a) * fh * 0.28 * ((1 + math.cos(a)) / 2) ** 0.6
        y = -(1 - math.cos(a)) / 2 * fh
        pts.append((cx + x * 1.6, fy + y))
    d.polygon(pts, fill=INK)


def diamond(d, cx, cy, r):
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=INK)


def leaf(d, cx, cy, length, width, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for i in range(24):
        t = math.pi * 2 * i / 24
        x = math.cos(t) * length / 2
        y = math.sin(t) * width / 2 * (1 - 0.35 * math.cos(t))
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    d.polygon(pts, fill=INK)


def wreath_cross(d, cx, cy, h):
    """Православный крест в лавровом венке (как на шаблонах магазина)."""
    r = h * 0.40
    n = 11
    for side in (-1, 1):
        for i in range(n):
            a = math.radians(90 + side * (22 + i * 13.5))
            px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
            tang = a + side * math.pi / 2
            size = h * (0.25 - i * 0.008)
            for k in (-1, 1):  # пара листьев: наружу и внутрь
                leaf(d, px + math.cos(a) * k * size * 0.18, py + math.sin(a) * k * size * 0.18,
                     size, size * 0.38, tang - side * k * 0.55)
        # стебель
        d.arc([cx - r, cy - r, cx + r, cy + r],
              *(sorted([90 + side * 15, 90 + side * (22 + (n - 1) * 13.5)])), fill=INK,
              width=max(1, int(h * 0.025)))
    ortho_cross(d, cx, cy, h * 0.6)


def crescent(d, cx, cy, h):
    """Полумесяц со звездой."""
    r = h * 0.42
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=INK)
    o = r * 0.32
    r2 = r * 0.82
    d.ellipse([cx - r2 + o, cy - r2 - o * 0.2, cx + r2 + o, cy + r2 - o * 0.2], fill=PAPER)
    star(d, cx + r * 0.42, cy - r * 0.05, r * 0.32)


def star(d, cx, cy, r, points=5):
    pts = []
    for i in range(points * 2):
        rr = r if i % 2 == 0 else r * 0.4
        a = -math.pi / 2 + i * math.pi / points
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=INK)


# --- дизайны -----------------------------------------------------------------
def _canvas(rb):
    mm = rb.dpi / 25.4
    W, H = max(10, int(rb.length_mm * mm)), max(4, int(rb.width_mm * mm))
    img = Image.new("L", (W, H), PAPER)
    return img, ImageDraw.Draw(img), W, H


def _halves(W, H, margin):
    half = W / 2
    return half / 2 + margin / 2, half + half / 2 - margin / 2, half - margin * 1.6


def _lw(H, k):
    return max(1, int(round(H * k)))


def d_klassika(rb):
    img, d, W, H = _canvas(rb)
    p = H * 0.08
    d.rectangle([p, p, W - p, H - p], outline=INK, width=_lw(H, 0.01))
    q = p + H * 0.028
    d.rectangle([q, q, W - q, H - q], outline=INK, width=_lw(H, 0.004))
    place_emblems(img, d, rb, (H * 0.6, W - H * 0.6), H / 2, H * 0.62, ortho_cross)
    cl, cr, mw = _halves(W, H, H * 1.2)
    f = fit_pair(d, (rb.left, rb.right), "Triodion-Regular.ttf", mw, H * 0.52)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H * 0.53, t, f)
    return img


def d_strogaya(rb):
    img, d, W, H = _canvas(rb)
    for y, k in ((0.1, 0.008), (0.9, 0.008), (0.14, 0.003), (0.86, 0.003)):
        d.line([0, H * y, W, H * y], fill=INK, width=_lw(H, k))
    place_emblems(img, d, rb, (H * 0.6, W - H * 0.6), H / 2, H * 0.56, ortho_cross)
    cl, cr, mw = _halves(W, H, H * 1.2)
    sp = H * 0.036
    f = fit_pair(d, (rb.left, rb.right), "RuslanDisplay-Regular.ttf", mw, H * 0.42, spacing=sp)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f, sp)
    return img


def d_kalligrafiya(rb):
    img, d, W, H = _canvas(rb)
    cl, cr, mw = _halves(W, H, H * 0.8)
    f = fit_pair(d, (rb.left, rb.right), "MarckScript-Regular.ttf", mw, H * 0.62)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        tw = draw_text(d, c, H / 2, t, f)
        lo, hi = (H * 0.3, W / 2 - H * 0.3) if c < W / 2 else (W / 2 + H * 0.3, W - H * 0.3)
        for s in (-1, 1):
            x0 = c + s * (tw / 2 + H * 0.25)
            x1 = max(lo, min(hi, c + s * (tw / 2 + H * 1.6)))
            if s * (x1 - x0) > H * 0.2:
                d.line([min(x0, x1), H / 2, max(x0, x1), H / 2], fill=INK, width=_lw(H, 0.005))
                diamond(d, x1, H / 2, H * 0.05)
    return img


def d_ornament(rb):
    img, d, W, H = _canvas(rb)
    r, step, dot = H * 0.04, H * 0.16, H * 0.009
    x = step / 2
    while x < W:
        for y in (H * 0.1, H * 0.9):
            diamond(d, x, y, r)
            d.ellipse([x + step / 2 - dot, y - dot, x + step / 2 + dot, y + dot], fill=INK)
        x += step
    place_emblems(img, d, rb, (H * 0.6, W - H * 0.6), H / 2, H * 0.5, ortho_cross)
    cl, cr, mw = _halves(W, H, H * 1.2)
    sp = H * 0.015
    f = fit_pair(d, (rb.left, rb.right), "OldStandard-Bold.ttf", mw, H * 0.4, spacing=sp)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f, sp)
    return img


def d_svecha(rb):
    img, d, W, H = _canvas(rb)
    d.rectangle([0, 0, W, H * 0.06], fill=INK)
    d.rectangle([0, H * 0.94, W, H], fill=INK)
    place_emblems(img, d, rb, (H * 0.55, W - H * 0.55), H * 0.52, H * 0.66,
                  lambda d_, x, cy, h: candle(d_, x, cy + h * 0.05, h))
    cl, cr, mw = _halves(W, H, H * 1.1)
    f = fit_pair(d, (rb.left, rb.right), "YesevaOne-Regular.ttf", mw, H * 0.44)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f)
    return img


def d_venok(rb):
    img, d, W, H = _canvas(rb)
    place_emblems(img, d, rb, (H * 0.6, W - H * 0.6), H / 2, H * 0.8, wreath_cross)
    cl, cr, mw = _halves(W, H, H * 1.3)
    f = fit_pair(d, (rb.left, rb.right), "OldStandard-Bold.ttf", mw, H * 0.5)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f)
    return img


def d_minimal(rb):
    img, d, W, H = _canvas(rb)
    cl, cr, mw = _halves(W, H, H * 0.6)
    sp = H * 0.048
    f = fit_pair(d, (rb.left, rb.right), "CormorantGaramond[wght].ttf", mw, H * 0.4, wght=600, spacing=sp)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f, sp)
    lw = _lw(H, 0.005)
    place_emblems(img, d, rb, (H * 0.3, W - H * 0.3), H / 2, H * 0.6,
                  lambda d_, x, cy, h: d_.line([x, cy - h / 2, x, cy + h / 2], fill=INK, width=lw))
    for x in (W / 2 - H * 0.2, W / 2 + H * 0.2):
        diamond(d, x, H / 2, H * 0.06)
    return img


def d_musulman(rb):
    img, d, W, H = _canvas(rb)
    for y, k in ((0.1, 0.006), (0.9, 0.006)):
        d.line([0, H * y, W, H * y], fill=INK, width=_lw(H, k))
    place_emblems(img, d, rb, (H * 0.65, W - H * 0.65), H / 2, H * 0.7, crescent)
    cl, cr, mw = _halves(W, H, H * 1.3)
    f = fit_pair(d, (rb.left, rb.right), "OldStandard-Bold.ttf", mw, H * 0.46)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f)
    return img


def d_voennaya(rb):
    img, d, W, H = _canvas(rb)
    def star_ring(d_, x, cy, h):
        r = h * 0.5
        star(d_, x, cy, r)
        d_.ellipse([x - r * 1.15, cy - r * 1.15, x + r * 1.15, cy + r * 1.15],
                   outline=INK, width=_lw(H, 0.012))
    place_emblems(img, d, rb, (H * 0.6, W - H * 0.6), H * 0.52, H * 0.72, star_ring)
    cl, cr, mw = _halves(W, H, H * 1.3)
    sp = H * 0.02
    f = fit_pair(d, (rb.left, rb.right), "OldStandard-Bold.ttf", mw, H * 0.46, spacing=sp)
    for c, t in ((cl, rb.left), (cr, rb.right)):
        draw_text(d, c, H / 2, t, f, sp)
    return img


DESIGNS = {
    "Венок с крестом": d_venok,
    "Классика (церковный шрифт)": d_klassika,
    "Строгая": d_strogaya,
    "Каллиграфия": d_kalligrafiya,
    "Орнамент": d_ornament,
    "Свеча": d_svecha,
    "Минимал (без символов)": d_minimal,
    "Мусульманская (полумесяц)": d_musulman,
    "Военная (звезда)": d_voennaya,
}


def render(design, rb: Ribbon) -> Image.Image:
    """Маска краски: режим 'L', 0 = краска, 255 = без печати."""
    return DESIGNS[design](rb)


def colorize(mask, ribbon="Белая", ink="Чёрный"):
    col = RIBBON_COLORS[ribbon]
    if isinstance(col, list):
        bg = Image.new("RGB", mask.size)
        d = ImageDraw.Draw(bg)
        n = len(col)
        for i, c in enumerate(col):
            d.rectangle([0, mask.height * i / n, mask.width, mask.height * (i + 1) / n], fill=c)
    else:
        bg = Image.new("RGB", mask.size, col)
    fg = Image.new("RGB", mask.size, INK_COLORS[ink])
    return Image.composite(bg, fg, mask)


def to_print_bitmap(mask, threshold=128):
    """1-битная картинка для принтера: чёрный пиксель = краска."""
    return mask.point(lambda v: 0 if v < threshold else 255, "1")
