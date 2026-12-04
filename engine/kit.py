"""Общие элементы для «пошаговых» рилсов (шаг-номер, окно, комментарий-призыв). Стиль — _Система_рилсов."""
import math
from PIL import Image, ImageDraw
import base as B
from base import *
from layout import fstamp, text_card, fit_lines

def pop(t, t0, d=0.25): return back(ramp(t, t0, t0 + d))
def at(word, after=None, k=0.1): return B.T(word, after) - k

def window(w, h, title="", fill=None):
    fill = PANEL if fill is None else fill
    im, pad = shadow_card((w, h), fill=fill); d = ImageDraw.Draw(im)
    for i, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]): d.ellipse((pad + 24 + i * 30, pad + 22, pad + 42 + i * 30, pad + 40), fill=c)
    if title:
        f = F("mono", 24)
        while f.getlength(title) > w - 220: f = F("mono", f.size - 2)
        d.text((pad + w / 2 + 40, pad + 31), title, font=f, fill=GR, anchor="mm")
    d.line((pad, pad + 60, pad + w, pad + 60), fill=LINE, width=3)
    return im, d, pad

def step_head(fr, t, t0, n, total, name):
    """Номер шага в оранжевом круге + название + полоска шагов."""
    g = eo(ramp(t, t0, t0 + 0.3)); X = B.CX
    im = Image.new("RGBA", (130, 130), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((6, 10, 124, 128), fill=INKB); d.ellipse((2, 2, 118, 118), fill=OR, outline=INKB, width=5)
    d.text((60, 62), str(n), font=F("k", 70), fill=INKB, anchor="mm")
    f = F("k", 76)
    while f.getlength(name) > B.MAXW - 220: f = F("k", f.size - 4)
    tw = f.getlength(name); x0 = X - (tw + 150) / 2
    paste(fr, im, int(x0 + 60), 300, scale=0.6 + 0.4 * back(ramp(t, t0, t0 + 0.3)), alpha=g)
    paste(fr, text_layer(name, f, INK), int(x0 + 150 + tw / 2), 300, alpha=g, scale=0.95 + 0.05 * g)
    d2 = ImageDraw.Draw(fr); w = 56; gap = 12; x = X - (total * w + (total - 1) * gap) / 2
    for k in range(total):
        c = OR if k < n else LINE
        d2.rounded_rectangle((x + k * (w + gap), 384, x + k * (w + gap) + w, 394), 5, fill=c)

def cta_comment(fr, t, t0, word, reply, tw_word, t_reply):
    """Комментарий с кодовым словом + ответ «в директ»."""
    X = B.CX
    g = pop(t, t0 + 0.1, 0.3)
    im, pad = paper(860, 230, r=30); d = ImageDraw.Draw(im)
    d.ellipse((pad + 36, pad + 40, pad + 116, pad + 120), fill=(200, 190, 176), outline=INKB, width=3)
    d.text((pad + 140, pad + 54), "ты · только что", font=F("m", 28), fill=MUTE)
    n, car = typed(word, t, tw_word - 0.3, tw_word + 0.2)
    if t < tw_word - 0.3: n, car = "", True
    d.text((pad + 140, pad + 96), n + ("|" if car or int(t * 3) % 2 else ""), font=F("k", 92), fill=INKB)
    d.text((pad + 800, pad + 70), "♥", font=F("b", 40), fill=REDC, anchor="mm")
    paste(fr, im, X, 760 + int(30 * (1 - g)), scale=0.92 + 0.08 * g, alpha=clamp(g * 2))
    if t >= t_reply:
        g2 = pop(t, t_reply, 0.3)
        im2, d2, p2 = window(760, 220, "Директ")
        f, lines = fit_lines(reply, 680, "xb", 44, 30, 2)
        for i, l in enumerate(lines): d2.text((p2 + 40, p2 + 100 + i * (f.size + 10)), l, font=f, fill=INK)
        paste(fr, im2, X + 30, 1110 + int(30 * (1 - g2)), scale=0.92 + 0.08 * g2, alpha=clamp(g2 * 2))

def check_list(fr, t, items, x, y, w, row=96, show=None):
    """Список с галочками: items = [(текст, t_on)]."""
    for i, (txt, ton) in enumerate(items):
        st = min(ton - 0.15, show + i * 0.15) if show is not None else ton - 0.15
        if t < st - 0.1: continue
        g = pop(t, st, 0.25); done = t >= ton
        im, pad = paper(w, 76, r=18); d = ImageDraw.Draw(im)
        d.rounded_rectangle((pad + 20, pad + 16, pad + 64, pad + 60), 10, fill=GRN if done else PAPER, outline=INKB, width=4)
        if done: d.text((pad + 42, pad + 38), "✓", font=F("k", 34), fill=INKB, anchor="mm")
        f, lines = fit_lines(txt, w - 120, "xb", 38, 26, 1)
        d.text((pad + 88, pad + 38), lines[0], font=f, fill=INKB, anchor="lm")
        paste(fr, im, x, y + i * row + int(20 * (1 - g)), scale=0.92 + 0.08 * g, alpha=clamp(g * 2))
