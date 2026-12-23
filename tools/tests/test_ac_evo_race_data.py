"""AC EVO: session, place, flags, fuel tank and the cars around, read from the game's shared memory.
Offsets follow SPageFileGraphicEvo / SPageFileStaticEvo (pack 4)."""
import struct

from _common import check, done, load

sc = load()


def blocks(session=1, pos=3, cars=12, total_lap=20, left_ms=0, flag=0, gflag=0, cap=60.0, coords=None, me=1,
           active=None, laps=5, speed=180.0):
    p, g, st = bytearray(800), bytearray(4900), bytearray(208)
    struct.pack_into("<i", g, 4, 2)                              # live
    st[136:140] = b"spa\x00"
    g[3086:3086 + 12] = b"Ferrari 296\x00"
    struct.pack_into("<f", st, 204, 7004.0)
    struct.pack_into("<i", st, 32, session)
    struct.pack_into("<f", p, 28, speed)
    struct.pack_into("<i", p, 16, 4)
    struct.pack_into("<i", g, 2384, laps)
    struct.pack_into("<f", g, 1244, 0.4)
    struct.pack_into("<i", g, 188, 40_000)
    struct.pack_into("<II", g, 2388, pos, cars)
    struct.pack_into("<i", g, 2524, left_ms)
    struct.pack_into("<i", g, 2544, total_lap)
    struct.pack_into("<ii", g, 2404, flag, gflag)
    struct.pack_into("<f", g, 3928, cap)
    struct.pack_into("<b", g, 116, 88)
    struct.pack_into("<f", g, 120, 104.5)
    g[3121] = 1
    coords = coords if coords is not None else [(500.0, 3.0, 200.0), (100.0, 2.0, -50.0), (102.5, 2.0, -49.0),
                                                (100.0, 30.0, -50.0), (0.0, 0.0, 0.0)]
    for k, c in enumerate(coords):
        struct.pack_into("<3f", g, 3124 + 12 * k, *c)
        struct.pack_into("<2Q", g, 3940 + 16 * k, 1000 + k, 7)
    g[3852] = len(coords) if active is None else active
    struct.pack_into("<2Q", g, 24, 1000 + me, 7)
    return bytes(p), bytes(g), bytes(st)


def read(**k):
    rd = sc.ACEvoReader()
    rd.m = blocks(**k)
    return rd.read()


f = read()
check(f is not None and f.game == "AC EVO" and f.track == "spa" and f.laps_done == 5, "the frame still reads as before")
check(f.session == "race" and f.position == 3 and f.cars == 12, "race session, place and field size")
check(f.race_laps == 20 and f.time_left is None, "a race by laps")
check(abs(f.fuel_cap - 60.0) < 1e-6 and f.water_temp == 88.0 and abs(f.oil_temp - 104.5) < 1e-3, "fuel tank and engine temperatures")
check(f.flag is None, "no flag")
check(f.pos is not None and abs(f.pos[0] - 100.0) < 1e-3 and abs(f.pos[2] + 50.0) < 1e-3, "the driver's own car is found by its id")
check(f.others is not None and len(f.others) == 2, f"only real cars within reach count (far car and an empty slot don't): {f.others}")
f = read(total_lap=0, left_ms=600_000)
check(f.race_laps == 0 and abs(f.time_left - 600.0) < 1e-6, "a timed race")
check(read(session=0).session == "practice" and read(session=2).session == "practice" and read(session=3).session is None
      and read(session=-1).session is None, "time attack and hot stint are practice; cruise isn't a session")
check(read(session=0, total_lap=20).race_laps == 0, "no race distance outside a race")
check(read(flag=5).flag == "yellow" and read(gflag=5).flag == "yellow" and read(flag=4).flag == "blue"
      and read(flag=2).flag is None, "yellow and blue flags")
f = read(pos=0, cars=0, cap=0.0)
check(f.position == 0 and f.cars == 0 and f.fuel_cap == 0.0, "empty fields stay unknown")
f = read(pos=70, cars=9000)
check(f.position == 0, "an impossible place is ignored")
f = read(me=9)
check(f.pos is None and f.others is None, "no spotter data when the driver's car isn't in the list")
f = read(active=0)
check(f.pos is None and f.others is None and f.session == "race", "no cars listed: no spotter data, the rest still reads")
check("AC EVO" in sc.SPOTTER_GAMES, "AC EVO is in the spotter's list (for the left/right swap setting)")

# the spotter itself: a car 2.5 m to the side, driving along +x
c = dict(sc.DEFAULT_CONFIG)
c.update(crew_chatter="off", briefing_mode="off")
import threading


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
now = 0.0
for i in range(120):
    x = 100.0 + i * 2.5                                          # 50 m/s at 20 Hz
    near = [(500.0, 3.0, 200.0), (x, 2.0, -50.0)] + ([(x + 0.5, 2.0, -47.4)] if i >= 60 else [])
    f = read(coords=near)
    cr.update(f, now)
    now += 0.05
check(any(t in ("Car left.", "Car right.") for t in v.out), f"a car alongside is called ({[t for t in v.out if 'Car' in t]})")

# --- timed or laps, and the finish -------------------------------------------------------------------------------------
class Drive:
    """One reader fed frame after frame, with its own clock."""

    def __init__(self):
        self.rd, self.t = sc.ACEvoReader(), 100.0
        self.rd._clock = lambda: self.t

    def step(self, dt=0.5, **k):
        self.t += dt
        self.rd.m = blocks(**k)
        return self.rd.read()


d = Drive()
f = d.step(total_lap=20, left_ms=0)
check(f.race_laps == 20 and f.time_left is None and not f.race_over, "a lap count and no clock: a race by laps, at once")
f = d.step(total_lap=20, left_ms=-1, laps=20)
check(f.race_over, "a race by laps is over when the laps are done")

