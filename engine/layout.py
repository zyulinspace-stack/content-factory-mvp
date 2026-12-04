"""Вёрстка без вылетов. Используй эти функции вместо ручного d.text() для любого текста в карточках, телефонах и плашках.
    from layout import fit_lines, text_card, fstamp, phone, screen_text, SAFE
Правила:
  * SAFE — безопасная зона контента сцены (x 70–1010, y 380–1360 для Instagram/YouTube; для TikTok — см. base.TT_SAFE);
  * текст только через fit_lines/text_card/screen_text: перенос по ширине контейнера и уменьшение до minfs;
  * ширину карточки задавай от зоны: min(нужная, B.MAXW - 40), позицию — от B.CX;
  * штамп поверх других объектов — fstamp (с тёмной подложкой), на пустом фоне можно обычный stamp;
  * после сборки: python3 build.py --audit → «0 нарушений»."""
from PIL import Image, ImageDraw
from common import *
import base as _B

SAFE = (70, 380, 1010, 1360)
PAPER = _B.PAPER; INKB = _B.INKB

def fit_lines(txt, maxw, key="b", fs=48, minfs=26, maxlines=4):
    """Перенос по словам + уменьшение кегля, пока текст не влезет в maxw и maxlines. -> (font, lines)."""
    while True:
        f = F(key, fs); lines = wrap(txt, f, maxw)
        if (len(lines) <= maxlines and all(f.getlength(l) <= maxw for l in lines)) or fs <= minfs: return f, lines
        fs -= 2

def text_card(txt, w, key="b", fs=48, minfs=26, maxlines=4, fill=None, col=None, shadow=None, pad_x=40, pad_y=30, r=22, align="l", lh=1.25, shown=None):
    """Бумажная карточка с текстом, высота по тексту. shown — видимая часть (для эффекта печати): размер считается по полному txt,
    поэтому карточка не прыгает, пока текст набирается."""
    fill = PAPER if fill is None else fill; col = INKB if col is None else col; shadow = OR if shadow is None else shadow
    f, lines = fit_lines(txt, w - 2 * pad_x, key, fs, minfs, maxlines)
    step = int(f.size * lh); h = pad_y * 2 + step * len(lines) - int(f.size * (lh - 1))
    im, pad = _B.paper(w, h, r=r, fill=fill, shadow=shadow); d = ImageDraw.Draw(im)
    vis = lines if shown is None else wrap(shown, f, w - 2 * pad_x)[:len(lines)]
    for i, l in enumerate(vis):
        y = pad + pad_y + i * step
        if align == "c": d.text((pad + w / 2, y), l, font=f, fill=col, anchor="mt")
        else: d.text((pad + pad_x, y), l, font=f, fill=col)
    return im

def fstamp(txt, col=None, fs=64, rot=-6):
    """Штамп с тёмной подложкой и белой обводкой-наклейкой: читается поверх карточек и телефонов."""
    col = _B.REDC if col is None else col
    f = F("k", fs); tw = f.getlength(txt); w, h = int(tw) + 76, fs + 58
    im = Image.new("RGBA", (w + 28, h + 28), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, w + 24, h + 24), 20, fill=(255, 255, 255))
    d.rounded_rectangle((14, 14, w + 14, h + 14), 14, fill=(20, 19, 18), outline=col, width=8)
    d.text((14 + w / 2, 14 + h / 2 + 2), txt, font=f, fill=col, anchor="mm")
    return im.rotate(rot, resample=Image.BICUBIC, expand=True)

def phone(w, h, fill=None):
    """Телефон-макет. -> (im, d, (sx0, sy0, sx1, sy1)) — прямоугольник экрана для screen_text."""
    fill = PAPER if fill is None else fill
    im = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 14, w + 12, h + 14), int(w * 0.14), fill=(0, 0, 0, 255))
    d.rounded_rectangle((0, 0, w, h), int(w * 0.14), fill=(14, 14, 16), outline=(120, 110, 100), width=4)
    b = max(10, int(w * 0.04)); d.rounded_rectangle((b, b, w - b, h - b), int(w * 0.11), fill=fill)
    d.rounded_rectangle((w / 2 - w * 0.13, b + 8, w / 2 + w * 0.13, b + 8 + w * 0.06), 10, fill=(14, 14, 16))
    return im, d, (b, b, w - b, h - b)

def screen_text(d, rect, txt, key="xb", fs=44, minfs=22, col=None, top=0.18, maxlines=6, lh=1.22, pad=0.1):
    """Текст внутри экрана телефона/окна: поля pad от ширины, перенос и уменьшение. -> y под последней строкой."""
    col = INKB if col is None else col
    sx0, sy0, sx1, sy1 = rect; mw = (sx1 - sx0) * (1 - 2 * pad)
    f, lines = fit_lines(txt, mw, key, fs, minfs, maxlines)
    y = sy0 + (sy1 - sy0) * top
    for l in lines: d.text((sx0 + (sx1 - sx0) * pad, y), l, font=f, fill=col); y += f.size * lh
    return y
