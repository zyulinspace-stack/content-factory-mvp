"""Стиль «Красный журнал» — шаблон инфо-роликов (утверждён 18.11.2026).
Подключение в build.py после `import base as B` и до B.init():  import style_red as S; S.apply(B)
Описание и правила — Рилсы/СТИЛЬ_рилсов_красный_журнал.md."""
import math, os
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageChops
import base as B
from base import F, paste, clamp, eo, W, H

RED_TOP = (214, 92, 56); RED_BOT = (234, 52, 36)       # градиент фона сверху вниз
INKD = (14, 14, 16); WHITE = (255, 255, 255); CREAM = (250, 244, 232)
YELLOW = (255, 214, 64); GREENOK = (70, 200, 120)
CAP_Y = 1330; CAP_MAXW = 760                          # субтитры выше нижнего UI Instagram

_BG = None
def _make_bg():
    bg = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / H; d.line((0, y, W, y), fill=tuple(int(a + (b - a) * k) for a, b in zip(RED_TOP, RED_BOT)) + (255,))
    v = Image.new("L", (W, H), 0); ImageDraw.Draw(v).ellipse((-300, -200, W + 300, H + 200), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(260)); dark = Image.new("RGBA", (W, H), (60, 8, 4, 255)); bg = Image.composite(bg, dark, v)
    import numpy as np
    n = Image.fromarray(np.random.default_rng(7).normal(128, 50, (H, W)).clip(0, 255).astype("uint8"), "L"); grain = Image.merge("RGBA", (n, n, n, n.point(lambda p: 26)))
    bg.alpha_composite(grain); return bg
def background(t):
    global _BG
    if _BG is None: _BG = _make_bg()
    return _BG.copy()

def header(fr, t):
    d = ImageDraw.Draw(fr)
    fr.alpha_composite(B.AVA56, (48, 52)); d.ellipse((46, 50, 106, 110), outline=WHITE, width=3)
    d.text((122, 62), B.HANDLE, font=F("b", 28), fill=WHITE)
    d.text((122, 96), B.CFG["sub"], font=F("r", 22), fill=(255, 220, 205))
    d.text((W - 48, 80), B.CFG["tag"], font=F("mono", 24), fill=(255, 200, 185), anchor="rm")
    p = clamp(t / B.DUR); d.line((48, 136, W - 48, 136), fill=(150, 40, 25), width=4); d.line((48, 136, 48 + (W - 96) * p, 136), fill=WHITE, width=4)

