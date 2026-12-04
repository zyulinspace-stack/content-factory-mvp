"""Псевдо-3D элементы в духе референса: пешки-агенты, диск с кольцами, изометрический бот, ноутбук.
Тёмный фон ролика + светлые «бумажные» объекты с чёрной обводкой."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from common import *

PAPER = (238, 232, 222); PAPER2 = (222, 214, 202); INKB = (14, 14, 16); GREYL = (190, 182, 170)

def pawn(d, x, y, s, body=INKB, hi=(78, 76, 80)):
    """Пешка высотой ~1.7s, точка (x, y) — центр основания."""
    d.ellipse((x - 0.62 * s, y - 0.12 * s, x + 0.62 * s, y + 0.2 * s), fill=(0, 0, 0, 90))
    d.ellipse((x - 0.5 * s, y - 0.16 * s, x + 0.5 * s, y + 0.12 * s), fill=body)
    d.rectangle((x - 0.5 * s, y - 0.3 * s, x + 0.5 * s, y - 0.02 * s), fill=body)
    d.ellipse((x - 0.5 * s, y - 0.44 * s, x + 0.5 * s, y - 0.16 * s), fill=hi)
    d.polygon([(x - 0.36 * s, y - 0.3 * s), (x + 0.36 * s, y - 0.3 * s), (x + 0.15 * s, y - 1.1 * s), (x - 0.15 * s, y - 1.1 * s)], fill=body)
    d.polygon([(x - 0.36 * s, y - 0.3 * s), (x - 0.22 * s, y - 0.3 * s), (x - 0.06 * s, y - 1.1 * s), (x - 0.15 * s, y - 1.1 * s)], fill=hi)
    d.ellipse((x - 0.3 * s, y - 1.2 * s, x + 0.3 * s, y - 1.0 * s), fill=body)
    d.ellipse((x - 0.3 * s, y - 1.72 * s, x + 0.3 * s, y - 1.12 * s), fill=body)
    d.ellipse((x - 0.2 * s, y - 1.64 * s, x - 0.02 * s, y - 1.46 * s), fill=hi)

def disk(d, cx, cy, rx, ry, rings=7, fill=PAPER, line=GREYL, rim=(150, 142, 132)):
    d.ellipse((cx - rx, cy - ry + 26, cx + rx, cy + ry + 26), fill=rim)  # толщина диска
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=fill, outline=INKB, width=4)
    for k in range(1, rings):
        f = k / rings; d.ellipse((cx - rx * f, cy - ry * f, cx + rx * f, cy + ry * f), outline=line, width=2)

def iso_bot(d, cx, cy, s, col=OR, eye=INKB):
    """Изометрический куб-бот (наш маскот): верх светлее, правая грань темнее, глаза на левой грани."""
    top = [(cx, cy - s), (cx + s, cy - s * 0.5), (cx, cy), (cx - s, cy - s * 0.5)]
    left = [(cx - s, cy - s * 0.5), (cx, cy), (cx, cy + s * 1.0), (cx - s, cy + s * 0.5)]
    right = [(cx, cy), (cx + s, cy - s * 0.5), (cx + s, cy + s * 0.5), (cx, cy + s * 1.0)]
    d.polygon(top, fill=tuple(min(255, c + 40) for c in col), outline=INKB, width=4)
    d.polygon(left, fill=col, outline=INKB, width=4)
    d.polygon(right, fill=tuple(int(c * 0.72) for c in col), outline=INKB, width=4)
    for ex in (-0.68, -0.32):
        x0 = cx + ex * s; y0 = cy + (-ex) * s * 0.5 * -1 + s * 0.05
        d.polygon([(x0, y0), (x0 + 0.16 * s, y0 + 0.08 * s), (x0 + 0.16 * s, y0 + 0.42 * s), (x0, y0 + 0.34 * s)], fill=eye)
    d.line((cx, cy - s, cx, cy - s * 1.45), fill=INKB, width=6); d.ellipse((cx - 12, cy - s * 1.45 - 12, cx + 12, cy - s * 1.45 + 12), fill=col, outline=INKB, width=3)

def crowd_on_disk(d, cx, cy, rx, ry, n, t=0.0, seed=4):
    rnd = random.Random(seed); pts = []
    for k in range(n):
        f = 0.32 + 0.66 * math.sqrt(rnd.random()); a = rnd.random() * 2 * math.pi
        pts.append((cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)))
    pts.sort(key=lambda p: p[1])
    for x, y in pts:
        depth = (y - (cy - ry)) / (2 * ry); pawn(d, x, y, 13 + 13 * depth)

def paper_card(w, h, r=10, fill=PAPER, title=None, tag=None):
    pad = 24; im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((pad + 12, pad + 12, pad + w + 12, pad + h + 12), fill=OR)          # оранжевая жёсткая тень
    d.rectangle((pad, pad, pad + w, pad + h), fill=fill, outline=INKB, width=5)
    if title:
        d.rectangle((pad, pad, pad + w, pad + 56), fill=PAPER2, outline=INKB, width=5)
        for i in range(3): d.rectangle((pad + 20 + i * 22, pad + 20, pad + 34 + i * 22, pad + 34), outline=INKB, width=3)
        d.text((pad + 100, pad + 28), title, font=F("mono", 26), fill=INKB, anchor="lm")
        if tag: d.text((pad + w - 20, pad + 28), tag, font=F("mono", 22), fill=(120, 112, 102), anchor="rm")
    return im, pad

def laptop(d, cx, cy, s, screen_fill=PAPER, t=0.0):
    """Изометрический ноутбук: экран с ботом, клавиатура."""
    base = [(cx - s, cy), (cx, cy + s * 0.5), (cx + s, cy), (cx, cy - s * 0.5)]
    d.polygon([(x, y + 22) for x, y in base], fill=(150, 142, 132), outline=INKB)
    d.polygon(base, fill=PAPER, outline=INKB, width=5)
    kb = [(cx - s * 0.62, cy - s * 0.06), (cx - s * 0.02, cy + s * 0.24), (cx + s * 0.5, cy - 0.02 * s), (cx - s * 0.1, cy - s * 0.32)]
    d.polygon(kb, fill=(40, 40, 44), outline=INKB)
    scr = [(cx - s, cy), (cx, cy - s * 0.5), (cx, cy - s * 1.55), (cx - s, cy - s * 1.05)]
    d.polygon(scr, fill=INKB)
    inner = [(cx - s * 0.92, cy - s * 0.08), (cx - s * 0.06, cy - s * 0.51), (cx - s * 0.06, cy - s * 1.45), (cx - s * 0.92, cy - s * 1.0)]
    d.polygon(inner, fill=screen_fill, outline=OR, width=6)
    return ((cx - s * 0.49), (cy - s * 0.76))  # центр экрана
