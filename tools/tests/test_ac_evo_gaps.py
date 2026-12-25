"""AC EVO: gaps to the cars ahead and behind, timed from the cars' world positions (the game shares no gaps, lap
counts or places for the other cars). A simulated race on a round track, fed through the reader's memory pages."""
import math
import random
import struct
import threading

from _common import check, done, load

sc = load()

RADIUS = 500.0
LENGTH = 2 * math.pi * RADIUS                                    # 3141.6 m


def blocks(me_s, others, pos, cars=None, laps=None, session=1, last_ms=0, me_xy=None):
    """The three pages: the driver `me_s` metres round the track, the others {id: (metres, sideways offset)}."""
    p, g, st = bytearray(800), bytearray(4900), bytearray(208)
    struct.pack_into("<i", g, 4, 2)
    st[136:140] = b"ring"
    g[3086:3086 + 12] = b"Ferrari 296\x00"
    struct.pack_into("<f", st, 204, LENGTH)
    struct.pack_into("<i", st, 32, session)
    struct.pack_into("<f", p, 28, 180.0)
    struct.pack_into("<i", p, 16, 4)
    struct.pack_into("<i", g, 2384, max(0, int(me_s // LENGTH)) if laps is None else laps)
    struct.pack_into("<f", g, 1244, (me_s % LENGTH) / LENGTH)
    struct.pack_into("<i", g, 188, 40_000)
    struct.pack_into("<i", g, 2396, last_ms)
    struct.pack_into("<II", g, 2388, pos, len(others) + 1 if cars is None else cars)
    struct.pack_into("<i", g, 2544, 50)
    g[3121] = 1

    def xyz(s, off=0.0):
        a = s / RADIUS
        return (RADIUS + off) * math.cos(a), 5.0, (RADIUS + off) * math.sin(a)
    slots = [(1, xyz(me_s) if me_xy is None else me_xy)] + [(cid, xyz(*v)) for cid, v in others.items()]
    for k, (cid, c) in enumerate(slots):
        struct.pack_into("<3f", g, 3124 + 12 * k, *c)
        struct.pack_into("<2Q", g, 3940 + 16 * k, cid, 7)
    g[3852] = len(slots)
    struct.pack_into("<2Q", g, 24, 1, 7)
    return bytes(p), bytes(g), bytes(st)


class Race:
    """Cars as {id: [metres, m/s]}; the driver is id 1. The true order gives the place the game would show."""

    def __init__(self, cars, laps=None, noise=0.0, last_ms=0, say_pos=None):
        self.cars, self.rd, self.t = {k: list(v) for k, v in cars.items()}, sc.ACEvoReader(), 100.0
        self.rd._clock = lambda: self.t
        self.laps, self.noise, self.last_ms, self.say_pos, self.rng = laps, noise, last_ms, say_pos, random.Random(7)
        self.go = True

    def true_gap(self, cid):
        """Seconds between the driver and this car at the spot the one behind is now (positive: it is ahead)."""
        d = self.cars[cid][0] - self.cars[1][0]
        return d / self.cars[cid][1] if d > 0 else d / self.cars[1][1]

    def step(self, dt=0.1, **k):
        self.t += dt
        if self.go:
            for c in self.cars.values():
                c[0] += c[1] * dt
        me = self.cars[1][0]
        pos = 1 + sum(1 for cid, c in self.cars.items() if cid != 1 and c[0] > me)
        others = {cid: (c[0], self.rng.uniform(-self.noise, self.noise)) for cid, c in self.cars.items() if cid != 1}
        self.rd.m = blocks(me, others, self.say_pos or pos, laps=self.laps, last_ms=self.last_ms, **k)
        return self.rd.read()

    def run(self, secs, **k):
        f = None
        for _ in range(int(round(secs * 10))):
            f = self.step(**k)
        return f


# --- a standing start: nothing on the grid, then the gaps -------------------------------------------------------------
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.5), 3: (-80.0, 49.0), 4: (-120.0, 49.0)})
r.go = False
f = r.run(2.0)
check(f.gap_ahead is None and f.gap_behind is None and f.car_ahead is None and f.car_behind is None,
      "standing on the grid there are no gaps yet")