d = Drive()
f = d.step(total_lap=0, left_ms=900_000)
check(f.race_laps == 0 and f.time_left == 900.0, "a clock and no lap count: a timed race, at once")

# the game fills in both: the clock decides
d = Drive()
f = d.step(total_lap=12, left_ms=900_000)
check(f.race_laps == 0 and f.time_left is None, "both filled in: nothing is claimed until the clock has been watched")
f = d.step(total_lap=12, left_ms=899_500)
f = d.step(total_lap=12, left_ms=898_400)
check(f.race_laps == 0 and abs(f.time_left - 898.4) < 1e-6, "both filled in and the clock counts down: a timed race")
f = d.step(total_lap=12, left_ms=500_000, laps=12)
check(not f.race_over and f.race_laps == 0, "a lap count left in a timed race never ends the race early")

d = Drive()
for _ in range(8):
    f = d.step(total_lap=12, left_ms=900_000)
check(f.race_laps == 12 and f.time_left is None, "both filled in and the clock stands still while racing: a race by laps")
d = Drive()
for _ in range(20):
    f = d.step(total_lap=12, left_ms=900_000, speed=0.0, laps=0)
check(f.race_laps == 0 and f.time_left is None, "on the grid with a still clock nothing is decided yet")
for i in range(6):
    f = d.step(total_lap=12, left_ms=900_000 - 500 * (i + 1), laps=0)
check(f.race_laps == 0 and f.time_left is not None, "and when the clock starts with the race it is a timed race")

# a timed race to the end: clock at zero (and below), chequered flag, finish at the next line crossing
d = Drive()
f = d.step(total_lap=0, left_ms=60_000, laps=7)
f = d.step(dt=59.8, total_lap=0, left_ms=200, laps=7)
f = d.step(total_lap=0, left_ms=0, laps=7)
check(f.time_left is None and f.race_laps == 0 and not f.race_over, "the clock at zero: still a timed race, not over")
f = d.step(total_lap=0, left_ms=-4000, laps=7)
check(f.time_left is None and f.race_laps == 0 and not f.race_over, "a clock below zero is still a timed race")
f = d.step(total_lap=0, left_ms=-9000, laps=8)
check(not f.race_over, "crossing the line after zero with no flag out (the leader is still behind): one more lap")
f = d.step(total_lap=0, left_ms=-9500, laps=8, flag=8)
check(not f.race_over, "the chequered flag is out, but this lap still has to be finished")
f = d.step(total_lap=0, left_ms=-20000, laps=9, flag=8)
check(f.race_over, "the race is over at the line")

# no flag ever shown: the leader is done at the first crossing after zero, anyone else at the second
d = Drive()
d.step(total_lap=0, left_ms=400, laps=7, pos=1)
d.step(total_lap=0, left_ms=-1, laps=7, pos=1)
check(d.step(total_lap=0, left_ms=-1, laps=8, pos=1).race_over, "with no flag the leader finishes at the first crossing")
d = Drive()
d.step(total_lap=0, left_ms=400, laps=7)
d.step(total_lap=0, left_ms=-1, laps=7)
check(not d.step(total_lap=0, left_ms=-1, laps=8).race_over and d.step(total_lap=0, left_ms=-1, laps=9).race_over,
      "with no flag anyone else finishes at the second crossing")

# a race left on its first lap doesn't decide the next one
d = Drive()
d.step(total_lap=0, left_ms=1_200_000, laps=0)
d.step(total_lap=0, left_ms=1_195_000, laps=0)
f = d.step(total_lap=10, left_ms=0, laps=0)
check(f.race_laps == 10 and f.time_left is None, "a timed race left on lap 1, then a 10-lap race: it reads as 10 laps")
f = d.step(total_lap=10, left_ms=0, laps=1)
check(not f.race_over, "and it doesn't end after one lap")
d = Drive()
for _ in range(8):
    d.step(total_lap=10, left_ms=600_000, laps=0)
f = d.step(total_lap=8, left_ms=1_800_000, laps=0)
f = d.step(total_lap=8, left_ms=1_798_000, laps=0)
check(f.race_laps == 0 and f.time_left == 1798.0, "a lap race left on lap 1, then a timed race: it reads as timed")
d = Drive()
d.step(total_lap=0, left_ms=1_200_000, laps=0)
d.rd.m = blocks(total_lap=0, left_ms=1_200_000)
g = bytearray(d.rd.m[1]); struct.pack_into("<i", g, 4, 0); d.rd.m = (d.rd.m[0], bytes(g), d.rd.m[2])
check(d.rd.read() is None and d.rd._timed is None, "back in the menus the race format is forgotten")

# the flag appears as the leader takes the line: over at once
d = Drive()
d.step(total_lap=0, left_ms=5000, laps=7, pos=1)
d.step(total_lap=0, left_ms=0, laps=8, pos=1)
f = d.step(dt=0.1, total_lap=0, left_ms=-100, laps=8, pos=1, gflag=8)
check(f.race_over, "the leader, shown the flag on crossing the line, has finished")

# a restart and a new session start clean
d = Drive()
d.step(total_lap=0, left_ms=60_000, laps=7)
d.step(total_lap=0, left_ms=-1, laps=7, flag=8)
f = d.step(total_lap=10, left_ms=0, laps=0)
check(not f.race_over and f.race_laps == 10, "after a restart the old flag and the old format are forgotten")
d.step(session=0)
f = d.step(total_lap=0, left_ms=300_000, laps=0)
check(f.time_left == 300.0 and f.race_laps == 0, "a new race after practice is judged afresh")

done()
