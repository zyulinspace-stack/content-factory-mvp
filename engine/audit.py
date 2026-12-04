"""Аудит вёрстки: ищет элементы сцен, которые вылезают за безопасную зону кадра.
Запуск из любого build.py на движке:  python3 build.py --audit   (REEL_PLATFORM=tt — зона TikTok).
Как работает: frame_loop включает запись на время отрисовки сцены, paste() сохраняет видимые границы каждого элемента
(по альфе, без прозрачных полей; пружинное перерастяжение и проявление не учитываются). Финальная карточка подписки не проверяется.
Ограничение: текст и фигуры, нарисованные прямо ImageDraw по кадру (d.text(...) на fr), аудит не видит —
ставь текст через layout.text_card / fit_lines и paste/put, тогда он под контролем."""
import sys
from common import AUDIT, W, H

def zone(platform, cap_y):
    """Безопасная зона (x0, y0, x1, y1): поля 40 px, ниже шапки, выше плашки субтитров."""
    if platform == "tt": return (60, 170, 900, min(cap_y, 1310) - 20)
    return (40, 150, W - 40, cap_y - 20)

def begin(scene, z):
    AUDIT["on"] = True; AUDIT["scene"] = scene; AUDIT["zone"] = z; AUDIT["start"] = len(AUDIT["boxes"])

def end(t, out):
    AUDIT["on"] = False
    z = AUDIT["zone"]
    for b in AUDIT["boxes"][AUDIT["start"]:]:
        over = [n for n, c in (("слева", b[0] < z[0]), ("сверху", b[1] < z[1]), ("справа", b[2] > z[2]), ("снизу", b[3] > z[3])) if c]
        if over: out.append((round(t, 2), AUDIT["scene"], b, over))
    del AUDIT["boxes"][AUDIT["start"]:]

VIOL = []
def run(frame, dur, fps=6):
    import os; os.environ["REEL_AUDIT"] = "1"
    for k in range(int(dur * fps)): frame(k / fps)
    seen = {}
    for t, sc, b, over in VIOL:
        key = (sc, tuple(v // 20 for v in b))
        if key not in seen: seen[key] = (t, sc, b, over)
    for t, sc, b, over in sorted(seen.values()):
        print(f"{t:7.2f} с  сцена {sc:10s} элемент {b}  вылезает: {', '.join(over)}")
    print(f"АУДИТ: {'0 нарушений — OK' if not seen else f'{len(seen)} нарушений'}")
    sys.exit(1 if seen else 0)
