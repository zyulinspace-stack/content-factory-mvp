"""Журнальный режим (живое видео): ты вырезан по контуру с белой обводкой-наклейкой, снизу рваный край вырезки,
голова-наклейка, тёмный клетчатый фон с оранжевым свечением и бумажные сцены со скетчами «от руки».
Использование (см. templates/magazine/build.py):
    import magazine as M; M.init(HERE, fix={...}); SC = [(t0, сцена, M.D|M.P, y_субтитров), ...]; M.run(lambda t: M.frame_loop(t, SC))
Вход в папке ролика: src.mp4 (1080×1920, 30 fps), audio.json (Whisper исходника, segments[].words[]), segs.json (tools/cuts.py),
m/ (маски, tools/masks.py)."""
import json, math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from base import PLATFORM, HANDLE
PAPER = (246, 238, 224); INKB = (12, 12, 14); MUTE = (128, 120, 110); GRN = (96, 200, 130); REDC = (226, 88, 70); INKS = (28, 26, 24)
D, P = "d", "p"     # фон сцены: тёмный клетчатый | бумага
HERE = "."; SEGS = []; OFF = []; SPEECH = 0.0; HOLD = 1.6; DUR = 0.0; WORDS = []; PHR = []

def init(here, fix=None, hold=1.6, src_words="audio.json"):
    """fix — исправления слов Whisper → текст из исправленного транскрипта: {"клод,": "Claude,", "промтом.": "промптом."}."""
    global HERE, SEGS, OFF, SPEECH, HOLD, DUR
    HERE = here; HOLD = hold
    SEGS[:] = [tuple(s) for s in json.load(open(os.path.join(HERE, "segs.json")))]
    OFF[:] = []; acc = 0.0
    for a, b in SEGS: OFF.append(acc); acc += b - a
    SPEECH = acc; DUR = SPEECH + HOLD
    FIX = fix or {}
    raw = [w for s in json.load(open(os.path.join(HERE, src_words)))["segments"] for w in s["words"]]
    WORDS.clear()
    for w in raw:
        txt = w["word"].strip(); s, e = w["start"], w["end"]
        if not any(a - 0.45 <= s <= b for a, b in SEGS): continue
        if txt.startswith("-") and WORDS: WORDS[-1]["w"] += txt; WORDS[-1]["e"] = ed_t(e, True); continue
        WORDS.append({"w": FIX.get(txt, txt), "s": ed_t(s), "e": ed_t(e, True)})
    for w in WORDS: w["e"] = max(w["e"], w["s"] + 0.12)
    PHR.clear(); cur = []
    for i, w in enumerate(WORDS):
        cur.append(i)
        if w["w"].endswith((".", ",", "?")) or len(cur) >= 3: PHR.append(cur); cur = []
    if cur: PHR.append(cur)

def idx(te):
    te = min(te, SPEECH - 0.04)
    for k, ((a, b), o) in enumerate(zip(SEGS, OFF)):
        if te < o + (b - a): return k, int(round((te - o) * 30))
    return len(SEGS) - 1, int((SEGS[-1][1] - SEGS[-1][0]) * 30) - 1
def ed_t(ts, end=False):
    for k, ((a, b), o) in enumerate(zip(SEGS, OFF)):
        if a <= ts <= b: return o + ts - a
        if ts < a: return (OFF[k - 1] + SEGS[k - 1][1] - SEGS[k - 1][0]) if end and k > 0 else o
    return SPEECH


def find(word, after=0):
    for i in range(after, len(WORDS)):
        if WORDS[i]["w"].strip(" .,?«»").lower().startswith(word.lower()): return i
    raise KeyError(word)
def T(word, after=None): return WORDS[find(word, 0 if after is None else find(after))]["s"]

