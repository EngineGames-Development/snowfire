#!/usr/bin/env python3
"""snowfire - Schnee, Kaminfeuer und Silvester im Terminal, im Stil von asciiquarium.

Start:   python snowfire.py [snow|fire|silvester] [--message "HALLO WELT"]
Tasten:  Mausrad oder Pfeil hoch/runter  schneller / langsamer
         Pfeil links/rechts Wind    1 Schnee   2 Kamin   3 Silvester
         a Autopilot an/aus   t Tageszeit   n Countdown ausprobieren
         Leertaste Pause   h Hilfe   q Beenden

Je schneller es läuft, desto mehr passiert. Ohne Eingaben übernimmt der
Autopilot: Er wechselt Szenen und Tempo und ist um Mitternacht beim Feuerwerk.
"""
import argparse
import datetime
import math
import os
import random
import shutil
import sys
import time

__version__ = "1.0.0"

MIN_W, MIN_H = 34, 14
SLOWEST, FASTEST = 0.25, 8.0
HELP = "scrollen: Tempo  1 Schnee  2 Kamin  3 Silvester  a: Autopilot  q: Ende"

GRAY, RED, GREEN, YELLOW, BLUE, PINK, CYAN, WHITE = 90, 91, 92, 93, 94, 95, 96, 97
SILVER, BROWN, DARKRED, DARKGREEN = 37, 33, 31, 32