r.go = True
f = r.run(4.0)
check(f.gap_ahead is not None and abs(f.gap_ahead - r.true_gap(2)) < 0.05, f"gap ahead after the start: {f.gap_ahead} vs {r.true_gap(2):.2f}")
check(f.gap_behind is not None and abs(f.gap_behind + r.true_gap(3)) < 0.05, f"gap behind after the start: {f.gap_behind} vs {-r.true_gap(3):.2f}")
check(f.car_ahead and f.car_ahead["position"] == 1 and f.car_ahead["gap_s"] == f.gap_ahead
      and abs(f.car_ahead["distance_m"] - (r.cars[2][0] - r.cars[1][0])) < 3, f"the car ahead: {f.car_ahead}")
check(f.car_behind and f.car_behind["position"] == 3
      and abs(f.car_behind["distance_m"] - (r.cars[1][0] - r.cars[3][0])) < 3, f"the car behind: {f.car_behind}")
f = r.run(120.0)                                                 # two laps on
check(abs(f.gap_ahead - r.true_gap(2)) < 0.05 and abs(f.gap_behind + r.true_gap(3)) < 0.05,
      f"the gaps follow the cars over the laps: {f.gap_ahead:.2f}/{r.true_gap(2):.2f}, {f.gap_behind:.2f}/{-r.true_gap(3):.2f}")
check(1.9 < f.gap_ahead < 2.1 and 2.9 < f.gap_behind < 3.4, "and are what the speeds say they should be")

# --- an overtake: the car behind comes past and becomes the car ahead --------------------------------------------------
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.0), 3: (-80.0, 52.0)})
f = r.run(10.0)
check(f.position == 2 and abs(f.gap_behind + r.true_gap(3)) < 0.05, "a quicker car behind, closing")
f = r.run(30.0)
check(f.position == 3 and f.car_ahead and abs(f.gap_ahead - r.true_gap(3)) < 0.05 and f.gap_behind is None
      and f.car_behind is None, f"once past it is the car ahead, and last has no car behind: {f.gap_ahead}, {f.car_behind}")

# --- lapped cars are not the next car in the order ---------------------------------------------------------------------
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.2), 3: (-80.0, 49.8), 4: (-120.0, 30.0)})
f = r.run(150.0)                                                 # the slow car is now just ahead on the road
d4 = (r.cars[4][0] - r.cars[1][0]) % LENGTH
check(d4 < 200.0, f"(the backmarker is {d4:.0f} m up the road)")
check(abs(f.gap_ahead - r.true_gap(2)) < 0.05 and f.car_ahead["position"] == 1, "about to lap a backmarker: the car ahead is still the leader")
f = r.run(20.0)                                                  # lapped it: it is right behind on the road
d4 = (r.cars[1][0] - r.cars[4][0]) % LENGTH
check(d4 < 400.0 and abs(f.gap_behind + r.true_gap(3)) < 0.05 and f.car_behind["position"] == 3,
      f"the lapped car right behind isn't the car behind ({d4:.0f} m back): {f.gap_behind:.2f} vs {-r.true_gap(3):.2f}")
r = Race({1: (-40.0, 50.0), 2: (0.0, 75.0), 3: (-80.0, 49.8)})
f = r.run(118.0)                                                 # the leader is about to lap the driver
d2 = (r.cars[1][0] - r.cars[2][0]) % LENGTH
check(d2 < 200.0 and abs(f.gap_behind + r.true_gap(3)) < 0.05, f"the leader coming to lap ({d2:.0f} m back) isn't the car behind")
check(f.gap_ahead is None and f.car_ahead is None, "a leader nearly a lap up the road: no gap is claimed")
f = r.run(20.0)
d2 = (r.cars[2][0] - r.cars[1][0]) % LENGTH
check(d2 < 400.0 and f.gap_ahead is None, f"after it laps the driver ({d2:.0f} m ahead on the road) it is a lap ahead, not the gap ahead")

