"""Bugs found going through the whole app after 6.38: coaching over whole simulated laps, rFactor 2's braking tones and
the voice with no internet. The race crew, setup and voice command ones are in test_debug_round_638.py."""
import contextlib
import io
import json
import math
import os
import re
import struct
import sys
import time
import types

from _common import REPO, check, done, headless_coach, load

sc = load()
quiet = io.StringIO()


class Drive:
    """Laps of the test track driven through Coach.update, with a tyre / brake model if asked."""

    def __init__(self, cfg=None, game="AMS2", refs=None):
        self.cfg, self.voice, self.coach = headless_coach(sc)
        self.cfg.update(driver_name="Sam", engineer_on=False, strategist_on=False, spotter_on=False, talk_level=1, crew_chatter="off",
                        shared_refs=False, starter_laps=False, coach_personality="bentley")
        self.cfg.update(cfg or {})
        if refs:
            self.coach.store = refs
        self.said, self.now = [], 1000.0
        say = self.voice.say
        self.voice.say = lambda text, now, kind="info", *a, **k: (self.said.append(text), say(text, now, kind, *a, **k))[1]
        self.sim, self.id = sc.SimReader(laps=10**6), (game, "Test Ring", "Test GT3")
        self.T, self.B, self.fuel, self.mod = [95.0] * 4, [450.0] * 4, 90.0, None
        self.err = lambda lap: [(0.001, 0, 0.001)] * 5
        self.start("practice")

    def start(self, session, pct=0.0):
        self.session, self.laps, self.last, self.cur, self.pct = session, 0, 0.0, 0.0, pct

    def go(self, laps, tyre=None, **fk):
        dt, end = 1 / 60, self.laps + laps
        self.sim.err = self.err(self.laps)
        while self.laps < end:
            v, b, th, st = self.sim.state(self.pct)
            if self.mod:
                v, b, th, st = self.mod(v, b, th, st)
            self.pct += v / 3.6 * dt / 4000.0
            self.cur, self.now, self.fuel = self.cur + dt, self.now + dt, self.fuel - 0.0002
            if self.pct >= 1:
                self.pct, self.laps, self.last, self.cur = self.pct - 1, self.laps + 1, self.cur, 0.0
                self.sim.err = self.err(self.laps)
            if tyre:
                tyre(self)
            f = sc.Frame(*self.id, self.laps, self.pct, v, th, b, st, 4, 7000, self.cur, self.last, False, False, self.fuel, 4000.0,
                         list(self.T), 8000.0, [v] * 4, None, session=self.session, position=2, cars=16, brake_temps=list(self.B))
            for a, x in fk.items():
                setattr(f, a, x)
            self.coach.update(f, self.now)


with contextlib.redirect_stdout(quiet):
    # a first lap driven slowly, as new drivers are told to
    d = Drive()
    d.mod = lambda v, b, th, st: (v * 0.62, b * 0.4, min(th, 0.7), st) if d.laps == 0 else (v, b, th, st)
    d.go(4)
    mapped, want = len(d.coach.corners), len(sc.find_corners(d.coach.ref))
    # the same map in a file saved by 6.38
    bad = [(178, 939, 1999)]
    refs = d.coach.store if hasattr(d.coach, "store") else None
    path = d.coach._path()
    d.coach.save()
    for _ in range(100):
        if os.path.exists(path):
            break
        time.sleep(0.05)
    time.sleep(0.2)
    saved = json.load(open(path, encoding="utf-8"))
    saved["corners"], saved["best_corner"] = bad, {"0": sc.corner_metrics(saved["ref"], bad[0])}
    json.dump(saved, open(path, "w", encoding="utf-8"))
    loaded = d.coach.load()
    for _ in range(50):
        if len(json.load(open(path, encoding="utf-8"))["corners"]) == want:
            break
        time.sleep(0.05)
    kept = len(json.load(open(path, encoding="utf-8"))["corners"])
check(want >= 4 and mapped == want, f"a slow first lap: the corners are mapped again from the first proper one ({mapped} of {want})")
check(loaded and len(d.coach.corners) == want, f"...and a map saved from a slow lap is put right when it's loaded ({len(d.coach.corners)})")
check(kept == want, f"...and saved, so it is done once ({kept})")

with contextlib.redirect_stdout(quiet):
    # a drill started while the map still came from laps cruised home after turn 3
    d = Drive()
    d.mod = lambda v, b, th, st: (v * 0.8, 0.0, min(th, 0.7), st) if d.laps < 2 and d.pct > 0.45 else (v, b, th, st)
    d.go(1)
    first = [tuple(c) for c in d.coach.corners]
    d.coach.start_drill(2, 4)
    d.go(4)
    now = [tuple(c) for c in d.coach.corners]
    n = len(d.said)
    d.err = lambda lap: [(0.001, 0, 0.001)] * 2 + [(0.012, 8, 0.006)] + [(0.001, 0, 0.001)] * 2
    d.go(2)