class Canvas:
    """Raster aus (Zeichen, Farbe) auf dem normalen Terminal-Hintergrund."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rows = [[(" ", SILVER)] * w for _ in range(h)]

    def put(self, x, y, ch, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.rows[y][x] = (ch, color)

    def text(self, x, y, s, color):
        for i, ch in enumerate(s):
            self.put(x + i, y, ch, color)

    def sprite(self, x, y, lines, color):
        """Leerzeichen am Rand sind durchsichtig, innen verdecken sie."""
        for dy, line in enumerate(lines):
            left = len(line) - len(line.lstrip())
            self.text(x + left, y + dy, line.strip(), color)

    def to_ansi(self, old=None):
        """Nur Zeilen ausgeben, die sich seit dem letzten Bild geändert haben."""
        out = []
        for y, row in enumerate(self.rows):
            if old and old.rows[y] == row:
                continue
            out.append(f"\x1b[{y + 1};1H")
            last = None
            for ch, color in row:
                if color != last and ch != " ":
                    out.append(f"\x1b[{color}m")
                    last = color
                out.append(ch)
        return "".join(out) + "\x1b[0m"


def mirror(lines):
    width = max(map(len, lines))
    table = str.maketrans("/\\()<>[]{}", "\\/)(><][}{")
    return [line.ljust(width)[::-1].translate(table) for line in lines]


# ------------------------------------------------------------------ Ereignisse
class Kind:
    """Etwas, das durchs Bild zieht. Alle Figuren schauen nach rechts."""

    def __init__(self, min_speed, lane, velocity, color, *frames, bob=0):
        self.min_speed, self.lane, self.velocity = min_speed, lane, velocity
        self.color, self.frames, self.bob = color, frames, bob


SNOW_EVENTS = {
    "Nordlicht": Kind(0, "aurora", 0, GREEN, []),
    "Sternschnuppe": Kind(0, "star", 45, WHITE, ["--==*"]),
    "Hase": Kind(0, "ground", 7, WHITE, ["(\\_/)", "(o.o)", "(> <)"], bob=1),
    "Eule": Kind(0, "sky", 9, BROWN, ["\\_(o,o)_/"], ["/^(o,o)^\\"]),
    "Hund": Kind(0, "ground", 10, BROWN,
                 ["        __", " ~____/ o\\_", "  |    |--'", "  /\\--/\\"],
                 ["        __", " \\____/ o\\_", "  |    |--'", "  |/--|/"]),
    "Schlitten": Kind(1.4, "sky", 16, RED,
                      ["   o           \\|/   \\|/",
                       "\\_/|\\__,------~(\")~~~(\")",
                       " \\_____)       / >   / >"],
                      ["   o           \\|/   \\|/",
                       "\\_/|\\__,------~(\")~~~(\")",
                       " \\_____)       < \\   < \\"]),
    "Skifahrer": Kind(1.8, "ground", 20, CYAN,
                      ["  o", " /|\\_", " / >  \\", "=======/"]),
    "Zug": Kind(2.8, "ground", 24, SILVER,
                [" ________   ________   ___  _",
                 "| [] [] |  | [] [] |  |[]|_| |_",
                 "|_______|==|_______|==|________>",
                 "  o   o      o   o     oo  oo"],
                [" ________   ________   ___  _",
                 "| [] [] |  | [] [] |  |[]|_| |_",
                 "|_______|==|_______|==|________>",
                 "  O   O      O   O     OO  OO"]),
    "Ufo": Kind(4.5, "sky", 26, GREEN,
                ["   _._", " _/o o\\_", "(_______)", "  '   '"],
                ["   _._", " _/ o o\\_", "(_______)", "   ' '"]),
}
FIRE_EVENTS = {
    "Maus": Kind(0, "ground", 13, SILVER, ["~~(__^'>"], ["-~(__^'>"]),
    "Verfolgungsjagd": Kind(1.2, "ground", 22, SILVER,
                            ["              /\\_/\\", "~\\__________( o.o )",
                             "  //     \\\\  `-'      ~~(__^'>"],
                            ["              /\\_/\\", "~/__________( o.o )",
                             "  \\\\     //  `-'      -~(__^'>"]),
    "Funkenregen": Kind(0, "sparks", 0, YELLOW, []),
    "Fledermaus": Kind(1.8, "sky", 14, PINK, ["/\\^._.^/\\"], ["\\/^._.^\\/"]),
    "Weihnachtsmann": Kind(2.8, "chimney", 5, RED,
                           ["  _\\/_", " (o.o)", "/(___)\\", "  U U"]),
}


class Director:
    """Schickt Figuren los: je höher das Tempo, desto öfter und verrückter."""

    def __init__(self, kinds, w, h, ground):
        self.kinds, self.w, self.h, self.ground = kinds, w, h, ground
        self.actors = []
        self.wait = 3.0
        self.last = None

    def update(self, dt, speed):
        self.wait -= dt * speed ** 1.3
        if self.wait <= 0 and len(self.actors) < 2 + speed:
            self.wait = random.uniform(5, 12)
            names = [n for n, k in self.kinds.items()
                     if speed >= k.min_speed and n != self.last]
            # Wer erst bei hohem Tempo auftaucht, kommt dann auch bevorzugt
            weights = [1 + self.kinds[n].min_speed for n in names]
            self.last = random.choices(names, weights)[0]
            return self.spawn(self.last)
        for a in self.actors:
            a["age"] += dt
            a["x"] += a["vx"] * dt * speed ** 0.6
            a["y"] += a["vy"] * dt * speed ** 0.6
        self.actors = [a for a in self.actors
                       if -40 < a["x"] < self.w + 40 and a["y"] < self.h]
        return None

    def spawn(self, name):
        kind = self.kinds[name]
        if kind.lane not in ("star", "ground", "sky", "water"):
            return name  # darum kümmert sich die Szene selbst
        right = random.random() < 0.5
        frames = [f if right else mirror(f) for f in kind.frames]
        width = max(len(line) for line in frames[0])
        height = len(frames[0])
        actor = {"name": name, "kind": kind, "frames": frames, "age": 0.0,
                 "x": float(-width if right else self.w), "vy": 0.0,
                 "vx": kind.velocity * (1 if right else -1)}
        if kind.lane == "ground":
            actor["y"] = float(self.ground - height + 1)
        elif kind.lane == "water":
            actor["y"] = float(self.h - height)
        else:
            actor["y"] = float(random.randint(1, max(1, self.h // 3)))
        if kind.lane == "star":
            actor["x"] = random.uniform(0.1, 0.9) * self.w
            actor["vy"] = kind.velocity * 0.25
        self.actors.append(actor)
        return name

    def draw(self, c):
        for a in self.actors:
            frame = a["frames"][int(a["age"] * 6) % len(a["frames"])]
            hop = a["kind"].bob * (int(a["age"] * 5) % 2)
            c.sprite(int(a["x"]), int(a["y"]) - hop, frame, a["kind"].color)


# ---------------------------------------------------------------------- Schnee
def moon_phase(now):
    """Mondphase von 0 (Neumond) über 0.5 (Vollmond) bis 1."""
    days = (now - datetime.datetime(2000, 1, 6, 18, 14)).total_seconds() / 86400
    return days / 29.530588853 % 1


def draw_moon(c, x, y, phase):
    """Zeichnet den Mond so, wie er heute wirklich am Himmel steht."""
    edge = math.cos(math.tau * phase)
    for dy, half in enumerate((2, 3, 3, 2)):
        for dx in range(-half, half + 1):
            side = dx / half if phase < 0.5 else -dx / half
            lit = side > edge
            c.put(x + 3 + dx, y + dy, "#" if lit else ".",
                  "38;5;229" if lit else "38;5;237")


def daytime(now):
    """Tageszeit an einem Wintertag."""
    hour = now.hour + now.minute / 60
    for end, name in ((7, "night"), (8.75, "dawn"), (16, "day"), (17.5, "dusk")):
        if hour < end:
            return name
    return "night"


class Snow:
    DAYTIMES = (None, "dawn", "day", "dusk", "night")
    RIDGE_COLORS = {"night": "38;5;239", "dawn": "38;5;175", "day": "38;5;110",
                    "dusk": "38;5;173"}
    AURORA = [f"38;5;{n}" for n in (121, 85, 49, 43, 37, 61, 97, 96)]
    LAYERS = ((".", GRAY, 2.5), ("+", SILVER, 4.5), ("*", WHITE, 7.0))
    TREE = ("   *", "  /|\\", " //|\\\\", "///|\\\\\\", "   |")
    HOUSE = ("    _____||_", "   /        \\", "  /__________\\",
             "   |  _  [] |", "   |_|_|____|")
    SMALL_TREE = (" *", "/|\\", " |")
    SNOWMAN = ("  _=_", "  (\")>", "\\( : )/", " ( : )")
    SURFACE = "_-\""
    LIGHTS = (RED, YELLOW, CYAN, PINK)

    def __init__(self, w, h, clock=datetime.datetime.now):
        self.w, self.h, self.clock = w, h, clock
        self.time = self.gust = 0.0
        self.aurora = 0.0  # Restdauer des Nordlichts
        self.fixed_daytime = None
        self.base = h - 3  # unterste Zeile der Figuren
        self.depth = [1.0 + 0.3 * math.sin(x / 6) for x in range(w)]
        self.stars = [(random.randrange(w), random.randrange(max(1, h // 2)))
                      for _ in range(w * h // 150)]
        self.house_x = w - 18
        self.trees, x = [], random.randint(1, 5)
        free = self.house_x - (17 if w >= 60 else 7)
        while x < free:
            self.trees.append((x, random.random() < 0.7))
            x += random.randint(9, 20)
        self.snowman_x = self.house_x - 9 if w >= 60 else None
        # Bergkette am Horizont: Höhe wandert zufällig auf und ab
        self.ridge, y, up = [], self.base - 3, True
        for _ in range(w):
            if random.random() < 0.16 or y <= self.base - h // 3:
                up = False
            if y >= self.base - 2:
                up = True
            self.ridge.append((y, "/" if up else "\\"))
            y += -1 if up else 1
        self.flakes = []
        self.director = Director(SNOW_EVENTS, w, h, self.base)

    def flake(self, y=-1.0):
        return [random.uniform(0, self.w), y, random.randrange(3),
                random.uniform(0, 6)]

    def update(self, dt, speed, wind):
        pace = dt * speed ** 0.7
        self.time += pace
        if self.director.update(dt, speed) == "Nordlicht":
            self.aurora = 22.0
        self.aurora = max(0.0, self.aurora - dt)
        # Ab doppeltem Tempo kommen Böen dazu, bis zum Schneesturm
        storm = max(0.0, speed - 2) * 0.35
        self.gust = storm * (1 + math.sin(self.time * 0.7))
        blow = wind + self.gust * (1 if wind >= 0 else -1)

        target = int(self.w * self.h * 0.022 * (0.6 + 0.4 * speed))
        if not self.flakes:
            self.flakes = [self.flake(random.uniform(0, self.h))
                           for _ in range(target)]
        missing = target - len(self.flakes)
        if missing > 0:
            rate = target / self.h * 6 * pace
            count = int(rate) + (random.random() < rate % 1)
            self.flakes += [self.flake() for _ in range(min(missing, count))]
        alive = []
        for f in self.flakes:
            fall = self.LAYERS[f[2]][2]
            f[1] += fall * pace
            f[0] += (blow * fall * 0.7 + math.sin(self.time + f[3])) * pace
            f[0] %= self.w
            x = int(f[0]) % self.w
            if f[1] < self.h - self.depth[x]:
                alive.append(f)
            else:
                self.settle(x)
        self.flakes = alive

    def settle(self, x):
        for n in (x - 1, x + 1):
            if 0 <= n < self.w and self.depth[n] < self.depth[x] - 0.2:
                x = n
        self.depth[x] += 0.04
        if self.depth[x] > 2.9:  # hoch genug: die Decke sackt zusammen
            self.depth = [max(0.4, d - 0.1) for d in self.depth]

    def draw(self, c):
        now = self.clock()
        light = self.fixed_daytime or daytime(now)
        if light == "night":
            if self.aurora:
                self.draw_aurora(c)
            for i, (x, y) in enumerate(self.stars):
                if int(self.time * 0.8 + i) % 5:
                    bright = (int(self.time * 0.5) + i * 3) % 11 == 0
                    c.put(x, y, "+" if bright else ".", WHITE if bright else BLUE)
            draw_moon(c, self.w // 8, 1, moon_phase(now))
        else:  # Die Sonne steht morgens links und abends rechts
            place = {"dawn": 0.12, "day": 0.45, "dusk": 0.72}[light]
            y = 1 if light == "day" else self.base - self.h // 3
            rays = ("\\ | /", "- O -", "/ | \\") if int(self.time) % 2 else (
                "  |", "--O--", "  |")
            c.sprite(int(self.w * place), y, rays,
                     YELLOW if light == "day" else "38;5;209")
        for x, (y, ch) in enumerate(self.ridge):
            c.put(x, y, ch, self.RIDGE_COLORS[light])
        for f in self.flakes:
            if f[2] == 0:
                self.draw_flake(c, f)
        for x, tall in self.trees:
            tree = self.TREE if tall else self.SMALL_TREE
            middle = x + (3 if tall else 1)
            y = self.base - len(tree) + 1
            c.sprite(x, y, tree, GREEN)
            for i in range(1, len(tree) - 1):  # Lichterkette
                side = (i * 5 + x) % (2 * i + 1) - i
                c.put(middle + side, y + i, "o",
                      self.LIGHTS[(int(self.time * 1.5) + i + x) % 4])
            c.put(middle, y, "*", YELLOW if int(self.time * 2 + x) % 4 else WHITE)
            c.put(middle, self.base, "|", BROWN)
        if self.snowman_x is not None:
            y = self.base - len(self.SNOWMAN) + 1
            c.sprite(self.snowman_x, y, self.SNOWMAN, WHITE)
            c.put(self.snowman_x + 5, y + 1, ">", "38;5;208")
        y = self.base - len(self.HOUSE) + 1
        c.sprite(self.house_x, y, self.HOUSE, BROWN)
        c.text(self.house_x + 9, y + 3, "[]", YELLOW)
        for i in range(3):  # Rauch
            sway = int(self.time * 2 + i) % 2
            c.put(self.house_x + 9 + sway + i, y - 1 - i, "(" if sway else ")", GRAY)
        self.director.draw(c)

        for x, d in enumerate(self.depth):
            full = int(d)
            for i in range(full):
                c.put(x, self.h - 1 - i, ":" if (x * 7 + i * 3) % 9 == 0 else " ",
                      GRAY)
            c.put(x, self.h - 1 - full, self.SURFACE[int((d - full) * 3)], WHITE)
        for f in self.flakes:
            if f[2]:
                self.draw_flake(c, f)

    def draw_aurora(self, c):
        """Wehende Vorhänge aus Licht, die langsam auf- und abblenden."""
        strength = min(1.0, self.aurora / 4, (22 - self.aurora) / 4)
        height = max(4, self.h // 4)
        t = self.time * 0.5
        for x in range(self.w):
            fold = math.sin(x * 0.07 + t) + math.sin(x * 0.19 - t * 1.4) * 0.6
            if fold < -0.4:
                continue  # Lücke zwischen zwei Vorhängen
            top = self.h * 0.14 + 2 * math.sin(x * 0.05 - t * 0.8)
            for dy in range(int(height * (0.6 + 0.3 * fold))):
                if (x * 31 + dy * 17) % 10 < strength * (9 - dy):
                    # Unten grün, nach oben violett
                    color = self.AURORA[min(7, dy * 8 // height)]
                    c.put(x, int(top) + height - dy, "|" if dy < 3 else
                          ":" if dy < height - 2 else ".", color)

    def draw_flake(self, c, f):
        ch, color, _ = self.LAYERS[f[2]]
        c.put(int(f[0]) % self.w, int(f[1]), ch, color)


# ------------------------------------------------------------------------ Kamin
class Fire:
    CHARS = "  ..::**xxss##%%@@"
    COLORS = [f"38;5;{n}" for n in (52, 88, 124, 160, 196, 202, 208, 214, 220,
                                    226, 228, 230, 231)]
    STOCKING = ("|\"|", "| |_", "(___)")
    CAT_ASLEEP = (" /\\_/\\", "( -.- )", " (\")(\")")
    CAT_AWAKE = (" /\\_/\\", "( o.o )", " (\")(\")")

    def __init__(self, w, h, clock=datetime.datetime.now):
        self.w, self.h, self.clock = w, h, clock
        self.time = self.burn_clock = 0.0
        self.level = 1.0
        self.floor = h - 2
        self.bh = max(6, min(18, h - 7))
        self.bw = max(16, min(50, w - 24, self.bh * 3))
        self.x = (w - self.bw) // 2
        self.y = self.floor - self.bh
        self.heat = [[0.0] * self.bw for _ in range(self.bh + 1)]
        self.sparks = []
        self.santa = None
        self.cat_x = self.x + self.bw + 5
        if self.cat_x + 7 > w:
            self.cat_x = None
        self.director = Director(FIRE_EVENTS, w, h, self.floor)

    def update(self, dt, speed, wind):
        pace = dt * speed ** 0.7
        self.time += pace
        event = self.director.update(dt, speed)
        if event == "Funkenregen":
            self.spark(25)
        elif event == "Weihnachtsmann" and self.santa is None:
            self.santa = 0.0
        if self.santa is not None:
            self.santa += pace
            if self.santa > 8:
                self.santa = None
                self.spark(15)
        if random.random() < 0.6 * pace * speed:
            self.spark(1)

        self.burn_clock += pace
        while self.burn_clock >= 0.06:
            self.burn_clock -= 0.06
            self.burn(0.8 + 0.12 * speed, wind)
        for s in self.sparks:
            s[0] += (s[2] + wind) * pace
            s[1] -= s[3] * pace
            s[4] -= pace
        self.sparks = [s for s in self.sparks if s[4] > 0]

    def spark(self, count):
        for _ in range(count):
            self.sparks.append([self.bw * random.uniform(0.3, 0.7), self.bh - 3.0,
                                random.uniform(-4, 4), random.uniform(3, 8),
                                random.uniform(0.6, 2)])

    def burn(self, power, wind):
        """Doom-Fire: Hitze steigt Zeile für Zeile auf und kühlt dabei ab."""
        rnd, w = random.random, self.bw
        self.level += (random.uniform(0.75, 1.1) - self.level) * 0.2
        mid = (w - 1) / 2
        for x in range(w):
            edge = 1 - abs((x - mid) / mid) ** 3
            self.heat[-1][x] = min(1.0, edge * self.level * (0.65 + 0.5 * rnd()))
        cooling = 2 / (self.bh * 0.8 * min(1.7, power))
        for y in range(self.bh):
            below, row = self.heat[y + 1], self.heat[y]
            for x in range(w):
                src = x + int(rnd() * 3) - 1
                if rnd() < abs(wind) * 0.2:
                    src -= 1 if wind > 0 else -1
                value = below[src] if 0 <= src < w else 0.0
                row[x] = max(0.0, value - rnd() * cooling)

    def draw(self, c):
        x, y, bw, bh = self.x, self.y, self.bw, self.bh
        c.text(0, self.floor + 1, "_" * self.w, GRAY)
        # Kamin: nur Umrisse
        c.text(x - 4, y - 2, "=" * (bw + 8), BROWN)
        c.text(x - 3, y - 1, "|" + "_" * (bw + 4) + "|", DARKRED)
        for yy in range(y, self.floor + 1):
            side = "|_|" if (yy - y) % 2 else "| |"
            c.text(x - 3, yy, side, DARKRED)
            c.text(x + bw, yy, side, DARKRED)
        for i, cx in enumerate((x - 1, x + bw)):  # Kerzen
            c.put(cx, y - 3, "|", WHITE)
            c.put(cx, y - 4, "'" if int(self.time * 6 + i) % 4 else ",", YELLOW)
        c.text(x + bw // 2 - 3, y - 3, self.clock().strftime("[%H:%M]"), SILVER)

        # Feuerschein auf dem Boden
        shine = int(bw * 0.4 * self.level)
        for dx in range(-shine, shine + 1):
            c.put(x + bw // 2 + dx, self.floor + 1, "_",
                  self.COLORS[6 if abs(dx) < shine * 0.6 else 2])
        top = len(self.CHARS) - 1
        for yy in range(bh):
            row = self.heat[yy]
            for xx in range(bw):
                # Mit den Nachbarn mitteln, dann züngelt es weicher
                heat = (row[max(0, xx - 1)] + 2 * row[xx] + row[min(bw - 1, xx + 1)]) / 4
                ch = self.CHARS[int(heat * top)]
                if ch != " ":
                    c.put(x + xx, y + yy, ch, self.COLORS[int(heat * 12)])
        for sx, sy, _, _, _ in self.sparks:
            if 0 <= int(sx) < bw and sy >= 0:
                c.put(x + int(sx), y + int(sy), random.choice(".'*"), YELLOW)
        if self.santa is not None:  # kommt durch den Schornstein und flieht wieder
            sprite = FIRE_EVENTS["Weihnachtsmann"].frames[0]
            deep = min(self.santa * 2, 16 - self.santa * 2, bh - 5)
            for i, line in enumerate(sprite):
                sy = int(deep) - len(sprite) + 1 + i
                if sy >= 0:
                    c.sprite(x + bw // 2 - 3, y + sy, [line], RED)
            if 2 < self.santa < 6:
                c.text(x + bw // 2 + 5, y + 1, "Ho ho heiss!"[:bw // 2 - 5], WHITE)
        length = bw * 3 // 5
        lx = x + (bw - length) // 2
        c.text(lx + 2, self.floor - 1, "(@)" + "=" * (length - 8) + ")", BROWN)
        c.text(lx, self.floor, "(@)" + "=" * (length - 4) + ")", BROWN)

        if x >= 13:  # Strümpfe und ein Bäumchen links vom Kamin
            c.sprite(x - 12, self.floor - 4, Snow.TREE, GREEN)
            for i in range(1, 4):
                c.put(x - 9 + (i * 5) % (2 * i + 1) - i, self.floor - 4 + i, "o",
                      Snow.LIGHTS[(int(self.time * 1.5) + i) % 4])
            c.put(x - 9, self.floor - 4, "*", YELLOW)
            c.put(x - 9, self.floor, "|", BROWN)
        if bh >= 10:
            for i, sx in enumerate((x + 2, x + bw - 7)):
                c.sprite(sx, y, self.STOCKING, (RED, GREEN)[i])

        chasing = any(a["name"] == "Verfolgungsjagd" for a in self.director.actors)
        if self.clock().month == 12 and x >= 13:  # Geschenke
            c.text(x - 13, self.floor, "[+]", RED)
            c.text(x - 7, self.floor, "[+]", CYAN)
        if self.cat_x is not None and not chasing:
            # Eine Maus oder viel Trubel weckt die Katze
            awake = self.santa is not None or any(
                a["name"] != "Sternschnuppe" for a in self.director.actors)
            c.sprite(self.cat_x, self.floor - 2,
                     self.CAT_AWAKE if awake else self.CAT_ASLEEP, SILVER)
            if not awake:
                z = int(self.time) % 3
                c.put(self.cat_x + 6 + z % 2, self.floor - 3 - z, "zzZ"[z], GRAY)
        self.director.draw(c)


# ------------------------------------------------------------------- Silvester
def rgb(n):
    """Farbe aus der 256er-Palette."""
    return f"38;5;{n}"


FONT = {
    "0": "### # # # # # # ###", "1": " #  ##   #   #  ###", "2": "###   # ### #   ###",
    "3": "###   # ###   # ###", "4": "# # # # ###   #   #", "5": "### #   ###   # ###",
    "6": "### #   ### # # ###", "7": "###   #   #   #   #", "8": "### # # ### # # ###",
    "9": "### # # ###   # ###",
}
FONT = {k: [v.ljust(19)[i:i + 3] for i in range(0, 20, 4)] for k, v in FONT.items()}
LETTERS = """
A  # /# #/###/# #/# #   B ## /# #/## /# #/##    C  ##/#  /#  /#  / ##
D ## /# #/# #/# #/##    E ###/#  /## /#  /###   F ###/#  /## /#  /#  
G  ##/#  /# #/# #/ ##   H # #/# #/###/# #/# #   I ###/ # / # / # /###
J   #/  #/  #/# #/ #    K # #/# #/## /# #/# #   L #  /#  /#  /#  /###
O ###/# #/# #/# #/###   P ## /# #/## /#  /#     Q ###/# #/# #/###/  #
R ## /# #/## /# #/# #   S  ##/#  / # /  #/##    T ###/ # / # / # / # 
U # #/# #/# #/# #/###   V # #/# #/# #/# #/ #    X # #/# #/ # /# #/# #
Y # #/# #/ # / # / #    Z ###/  #/ # /#  /###   ! ## /## /## /   /## 
"""
for line in LETTERS.strip("\n").splitlines():
    for i in range(0, len(line), 24):
        FONT[line[i]] = line[i + 2:i + 21].ljust(19).split("/")
FONT["M"] = ["#   #", "## ##", "# # #", "#   #", "#   #"]
FONT["W"] = FONT["M"][::-1]
FONT["N"] = ["#  #", "## #", "# ##", "#  #", "#  #"]
HEART = [" ## ## ", "#  #  #", "#     #", " #   # ", "  # #  ", "   #   "]
FIR = ["   #   ", "  # #  ", " #   # ", "#######", "  # #  "]
SEGMENTS = {  # kleine Uhr, drei Zeilen hoch
    "0": (" _ ", "| |", "|_|"), "1": ("   ", "  |", "  |"), "2": (" _ ", " _|", "|_ "),
    "3": (" _ ", " _|", " _|"), "4": ("   ", "|_|", "  |"), "5": (" _ ", "|_ ", " _|"),
    "6": (" _ ", "|_ ", "|_|"), "7": (" _ ", "  |", "  |"), "8": (" _ ", "|_|", "|_|"),
    "9": (" _ ", "|_|", " _|"), ":": (" ", ".", "."),
}
GOLD = [rgb(n) for n in (136, 178, 220, 221, 228, 231, 228, 221, 220, 178)]
# Jede Rakete verglüht von hell nach dunkel
GLOW = [[rgb(n) for n in row] for row in (
    (231, 220, 214, 130, 94), (231, 213, 201, 127, 53), (231, 123, 45, 32, 24),
    (231, 157, 83, 34, 22), (231, 217, 203, 160, 88), (231, 189, 141, 97, 60))]

PARTY_EVENTS = {
    "Glücksschwein": Kind(0, "ground", 8, PINK,
                          ["  .-----^^.", " @(      o 8", "  `w----w-'"],
                          ["  .-----^^.", " @(      o 8", "  `-w--w--'"]),
    "Boot": Kind(0, "water", 6, SILVER, ["   __|__o_", " __|_|_|_|__", " \\_o_o_o_o_/"]),
    "Schornsteinfeger": Kind(1.5, "ground", 9, SILVER,
                             ["  _", " _|_|_ *", "  (o)  |", " /|_|\\-|", "  / \\"],
                             ["  _", " _|_|_ *", "  (o)  |", " /|_|\\-|", "  | |"]),
    "Drohnenshow": Kind(0, "drones", 0, WHITE, []),
    "Salve": Kind(1.8, "salvo", 0, WHITE, []),
}


def drone_words(message):
    """Zerlegt den Wunschtext in Wörter, die unsere Schrift schreiben kann."""
    text = message.upper()
    for old, new in (("Ä", "AE"), ("Ö", "OE"), ("Ü", "UE"), ("ẞ", "SS")):
        text = text.replace(old, new)
    words = ("".join(ch for ch in word if ch in FONT) for word in text.split())
    return [word for word in words if word]


class Drones:
    """Leuchtdrohnen steigen auf und bilden nacheinander Wörter und Bilder."""
    HOLD = 5.5
    COLORS = [rgb(n) for n in (51, 87, 123, 159, 195, 225, 219, 213)]

    def __init__(self, w, h, shore, words):
        self.age, self.w, self.shore = 0.0, w, shore
        pictures = [big_text(word) for word in words] + [HEART, FIR]
        self.shapes = []
        for picture in pictures:
            width = max(map(len, picture))
            wide = 2 if width * 2 < w - 4 else 1
            if width >= w - 2:
                continue  # Wort passt nicht ins Fenster
            left, top = (w - width * wide) // 2, max(2, h // 6)
            self.shapes.append([(left + x * wide, top + y)
                                for y, line in enumerate(picture)
                                for x, ch in enumerate(line) if ch != " "])
        count = max(map(len, self.shapes))
        self.drones = [[random.uniform(0.2, 0.8) * w, float(shore)]
                       for _ in range(count)]
        self.goals = []
        self.stage = -1

    def update(self, dt):
        """Gibt False zurück, wenn alle wieder gelandet sind."""
        self.age += dt
        stage = int(self.age / self.HOLD)
        if stage != self.stage:
            self.stage = stage
            if stage < len(self.shapes):
                shape = self.shapes[stage]
                goals = shape + random.choices(shape, k=len(self.drones) - len(shape))
            else:  # nach Hause
                goals = [(random.uniform(0.2, 0.8) * self.w, self.shore)
                         for _ in self.drones]
            # Von links nach rechts zuordnen, dann kreuzen sich die Wege kaum
            self.drones.sort()
            self.goals = sorted(goals)
        pull = 1 - 0.12 ** dt
        for d, goal in zip(self.drones, self.goals):
            d[0] += (goal[0] - d[0]) * pull
            d[1] += (goal[1] - d[1]) * pull
        return self.age < self.HOLD * (len(self.shapes) + 0.7)

    def draw(self, c):
        for x, y in self.drones:
            shade = int(x / 5 + self.age * 3) % len(self.COLORS)
            c.put(round(x), round(y), "*", self.COLORS[shade])


class Silvester:
    """Feuerwerk über der Stadt mit Jahr, Uhrzeit und Countdown."""
    MAX_PARTICLES = 1500

    def __init__(self, w, h, clock=datetime.datetime.now, message=""):
        self.w, self.h, self.clock = w, h, clock
        self.words = drone_words(message)
        self.drones = None
        self.time = 0.0
        self.rehearsal = None  # (echter Start, gespielter Start) nach Taste n
        self.water = 4 if h >= 22 else 2
        self.shore = h - self.water - 1
        self.rockets, self.sparks = [], []
        self.launch = 0.0
        self.last_year = self.now().year
        self.windows, self.roofs = [], []
        x = 0
        while x < w:  # Skyline
            bw = random.randint(5, 10)
            tall = random.randint(2, max(3, h // 5))
            self.roofs.append((x, bw, tall, random.random() < 0.3))
            for wy in range(1, tall):
                for wx in range(x + 1, x + bw - 1, 2):
                    if random.random() < 0.55:
                        self.windows.append((wx, self.shore - wy + 1,
                                             random.choice((220, 222, 178, 180))))
            x += bw
        self.director = Director(PARTY_EVENTS, w, h, self.shore)

    # -- Zeit
    def now(self):
        real = self.clock()
        if self.rehearsal:
            started, played = self.rehearsal
            if real - started < datetime.timedelta(seconds=40):
                return played + (real - started)
            self.rehearsal = None
            self.last_year = real.year
        return real

    def rehearse(self):
        """Countdown zum Ausprobieren: springt zehn Sekunden vor Mitternacht."""
        real = self.clock()
        year = real.year + (real.month == 12)
        self.rehearsal = (real, datetime.datetime(year, 1, 1)
                          - datetime.timedelta(seconds=10.9))
        self.last_year = year - 1
        self.drones = None

    @staticmethod
    def message(now):
        """Der passende Text zum Datum und die Sekunden bis Neujahr."""
        left = math.ceil((datetime.datetime(now.year + 1, 1, 1) - now).total_seconds())
        if now.month == 1 and now.day <= 7:
            return "*  FROHES NEUES JAHR  *", left
        if left <= 86400:
            clock = f"{left // 3600:02}:{left // 60 % 60:02}:{left % 60:02}"
            return f"noch {clock} bis {now.year + 1}", left
        days = (datetime.date(now.year + 1, 1, 1) - now.date()).days
        return f"noch {days} Tage bis {now.year + 1}", left

    # -- Feuerwerk
    def fire_rocket(self, x=None):
        if x is None:
            x = random.uniform(0.08, 0.92) * self.w
        goal = random.uniform(0.08, 0.5) * self.shore
        self.rockets.append([x, float(self.shore - 2), random.uniform(-2, 2), goal,
                             random.choice(GLOW)])

    def explode(self, x, y, glow, shape=None):
        shape = shape or random.choice(("ball", "ball", "ring", "willow", "star", "year"))
        size = random.uniform(0.7, 1.2) * min(9.0, self.h / 3)
        points = []
        if shape == "year":
            pattern = big_text(str(self.now().year))
            for py, line in enumerate(pattern):
                for px, ch in enumerate(line):
                    if ch != " ":
                        points.append(((px - len(line) / 2) * 1.1, (py - 2) * 1.2, 1.7))
        else:
            count = {"ball": 46, "ring": 26, "willow": 40, "star": 40}[shape]
            for i in range(count):
                angle = math.tau * i / count
                far = size
                if shape in ("ball", "willow"):
                    far *= math.sqrt(random.uniform(0.05, 1))
                elif shape == "star":
                    far *= 0.45 + 0.55 * abs(math.cos(angle * 2.5))
                life = random.uniform(1.0, 1.7) * (1.7 if shape == "willow" else 1)
                points.append((math.cos(angle) * far * 2, math.sin(angle) * far, life))
        if shape == "willow":
            glow = GLOW[0]
        weight = {"willow": 3.0, "year": 0.4}.get(shape, 1.4)
        room = self.MAX_PARTICLES - len(self.sparks)
        for vx, vy, life in points[:max(0, room)]:
            self.sparks.append([x, y, vx, vy, life, life, weight, glow])

    def update(self, dt, speed, wind):
        pace = dt * speed ** 0.5
        self.time += pace
        now = self.now()
        if now.year != self.last_year:  # Mitternacht!
            self.last_year = now.year
            for i in range(9):
                self.explode(self.w * (i + 0.5) / 9, random.uniform(0.1, 0.45) * self.shore,
                             random.choice(GLOW), "ball")
        event = self.director.update(dt, speed)
        if event == "Salve":
            for i in range(7):
                self.fire_rocket(self.w * (i + 1) / 8)
        elif event == "Drohnenshow":
            self.start_drones()
        if self.drones and (self.big_moment() or not self.drones.update(pace)):
            self.drones = None

        rate = 0.7 * speed ** 1.1 * self.w / 100
        if now.month == 1 and now.day == 1 and now.hour == 0 and now.minute < 5:
            rate = rate * 2 + 2.5  # großes Finale
        elif self.drones:
            rate *= 0.3  # damit man die Drohnen gut sieht
        self.launch += rate * dt
        while self.launch >= 1:
            self.launch -= random.uniform(0.7, 1.3)
            if len(self.rockets) < 25:
                self.fire_rocket()

        flying = []
        for r in self.rockets:
            r[0] += (r[2] + wind) * pace
            r[1] -= 13 * pace
            if r[1] > r[3]:
                flying.append(r)
            else:
                self.explode(r[0], r[1], r[4])
        self.rockets = flying
        drag = 0.25 ** pace
        for s in self.sparks:
            s[0] += (s[2] + wind) * pace
            s[1] += s[3] * pace
            s[2] *= drag
            s[3] = s[3] * drag + s[6] * pace
            s[4] -= pace
        self.sparks = [s for s in self.sparks if s[4] > 0 and s[1] < self.shore]

    def big_moment(self):
        """Eine Minute vor und nach Mitternacht gehört dem neuen Jahr."""
        shifted = self.now() + datetime.timedelta(minutes=1)
        return (shifted.month, shifted.day, shifted.hour) == (1, 1, 0) \
            and shifted.minute < 2

    def start_drones(self):
        if self.drones is None and self.h >= 18 and not self.big_moment():
            words = self.words or [str(self.now().year)]
            self.drones = Drones(self.w, self.h, self.shore - 1, words)

    # -- Bild
    def draw(self, c):
        w, h = self.w, self.h
        for i in range(w * h // 90):  # feste Sterne aus einer Formel
            if (int(self.time) + i) % 7:
                c.put(i * 37 % w, i * 53 % max(1, self.shore - 4), ".", rgb(238))
        for x, y, _, _, glow in self.rockets:
            c.put(int(x), int(y), "|", glow[1])
            c.put(int(x), int(y) + 1, ":", glow[2])
            c.put(int(x), int(y) + 2, ".", glow[3])
        reflections = []
        for x, y, _, _, left, life, _, glow in self.sparks:
            age = min(4, int((1 - left / life) * 5))
            if age == 4 and int(left * 30) % 2:
                continue  # Funkeln beim Verglühen
            c.put(int(x), int(y), "@*+:."[age], glow[age])
            if age < 4:
                reflections.append((int(x), y, glow[min(4, age + 2)]))
        self.draw_city(c)
        self.draw_water(c, reflections)
        self.draw_time(c)
        self.director.draw(c)

    def draw_city(self, c):
        edge = rgb(241)
        for x, bw, tall, antenna in self.roofs:
            top = self.shore - tall
            c.text(x, top, " " + "_" * (bw - 2) + " ", edge)
            for y in range(top + 1, self.shore + 1):
                c.text(x, y, "|" + " " * (bw - 2) + "|", edge)
            if antenna:
                c.put(x + bw // 2, top - 1, "|", edge)
                c.put(x + bw // 2, top - 2, "." if int(self.time * 2) % 2 else "*", RED)
        for i, (x, y, color) in enumerate(self.windows):
            if (int(self.time / 3) + i * 7) % 23:  # ab und zu geht ein Licht aus
                c.put(x, y, "#", rgb(color))

    def draw_water(self, c, reflections):
        first = self.shore + 1
        c.text(0, first, "=" * self.w, rgb(240))
        for y in range(first + 1, self.h):
            for x in range(self.w):
                wave = math.sin(x * 0.35 + self.time * 1.3 + y * 2)
                c.put(x, y, "~" if wave > 0.55 else " ", rgb(24))
        rows = self.water - 1
        for x, y, color in reflections:
            depth = first + 1 + int((1 - y / self.shore) * rows)
            if depth < self.h:
                c.put(x + int(math.sin(self.time * 3 + depth)), depth, "~", color)

    def draw_time(self, c):
        def clear(x, y, w, h):  # Funken hinter der Schrift ausblenden
            for yy in range(y, y + h):
                c.text(x - 2, yy, " " * (w + 4), WHITE)

        now = self.now()
        text, left = self.message(now)
        countdown = left <= 10
        big = str(left if countdown else now.year)
        roomy = self.w >= 64 and self.h >= 22
        lines = big_text(big, 2 if roomy else 1)
        y = max(1, self.h // 7)
        if self.drones:  # Bühne frei für die Drohnen, die Uhr rückt nach oben
            line = f" {now.year}  {now:%H:%M:%S} "
            c.text((self.w - len(line)) // 2, 0, line, rgb(221))
            self.drones.draw(c)
            return
        x = (self.w - len(lines[0])) // 2
        clear(x, y, len(lines[0]), len(lines))
        for dy, line in enumerate(lines):
            for dx, ch in enumerate(line):
                if ch != " ":
                    # Ein Lichtschimmer läuft über die Zahl
                    shade = int(dx / 3 + dy - self.time * 6) % len(GOLD)
                    c.put(x + dx, y + dy, "#", rgb(203) if countdown else GOLD[shade])
        y += len(lines) + 1
        stamp = now.strftime("%H:%M:%S")
        if roomy:
            rows = ["  ".join(SEGMENTS[ch][i] for ch in stamp) for i in range(3)]
            x = (self.w - len(rows[0])) // 2
            clear(x, y, len(rows[0]), 3)
            for dy, row in enumerate(rows):
                for dx, ch in enumerate(row):
                    if ch != " ":
                        c.put(x + dx, y + dy, ch, WHITE)
            y += 4
        else:
            c.text((self.w - len(stamp)) // 2 - 1, y, f" {stamp} ", WHITE)
            y += 1
        c.text((self.w - len(text)) // 2 - 1, y, f" {text} ", rgb(221))
        if self.rehearsal:
            c.text(1, 0, "Probe-Countdown", GRAY)


def big_text(text, wide=1):
    return [(" " * wide).join("".join(ch * wide for ch in FONT[d][row]) for d in text)
            for row in range(5)]


def festive(day):
    """Silvester und Neujahr startet das Programm gleich mit Feuerwerk."""
    return (day.month, day.day) in ((12, 31), (1, 1))


SCENES = {"snow": Snow, "fire": Fire, "silvester": Silvester}


# -------------------------------------------------------------------- Terminal
class Terminal:
    """Schaltet das Terminal um und stellt es am Ende immer wieder her."""

    def __enter__(self):
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self.k32.GetStdHandle.restype = wintypes.HANDLE
            self.k32.GetConsoleMode.argtypes = [wintypes.HANDLE,
                                                ctypes.POINTER(wintypes.DWORD)]
            self.k32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            self.handle = self.k32.GetStdHandle(wintypes.DWORD(-11 & 0xFFFFFFFF))
            mode = wintypes.DWORD()
            self.mode = None
            if self.k32.GetConsoleMode(self.handle, ctypes.byref(mode)):
                self.mode = mode.value
                self.k32.SetConsoleMode(self.handle, self.mode | 0x0004)
        else:
            import termios
            import tty
            self.fd = sys.stdin.fileno()
            self.mode = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        # Zweiter Bildschirm, Cursor aus, kein Umbruch. Mit ?1007 schickt das
        # Terminal für das Mausrad Pfeiltasten.
        sys.stdout.write("\x1b[?1049h\x1b[?1007h\x1b[?25l\x1b[?7l\x1b[2J")
        sys.stdout.flush()
        return self

    def __exit__(self, *_):
        sys.stdout.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1007l\x1b[?1049l")
        sys.stdout.flush()
        if os.name == "nt":
            if self.mode is not None:
                self.k32.SetConsoleMode(self.handle, self.mode)
        else:
            import termios
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.mode)

    def keys(self):
        """Alle wartenden Tasten; Pfeile heißen up, down, left, right."""
        found = []
        if os.name == "nt":
            import msvcrt
            while msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in "\x00\xe0":
                    ch = {"H": "up", "P": "down", "K": "left",
                          "M": "right"}.get(msvcrt.getwch(), "")
                found.append(ch.lower())
            return found
        import select
        while select.select([self.fd], [], [], 0)[0]:
            data = os.read(self.fd, 1024).decode("latin-1")
            if not data:
                return ["q"]  # Eingabe geschlossen
            for code, name in (("A", "up"), ("B", "down"), ("C", "right"),
                               ("D", "left")):
                for prefix in ("\x1b[", "\x1bO"):
                    found += [name] * data.count(prefix + code)
                    data = data.replace(prefix + code, "")
            if "\x1b" not in data:  # andere Sondertasten ignorieren
                found += list(data.lower())
        return found


class Autopilot:
    """Wechselt Szenen und Tempo von selbst, solange niemand steuert."""
    STAY = 45  # Sekunden pro Szene
    PATIENCE = 30  # so lange nach einem Tastendruck hält er sich zurück

    def __init__(self, active, clock=datetime.datetime.now):
        self.active, self.clock = active, clock
        self.time = self.on_stage = 0.0
        self.hold = 0.0

    def touched(self):
        self.hold = self.PATIENCE

    def update(self, dt, scene):
        """Liefert (Szene, Tempo) oder None, wenn der Mensch dran ist."""
        self.hold = max(0.0, self.hold - dt)
        if not self.active or self.hold:
            self.on_stage = 0.0
            return None
        self.time += dt
        self.on_stage += dt
        # Zwei Wellen ergeben ruhige Phasen und ab und zu einen Sturm
        speed = 1.3 * math.exp(1.1 * math.sin(self.time / 11)
                               + 0.5 * math.sin(self.time / 4.3))
        if new_year_is_near(self.clock()):
            return "silvester", max(1.5, speed)
        if self.on_stage > self.STAY:
            self.on_stage = 0.0
            names = list(SCENES)
            scene = names[(names.index(scene) + 1) % len(names)]
        return scene, speed


def new_year_is_near(now):
    """Von fünf Minuten vor bis zehn Minuten nach Mitternacht."""
    shifted = now + datetime.timedelta(minutes=5)
    return (shifted.month, shifted.day, shifted.hour) == (1, 1, 0) and shifted.minute < 15


def curtain(new, old, progress):
    """Überblendung: ein Vorhang aus Schnee fällt über das alte Bild."""
    for y in range(new.h):
        for x in range(new.w):
            edge = progress * (new.h + 8) - (x * 37 % 11) * 0.7 - y
            if edge < 0:
                new.rows[y][x] = old.rows[y][x]
            elif edge < 1.5:
                new.rows[y][x] = ("*" if x % 2 else ".", WHITE)


def make_scene(name, size, message):
    if name == "silvester":
        return Silvester(*size, message=message)
    return SCENES[name](*size)


def run(name, fps, speed, auto=True, message=""):
    wind, paused, show_help = 0.0, False, time.monotonic() + 5
    note, note_until = "", 0.0
    size = scene = old = None
    fading, fade_start = None, 0.0
    pilot = Autopilot(auto)
    with Terminal() as term:
        last = time.monotonic()
        while True:
            now = time.monotonic()
            dt, last = min(0.2, now - last), now
            wanted = name
            for key in term.keys() if size else ():
                if key in ("q", "\x03"):
                    return
                if key == "a":
                    pilot.active = not pilot.active
                    pilot.hold = 0.0
                    note = "Autopilot an" if pilot.active else "Autopilot aus"
                    note_until = now + 2
                    continue
                if key == "h":
                    show_help = 0 if now < show_help else math.inf
                    continue
                if key == " ":
                    paused = not paused
                    continue
                pilot.touched()
                if key in ("1", "2", "3"):
                    wanted = tuple(SCENES)[int(key) - 1]
                elif key in ("up", "+", "down", "-"):
                    step = 1.12 if key in ("up", "+") else 1 / 1.12
                    speed = max(SLOWEST, min(FASTEST, speed * step))
                    note = f"{'>' * max(1, min(5, int(speed)))} x{speed:.1f}"
                    note_until = now + 1.5
                elif key in ("left", "right"):
                    wind += 0.4 if key == "right" else -0.4
                    wind = max(-2.0, min(2.0, round(wind, 1)))
                elif key == "t" and isinstance(scene, Snow):
                    times = Snow.DAYTIMES
                    index = times.index(scene.fixed_daytime) + 1
                    scene.fixed_daytime = times[index % len(times)]
                elif key == "n" and scene is not None:
                    if name != "silvester":
                        name = wanted = "silvester"
                        scene, fading, fade_start = make_scene(name, size, message), old, now
                    pilot.hold = 45.0
                    scene.rehearse()
            if not paused:
                choice = pilot.update(dt, wanted)
                if choice:
                    wanted, speed = choice
                    speed = max(SLOWEST, min(FASTEST, speed))
            if wanted != name:
                name, scene, fading, fade_start = wanted, None, old, now

            new_size = tuple(shutil.get_terminal_size())
            if new_size != size:
                size, scene, old, fading = new_size, None, None, None
                sys.stdout.write("\x1b[0m\x1b[2J")
            w, h = size
            canvas = Canvas(w, h)
            if w < MIN_W or h < MIN_H:
                canvas.text(0, 0, f"Bitte größer: {MIN_W}x{MIN_H}", YELLOW)
            else:
                if scene is None:
                    scene = make_scene(name, size, message)
                if not paused:
                    scene.update(dt, speed, wind)
                scene.draw(canvas)
                if fading:
                    progress = (now - fade_start) / 1.2
                    if progress < 1:
                        curtain(canvas, fading, progress)
                    else:
                        fading = None
                if now < show_help:
                    canvas.text(max(0, (w - len(HELP)) // 2), h - 1, HELP, GRAY)
                label = "PAUSE" if paused else note if now < note_until else ""
                canvas.text(w - len(label) - 1, 0, label, YELLOW)
            # ?2026: das Terminal zeigt das Bild erst, wenn es komplett ist
            sys.stdout.write("\x1b[?2026h" + canvas.to_ansi(old) + "\x1b[?2026l")
            sys.stdout.flush()
            old = canvas
            time.sleep(max(0.0, 1 / fps - (time.monotonic() - now)))


def main():
    p = argparse.ArgumentParser(
        prog="snowfire",
        description="Schnee, Kaminfeuer und Silvester im Terminal.",
        epilog="Tasten: " + HELP)
    p.add_argument("scene", nargs="?", choices=SCENES,
                   help="ohne Angabe: Schnee, am 31.12. und 1.1. Silvester")
    p.add_argument("--version", action="version", version=f"snowfire {__version__}")
    p.add_argument("--message", default="", metavar="TEXT",
                   help="Text, den die Drohnen an Silvester schreiben")
    p.add_argument("--no-auto", action="store_true", help="ohne Autopilot starten")
    p.add_argument("--speed", type=float, default=1.0,
                   help=f"Tempo am Anfang ({SLOWEST}-{FASTEST:g})")
    p.add_argument("--fps", type=int, default=20, help="Bilder pro Sekunde (5-60)")
    args = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("snowfire braucht ein richtiges Terminal.")
    try:
        start = "silvester" if festive(datetime.date.today()) else "snow"
        run(args.scene or start, max(5, min(60, args.fps)),
            max(SLOWEST, min(FASTEST, args.speed)), not args.no_auto, args.message)
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()
