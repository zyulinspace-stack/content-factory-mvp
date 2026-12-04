"""Общий движок рилсов: тайминги по словам, субтитры-плашки, шапка, финальная подписка, рендер в ffmpeg.
Использование: import base as B; B.init(here, acc=[...], sub="...", tag="{ ... }"); затем B.T/B.find/B.captions/B.header/B.sub_scene/B.run.
"""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

PAPER = (246, 238, 224); PAPER2 = (228, 218, 202); INKB = (12, 12, 14); MUTE = (128, 120, 110)
WORDS = []; PHR = []; ACC = set(); DUR = 0.0; HERE = "."; CFG = {}
GRN = (96, 200, 130); REDC = (226, 88, 70); YEL = (240, 196, 80)
# Площадка задаётся переменной окружения: REEL_PLATFORM=ig (Instagram, по умолчанию) | yt (YouTube) | tt (TikTok)
PLATFORM = os.environ.get("REEL_PLATFORM", "ig")
HANDLE = os.environ.get("REEL_HANDLE", "@your_channel")
TT_SAFE = (60, 170, 900, 1450)   # TikTok: весь текст и важная графика только внутри x 60–900, y 170–1450
CX = 480 if PLATFORM == "tt" else W // 2          # центр композиции по x — ставь объекты относительно CX
MAXW = 820 if PLATFORM == "tt" else 960           # максимальная ширина объекта сцены

def norm(x): return x.strip(" .,—:!?«»\"").lower()
def find(word, start=0):
    for i in range(start, len(WORDS)):
        if norm(WORDS[i]["w"]).startswith(norm(word)): return i
    raise KeyError(word)
def T(word, after=None):
    st = 0 if after is None else (find(after) if isinstance(after, str) else after)
    return WORDS[find(word, st)]["s"]
def chain(words):
    """Последовательные якоря: каждое слово ищется после предыдущего. -> список индексов."""
    out = []; p = 0
    for w in words:
        i = find(w, p); out.append(i); p = i + 1
    return out

