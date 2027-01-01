"""Erzeugt die Bilder für die README:  pip install pillow && python tools/make_gifs.py

Rendert die Szenen direkt aus snowfire.py, ganz ohne Bildschirmaufnahme.
"""
import os
import random
import sys
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import snowfire as sf

W, H, STEP = 100, 28, 0.08
BACKGROUND = (12, 12, 12)
BASIC = {90: (118, 118, 118), 91: (231, 72, 86), 92: (22, 198, 12), 93: (249, 241, 165),
         94: (59, 120, 255), 95: (214, 112, 214), 96: (97, 214, 214), 97: (242, 242, 242),
         37: (204, 204, 204), 33: (193, 156, 0), 31: (197, 15, 31), 32: (19, 161, 14)}


def color(code):
    if code in BASIC:
        return BASIC[code]
    n = int(code.split(";")[2])
    if n >= 232:
        return (8 + (n - 232) * 10,) * 3
    n -= 16
    return tuple(55 + 40 * v if v else 0 for v in (n // 36, n // 6 % 6, n % 6))


def load_font():
    """Nur frei lizenzierte Schriften (Cascadia Mono: OFL, DejaVu: freie Lizenz)."""
    for name in ("CascadiaMono.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(name, 15)
        except OSError:
            pass
    sys.exit("Keine passende Schrift gefunden.")


def picture(canvas, font, cw, ch):
    image = Image.new("RGB", (canvas.w * cw + 16, canvas.h * ch + 16), BACKGROUND)
    draw = ImageDraw.Draw(image)
    for y, row in enumerate(canvas.rows):
        for x, (char, code) in enumerate(row):
            if char != " ":
                draw.text((8 + x * cw, 8 + y * ch), char, font=font, fill=color(code))
    return image


def record(name, make, start, seconds, warmup=0, speed=1.0, action=None):
    random.seed(7)
    clock = [start - timedelta(seconds=warmup)]
    scene = make(lambda: clock[0])
    font = load_font()
    cw, ch = round(font.getlength("M")), 17
    images = []
    for i in range(int((warmup + seconds) / STEP)):
        shown = i - int(warmup / STEP)
        if shown == 0 and action:
            action(scene)
        scene.update(STEP, speed, 0)
        clock[0] += timedelta(seconds=STEP)
        if shown >= 0:
            canvas = sf.Canvas(W, H)
            scene.draw(canvas)
            images.append(picture(canvas, font, cw, ch))
    # Eine gemeinsame Palette aus mehreren Bildern hält die Datei klein
    sample = Image.new("RGB", (images[0].width, images[0].height * 6))
    for i in range(6):
        sample.paste(images[i * (len(images) - 1) // 5], (0, i * images[0].height))
    palette = sample.quantize(128)
    frames = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    path = os.path.join(ROOT, "docs", name + ".gif")
    frames[0].save(path, save_all=True, append_images=frames[1:], loop=0,
                   duration=int(STEP * 1000), optimize=True)
    print(f"{name}: {len(frames)} Bilder, {os.path.getsize(path) // 1024} KB")


def send(*events):
    def action(scene):
        for event in events:
            scene.director.spawn(event)
        if "Nordlicht" in events:
            scene.aurora = 18
        if "Drohnenshow" in events:
            scene.start_drones()
    return action


JOBS = {
    "silvester": lambda: record(
        "silvester", lambda clock: sf.Silvester(W, H, clock),
        datetime(2027, 12, 31, 23, 59, 55), 13, warmup=6, speed=1.5),
    "drones": lambda: record(
        "drones", lambda clock: sf.Silvester(W, H, clock, "Hallo GitHub"),
        datetime(2027, 1, 1, 20, 27), 23, warmup=3, speed=1.0, action=send("Drohnenshow")),
    "snow": lambda: record(
        "snow", lambda clock: sf.Snow(W, H, clock),
        datetime(2026, 12, 25, 20, 0), 9, warmup=12, speed=1.6,
        action=send("Nordlicht", "Schlitten", "Hase")),
    "fire": lambda: record(
        "fire", lambda clock: sf.Fire(W, H, clock),
        datetime(2026, 12, 24, 19, 30), 8, warmup=6, speed=1.3,
        action=send("Verfolgungsjagd")),
}

if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    for job in sys.argv[1:] or JOBS:
        JOBS[job]()