drill = [t for t in d.said if t.startswith("Drill lap") or " Drill lap" in t]
wild = [t for t in drill if any(int(x) > 3 for x in re.findall(r"(\d+) seconds? (?:off|down|slower)", t))]
check(first != now and drill and not wild, f"a drill goes on over the new corner map, measured on the new corner: {len(first)} -> {len(now)} corners, {len(drill)} calls")


def launch(vfun, secs, thr=lambda t: 1.0, start=0.985):
    """A standing start in a race: vfun(t) -> (km/h, position). What was said from the grid on."""
    with contextlib.redirect_stdout(quiet):
        d = Drive(game="AMS2")
        d.go(2)
        d.start("race")
        n, t, dist = len(d.said), 0.0, 0.0
        while t < secs:
            t, d.now = t + 1 / 60, d.now + 1 / 60
            v, pos = vfun(t)
            dist += v / 3.6 / 60 / 4000.0
            d.coach.update(sc.Frame(*d.id, 0, (start + dist) % 1.0, v, thr(t) if v else 0.0, 0.0, 0.0, 2, 5000, max(0.0, t - 10), 0.0, False, False,
                                    60, 4000.0, None, 8000, None, None, session="race", position=pos, cars=20, race_laps=15), d.now)
    return [x for x in d.said[n:] if "Start review" in x]


got = launch(lambda t: (0.0 if t < 10 else min(75.0, (t - 10) * 12), 9 if t < 14 else 6), 60)
check(len(got) == 1 and "ogged" not in got[0], f"a kart that tops out at 75 km/h gets its start review: {got}")
got = launch(lambda t: (0.0 if t < 40 else min(110.0, (t - 40) * 12), 9), 120, thr=lambda t: 1.0 if t < 42.5 else 0.45)
check(not got, f"driving off for a formation lap isn't a start: {got}")

nested = []
for n in sorted(os.listdir(os.path.join(REPO, "references"))):
    if n.endswith(".json") and "__" in n:
        cs = sc.find_corners(json.load(open(os.path.join(REPO, "references", n), encoding="utf-8"))["ref"])
        nested += [n for a, b in zip(cs, cs[1:]) if a[2] > b[0]]
check(not nested, f"no corner runs into the next one in the library laps: {nested}")


def heat(which):
    def model(d):
        dt = 1 / 60
        if which == "tyre":
            d.T[0] += (d.gain * dt if 0.44 <= d.pct < 0.51 else 0.0)
            d.T[0] += (96.0 - d.T[0]) * 0.25 * dt
        else:
            for w in (0, 1):
                d.B[w] += (d.gain * dt if 0.44 <= d.pct < 0.48 else 0.0)
                d.B[w] += (450 - d.B[w]) * 0.2 * dt
    return model


for which, lo, hi in (("tyre", 4.0, 9.0), ("brake", 250.0, 330.0)):
    with contextlib.redirect_stdout(quiet):
        d = Drive(game="ACC")
        d.gain = 0.0
        d.go(7, tyre=heat(which))
        d.gain = lo
        d.go(5, tyre=heat(which))
        d.start("race")
        d.gain, n = hi, len(d.said)
        d.go(5, tyre=heat(which), race_laps=60)
    check(any("overheating" in t or "very hot" in t for t in d.said[n:]), f"{which} heat is called in the race after a long practice")

with contextlib.redirect_stdout(quiet):
    d = Drive()
    d.go(3)
    d.coach.rookie.last_spin = {"lap": 3, "ci": 2, "why": "x", "text": "You lost the rear there."}
    d.start("race")
    slow = [0.0]
    d.mod = lambda v, b, th, st: (v * 0.8, b, th, st) if d.laps == 0 else (v, b, th, st)
    n = len(d.said)
    d.go(1, race_laps=20)
    d.coach.update(d.coach.last_frame, d.now)
lap1 = [t for t in d.said[n:] if "off your best" in t]
check(lap1 and "still coming in" in lap1[0], f"lap 1 of the race after practice has its excuse: {lap1[:1]}")
check(d.coach.rookie.last_spin is None, "a spin in practice isn't the answer in the race")

with contextlib.redirect_stdout(quiet):
    d = Drive(game="iRacing")
    d.start("race", pct=0.985)
    t = v = dist = 0.0
    while t < 110:                                  # stands on the grid, then one lap behind the pace car at 85 km/h
        t += 1 / 60
        d.now += 1 / 60
        v = 0.0 if t < 40 else min(v + 7 / 60, 85.0)
        dist += v / 3.6 / 60 / 4000.0
        d.coach.update(sc.Frame(*d.id, 0, (0.985 + dist) % 1.0, v, 0.35 if v else 0.0, 0.0, 0.0, 2, 5000, max(0.0, t - 40), 0.0, False, False,
                                60, 4000.0, None, 8000, None, None, session="race", position=9, cars=20, race_laps=15), d.now)
