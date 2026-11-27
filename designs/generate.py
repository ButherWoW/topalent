from PIL import Image, ImageDraw, ImageFont
import math, os

import pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
F = str(ROOT / "fonts") + "/"
DPI = 203   # родное разрешение TSC TE200
MM = DPI / 25.4
W, H = int(2000 * MM), int(100 * MM)   # лента 2000 x 100 мм (как в BarTender)
OUT = str(ROOT / "designs" / "out")
os.makedirs(OUT, exist_ok=True)

def font(name, size, wght=None):
    f = ImageFont.truetype(F + name, size)
    if wght:
        try: f.set_variation_by_axes([wght])
        except Exception: pass
    return f

def text_center(d, cx, cy, txt, fnt, fill, spacing=0):
    if spacing:
        widths = [d.textlength(c, font=fnt) for c in txt]
        total = sum(widths) + spacing * (len(txt) - 1)
        x = cx - total / 2
        for c, w in zip(txt, widths):
            d.text((x, cy), c, font=fnt, fill=fill, anchor="lm")
            x += w + spacing
    else:
        d.text((cx, cy), txt, font=fnt, fill=fill, anchor="mm")

def fit(d, txt, name, maxw, maxh, wght=None, spacing=0):
    s = int(maxh)
    while s > 10:
        f = font(name, s, wght)
        bb = d.textbbox((0, 0), txt, font=f)
        w = bb[2] - bb[0] + spacing * (len(txt) - 1)
        if w <= maxw and (bb[3] - bb[1]) <= maxh:
            return f
        s -= 4
    return font(name, 10, wght)

def ortho_cross(d, cx, cy, h, fill, outline=None):
    t = h * 0.085
    def bar(y, half):
        d.rectangle([cx - half, y - t / 2, cx + half, y + t / 2], fill=fill)
    d.rectangle([cx - t / 2, cy - h / 2, cx + t / 2, cy + h / 2], fill=fill)
    bar(cy - h * 0.34, h * 0.14)
    bar(cy - h * 0.18, h * 0.30)
    # косая перекладина
    y, a, half = cy + h * 0.24, math.radians(-22), h * 0.2
    dx, dy = math.cos(a) * half, math.sin(a) * half
    nx, ny = -math.sin(a) * t / 2, math.cos(a) * t / 2
    d.polygon([(cx - dx + nx, y - dy + ny), (cx + dx + nx, y + dy + ny),
               (cx + dx - nx, y + dy - ny), (cx - dx - nx, y - dy - ny)], fill=fill)

def candle(d, cx, cy, h, fill, bg):
    w = h * 0.18
    top = cy - h * 0.1
    d.rectangle([cx - w / 2, top, cx + w / 2, cy + h / 2], fill=fill)
    d.rectangle([cx - w * 0.9, cy + h / 2 - h * 0.05, cx + w * 0.9, cy + h / 2], fill=fill)
    d.line([cx, top, cx, top - h * 0.06], fill=fill, width=max(2, int(h * 0.02)))
    fh = h * 0.3
    fy = top - h * 0.07
    pts = []
    for i in range(41):
        a = math.pi * 2 * i / 40
        r = 1 - 0.85 * (math.sin(a / 2) ** 0.0 if False else 0)
        x = math.sin(a) * fh * 0.28 * (1 - (1 - math.cos(a)) / 2) ** 0.6
        y = -(1 - math.cos(a)) / 2 * fh
        pts.append((cx + x * 1.6, fy + y))
    d.polygon(pts, fill=fill)

def diamond(d, cx, cy, r, fill):
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)

def halves(margin):
    """центры левой и правой половины, ширина под текст"""
    half = W / 2
    return (half / 2 + margin / 2, half + half / 2 - margin / 2, half - margin * 1.6)

def save(img, name):
    img.save(f"{OUT}/{name}.png", dpi=(DPI, DPI))
    img.convert("RGB").save(f"{OUT}/{name}.pdf", resolution=DPI)

BLACK, WHITE, GOLD = (20, 20, 20), (255, 255, 255), (196, 160, 82)

# 1. Классика — церковный шрифт, кресты, двойная рамка
def d1(L, R):
    img = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(img)
    p = H * 0.08
    d.rectangle([p, p, W - p, H - p], outline=BLACK, width=8)
    d.rectangle([p + 22, p + 22, W - p - 22, H - p - 22], outline=BLACK, width=3)
    for x in (H * 0.6, W - H * 0.6):
        ortho_cross(d, x, H / 2, H * 0.62, BLACK)
    cl, cr, mw = halves(H * 1.2)
    for c, t in ((cl, L), (cr, R)):
        f = fit(d, t, "Triodion-Regular.ttf", mw, H * 0.52)
        text_center(d, c, H / 2 + H * 0.03, t, f, BLACK)
    save(img, "01_klassika")

# 2. Строгая — чёрная лента, золото
def d2(L, R):
    img = Image.new("RGB", (W, H), BLACK); d = ImageDraw.Draw(img)
    for y in (H * 0.1, H * 0.9):
        d.line([0, y, W, y], fill=GOLD, width=6)
    for y in (H * 0.14, H * 0.86):
        d.line([0, y, W, y], fill=GOLD, width=2)
    for x in (H * 0.6, W - H * 0.6):
        ortho_cross(d, x, H / 2, H * 0.56, GOLD)
    cl, cr, mw = halves(H * 1.2)
    for c, t in ((cl, L), (cr, R)):
        f = fit(d, t, "RuslanDisplay-Regular.ttf", mw, H * 0.42, spacing=30)
        text_center(d, c, H / 2, t, f, GOLD, spacing=30)
    save(img, "02_strogaya_zoloto")