# --- more than half a lap apart: a lap less the time the other way -----------------------------------------------------
r = Race({1: (0.0, 50.0), 2: (40.0, 62.0)}, last_ms=62_832)
f = r.run(160.0)
d2 = r.cars[2][0] - r.cars[1][0]
check(0.55 * LENGTH < d2 < LENGTH and f.gap_ahead is not None and abs(f.gap_ahead - (62.832 - (LENGTH - d2) / 50.0)) < 0.3,
      f"a car {d2:.0f} m ahead in a two-car race: {f.gap_ahead}")

# --- smooth: sideways scatter in the positions doesn't make the gap jump ------------------------------------------------
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.0), 3: (-70.0, 50.0)}, noise=3.0)
r.run(5.0)
seen = [(f.gap_ahead, f.gap_behind) for f in (r.step() for _ in range(300))]
check(all(a is not None and b is not None for a, b in seen), "with cars weaving the gaps are there on every frame")
jump = max(max(abs(seen[i][j] - seen[i - 1][j]) for i in range(1, len(seen))) for j in (0, 1))
check(jump < 0.03 and all(abs(a - 0.8) < 0.06 and abs(b - 0.6) < 0.06 for a, b in seen), f"and steady (largest step {jump:.3f} s)")
# frames faster than the tracker ticks repeat the last answer
f1, f2 = r.step(dt=0.1), r.step(dt=0.01)
check(f2.gap_ahead == f1.gap_ahead and f2.car_behind == f1.car_behind, "frames between two looks carry the same gaps")

# --- picked up mid-race: nothing until the order agrees with the driver's place ------------------------------------------
r = Race({1: (5000.0, 50.0), 2: (5060.0, 50.0), 3: (4900.0, 50.0), 4: (6200.0, 50.0)}, laps=3)
f = r.run(2.5)
check(f.gap_ahead is None and f.gap_behind is None, "joined mid-race: no gaps straight away")
f = r.run(40.0)
check(f.gap_ahead is not None and abs(f.gap_ahead - 1.2) < 0.05 and abs(f.gap_behind - 2.0) < 0.05,
      f"once every car is placed and the place agrees, the gaps come: {f.gap_ahead}, {f.gap_behind}")
# the same, but the car just ahead on the road is really a lap down: the place never agrees, so nothing is said
r = Race({1: (5000.0, 50.0), 2: (5060.0 - LENGTH, 50.0), 3: (4900.0, 50.0)}, laps=3)
f = r.run(60.0)
check(f.position == 1 and f.gap_ahead is None, "joined mid-race behind a lapped car: it is not called the car ahead")
r = Race({1: (5000.0, 50.0), 2: (5060.0, 50.0), 3: (4900.0 + LENGTH, 50.0)}, laps=3)
f = r.run(60.0)
check(f.position == 3 and f.gap_ahead is None and f.gap_behind is None,
      "joined mid-race with a car a lap ahead sitting behind: the order can't be trusted, so no gaps")

# --- a car that stops, a restart, practice -----------------------------------------------------------------------------
r = Race({1: (-40.0, 50.0), 2: (360.0, 50.0), 3: (-80.0, 50.0), 4: (560.0, 50.0)})
f = r.run(20.0)
check(abs(f.gap_ahead - 8.0) < 0.05 and f.car_ahead["position"] == 2, f"(a car 400 m ahead: {f.gap_ahead})")
r.cars[2][1] = 0.0                                               # the car ahead stops at the side of the track
f = r.run(3.5)
d2 = r.cars[2][0] - r.cars[1][0]
check(d2 > 200 and f.car_ahead and f.car_ahead["position"] == 1 and abs(f.gap_ahead - r.true_gap(4)) < 0.05,
      f"a car standing still {d2:.0f} m up the road is not the car ahead, the next one is: {f.car_ahead}")