check(not [x for x in d.said if "Start review" in x], "the formation lap isn't reviewed as a race start")

with contextlib.redirect_stdout(quiet):
    d = Drive()
    e = {0: (.012, 8, .006), 1: (.012, 8, .006), 2: (.001, 0, .001), 3: (.006, 4, .003)}
    d.err = lambda k: [(0.001, 0, 0.001)] * 2 + [e.get(k, (.006, 4, .003))] + [(0.001, 0, 0.001)] * 2
    d.go(2)
    d.coach.start_drill(2, 3)
    d.go(1)
    n = len(d.said)
    d.go(1)
second = [x for x in d.said[n:] if "Drill lap 2" in x]
check(second and "quicker" not in second[0].split("Drill lap 2")[1], f"a drill lap slower than the one before isn't 'quicker than your best': {second}")

check(sc.benchmark_track("iRacing", "Indianapolis Motor Speedway (Oval)", 4023.0) is None, "an oval isn't measured against the road course")

# after beating a library lap, the best corners are the driver's own
with contextlib.redirect_stdout(quiet):
    d = Drive()
    d.go(2)
    c = d.coach
    lib = {ci: dict(m, seg=m["seg"] - 0.5) for ci, m in c.best_corner.items()}
    c.ref_source, c.best_corner, c.best_time = "library", lib, c.best_time + 0.3
    d.go(1)
mine = {ci: min(h["corners"][ci]["seg"] for h in c.history if ci in h["corners"]) for ci in c.best_corner}
check(c.ref_source == "own" and all(abs(c.best_corner[ci]["seg"] - s) < 1e-6 for ci, s in mine.items()),
      "after beating the library lap 'your best corners' are yours")

# --- rFactor 2: positions come five times a second, the rest fifty ------------------------------------------------
L, COR, DT = 5000.0, [(700, 90), (1700, 140), (2600, 70), (3500, 150), (4400, 110)], 1 / 250


def target(s):
    v = 250 / 3.6
    for a, vm in COR:
        v = min(v, math.sqrt((vm / 3.6) ** 2 + (22.0 * (a - s) if s <= a else 9.0 * (s - a))))
    return v


path, s, v = [], 0.0, target(0)
while s < L:
    nv = target(s)
    a, v = (nv - v) / DT, nv
    path.append((s, v, 1.0 if a > -1 else 0.0, 0.8 if a < -5 else 0.0))
    s += v * DT
LT = len(path) * DT
P = struct.pack_into


def blocks(clock, scored):
    p = path[min(len(path) - 1, int((clock % LT) / DT))]
    q = path[min(len(path) - 1, int((scored % LT) / DT))]
    t = bytearray(1888)
    P("<i", t, 0, 7), P("<d", t, 12, clock), P("<3d", t, 184, 0, 0, -p[1]), P("<i", t, 352, 4), P("<d", t, 356, 7000)
    P("<d", t, 388, p[2]), P("<d", t, 396, p[3]), P("<d", t, 524, 50.0), P("<d", t, 532, 8000.0), P("<d", t, 608, 100.0)
    t[32:36] = b"GT3x"
    for w in range(4):
        b = 848 + w * 260
        P("<3d", t, b + 128, 358.0, 358.0, 358.0), P("<d", t, b + 120, 180.0), P("<d", t, b + 24, 600.0), P("<d", t, b + 40, p[1] / 0.33)
        t[b + 179] = 33
    o = bytearray(560 + 584)
    o[12:21] = b"Test Ring"
    P("<i", o, 76, 1), P("<d", o, 80, scored), P("<d", o, 100, L), P("<i", o, 116, 1), P("<i", o, 96, 2**31 - 1)
    o[120], o[127] = 5, 1
    n = int(scored / LT)
    P("<i", o, 560, 7), P("<h", o, 660, n), P("<d", o, 664, q[0]), P("<d", o, 728, LT if n else -1.0), P("<d", o, 1024, scored % LT)
    o[756], o[759], o[1066] = 1, 1, 2
    return sc._RawBlock(bytes(o)), sc._RawBlock(bytes(12) + struct.pack("<i", 1) + bytes(t))