def captions(fr, t, y=CAP_Y, cx=None, maxw=CAP_MAXW, fs0=56):
    """Субтитры: белый текст на чёрной плашке; акцентные слова — жёлтые на красной подложке."""
    WD, PH, ACC = B.WORDS, B.PHR, B.ACC
    pi = None
    for k, ph in enumerate(PH):
        if WD[ph[0]]["s"] - 0.04 <= t: pi = k
    if pi is None: return
    ph = PH[pi]
    if t > WD[ph[-1]]["e"] + 0.7: return
    f = F("k", fs0); toks = [WD[i]["w"].upper() for i in ph]; sp = f.getlength(" ")
    tot = sum(f.getlength(x) for x in toks) + sp * (len(toks) - 1)
    if tot > maxw: f = F("k", int(fs0 * maxw / tot)); sp = f.getlength(" "); tot = sum(f.getlength(x) for x in toks) + sp * (len(toks) - 1)
    pop = B.back(B.ramp(t, WD[ph[0]]["s"] - 0.04, WD[ph[0]]["s"] + 0.16))
    bw, bh = tot + 56, f.size + 40
    box = Image.new("RGBA", (int(bw) + 4, int(bh) + 4), (0, 0, 0, 0)); d = ImageDraw.Draw(box)
    d.rounded_rectangle((0, 0, bw, bh), 10, fill=INKD)
    x = 28
    for j, i in enumerate(ph):
        said = t >= WD[i]["s"] - 0.03; tk = toks[j]; tw = f.getlength(tk)
        if i in ACC and said: d.rounded_rectangle((x - 8, 10, x + tw + 8, bh - 10), 6, fill=RED_BOT); d.text((x, 18), tk, font=f, fill=YELLOW)
        else: d.text((x, 18), tk, font=f, fill=WHITE if said else (120, 116, 112))
        x += tw + sp
    paste(fr, box, W // 2 if cx is None else cx, y + bh / 2, scale=0.92 + 0.08 * pop)

def apply(Bmod):
    Bmod.background = background; Bmod.header = header; Bmod.captions = captions

# ---------- элементы стиля ----------
_CUT = {}
def cutout(path, h, border=16, torn=True, bw=True):
    """Лицо-вырезка: ч/б, контраст, рваная белая обводка (журнальная вырезка)."""
    key = (path, h, border, torn, bw)
    if key in _CUT: return _CUT[key]
    im = Image.open(path).convert("RGBA"); k = h / im.height; im = im.resize((int(im.width * k), h), Image.LANCZOS); a = im.getchannel("A")
    if bw:
        g = ImageOps.autocontrast(ImageOps.grayscale(im.convert("RGB")), cutoff=2); g = ImageOps.colorize(g, (20, 18, 16), CREAM); im = Image.merge("RGBA", (*g.split(), a))
    pad = border + 24; big = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0)); A = Image.new("L", big.size, 0); A.paste(a, (pad, pad))
    edge = A.filter(ImageFilter.MaxFilter(border * 2 + 1))
    if torn:
        import random; random.seed(h)
        rnd = Image.effect_noise(big.size, 90).filter(ImageFilter.GaussianBlur(2))
        edge = ImageChops.multiply(edge, rnd.point(lambda v: 255 if v > 70 else 0)).filter(ImageFilter.MaxFilter(5))
        edge = ImageChops.lighter(edge, A.filter(ImageFilter.MaxFilter(9)))
    sh = Image.new("RGBA", big.size, (60, 6, 2, 0)); sh.putalpha(edge.point(lambda v: v * 0.45).filter(ImageFilter.GaussianBlur(10)))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0)); out.alpha_composite(sh, (0, 0))
    out2 = Image.new("RGBA", (big.width + 16, big.height + 16), (0, 0, 0, 0)); out2.alpha_composite(sh, (12, 14))
    wb = Image.new("RGBA", big.size, WHITE + (255,)); wb.putalpha(edge); out2.alpha_composite(wb, (0, 0)); out2.alpha_composite(im, (pad, pad))
    _CUT[key] = out2; return out2

def headline(txt, fs=150, fill=INKD, stroke=WHITE, sw=10):
    """Заголовок: Inter Display Black, толстая контрастная обводка."""
    f = F("k", fs); w = int(f.getlength(txt)) + sw * 4 + 20; h = int(fs * 1.3) + sw * 4
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(im).text((w / 2, h / 2), txt, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=stroke); return im

def tag(txt, fs=46, fill=INKD, fg=WHITE, accent=None, pad=(26, 14)):
    """Плашка-тег: чёрная, белый текст; accent — цветная полоса слева."""
    f = F("k", fs); w = int(f.getlength(txt)) + pad[0] * 2 + (14 if accent else 0); h = fs + pad[1] * 2
    im = Image.new("RGBA", (w + 10, h + 10), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, w + 8, h + 8), 8, fill=(60, 6, 2, 160)); d.rounded_rectangle((0, 0, w, h), 8, fill=fill)
    if accent: d.rounded_rectangle((0, 0, 12, h), 4, fill=accent)
    d.text((w / 2 + (7 if accent else 0), h / 2), txt, font=f, fill=fg, anchor="mm"); return im

def fail_tag(fs=44):
    return tag("✗ ПРОВАЛ", fs, fill=WHITE, fg=RED_BOT)

def place(fr, im, cx, cy, rot=0, scale=1.0, alpha=1.0):
    if rot: im = im.rotate(rot, Image.BICUBIC, expand=True)
    paste(fr, im, cx, cy, scale=scale, alpha=alpha)

def shake(t, hits, amp=12, dur=0.28):
    dx = dy = 0
    for h in hits:
        k = (t - h) / dur
        if 0 <= k < 1: a = amp * (1 - k); dx += math.sin(t * 97) * a; dy += math.cos(t * 81) * a
    return int(dx), int(dy)
def comp(fr, L, dx, dy):
    if dx or dy: L = L.crop((max(0, -dx), max(0, -dy), W - max(0, dx), H - max(0, dy)))
    fr.alpha_composite(L, (max(0, dx), max(0, dy)))