def init(here, acc=(), sub="", tag="", sub_line="инструменты для вайбкодинга", hold=0.0):
    global WORDS, PHR, ACC, DUR, HERE, AVA56, BUST
    HERE = os.path.abspath(here); CFG.update(sub=sub, tag=tag, sub_line=sub_line)
    WORDS.clear()
    for _w in json.load(open(os.path.join(here, "words.json"))):
        if _w["w"] in ("—", "-", "–") and WORDS: WORDS[-1] = dict(WORDS[-1], w=WORDS[-1]["w"] + " —", e=_w["e"])
        else: WORDS.append(dict(_w))
    ad = None
    for v in ["voice.wav", "voice.mp3"]:
        p = os.path.join(here, v)
        if os.path.exists(p):
            ad = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).decode()); break
    DUR = (max(ad, WORDS[-1]["e"] + 0.3) + hold) if ad else WORDS[-1]["e"] + 2.2
    ph = []; cur = []
    for i, w in enumerate(WORDS):
        cur.append(i); x = w["w"]
        if x.endswith((".", "!", "?", ":", "»", ",")) or x.endswith(" —") or len(cur) >= 3: ph.append(cur); cur = []
    if cur: ph.append(cur)
    m = []
    for p in ph:
        if m and len(p) == 1 and len(m[-1]) <= 3 and not WORDS[m[-1][-1]]["w"].endswith((".", "!", "?", ":")): m[-1] = m[-1] + p
        else: m.append(p)
    PHR[:] = m
    na = [norm(a) for a in acc]
    ACC.clear(); ACC.update(i for i, w in enumerate(WORDS) if norm(w["w"]) in na)
    AVA56 = avatar(56)
    bp = os.path.join(here, "avatar_bust.png")
    BUST = load_bust(bp if os.path.exists(bp) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatar_bust.png"), width=760)

def captions(fr, t, y=1440, cx=None, maxw=900, fs0=60):
    if PLATFORM == "tt": y = min(y, 1310); cx = 480; maxw = min(maxw, 780)
    pi = None
    for k, ph in enumerate(PHR):
        if WORDS[ph[0]]["s"] - 0.04 <= t: pi = k
    if pi is None: return
    ph = PHR[pi]
    if t > WORDS[ph[-1]]["e"] + 0.7: return
    f = F("k", fs0); toks = [WORDS[i]["w"].upper() for i in ph]; sp = f.getlength(" ")
    tot = sum(f.getlength(x) for x in toks) + sp * (len(toks) - 1)
    if tot > maxw: f = F("k", int(fs0 * maxw / tot)); sp = f.getlength(" "); tot = sum(f.getlength(x) for x in toks) + sp * (len(toks) - 1)
    pop = back(ramp(t, WORDS[ph[0]]["s"] - 0.04, WORDS[ph[0]]["s"] + 0.16))
    bw, bh = tot + 64, f.size + 44
    box = Image.new("RGBA", (int(bw) + 14, int(bh) + 14), (0, 0, 0, 0)); d = ImageDraw.Draw(box)
    d.rounded_rectangle((10, 10, bw + 10, bh + 10), 14, fill=OR)
    d.rounded_rectangle((0, 0, bw, bh), 14, fill=PAPER, outline=(8, 8, 8), width=5)
    x = 32
    for j, i in enumerate(ph):
        said = t >= WORDS[i]["s"] - 0.03; tk = toks[j]; tw = f.getlength(tk)
        if i in ACC and said:
            d.rounded_rectangle((x - 8, 14, x + tw + 8, bh - 12), 8, fill=OR); d.text((x, 20), tk, font=f, fill=(8, 8, 8))
        else: d.text((x, 20), tk, font=f, fill=(8, 8, 8) if said else (165, 156, 146))
        x += tw + sp
    paste(fr, box, W // 2 if cx is None else cx, y + bh / 2, scale=0.92 + 0.08 * pop)

def header(fr, t):
    if PLATFORM == "tt": return                       # в TikTok шапки нет: её перекрывает интерфейс
    d = ImageDraw.Draw(fr)
    fr.alpha_composite(AVA56, (48, 52)); d.ellipse((46, 50, 106, 110), outline=OR, width=3)
    d.text((122, 60), HANDLE, font=F("b", 28), fill=INK)
    d.text((122, 94), CFG["sub"], font=F("r", 22), fill=GR)
    d.text((W - 48, 80), CFG["tag"], font=F("mono", 24), fill=DIM, anchor="rm")
    p = clamp(t / DUR); d.line((48, 136, W - 48, 136), fill=LINE, width=4); d.line((48, 136, 48 + (W - 96) * p, 136), fill=OR, width=4)

def paper(w, h, r=24, fill=PAPER, shadow=OR, outline=INKB, ow=5):
    """Бумажная карточка с жёсткой оранжевой тенью. -> (im, pad)."""
    pad = 20; im = Image.new("RGBA", (w + pad * 2 + 14, h + pad * 2 + 14), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad + 14, pad + 14, pad + w + 14, pad + h + 14), r, fill=shadow)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), r, fill=fill, outline=outline, width=ow)
    return im, pad

def big(fr, txt, y, t, t0, col=INK, fs=84, maxw=960):
    g = eo(ramp(t, t0, t0 + 0.3)); maxw = min(maxw, MAXW)
    while F("k", fs).getlength(txt) > maxw: fs -= 4
    paste(fr, text_layer(txt, F("k", fs), col), CX, y, alpha=g, scale=0.95 + 0.05 * g)