def captions(fr, t, y, col=(255, 255, 255)):
    if PLATFORM == "tt": y = min(y, 1310)
    pi = None
    for k, ph in enumerate(PHR):
        if WORDS[ph[0]]["s"] - 0.05 <= t: pi = k
    if pi is None or t > WORDS[PHR[pi][-1]]["e"] + 0.5: return
    txt = " ".join(WORDS[i]["w"] for i in PHR[pi])
    f = F("b", 60)
    while f.getlength(txt) > 920: f = F("b", f.size - 2)
    lay = Image.new("RGBA", (W, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if col == (255, 255, 255):
        sh = Image.new("RGBA", (W, 150), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((W // 2, 78), txt, font=f, fill=(0, 0, 0, 230), anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0, 230))
        lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    d.text((W // 2, 75), txt, font=f, fill=col, anchor="mm")
    g = eo(ramp(t, WORDS[PHR[pi][0]]["s"] - 0.05, WORDS[PHR[pi][0]]["s"] + 0.1))
    paste(fr, lay, W // 2, y + 6 * (1 - g), alpha=g)

# ---------- фоны ----------
def make_dark():
    bg = Image.new("RGB", (W, H), (22, 21, 20)); d = ImageDraw.Draw(bg)
    for x in range(0, W, 54): d.line((x, 0, x, H), fill=(33, 31, 29), width=2)
    for y in range(0, H, 54): d.line((0, y, W, y), fill=(33, 31, 29), width=2)
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.ellipse((-300, 1200, 700, 2150), fill=(200, 80, 30, 130)); gd.ellipse((560, -200, 1400, 640), fill=(200, 80, 30, 70))
    bg = bg.convert("RGBA"); bg.alpha_composite(gl.filter(ImageFilter.GaussianBlur(170)))
    n = (np.random.default_rng(1).normal(0, 6, (H, W, 1))).astype(np.int16)
    a = np.clip(np.array(bg)[..., :3].astype(np.int16) + n, 0, 255).astype(np.uint8)
    return Image.fromarray(a).convert("RGBA")
def make_paper():
    n = np.random.default_rng(2).normal(0, 5, (H, W, 1))
    a = np.clip(np.array(PAPER, np.float32)[None, None] + n, 0, 255).astype(np.uint8)
    return Image.fromarray(a).convert("RGBA")
DARK, PAP = make_dark(), make_paper()

# ---------- исходник: кадры по кускам, маски ----------
class Reader:
    def __init__(self): self.k = None; self.j = -1; self.p = None; self.b = None
    def get(self, k, j):
        if k != self.k or j < self.j:
            if self.p: self.p.kill()
            a, b = SEGS[k]
            self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", os.path.join(HERE, "src.mp4"), "-frames:v", str(int((b - a) * 30) + 3),
                                       "-vf", "fps=30", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
            self.k, self.j = k, -1
        while self.j < j:
            b = self.p.stdout.read(W * H * 3)
            if len(b) < W * H * 3: break
            self.b = b; self.j += 1
        return Image.frombytes("RGB", (W, H), self.b)
RD = Reader(); _MC = {}
def mload(k, j):
    a = SEGS[k][0]; key = (k, j)
    if key not in _MC:
        p = os.path.join(HERE, "m", f"{a:.2f}_{j:03d}.png")
        while not os.path.exists(p) and j > 0: j -= 1; p = os.path.join(HERE, "m", f"{a:.2f}_{j:03d}.png")
        _MC[key] = np.asarray(Image.open(p), np.float32) / 255
        if len(_MC) > 40: _MC.pop(next(iter(_MC)))
    return _MC[key]
def pmask(k, j):
    m = (mload(k, max(0, j - 1)) + 2 * mload(k, j) + mload(k, j + 1)) / 4
    return np.clip((m - 0.3) / 0.4, 0, 1)
def headpos(k, j):
    xs, ys = [], []
    for jj in range(j - 3, j + 4):
        m = mload(k, max(0, jj)) > 0.5; r = np.nonzero(m.any(1))[0]
        y0 = r[0] if len(r) else 410; cols = np.nonzero(m[y0:y0 + 60].any(0))[0]
        xs.append(cols.mean() if len(cols) else 236); ys.append(y0)
    return float(np.median(xs)), float(np.median(ys))

_rng = np.random.default_rng(7)
_x = np.arange(540)
TORN = np.convolve(_rng.normal(0, 7, 600), np.ones(15) / 15, "same")[:540] * 2 + np.abs(((_x * 0.9) % 9) - 4.5) * 1.3 + _rng.normal(0, 0.8, 540)
KB = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)); KH = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
_FC = {}
def cutout(t, head=False):
    """-> RGBA во весь кадр 1080×1920 (координаты исходника): вырезанный ты + белая обводка + тень."""
    k, j = idx(t); key = (k, j, head)
    if key in _FC: return _FC[key]
    im = RD.get(k, j); m = pmask(k, j); hx, hy = headpos(k, j)
    if head:
        yy, xx = np.mgrid[0:960, 0:540]; cy = hy + 118
        e = ((xx - hx) / 104) ** 2 + ((yy - cy) / 136) ** 2
        a = m * np.clip((1.0 - e) / 0.08, 0, 1)
    else:
        x = np.arange(540); ty = 930 - 290 * ((x - 270) / 270) ** 4 + TORN
        a = m * (np.arange(960)[:, None] < ty[None, :])
        a[:, :3] = 0; a[:, -3:] = 0
    hard = (a > 0.5).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(hard, connectivity=8)
    if n > 2:                                              # убрать оторванные краем куски (кисть и т.п.)
        big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); keep = (lab == big).astype(np.float32)
        keep = cv2.dilate(keep, np.ones((3, 3), np.uint8)); a = a * keep; hard = hard * keep.astype(np.uint8)
    bd = cv2.dilate(hard, KH if head else KB).astype(np.float32)
    bd = cv2.GaussianBlur(bd, (3, 3), 0)
    A = Image.fromarray((a * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1))
    B = Image.fromarray((bd * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh.putalpha(B.point(lambda v: int(v * 0.55)))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)), (10, 18))
    wh = Image.new("RGBA", (W, H), (255, 255, 255, 255)); wh.putalpha(B); out.alpha_composite(wh)
    p = im.convert("RGBA"); p.putalpha(A); out.alpha_composite(p)
    bb = out.getbbox() or (0, 0, W, H); out = out.crop(bb)
    res = (out, bb, (hx * 2, hy * 2))
    if len(_FC) > 6: _FC.clear()
    _FC[key] = res; return res
def put_fig(fr, t, cx, top, s=1.0, rot=0.0, alpha=1.0, head=False):
    """Ставит вырезку: голова (верх) в точке (cx, top)."""
    im, bb, (hx, hy) = cutout(t, head)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if s != 1.0: im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    x = cx - (hx - bb[0]) * s; y = top - (hy - bb[1]) * s
    paste(fr, im, x, y, alpha=alpha, anchor="tl", audit=head)   # полная вырезка намеренно уходит за низ кадра

# ---------- элементы ----------
def pop(t, t0, d=0.22): return back(ramp(t, t0, t0 + d))
def fade(t, t0, d=0.2): return eo(ramp(t, t0, t0 + d))
def sticker(im, border=10):
    a = im.getchannel("A").filter(ImageFilter.MaxFilter(border * 2 + 1))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.paste((255, 255, 255, 255), (0, 0), a); out.alpha_composite(im); return out
def pad(im, p=30):
    o = Image.new("RGBA", (im.width + 2 * p, im.height + 2 * p), (0, 0, 0, 0)); o.alpha_composite(im, (p, p)); return o
def stamp(txt, col=REDC, fs=64, rot=-8):
    f = F("k", fs); tw = f.getlength(txt)
    im = Image.new("RGBA", (int(tw) + 70, fs + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, tw + 62, fs + 52), 14, fill=(20, 19, 18, 235), outline=col, width=8); d.text((tw / 2 + 34, fs / 2 + 30), txt, font=f, fill=col, anchor="mm")
    return pad(im, 12).rotate(rot, resample=Image.BICUBIC, expand=True)
def wob(d, pts, w=6, col=INKS, seed=0, amp=2.5):
    """Линия «от руки»."""
    r = np.random.default_rng(seed); out = []
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 18))
        for i in range(n): u = i / n; out.append((x0 + (x1 - x0) * u + r.normal(0, amp), y0 + (y1 - y0) * u + r.normal(0, amp)))
    out.append(pts[-1]); d.line(out, fill=col, width=w, joint="curve")
def wrect(d, x0, y0, x1, y1, seed=0, w=6, col=INKS): wob(d, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + 3)], w, col, seed)
def scribble_x(fr, t, t0, box, w=20):
    a = eio(ramp(t, t0, t0 + 0.25)); b = eio(ramp(t, t0 + 0.12, t0 + 0.37)); d = ImageDraw.Draw(fr); x0, y0, x1, y1 = box
    if a > 0: d.line((x0, y0, x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), fill=REDC, width=w)
    if b > 0: d.line((x1, y0, x1 - (x1 - x0) * b, y0 + (y1 - y0) * b), fill=REDC, width=w)

