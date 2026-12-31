"""Tests ohne Zusatzpakete:  python -m unittest discover -s tests -v"""
import os
import random
import sys
import time
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import snowfire as sf

SCRIPT = os.path.abspath(sf.__file__)


class FakeClock:
    def __init__(self, *when):
        self.now = datetime(*when)

    def __call__(self):
        return self.now

    def tick(self, seconds):
        self.now += timedelta(seconds=seconds)


class Drawing(unittest.TestCase):
    def test_every_scene_fits_every_window(self):
        for name, scene_class in sf.SCENES.items():
            for w in (34, 35, 51, 60, 64, 80, 137, 200):
                for h in (14, 15, 18, 22, 30, 60):
                    with self.subTest(scene=name, w=w, h=h):
                        random.seed(w * h)
                        scene = scene_class(w, h)
                        for i in range(30):
                            scene.update(0.2, (0.25, 1, 8)[i % 3], (0, 2, -2)[i % 3])
                            canvas = sf.Canvas(w, h)
                            scene.draw(canvas)
                        self.assertEqual(len(canvas.rows), h)
                        for row in canvas.rows:
                            self.assertEqual(len(row), w)
                            self.assertTrue(all(len(c) == 1 and " " <= c <= "~"
                                                for c, _ in row))

    def test_every_event_can_be_drawn(self):
        for name, scene_class in sf.SCENES.items():
            for event in scene_class(100, 30).director.kinds:
                with self.subTest(scene=name, event=event):
                    scene = scene_class(100, 30)
                    scene.director.kinds = {event: scene.director.kinds[event]}
                    scene.director.wait = 0
                    for _ in range(400):
                        scene.director.last = None  # Wiederholung erlauben
                        scene.update(0.05, 8, 0)
                        scene.draw(sf.Canvas(100, 30))

    def test_daytimes_and_aurora(self):
        for light in sf.Snow.DAYTIMES:
            scene = sf.Snow(80, 24)
            scene.fixed_daytime, scene.aurora = light, 10
            scene.draw(sf.Canvas(80, 24))

    def test_unchanged_rows_are_not_sent_again(self):
        a, b = sf.Canvas(10, 3), sf.Canvas(10, 3)
        b.put(2, 1, "x", sf.RED)
        self.assertIn("\x1b[2;1H", b.to_ansi(a))
        self.assertNotIn("\x1b[1;1H", b.to_ansi(a))

    def test_faster_means_more_events(self):
        def count(speed):
            random.seed(1)
            director = sf.Director(sf.SNOW_EVENTS, 100, 30, 27)
            return sum(director.update(0.05, speed) is not None for _ in range(2400))
        self.assertGreater(count(8), 5 * count(1))


class Dates(unittest.TestCase):
    def test_messages(self):
        for when, text in (
                ((2027, 1, 1), "*  FROHES NEUES JAHR  *"),
                ((2027, 1, 7, 23), "*  FROHES NEUES JAHR  *"),
                ((2027, 6, 1, 12), "noch 214 Tage bis 2028"),
                ((2027, 12, 30, 12), "noch 2 Tage bis 2028"),
                ((2027, 12, 31, 20, 15, 30), "noch 03:44:30 bis 2028"),
                ((2028, 2, 29), "noch 307 Tage bis 2029")):
            self.assertEqual(sf.Silvester.message(datetime(*when))[0], text)

    def test_midnight_starts_one_big_finale(self):
        clock = FakeClock(2027, 12, 31, 23, 59, 55)
        scene = sf.Silvester(100, 30, clock)
        bursts = 0
        for _ in range(200):
            clock.tick(0.05)
            before = len(scene.sparks)
            scene.update(0.05, 1, 0)
            bursts += len(scene.sparks) - before > 250
        self.assertEqual(bursts, 1)
        self.assertEqual(scene.last_year, 2028)

    def test_rehearsal_returns_to_real_time(self):
        clock = FakeClock(2027, 6, 1, 12)
        scene = sf.Silvester(100, 30, clock)
        scene.rehearse()
        self.assertEqual(scene.now().month, 12)
        clock.tick(12)
        self.assertEqual((scene.now().year, scene.now().month), (2027, 1))
        clock.tick(30)
        self.assertEqual(scene.now(), clock.now)

    def test_moon(self):
        # Finsternisse verraten die Phase: 12.8.2026 Neumond, 28.8.2026 Vollmond
        new = sf.moon_phase(datetime(2026, 8, 12, 17, 45))
        full = sf.moon_phase(datetime(2026, 8, 28, 4, 15))
        self.assertLess(min(new, 1 - new), 0.03)
        self.assertAlmostEqual(full, 0.5, delta=0.03)