def sub_scene(fr, t, tp, card_y=1000):
    """Карточка подписки + бюст. tp — момент слова «Подписывайся»."""
    d = ImageDraw.Draw(fr); tp -= 0.1; g = ramp(t, tp, tp + 0.4)
    cw, chh = 900, 300; cd_, pad = shadow_card((cw, chh)); d2 = ImageDraw.Draw(cd_); ox, oy = pad, pad
    cd_.alpha_composite(avatar(150), (ox + 40, oy + 36)); d2.ellipse((ox + 36, oy + 32, ox + 194, oy + 190), outline=OR, width=5)
    name = HANDLE[:24]
    d2.text((ox + 230, oy + 52), name, font=F("xb", 52), fill=INK)
    ix = ox + 230 + F("xb", 52).getlength(name) + 22; iy = oy + 58
    if PLATFORM == "yt":
        d2.rounded_rectangle((ix, iy, ix + 66, iy + 46), 13, fill=(255, 0, 0)); d2.polygon([(ix + 26, iy + 12), (ix + 26, iy + 34), (ix + 45, iy + 23)], fill=(255, 255, 255))
    else:
        d2.rounded_rectangle((ix, iy, ix + 46, iy + 46), 13, outline=(225, 48, 108), width=5)
        d2.ellipse((ix + 12, iy + 12, ix + 34, iy + 34), outline=(225, 48, 108), width=5); d2.ellipse((ix + 33, iy + 7, ix + 39, iy + 13), fill=(225, 48, 108))
    d2.text((ox + 232, oy + 126), CFG["sub_line"], font=F("r", 30), fill=GR)
    pressed = t >= tp + 1.3
    yt = PLATFORM == "yt"
    d2.rounded_rectangle((ox + 40, oy + 216, ox + 860, oy + 280), 32 if yt else 18, fill=LINE if pressed else ((241, 241, 241) if yt else OR))
    d2.text((ox + 450, oy + 248), "Вы подписаны ✓" if pressed else "Подписаться", font=F("b", 34), fill=INK if pressed else ((15, 15, 15) if yt else CARD), anchor="mm")
    paste(fr, cd_, W // 2, card_y, scale=back(g), alpha=clamp(g * 2))
    if tp + 0.7 < t < tp + 1.7:
        c = ramp(t, tp + 0.7, tp + 1.3); x = lerp(980, 560, eio(c)); y = lerp(card_y + 340, card_y + 100, eio(c))
        r = 22 + 40 * ramp(t, tp + 1.3, tp + 1.7); d.ellipse((x - r, y - r, x + r, y + r), outline=OR, width=5)
    gb = eo(ramp(t, tp + 0.2, tp + 0.7))
    if gb > 0 and BUST is not None:
        y = H - BUST.height + 10 + int(140 * (1 - gb)) + int(3 * math.sin(t * 2))
        paste(fr, BUST, W // 2 - BUST.width // 2, y, alpha=gb, anchor="tl", audit=False)

def stamp(txt, col=REDC, fs=64, rot=-8):
    """Штамп-печать: рамка 8 px цветом col, текст InterDisplay-Black. Поворот −10…+10°."""
    f = F("k", fs); tw = f.getlength(txt)
    im = Image.new("RGBA", (int(tw) + 70, fs + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, tw + 62, fs + 52), 14, outline=col, width=8); d.text((tw / 2 + 34, fs / 2 + 30), txt, font=f, fill=col, anchor="mm")
    return im.rotate(rot, resample=Image.BICUBIC, expand=True)

def chip(d, x, y, txt, fg=INKB, bg=PAPER, fs=34, outline=INKB):
    """Пилюля-тег с жёсткой чёрной тенью 6 px. -> ширина."""
    f = F("b", fs); w = f.getlength(txt) + 44; h = fs + 30
    d.rounded_rectangle((x + 6, y + 6, x + w + 6, y + h + 6), h // 2, fill=INKB)
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=bg, outline=outline, width=4); d.text((x + w / 2, y + h / 2), txt, font=f, fill=fg, anchor="mm")
    return w

def bubble(txt, fs=38, w=520):
    """Реплика-облачко на бумажной карточке."""
    lines = wrap(txt, F("b", fs), w - 60); h = 40 + len(lines) * (fs + 10)
    im, pad = paper(w, h, r=22); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines): d.text((pad + 30, pad + 22 + i * (fs + 10)), l, font=F("b", fs), fill=INKB)
    d.polygon([(pad + 60, pad + h - 3), (pad + 110, pad + h - 3), (pad + 50, pad + h + 40)], fill=PAPER, outline=INKB)
    d.line((pad + 62, pad + h - 3, pad + 108, pad + h - 3), fill=PAPER, width=6)
    return im

def edu(d, y=176, txt="УЧЕБНЫЙ ПРИМЕР · не реальные данные"):
    """Плашка-оговорка для демонстрационных цифр. Обязательна, если цифры не настоящие."""
    f = F("b", 24); w = f.getlength(txt) + 40
    d.rounded_rectangle((W / 2 - w / 2, y, W / 2 + w / 2, y + 42), 21, fill=(52, 48, 44), outline=YEL, width=2)
    d.text((W / 2, y + 21), txt, font=f, fill=YEL, anchor="mm")

def scenes(anchors):
    """anchors: [(имя, слово-якорь или None, сколько слов назад)] -> список (имя, t0). Сцена стартует за 0,15 с до слова."""
    out = []; p = 0
    for n, w, back_n in anchors:
        if w is None: out.append((n, 0.0)); continue
        i = find(w, p); p = i + 1; out.append((n, WORDS[i - back_n]["s"] - 0.15))
    return out

def frame_loop(t, SC, FUN, cap_y=1440, sub_name="sub", sub_cap_y=790):
    """Стандартный кадр: фон → сцена (въезд снизу 80 px за 0,3 с, проявление 0,15 с, уход 0,12 с) → шапка → субтитры."""
    T_ = [s for _, s in SC] + [DUR + 1]
    i = max(k for k in range(len(SC)) if t >= T_[k]); name, t0 = SC[i]; t1 = T_[i + 1]
    fr = background(t); layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    aud = os.environ.get("REEL_AUDIT") and name != sub_name
    if aud: import audit as _A; _A.begin(name, _A.zone(PLATFORM, cap_y))
    FUN[name](layer, t, t0, t1)
    if aud: _A.end(t, _A.VIOL)
    fin = eo(ramp(t, t0, t0 + 0.15)) if i > 0 else 1.0; fout = 1 - ramp(t, t1 - 0.12, t1) if name != sub_name else 1.0
    dy = int(80 * (1 - eo(ramp(t, t0, t0 + 0.3)))) if i > 0 else 0
    compose(fr, layer, fin * fout, dy); header(fr, t)
    captions(fr, t, y=cap_y if name != sub_name else sub_cap_y)
    return fr

def background(t):
    fr = BG.copy(); paste(fr, GLOW, W // 2, 900, alpha=0.8)
    pl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(pl)
    for (x, y, r, sp, ph) in PART:
        yy = (y - t * sp) % H; d.ellipse((x - r, yy - r, x + r, yy + r), fill=OR + (int(50 + 35 * math.sin(t + ph)),))
    fr.alpha_composite(pl); return fr

def compose(fr, layer, a, dy=0):
    if a < 0.999: layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
    if dy: fr.alpha_composite(layer.crop((0, 0, W, H - dy)), (0, dy))
    else: fr.alpha_composite(layer)

def run(frame):
    if sys.argv[1:2] == ["--audit"]:
        import audit; audit.run(frame, DUR); return
    sfx = {"ig": "", "yt": "_YouTube", "tt": "_TikTok"}[PLATFORM]
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, f"out{sfx}.mp4")
    if len(sys.argv) > 2:
        for k, ts in enumerate(sys.argv[2:]):
            o = out if len(sys.argv) == 3 else out.replace(".png", f"_{ts}.png")
            frame(float(ts)).convert("RGB").save(o)
        return
    N = int(DUR * FPS)
    voice = next((os.path.join(HERE, v) for v in ["voice.wav", "voice.mp3"] if os.path.exists(os.path.join(HERE, v))), None)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if voice: cmd += ["-i", voice, "-map", "0:v", "-map", "1:a", "-af", "apad", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", "-t", f"{DUR:.2f}", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(N):
        p.stdin.write(frame(k / FPS).convert("RGB").tobytes())
        if k % 300 == 0: print(f"{k}/{N}", flush=True)
    p.stdin.close(); p.wait(); print("done", out, DUR)