f = r.run(10.0)
check(f.position == 2 and abs(f.gap_ahead - r.true_gap(4)) < 0.05 and abs(f.gap_behind + r.true_gap(3)) < 0.05,
      "and once past it, it is not the car behind either")
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.0), 3: (-80.0, 50.0)})
f = r.run(70.0)
check(f.laps_done == 1 and f.gap_ahead is not None, "(racing, a lap in)")
for c, s in zip(r.cars.values(), (-40.0, 0.0, -80.0)):           # restart: everyone back on the grid
    c[0] = s
r.go = False
f = r.run(1.0)
check(f.gap_ahead is None and f.gap_behind is None and f.laps_done == 0, "a restart clears the gaps")
r.go = True
f = r.run(5.0)
check(abs(f.gap_ahead - 0.8) < 0.05 and abs(f.gap_behind - 0.8) < 0.05, "and they come back after the new start")
f = r.run(1.0, session=0)
check(f.gap_ahead is None and f.car_behind is None, "no gaps outside a race (the place there is by lap time)")
# two cars swapping places slowly, the last lap time known: never a whole lap's gap
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.0), 3: (-120.0, 49.0)}, last_ms=62_832)
r.run(40.0)
worst = 0.0
for k in range(1000):
    r.t += 0.02
    r.cars[1][0] += 1.0
    r.cars[3][0] += 0.98
    r.cars[2][0] = r.cars[1][0] + 40 - 2.4 * k * 0.02
    me = r.cars[1][0]
    r.rd.m = blocks(me, {n: (q[0], 3.0 if n == 2 else 0) for n, q in r.cars.items() if n != 1}, 1 + sum(1 for n, q in r.cars.items() if n != 1 and q[0] > me),
                    laps=None, last_ms=62_832)
    f = r.rd.read()
    worst = max(worst, f.gap_ahead or 0.0, f.gap_behind or 0.0)
check(0 < worst < 10, f"a slow pass never shows a lap's gap: {worst:.1f} s")
# the driver's own car missing from the list, or no track length: no gaps, no error
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.0)})
r.run(5.0)
rd = r.rd
p, g, st = blocks(300.0, {2: (340.0, 0.0)}, 2)
st = bytearray(st); struct.pack_into("<f", st, 204, 0.0)
rd.m = (p, g, bytes(st))
f = rd.read()
check(f is not None and f.gap_ahead is None and rd._gaps is None, "no track length: no gaps")

# --- the crew uses them --------------------------------------------------------------------------------------------------
c = dict(sc.DEFAULT_CONFIG)
c.update(crew_chatter="off", briefing_mode="off")


class V:
    def __init__(self):
        self.on_straight, self.out = threading.Event(), []
        self.on_straight.set()

    def say(self, text, now, pri, voice=None, who=None):
        self.out.append(text)

    def idle(self, now):
        return True

    def prefetch(self, *a, **k):
        pass


v = V()
cr = sc.Crew(c, v, sc.NullOverlay(), log=lambda *a: None)
cr._first_session_today = lambda f: False
r = Race({1: (-40.0, 50.0), 2: (0.0, 50.0), 3: (-200.0, 50.9)}, last_ms=62_832)
now = 0.0
for _ in range(2400):
    f = r.step()
    cr.update(f, now)
    now += 0.1
closing = [t for t in v.out if "closing" in t]
check(bool(closing), f"the strategist calls the car behind closing: {closing or v.out}")
desc = cr._nearest_car_desc(f, "ahead")
check(desc.startswith("P") and "metre" in desc, f"'who's ahead' has a place and a distance: {desc!r}")

done()
