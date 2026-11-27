"""Сгенерировать примеры всех дизайнов в designs/out и превью в docs/preview.png."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PIL import Image
from topalent.render import DESIGNS, Ribbon, render, colorize

SAMPLES = [
    ("ВЕЧНАЯ ПАМЯТЬ", "МИХАИЛУ ОТ ЗЯТЯ", "Белая", "Чёрный"),
    ("ВЕЧНАЯ ПАМЯТЬ", "ОТ РОДНЫХ И БЛИЗКИХ", "Белая", "Чёрный"),
    ("СКОРБИМ", "ОТ ДРУЗЕЙ И КОЛЛЕГ", "Чёрная", "Золото"),
    ("Любимой маме и бабушке", "от детей и внуков", "Белая", "Чёрный"),
    ("С ГЛУБОКОЙ СКОРБЬЮ", "ОТ СЕМЬИ ИВАНОВЫХ", "Бордовая", "Золото"),
    ("Дорогому мужу и отцу", "помним, любим, скорбим", "Белая", "Чёрный"),
    ("ПОМНИМ  ЛЮБИМ", "ОТ КОЛЛЕКТИВА", "Чёрная", "Серебро"),
    ("ВЕЧНАЯ ПАМЯТЬ", "ОТ РОДНЫХ И БЛИЗКИХ", "Зелёная", "Золото"),
    ("ВЕЧНАЯ СЛАВА ГЕРОЮ", "ОТ СОСЛУЖИВЦЕВ", "Триколор", "Чёрный"),
]
out = os.path.join(ROOT, "designs", "out"); os.makedirs(out, exist_ok=True)
rows = []
for i, (name, (l, r, rib, ink)) in enumerate(zip(DESIGNS, SAMPLES), 1):
    mask = render(name, Ribbon(l, r))
    img = colorize(mask, rib, ink)
    img.save(os.path.join(out, f"{i:02d}.png"), dpi=(203, 203))
    rows.append(img)
pw = 2400
parts = []
for im in rows:
    W, H = im.size
    for box in ((0, 0, W // 2, H), (W // 2, 0, W, H)):
        parts.append(im.crop(box).resize((pw, int(H * pw / (W // 2)))))
    parts.append(None)
tot = sum(p.height + 12 if p else 50 for p in parts)
prev = Image.new("RGB", (pw + 80, tot + 40), (120, 120, 120))
y = 20
for p in parts:
    if p is None: y += 50; continue
    prev.paste(p, (40, y)); y += p.height + 12
os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
prev.save(os.path.join(ROOT, "docs", "preview.png"))
print("ok", len(rows))