# 3. Каллиграфия — рукописный шрифт, тонкие росчерки
def d3(L, R):
    img = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(img)
    cl, cr, mw = halves(H * 0.8)
    for c, t in ((cl, L), (cr, R)):
        f = fit(d, t, "MarckScript-Regular.ttf", mw, H * 0.62)
        text_center(d, c, H / 2, t, f, BLACK)
        tw = d.textlength(t, font=f)
        lo, hi = (H * 0.3, W / 2 - H * 0.3) if c < W / 2 else (W / 2 + H * 0.3, W - H * 0.3)
        for s in (-1, 1):
            x0 = c + s * (tw / 2 + H * 0.25)
            x1 = c + s * (tw / 2 + H * 1.6)
            x1 = max(lo, min(hi, x1))
            d.line([min(x0, x1), H / 2, max(x0, x1), H / 2], fill=BLACK, width=4)
            diamond(d, x1, H / 2, H * 0.05, BLACK)
    save(img, "03_kalligrafiya")

# 4. Орнамент — классическая антиква, бордюр из ромбов
def d4(L, R):
    img = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(img)
    r, step = H * 0.04, H * 0.16
    x = step / 2
    while x < W:
        for y in (H * 0.1, H * 0.9):
            diamond(d, x, y, r, BLACK)
        d.ellipse([x + step / 2 - 7, H * 0.1 - 7, x + step / 2 + 7, H * 0.1 + 7], fill=BLACK)
        d.ellipse([x + step / 2 - 7, H * 0.9 - 7, x + step / 2 + 7, H * 0.9 + 7], fill=BLACK)
        x += step
    for x in (H * 0.6, W - H * 0.6):
        ortho_cross(d, x, H / 2, H * 0.5, BLACK)
    cl, cr, mw = halves(H * 1.2)
    for c, t in ((cl, L), (cr, R)):
        f = fit(d, t, "OldStandard-Bold.ttf", mw, H * 0.4, spacing=12)
        text_center(d, c, H / 2, t, f, BLACK, spacing=12)
    save(img, "04_ornament")

# 5. Свеча — свечи по краям, контрастный шрифт
def d5(L, R):
    img = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, H * 0.06], fill=BLACK); d.rectangle([0, H * 0.94, W, H], fill=BLACK)
    for x in (H * 0.55, W - H * 0.55):
        candle(d, x, H / 2 + H * 0.05, H * 0.66, BLACK, WHITE)
    cl, cr, mw = halves(H * 1.1)
    for c, t in ((cl, L), (cr, R)):
        f = fit(d, t, "YesevaOne-Regular.ttf", mw, H * 0.44)
        text_center(d, c, H / 2, t, f, BLACK)
    save(img, "05_svecha")

# 6. Минимал — без религиозных символов, разрядка
def d6(L, R):
    img = Image.new("RGB", (W, H), WHITE); d = ImageDraw.Draw(img)
    cl, cr, mw = halves(H * 0.6)
    for c, t in ((cl, L), (cr, R)):
        f = fit(d, t, "CormorantGaramond[wght].ttf", mw, H * 0.4, wght=600, spacing=40)
        text_center(d, c, H / 2, t, f, BLACK, spacing=40)
    d.line([H * 0.3, H * 0.2, H * 0.3, H * 0.8], fill=BLACK, width=4)
    d.line([W - H * 0.3, H * 0.2, W - H * 0.3, H * 0.8], fill=BLACK, width=4)
    for x in (W / 2 - H * 0.2, W / 2 + H * 0.2):
        diamond(d, x, H / 2, H * 0.06, BLACK)
    save(img, "06_minimal_bez_simvolov")

d1("ВЕЧНАЯ ПАМЯТЬ", "ОТ РОДНЫХ И БЛИЗКИХ")
d2("СКОРБИМ", "ОТ ДРУЗЕЙ И КОЛЛЕГ")
d3("Любимой маме и бабушке", "от детей и внуков")
d4("С ГЛУБОКОЙ СКОРБЬЮ", "ОТ СЕМЬИ ИВАНОВЫХ")
d5("Дорогому мужу и отцу", "помним, любим, скорбим")
d6("ПОМНИМ  ЛЮБИМ", "ОТ КОЛЛЕКТИВА")

# превью: все ленты стопкой (каждая разрезана пополам для читаемости)
names = sorted(f for f in os.listdir(OUT) if f.endswith(".png"))
pw = 2400
rows = []
for n in names:
    im = Image.open(f"{OUT}/{n}")
    a, b = im.crop((0, 0, W // 2, H)), im.crop((W // 2, 0, W, H))
    for part in (a, b):
        rows.append(part.resize((pw, int(H * pw / (W // 2)))))
    rows.append(None)
rh = rows[0].height
tot = sum(r.height + 12 if r else 50 for r in rows)
prev = Image.new("RGB", (pw + 80, tot + 40), (110, 110, 110))
y = 20
for r in rows:
    if r is None: y += 50; continue
    prev.paste(r, (40, y)); y += r.height + 12
prev.save(str(ROOT / "docs" / "preview.png"))
print(names)