# ---------- сцены (bg, функция, цвет субтитров, y субтитров) ----------

# ---------- телефон с вырезкой ----------
def phone_screen(t, w, h):
    sc = DARK.crop((0, 0, W, H)).copy(); put_fig(sc, t, 540, 330, 1.0)
    return sc.resize((w, h), Image.LANCZOS)
def phone(content, w=440, h=900):
    im = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, w + 50, h + 50), 64, fill=(14, 14, 16), outline=(90, 86, 82), width=6)
    m = Image.new("L", content.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, content.width - 1, content.height - 1), 48, fill=255)
    im.paste(content, (30, 30), m); d.rounded_rectangle((w // 2 - 30 + 30, 44, w // 2 + 70, 66), 11, fill=(14, 14, 16))
    return im

def sub_scene(fr, t, t0, like="лайк", sub="подписывайтесь"):
    """Финал: ты вырезан снизу, над тобой карточка профиля, кнопка нажимается, сердечки на «лайк»."""
    tlike, tsub = T(like), T(sub)
    g = pop(t, t0, 0.3)
    put_fig(fr, t, 540, 760 + 60 * (1 - g), 1.0, rot=0)
    cd = Image.new("RGBA", (860, 400), (0, 0, 0, 0)); d = ImageDraw.Draw(cd)
    d.rounded_rectangle((0, 0, 840, 380), 30, fill=(255, 255, 255), outline=INKB, width=5)
    cd.alpha_composite(avatar(130), (40, 40)); d.ellipse((36, 36, 174, 174), outline=OR, width=5)
    d.text((200, 70), os.environ.get("REEL_NAME", HANDLE.lstrip("@")), font=F("k", 46), fill=INKB, anchor="lm"); d.text((200, 125), os.environ.get("REEL_TAGLINE", HANDLE), font=F("m", 28), fill=MUTE, anchor="lm")
    pressed = t >= tsub + 0.6
    d.rounded_rectangle((40, 220, 800, 300), 20, fill=(230, 226, 220) if pressed else OR)
    d.text((420, 260), "Вы подписаны ✓" if pressed else "Подписаться", font=F("b", 38), fill=INKB if pressed else (255, 255, 255), anchor="mm")
    d.text((420, 340), "♥ лайк", font=F("b", 30), fill=REDC, anchor="mm")
    gc = pop(t, t0 + 0.05)
    paste(fr, sticker(pad(cd), 8).rotate(-2, resample=Image.BICUBIC, expand=True), W // 2, 470 + 20 * (1 - gc), scale=0.9 + 0.1 * gc, alpha=clamp(gc * 2))
    if tlike - 0.1 < t < tlike + 1.3:
        for k in range(7):
            u = ramp(t, tlike - 0.1 + k * 0.1, tlike + 0.8 + k * 0.1)
            if 0 < u < 1:
                hl = Image.new("RGBA", (120, 120), (0, 0, 0, 0)); ImageDraw.Draw(hl).text((60, 60), "♥", font=F("b", 84), fill=REDC, anchor="mm")
                paste(fr, hl, 900 + 40 * math.sin(k * 1.7 + u * 3), 1250 - 560 * u, alpha=1 - u, scale=0.8 + 0.4 * u)


def frame_loop(t, SC):
    """SC: [(t0, функция_сцены, D|P, y_субтитров)]. Склейка сцен — белая вспышка 0,07 с; полоса прогресса y=96."""
    i = max(k for k, s in enumerate(SC) if t >= s[0]); t0, fn, bg, cy = SC[i]; t1 = SC[i + 1][0] if i + 1 < len(SC) else DUR + 1
    fr = (DARK if bg == D else PAP).copy()
    aud = os.environ.get("REEL_AUDIT") and fn.__name__ not in ("s_sub", "<lambda>")
    if aud: import audit as _A; _A.begin(fn.__name__, (40, 120, W - 40, cy - 20) if PLATFORM != "tt" else (60, 170, 900, min(cy, 1310) - 20))
    fn(fr, t, t0, t1)
    if aud: _A.end(t, _A.VIOL)
    if i > 0 and t < t0 + 0.07:
        fl = Image.new("RGBA", (W, H), (255, 255, 255, int(110 * (1 - (t - t0) / 0.07)))); fr.alpha_composite(fl)
    captions(fr, t, cy, (255, 255, 255) if bg == D else INKS)
    if PLATFORM != "tt":
        d = ImageDraw.Draw(fr); p = clamp(t / DUR)
        d.line((48, 96, W - 48, 96), fill=(255, 255, 255, 60) if bg == D else (0, 0, 0, 40), width=5); d.line((48, 96, 48 + (W - 96) * p, 96), fill=OR, width=5)
    return fr

def run(frame):
    """Звук режется теми же кусками, что и видео (микрофейды 12–15 мс), в конце тишина HOLD. Аргументы: [out.mp4] | [out.png t1 t2 …] | --audit."""
    if sys.argv[1:2] == ["--audit"]:
        import audit; audit.run(frame, DUR); return
    sfx = {"ig": "", "yt": "_YouTube", "tt": "_TikTok"}[PLATFORM]
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, f"out{sfx}.mp4")
    if len(sys.argv) > 2:
        for x in sorted(sys.argv[2:], key=float): frame(float(x)).convert("RGB").save(out.replace(".png", f"_{x}.png"))
        return
        return
    fl = ";".join(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={b - a - 0.015:.3f}:d=0.015[a{k}]" for k, (a, b) in enumerate(SEGS))
    fl += ";" + "".join(f"[a{k}]" for k in range(len(SEGS))) + f"concat=n={len(SEGS)}:v=0:a=1,apad[aout]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "src.mp4"), "-filter_complex", fl, "-map", "[aout]", "-t", f"{DUR:.3f}",
                    "-ar", "48000", "-ac", "2", os.path.join(HERE, "cut.wav")], check=True)
    N = int(DUR * FPS)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", os.path.join(HERE, "cut.wav"),
           "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-t", f"{DUR:.2f}", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(N):
        p.stdin.write(frame(k / FPS).convert("RGB").tobytes())
        if k % 150 == 0: print(k, N, flush=True)
    p.stdin.close(); p.wait(); print("done", out, DUR)