clk, real_clock = [5000.0], time.monotonic
sc.time = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("__")})
sc.time.monotonic = lambda: clk[0]
with contextlib.redirect_stdout(quiet):
    cfg, voice, coach = headless_coach(sc)
    cfg.update(brake_callouts="all", starter_laps=False, shared_refs=False)
    rd, tones, T = sc.RF2Reader(), [], 0.0
    voice.tone = lambda f, ms: tones.append((int(T / LT), f))
    while T < 5 * LT:
        rd.s, rd.t = blocks(math.floor(T * 50) / 50, math.floor(T * 5) / 5)
        f = rd.read()
        if f is not None:
            coach.update(f, clk[0])
        T += 1 / 60
        clk[0] += 1 / 60
sc.time = time
high = max(f for _n, f in tones)
heard = sum(f == high for n, f in tones if n >= 2)
check(heard == 15, f"rFactor 2: the BRAKE tone sounds at every corner of three laps: {heard} of 15")
true_bp = [next(p[0] for p in path if p[3] > 0 and a - 250 < p[0] < a) for a, _ in COR]
got = [coach.best_corner[ci]["bp"] / sc.BINS * L for ci in sorted(coach.best_corner)]
check(len(got) == 5 and all(abs(a - b) < 6 for a, b in zip(got, true_bp)), f"...and braking points are where the driver brakes: {[round(x) for x in got]}")

# --- the voice with the internet gone ---------------------------------------------------------------------------


class Talk:
    def __init__(self, *a, **k):
        pass

    async def save(self, part):
        import asyncio
        await asyncio.sleep(6)
        raise OSError("Connection timeout")


music = types.SimpleNamespace(**{k: (lambda *a: None) for k in ("set_volume", "load", "play", "stop", "unload")}, get_busy=lambda: False)
sys.modules["edge_tts"] = types.SimpleNamespace(Communicate=Talk)
sys.modules["pygame"] = types.SimpleNamespace(mixer=types.SimpleNamespace(init=lambda **k: None, get_init=lambda: None, quit=lambda: None, music=music))
heard = {}
t0 = time.monotonic()
sapi = types.SimpleNamespace(Speak=lambda t, f: heard.setdefault(t, time.monotonic() - t0) if t else None, WaitUntilDone=lambda ms: True)
v = sc.Voice(sc.load_config(), enabled=True, log=lambda m: None)
v._sapi = sapi
time.sleep(0.3)
for at, text, kind in ((0.5, "Box, box, box this lap.", "urgent"), (1.0, "Car left.", "spot"), (6.5, "Car right.", "spot"), (7.5, "Yellow flag.", "urgent")):
    time.sleep(max(0.0, at - (time.monotonic() - t0)))
    v.say(text, time.monotonic(), kind=kind)
time.sleep(1.0)
late = {t: round(heard.get(t, 99) - at, 1) for t, at in (("Box, box, box this lap.", 0.5), ("Car left.", 1.0), ("Car right.", 6.5), ("Yellow flag.", 7.5))}
check(late["Car left."] < 2.0 and late["Box, box, box this lap."] < 6.0, f"no internet: the Windows voice takes over in time: {late}")
check(late["Car right."] < 0.8 and late["Yellow flag."] < 0.8, "...and after that at once")


class Service:
    """The voice service with the internet there: one voice it doesn't have, and one hiccup."""
    hiccup = 1

    def __init__(self, text, voice, **k):
        self.text, self.voice = text, voice

    async def save(self, part):
        if "Gone" in self.voice or (self.text in sc.SPOT_PHRASES and Service.hiccup):
            Service.hiccup = 0 if self.text in sc.SPOT_PHRASES else Service.hiccup
            raise RuntimeError("No audio was received. Please verify that your parameters are correct.")
        with open(part, "wb") as fh:
            fh.write(b"x" * 10)


sys.modules["edge_tts"] = types.SimpleNamespace(Communicate=Service)
v = sc.Voice(sc.load_config(), enabled=True, log=lambda m: None)
v._sapi = types.SimpleNamespace(Speak=lambda t, f: None, WaitUntilDone=lambda ms: True)
used = []
v.events = lambda **k: used.append((k["rc_voice"][3], k["rc_voice"][0])) if "rc_voice" in k else None
time.sleep(0.3)
for text, who in (("Box this lap.", "en-GB-GoneNeural"), ("Turn three, brake later.", None)):
    v.say(text, time.monotonic(), "urgent", voice=who)
    time.sleep(0.8)
used = dict(used)
check("Microsoft" in used.get("Box this lap.", "") and "Microsoft" in used.get("Turn three, brake later.", ""),
      f"one voice the service doesn't have: another online voice says that line, not the Windows one: {used}")
for p in sc.SPOT_PHRASES:
    v.prefetch(p)
time.sleep(1.0)
ready = sum(bool(v._is_cached(p)) for p in sc.SPOT_PHRASES)
check(ready >= len(sc.SPOT_PHRASES) - 1, f"one hiccup doesn't stop the spotter's calls being fetched ahead: {ready} of {len(sc.SPOT_PHRASES)}")

done()
