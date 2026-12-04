#!/usr/bin/env python3
"""Общие помощники рилсов (шрифты, цвета, easing).
Вход: words.json [{w,s,e}], voice.(mp3|wav) опционально, avatar_bust.png, photo.jpg.
"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
FD = os.path.join(HERE, "fonts") + "/"
MONO = os.path.join(HERE, "fonts", "DejaVuSansMono.ttf")
_fc = {}
def F(w, s):
    k = (w, s)
    if k not in _fc:
        p = MONO if w == "mono" else FD + {"r": "Inter-Regular", "m": "Inter-Medium", "sb": "Inter-SemiBold",
                                           "b": "Inter-Bold", "xb": "InterDisplay-ExtraBold", "k": "InterDisplay-Black"}[w] + ".otf"
        _fc[k] = ImageFont.truetype(p, s)
    return _fc[k]

OR = (214, 108, 52); OR2 = (240, 150, 90); INK = (246, 238, 224); GR = (138, 132, 124)
PANEL = (36, 34, 32); PANEL2 = (44, 42, 39); LINE = (64, 60, 56); DIM = (78, 74, 70)
BGC = (24, 23, 22); CARD = (255, 250, 242); GREEN = (96, 200, 130); RED = (235, 90, 75)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(t): t = clamp(t); return 1 - (1 - t) ** 3
def eio(t): t = clamp(t); return 3 * t * t - 2 * t * t * t
def back(t):
    t = clamp(t); c = 1.7
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def ramp(t, a, b): return clamp((t - a) / max(1e-6, b - a))
def lerp(a, b, t): return a + (b - a) * t


# ---------- ассеты ----------
def load_bust(p, width=1000):
    if not os.path.exists(p): return None
    im = Image.open(p).convert("RGBA")
    a = np.array(im); al = a[..., 3]; al[al >= 245] = 255; a[..., 3] = al
    im = Image.fromarray(a, "RGBA"); im = im.crop((0, im.getbbox()[1], im.width, im.height))
    return im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
PHOTO = Image.open(os.path.join(HERE, "photo.jpg")).convert("RGB") if os.path.exists(os.path.join(HERE, "photo.jpg")) else Image.new("RGB", (300,300), OR)
def avatar(d):
    im = PHOTO.resize((d, d), Image.LANCZOS); m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse((0, 0, d - 1, d - 1), fill=255); out = Image.new("RGBA", (d, d)); out.paste(im, (0, 0), m); return out
AVA = avatar(150)

def bg_base():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H * 0.5) / H) ** 2)
    base = np.array(BGC, np.float32)[None, None] * (1.15 - 0.45 * np.clip(r * 1.6, 0, 1)[..., None])
    return Image.fromarray(base.clip(0, 255).astype(np.uint8)).convert("RGBA")
BG = bg_base()
GLOW = Image.new("RGBA", (1000, 1000), (0, 0, 0, 0))
ImageDraw.Draw(GLOW).ellipse((150, 150, 850, 850), fill=OR + (60,))
GLOW = GLOW.filter(ImageFilter.GaussianBlur(140))
random.seed(7)
PART = [(random.uniform(0, W), random.uniform(0, H), random.uniform(2, 5), random.uniform(10, 40), random.uniform(0, 6.28)) for _ in range(22)]

def shadow_card(size, r=28, fill=PANEL, blur=26, alpha=40):
    w, h = size; pad = blur * 2
    im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad + 12, pad + w, pad + h + 12), r, fill=(0, 0, 0, alpha * 3))
    im = im.filter(ImageFilter.GaussianBlur(blur)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad + 10, pad + 10, pad + w + 10, pad + h + 10), r, fill=(8, 8, 8, 255))  # жёсткая тень (бруталистский стиль)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), r, fill=fill, outline=(120, 110, 100), width=4)
    return im, pad

# Аудит вёрстки: при REEL_AUDIT движок включает запись, и каждый paste() сцены сохраняет видимые границы элемента.
AUDIT = {"on": False, "boxes": []}

def paste(base, im, x, y, alpha=1.0, scale=1.0, anchor="c", audit=True):
    """audit=False — для элементов, которые намеренно уходят за край (бюст снизу, вырезка человека, фон)."""
    if alpha <= 0.01 or im is None: return
    if abs(scale - 1) > 0.01:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if alpha < 0.999:
        a = im.getchannel("A").point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    if anchor == "c": x, y = x - im.width // 2, y - im.height // 2
    x, y = int(x), int(y)
    if AUDIT["on"] and audit and alpha >= 0.9 and abs(scale - 1) <= 0.03:   # пружина и проявление не считаются
        bb = im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
        if bb: AUDIT["boxes"].append((x + bb[0], y + bb[1], x + bb[2], y + bb[3]))
    # обрезка по кадру, чтобы всегда честно смешивать альфу
    cx0, cy0 = max(0, -x), max(0, -y); cx1, cy1 = min(im.width, W - x), min(im.height, H - y)
    if cx1 <= cx0 or cy1 <= cy0: return
    base.alpha_composite(im.crop((cx0, cy0, cx1, cy1)), (x + cx0, y + cy0))

def text_layer(txt, font, fill=INK):
    bb = font.getbbox(txt); sh = 7 if font.size >= 64 else 0
    im = Image.new("RGBA", (bb[2] + 8 + sh, bb[3] + 12 + sh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if sh: d.text((4 + sh, 2 + sh), txt, font=font, fill=(8, 8, 8))  # жёсткая тень у крупных заголовков
    d.text((4, 2), txt, font=font, fill=fill); return im

def star(d, cx, cy, R, col, n=12, wdt=None):
    for k in range(n):
        a = k * math.pi * 2 / n + 0.13 * (k % 3)
        rr = R * (0.78 + 0.22 * ((k * 7) % 5) / 4)
        d.line((cx, cy, cx + rr * math.cos(a), cy + rr * math.sin(a)), fill=col, width=wdt or max(3, int(R * 0.16)))

def pill(d, x, y, txt, font, fg, bg, padx=22, h=52, outline=None):
    w = font.getlength(txt) + padx * 2
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=bg, outline=outline, width=2 if outline else 0)
    d.text((x + w / 2, y + h / 2), txt, font=font, fill=fg, anchor="mm"); return w

def typed(full, t, a, b):
    n = int(len(full) * clamp(ramp(t, a, b)))
    return full[:n], n < len(full)

def wrap(txt, font, maxw):
    lines, cur = [], ""
    for w in txt.split(" "):
        tr = (cur + " " + w).strip()
        if font.getlength(tr) <= maxw: cur = tr
        else: lines.append(cur); cur = w
    lines.append(cur); return lines

def cursor(d, x, y, s=1.0):
    pts = [(0, 0), (0, 34), (9, 26), (15, 40), (21, 37), (15, 24), (27, 24)]
    d.polygon([(x + px * s, y + py * s) for px, py in pts], fill=CARD, outline=(0, 0, 0))