class DroneShow(unittest.TestCase):
    def test_words(self):
        self.assertEqual(sf.drone_words("Grüße, Mia!"), ["GRUESSE", "MIA!"])
        self.assertEqual(sf.drone_words("  ??? "), [])

    def test_drones_form_the_word_and_land(self):
        drones = sf.Drones(100, 30, 25, ["HI"])
        for _ in range(100):
            drones.update(0.05)
        here = {(round(x), round(y)) for x, y in drones.drones}
        self.assertEqual(here, set(drones.shapes[0]))
        steps = 0
        while drones.update(0.05):
            steps += 1
            self.assertLess(steps, 1000)

    def test_no_show_around_midnight(self):
        for when, allowed in (((2027, 12, 31, 23, 58, 59), True),
                              ((2027, 12, 31, 23, 59, 1), False),
                              ((2028, 1, 1, 0, 0, 59), False),
                              ((2028, 1, 1, 0, 1), True)):
            scene = sf.Silvester(100, 30, FakeClock(*when))
            scene.start_drones()
            self.assertEqual(scene.drones is not None, allowed, when)

    def test_word_that_is_too_long_is_skipped(self):
        self.assertEqual(len(sf.Drones(40, 20, 16, ["X" * 30]).shapes), 2)


class Pilot(unittest.TestCase):
    def test_visits_every_scene_with_changing_speed(self):
        pilot = sf.Autopilot(True, FakeClock(2027, 6, 1))
        scene, seen, speeds = "snow", set(), []
        for _ in range(3000):
            scene, speed = pilot.update(0.1, scene)
            seen.add(scene)
            speeds.append(speed)
        self.assertEqual(seen, set(sf.SCENES))
        self.assertLess(min(speeds), 0.6)
        self.assertGreater(max(speeds), 4)

    def test_waits_while_someone_is_steering(self):
        pilot = sf.Autopilot(True, FakeClock(2027, 6, 1))
        pilot.touched()
        self.assertIsNone(pilot.update(1, "fire"))
        self.assertEqual(pilot.update(pilot.PATIENCE, "fire")[0], "fire")

    def test_is_at_the_fireworks_at_midnight(self):
        for when, near in (((2027, 12, 31, 23, 54, 59), False),
                           ((2027, 12, 31, 23, 55), True), ((2028, 1, 1, 0, 9), True),
                           ((2028, 1, 1, 0, 10), False), ((2027, 6, 1), False)):
            self.assertEqual(sf.new_year_is_near(datetime(*when)), near, when)
        pilot = sf.Autopilot(True, FakeClock(2027, 12, 31, 23, 56))
        self.assertEqual(pilot.update(0.1, "snow")[0], "silvester")


@unittest.skipIf(os.name == "nt", "braucht ein Unix-Pseudoterminal")
class RealTerminal(unittest.TestCase):
    def test_keys_resize_and_clean_exit(self):
        import fcntl
        import pty
        import select
        import struct
        import termios
        pid, fd = pty.fork()
        if pid == 0:
            os.execv(sys.executable, [sys.executable, "-B", SCRIPT, "snow", "--no-auto"])

        def size(rows, cols):
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

        seen = bytearray()

        def expect(text):
            start, end = len(seen), time.monotonic() + 10
            while text not in seen[start:]:
                self.assertLess(time.monotonic(), end, f"{text!r} fehlt")
                if select.select([fd], [], [], 0.1)[0]:
                    try:
                        seen.extend(os.read(fd, 65536))
                    except OSError:
                        if text not in seen[start:]:
                            raise
        size(24, 80)
        expect(b"Autopilot")
        for key, answer in ((b"\x1b[A" * 30, b"x8.0"), (b"\x1bOB" * 60, b"x0.2"),
                            (b"a", b"Autopilot an"), (b"a", b"Autopilot aus"),
                            (b"n", b"Probe"), (b" ", b"PAUSE"), (b" ", b"Probe")):
            os.write(fd, key)
            expect(answer)
        size(8, 20)
        expect("größer".encode())
        size(30, 100)
        os.write(fd, b"2t1tttq")
        expect(b"\x1b[?1049l")
        _, status = os.waitpid(pid, 0)
        self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        self.assertNotIn(b"Traceback", seen)


if __name__ == "__main__":
    unittest.main()
