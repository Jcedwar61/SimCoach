"""Found by the third review of the whole app: laps SimCoach joined part way round, formation laps, flashbacks, and
answers and setup rows the second round's fixes had got wrong."""
import contextlib
import copy
import io
import json
import os
import random
import re
import struct
import tempfile
import threading
import types
import time as _time

from _common import check, done, headless_coach, load

sc = load()
clock = [1000.0]
sc.time = types.SimpleNamespace(**{k: getattr(_time, k) for k in dir(_time) if not k.startswith("__")})
sc.time.monotonic = lambda: clock[0]


class Run:
    """A lap after lap drive of the test track, frame by frame."""
    def __init__(self, session="practice", store=None, **k):
        cfg = sc.load_config()
        cfg.update(driver_name="Jo", shared_refs=False, crew_chatter="off", starter_laps=False)
        with contextlib.redirect_stdout(io.StringIO()):
            self.cfg, self.voice, self.c = headless_coach(sc, cfg)
        self.voice.log = self.c.log = lambda *a: None
        self.c.crew = None
        self.c.store_dir = store or tempfile.mkdtemp()
        self.said, self.tones = [], []
        say = self.voice.say
        self.voice.say = lambda text, now, *a, **kw: (self.said.append(text), say(text, now, *a, **kw))[1]
        self.voice.tone = lambda f, ms: self.tones.append((clock[0], f))
        self.r = sc.SimReader(laps=10 ** 6)
        self.kw = dict(session=session, fuel_cap=110.0, position=5, cars=20, **k)
        self.done, self.pct, self.cur, self.last = 0, 0.0, 0.0, 0.0
        self.count, self.scale, self.thr, self.lastf = True, 1.0, 1.0, None

    def step(self, speed=None):
        v, b, th, st = self.r.state(self.pct)
        v = v * self.scale if speed is None else speed
        self.pct += v / 3.6 / 60 / 4000.0
        self.cur += 1 / 60
        clock[0] += 1 / 60
        if self.pct >= 1.0:
            self.pct -= 1.0
            if self.count:
                self.last, self.done = self.cur, self.done + 1
            self.r.done += 1
            self.r.new_errors()
            self.cur = 0.0
        self.c.update(sc.Frame("ACC", "Test Ring", "Ferrari 296 GT3", self.done, self.pct, v, min(th, self.thr), b, st, 4, 7000, self.cur,
                               self.last if self.lastf is None else self.lastf, False, False, fuel=60.0, track_len=4000.0, max_rpm=8000.0, **self.kw), clock[0])

    def until(self, lap, pct=0.02):
        while (self.done, self.pct) < (lap, pct):
            self.step()
        return self

    def join(self, at):
        q, t = sc.SimReader(laps=10 ** 6), 0.0
        while self.pct < at:
            self.pct += q.state(self.pct)[0] / 3.6 / 60 / 4000
            t += 1 / 60
        self.cur = t
        return self


def saved(d):
    _time.sleep(0.5)
    p = next(os.path.join(d, n) for n in os.listdir(d) if n.endswith("GT3.json"))
    return p, json.load(open(p, encoding="utf-8"))


# --- 1. a lap joined part way round says nothing about the corners before that ----------------------------------------
r = Run().until(4, 0.05)
path, good = saved(r.c.store_dir)
t1 = good["best_corner"]["0"]["seg"]
for at in (0.05, 0.12, 0.19):
    d = tempfile.mkdtemp()
    json.dump(good, open(os.path.join(d, os.path.basename(path)), "w", encoding="utf-8"))
    q = Run(store=d).join(at).until(2, 0.05)
    check(q.c.best_corner[0]["seg"] > 0.95 * t1, f"joined at {at:.0%}: Turn 1's best is still a real one ({q.c.best_corner[0]['seg']:.2f} s, was {t1:.2f})")
q = Run().join(0.15).until(1, 0.05)
check(q.c.ref is None and any("Didn't see that whole lap" in x for x in q.said), "no reference is made from such a lap, and it says so")
q.until(2, 0.05)
check(q.c.ref is not None and len(q.c.corners) == 5 and all(b["seg"] == b["seg"] for b in q.c.best_corner.values()), "...the next one is")
r = Run().until(2, 0.445)
best = r.c.best_corner[2]["seg"]
up, r.c.update = r.c.update, lambda f, now: None
t = clock[0]
while clock[0] - t < 2.0:
    r.step()
r.c.update = up
r.until(3, 0.05)
check(r.c.best_corner[2]["seg"] == best and r.c.history[-1]["corners"][2]["seg"] != r.c.history[-1]["corners"][2]["seg"],
      "two seconds of data missing in Turn 3: no time for it that lap")

# a file an older version damaged is put right when it's read
bad = copy.deepcopy(good)
bad["best_corner"]["0"]["seg"] = 0.4 * t1
d = tempfile.mkdtemp()
json.dump(bad, open(os.path.join(d, os.path.basename(path)), "w", encoding="utf-8"))
q = Run(store=d)
q.step()
check(abs(q.c.best_corner[0]["seg"] - t1) < 0.25 * t1, f"a saved Turn 1 no lap can beat is measured again: {q.c.best_corner[0]['seg']:.2f} s")
check(sc.ref_damage(good) == (False, []) and sc.ref_damage(bad)[1] == [0], "...and a good file is left alone")
half = copy.deepcopy(good)
half["ref"]["t"][:300] = [half["ref"]["t"][300]] * 300
check(sc.ref_damage(half)[0] and sc.library_submission_problem(dict(half), sc.library_file_name(half["key"])) is not None,
      "a lap whose start is missing isn't taken into the library")
d = tempfile.mkdtemp()
json.dump(half, open(os.path.join(d, os.path.basename(path)), "w", encoding="utf-8"))
q = Run(store=d)
q.step()
check(q.c.ref_provisional, "...and the next clean lap replaces it")

# --- 2. a formation lap is not a lap time -------------------------------------------------------------------------------
for lastf in (None, 2147483.647):
    r = Run().until(2)
    n = len(r.said)
    r.kw.update(session="race", race_laps=10)
    r.done, r.pct, r.cur, r.count, r.lastf, r.last = 0, 0.985, 0.0, False, lastf, 0.0
    for _ in range(600):
        r.step(speed=0.0)
    r.scale, r.thr, crossed, prev = 0.5, 0.4, 0, r.pct
    while crossed < 2:
        r.step()
        crossed += r.pct < prev - 0.5
        prev = r.pct
    check(not any("lost." in x for x in r.said[n:]), f"no criticism of a formation lap: {r.said[n:]}")
    r.scale, r.thr, r.count, r.cur = 1.0, 1.0, True, 0.0
    r.until(1, 0.05)
    r.lastf = None
    r.until(2, 0.05)
    times = [h["time"] for h in r.c.history if not h.get("partial")]
    check(times and max(times) < 90.0 and len(times) == 2, f"only the racing laps are timed (last lap {lastf}): {times}")

# pedals that never read more than 80 %: still racing
r = Run(session="race", race_laps=10)
r.thr = 0.8
r.count = False
r.until(0, 0.9)
check(not r.c.lap.gently_driven(), "a throttle that stops at 80 % isn't a formation lap")

# a point-to-point track timed from 3.5 % to 94 % of the sim's own distance: the lap clock says it was seen whole
for lo, hi in ((0.035, 0.999), (0.02, 0.94)):
    r = Run()
    for n in range(2):
        r.pct, r.cur = lo, 0.0
        while r.pct < hi:
            r.step()
        r.last, r.done = r.cur, r.done + 1
    r.pct, r.cur = lo, 0.0
    r.step()
    check(r.c.ref is not None and len([h for h in r.c.history if not h.get("partial")]) == 2, f"timed from {lo:.1%} to {hi:.1%}: both laps count")

# a standing start on a long hill timed from 3.5 %: the clock runs before the car moves
def hill(reaction, metres):
    r = Run()
    r.kw["session"] = "practice"
    for n in range(2):
        pct, v, t = 0.035, 0.0, 0.0
        while pct < 0.999:
            t += 1 / 60
            clock[0] += 1 / 60
            v = min(v + 6.0 / 60, 45.0) if t > reaction else 0.0
            pct += v / 60 / metres
            r.c.update(sc.Frame("AC", "Hill", "Car", n, min(pct, 0.9995), v * 3.6, 1.0, 0.0, 0.0, 4, 7000, t, r.last, False, False, fuel=60.0,
                                track_len=float(metres), max_rpm=8000.0, **r.kw), clock[0])
        r.last = t
    clock[0] += 1 / 60
    r.c.update(sc.Frame("AC", "Hill", "Car", 2, 0.035, 0.0, 1.0, 0.0, 0.0, 1, 7000, 0.0, r.last, False, False, fuel=60.0,
                        track_len=float(metres), max_rpm=8000.0, **r.kw), clock[0])
    return [h for h in r.c.history if not h.get("partial")]


check(len(hill(1.0, 10000)) == 2, "a standing start on a 10 km hill counts")

# the end of a lap never seen: no lap time from it, whatever the lap counter says
for cut in (0.83, 0.90, 0.94):
    r = Run()
    r.until(2)
    best = r.c.best_time
    r.until(2, cut)
    r.pct, r.cur, r.done = 0.01, 0.0, r.done + 1            # back to the pits, and the sim counts the lap
    r.until(4)
    check(r.c.best_time >= best - 0.6 and r.c.best_time > 60 and sum(bool(h.get("partial")) for h in r.c.history) == 1,
          f"a lap that ends at {cut:.0%} is no best lap: {best} -> {r.c.best_time}")

# --- 3. the braking tones over the line, 4. a flashback, 5. leaving a race -----------------------------------------------
r = Run()
r.r.CORNERS = [(0.046, 90), (0.30, 140), (0.47, 70), (0.66, 160), (0.85, 110)]
r.r.new_errors = lambda: setattr(r.r, "err", [(0.0, 0, 0.0)] * 5)
r.r.new_errors()
r.cfg["brake_callouts"] = "all"
r.until(3, 0.2)
near = [f for t, f in r.tones if t > clock[0] - 20.0]
check(near == [760, 760, 1250], f"a braking point just after the line: three tones, no more ({near})")

r = Run(session="race", race_laps=10).until(1, 0.08)
sid = r.c.session_id
r.done, r.pct, r.cur, r.last = 0, 0.95, r.last - 2.8, 0.0
r.step()
r.until(1, 0.05)
check(r.c.session_id == sid and r.c.history, "a flashback over the line isn't a new race")
r.done, r.pct, r.cur, r.last = 0, 0.985, 0.0, 0.0
r.until(0, 0.99)
check(r.c.session_id != sid, "...a restart is")
r = Run(session="race", race_laps=10).until(2, 0.3)
sid = r.c.session_id
r.kw.update(session="practice", race_laps=0)
r.done, r.pct, r.cur, r.last = 0, 0.02, 1.0, 0.0
r.until(0, 0.1)
check(r.c.session_id != sid and not r.c.history, "a race that's left, then practice: another session")

# --- 6. what the second round's answers got wrong ------------------------------------------------------------------------
F = lambda **k: sc.Frame(**{**dict(game="LMU", track="Spa", car="Ferrari 296 GT3", laps_done=4, pct=0.4, speed=180.0, throttle=1.0, brake=0.0,
                                  steer=0.0, gear=4, rpm=7000.0, cur_time=50.0, last_time=139.0, in_pit=False, off_track=False, fuel=40.0,
                                  track_len=7004.0, session="race", position=5, cars=20, fuel_cap=110.0), **k})


def talk(f, hist=(141.0, 139.5, 140.2), fuel=(3.0, 3.0)):
    conf = sc.load_config()
    conf.update(driver_name="Jo", shared_refs=False, crew_chatter="off", openai_api_key="")
    with contextlib.redirect_stdout(io.StringIO()):
        conf, voice, c = headless_coach(sc, conf)
        conv = sc.Conversation(conf, c, voice, sc.NullOverlay())
        c.update(f, 1000.0)
    c.last_frame = f
    c.crew.fuel_laps = list(fuel)
    c.history = [{"time": t, "corners": {}, "fuel": 3.0} for t in hist]
    c.own_best = lambda: 139.5
    return conv, c, conf


conv, c, conf = talk(F(race_laps=12, penalty_s=5, track_limits=2, rain=0.0))
for q in ("don't let me miss the pit window", "don't forget the pit stop", "i don't know when to pit", "i won't make the pit window"):
    check("staying out" not in (conv.local(q) or ""), f"{q!r} isn't an order to stay out")
for q in ("don't pit", "stay out", "i'm not pitting yet", "we're not going to box this lap"):
    check(conv.local(q) == "Copy, staying out.", f"{q!r} is")
for q in ("what's my best lap in this session", "what's my best lap on this track", "what's my best lap in the race"):
    check("2 19.5" in (conv.local(q) or ""), f"{q!r}: {conv.local(q)!r}")
for q in ("what was my tyre temperature two laps ago", "what was the gap two laps ago", "what was wrong with my first lap", "what was the leader's lap time two laps ago"):
    check("That lap was" not in (conv.local(q) or ""), f"{q!r} isn't a lap time")
for q in ("does tc help in the rain", "is it safe to push in the rain", "when do i serve my penalty", "how many laps have i done on these tyres",
          "what's my position in class", "what position am i starting from", "i never use the brake markers here"):
    check(conv.local(q) is None, f"{q!r} goes to the engineer: {conv.local(q)!r}")
check("add about 20" in conv.local("how much fuel should i add for 20 laps"), "fuel to add: what's in the tank counts")
check(conv.local("never mind turn off the brake tones") == "Copy, braking tones off." and "split deltas on" in conv.local("let me hear the split deltas"), "orders heard")
for now_, ten, half_, later, words in ((0.4, 0.4, 0.4, 0.4, "No change"), (0.4, 0.4, 0.4, 0.0, "ease off later on"), (0.5, 0.5, 0.5, 1.0, "heavier later on"), (0.1, 0.1, 0.1, None, "No change"), (0.0, 0.1, 0.1, None, "Light rain is possible"),
                                       (1.0, 0.3, 0.3, None, "ease off"), (0.3, 0.8, 0.8, None, "heavier"), (0.0, 0.0, 0.0, 0.0, "No rain")):
    a = talk(F(rain=now_, precip=now_, rain_in_10=ten, rain_in_30=half_, rain_later=later))[0].local("will the rain stop")
    check(words in a, f"rain {now_}, then {ten} / {half_} / {later}: {a!r}")

# --- 7. setup rows: the new value, or a note ------------------------------------------------------------------------------
P = lambda a, s, ch: [(x["key"], x["op"], x["val"]) if x["key"] != "custom" else "note" for x in sc.SetupApplier.parse_items(a, s, ch)]
for s, ch, want in (("Brake bias", "Decrease from 56% to 55%", 55.0), ("Brake bias", "Shift forward from 55% to 56%", 56.0), ("Brake bias", "76 -> 74", 74.0),
                    ("Brake bias", "56/44 -> 55/45", 55.0), ("Brake bias", "38 -> 40", 40.0), ("Brake force distribution", "56 -> 55", 55.0)):
    check(P("Brakes", s, ch) == [("brake_bias_pct", "set", want)], f"{s} {ch!r}: {P('Brakes', s, ch)}")
check(P("Brakes", "Brake bias", "44% rear -> 45% rear") == [("brake_bias_pct", "set", 55.0)] and P("Differential", "Torque bias", "44 -> 45") == ["note"],
      "the rear's share, and a differential's bias")
for ch, want in (("49.5% -> 48.5% for more rear bias and rotation", 48.5), ("48% -> 47%, shifts it to the rear to help turn-in", 47.0),
                 ("Shift to the rear 49.5 -> 49", 49.0), ("50.5 -> 49.5, rear brakes are cold", 49.5), ("49/51 -> 48/52 (front/rear)", 48.0),
                 ("49.0 -> 49.8 to stop the rear locking", 49.8), ("56F/44R -> 55F/45R", 55.0), ("Rear 44 -> 45", 55.0), ("44 -> 45 (rear)", 55.0),
                 ("45% rear", 55.0), ("Set to 45% rear", 55.0), ("56% front -> 55% front", 55.0)):
    check(P("Brakes", "Brake bias", ch) == [("brake_bias_pct", "set", want)], f"Brake bias {ch!r}: {P('Brakes', 'Brake bias', ch)}")
check(P("Brakes", "Rear brake bias", "44 -> 45") in (["note"], [("brake_bias_pct", "set", 55.0)])
      and P("Brakes", "Brake torque distribution", "56 -> 55") == [("brake_bias_pct", "set", 55.0)] and P("Drivetrain", "AWD bias", "44 -> 45") == ["note"],
      "other names for it")
for s, ch, want in (("Rear ARB", "Decrease from 6 to 4 clicks", -2), ("Rear ARB", "-2 clicks (5 -> 3)", -2), ("Rear ARB", "Reduce by 2, 5 -> 3", -2),
                    ("Rear ARB", "Go softer, 5 -> 3", -2), ("Rear dampers", "Low-speed compression: 8 -> 6 clicks", -2), ("Rear dampers", "High-speed rebound 10 -> 8", -2),
                    ("Rear ARB", "Soften a click, tyre temps 95 -> 90", -1)):
    got = P("Suspension", s, ch)
    check(len(got) == 1 and got[0][1:] == ("delta", want), f"{s} {ch!r}: {got}")
check(P("Suspension", "Rear ARB", "1 step softer (5 -> 3)") == ["note"], "a row that says two different things is a note")
check(all(P("Electronics", s, ch) in (["note"], [(s.lower(), "set", 4)]) for s in ("TC", "ABS") for ch in ("Decrease 5 -> 4", "Turn down 5 -> 4")), "TC and ABS don't go to 0")
check(P("Fuel", "Fuel (no stop)", "20 laps x 2.9 L = 58 L + 4 L margin = 62 L") == [("fuel_load", "set", 62.0)]
      and P("Fuel", "Fuel load", "2.9 L per lap x 20 laps = 58 L") == [("fuel_load", "set", 58.0)], "a fuel sum: its result")

# --- 8. a car whose name is a team entry: the class the sim gives ---------------------------------------------------------
car = "AF Corse 2024 #21:LM"
sc.note_class("LMU", "IDEC Sport 2025 #28:LM", "LMP2")
check(sc.class_gap("LMU", "IDEC Sport 2025 #28:LM", "Ferrari 499P Hypercar")[0] == -1 and sc.real_class("LMU", "IDEC Sport 2025 #28:LM") == "lmp2",
      "...an LMP2 isn't a Hypercar")
sc.note_class("LMU", "Duqueine Team 2025 #30:ELMS", "LMP2_ELMS")
check(sc.real_class("LMU", "Duqueine Team 2025 #30:ELMS") == "lmp2", "...and the sim's class beats a team's name")
for cls, want in (("LMGT3", "gt3"), ("GT3", "gt3"), ("Hyper", "proto"), ("LMP2", "proto"), ("GTE", "gte")):
    sc.note_class("LMU", car, cls)
    check(sc.known_class("LMU", car) is not None and sc.car_class("LMU", car) == want, f"{cls}: {sc.car_class('LMU', car)}")
S = talk(F(rain=0.9))[1].crew
S.strat["on_wets"] = True
S._new_race(F(laps_done=0, rain=0.0))
check(not S.strat["on_wets"], "the next race doesn't start on the last one's wet tyres")

# original AC's rain, from Custom Shaders Patch: the same weather now and next is no change, however hard it rains
for kind, rain in ((2, 0.5), (7, 0.8), (1, 0.3), (7, 0.45), (2, 0.4)):
    rd = sc.ACReader()
    for seq in (2, 4):
        raw = bytearray(64)
        struct.pack_into("<4i4f", raw, 0, 1, seq, kind, kind, 0.0, rain, 0.5, 0.2)
        rd.cspw = bytes(raw)
        f = F(rain=0.0)
        clock[0] += 1.0
        rd._csp_weather(f)
    check(abs(f.rain_in_10 - rain) < 0.01 and abs(f.rain_in_30 - rain) < 0.01, f"steady rain, type {kind} at {rain}: {f.rain_in_10}, {f.rain_in_30}")
    a = talk(f)[0].local("will the rain stop")
    check(a and "No change" in a, f"...and says so: {a!r}")

# ...and rain on its way out or getting worse: as it is now until the change is due
def csp(cur, nxt, rain, blend, seconds=30):
    rd = sc.ACReader()
    for n in range(seconds):
        raw = bytearray(64)
        struct.pack_into("<4i4f", raw, 0, 1, 2 * n + 2, cur, nxt, blend * n, rain, 0.5, 0.2)
        rd.cspw = bytes(raw)
        f = F(rain=0.0)
        clock[0] += 1.0
        rd._csp_weather(f)
    return f, talk(f)[0].local("will the rain stop")


for args, ten, words in (((2, 15, 0.4, 0.0), 0.4, "ease off later on"), ((2, 15, 0.4, 0.01), 0.0, "ease off in the next ten minutes"),
                         ((2, 15, 0.4, 0.0007), 0.4, "ease off within half an hour"), ((2, 1, 0.5, 0.0), 0.5, "ease off later on"),
                         ((2, 8, 0.5, 0.0), 0.5, "heavier later on"), ((2, 8, 0.5, 0.01), 1.0, "heavier in the next ten minutes")):
    f, a = csp(*args)
    check(abs(f.rain_in_10 - ten) < 0.01 and a and words in a, f"{args}: {f.rain_in_10:.2f}, {a!r}")
# the last stretch of a change for the worse: it isn't easing off
for target, now_, blend in ((8, 0.9, 0.95), (2, 0.35, 0.9)):
    rd = sc.ACReader()
    for n in range(30):
        raw = bytearray(64)
        struct.pack_into("<4i4f", raw, 0, 1, 2 * n + 2, 1, target, blend + 0.001 * n, now_, 0.5, 0.2)
        rd.cspw = bytes(raw)
        f = F(rain=0.0)
        clock[0] += 1.0
        rd._csp_weather(f)
    a = talk(f)[0].local("will the rain stop")
    check(a and "ease off" not in a, f"nearly at its worst: {f.rain:.2f} now, {f.rain_later:.2f} later: {a!r}")

# --- 9. goals between sessions, tyres after a stop, prepared lines ----------------------------------------------------------
def goal_session(store, laps, slow=1.0585):
    r = Run(store=store)
    r.r.new_errors = lambda: setattr(r.r, "err", [(0.0, 0, 0.0)] * 5)
    r.r.new_errors()
    base = r.r.state

    def state(p):
        v, b, th, st = base(p)
        return (v * (2 - slow) if r.done >= 1 and 0.42 < p < 0.50 else v), b, th, st
    r.r.state = state
    r.until(laps, 0.05)
    r.c.end_session()
    _time.sleep(0.3)
    return r


d = tempfile.mkdtemp()
first = goal_session(d, 6)
goals = first.c.past_sessions()[-1]["goals"]
check(bool(goals) and all(len(g["win"]) == 2 for g in goals), "a session sets goals")
short = goal_session(d, 2)
check(short.c.past_sessions()[-1]["goals"] is None, "a session too short to judge records nothing about them")
kept = sc.carry_goals(short.c.past_sessions(), first.c.corners)
check([g["ci"] for g in kept] == [g["ci"] for g in goals], "...so the goal still stands in the next one")
g, corners = goals[0], [list(x) for x in first.c.corners]
check([x["ci"] for x in sc.remap_goals([g], corners)] == [g["ci"]], "the same corners: the goal stays")
corners[g["ci"]][0] += 5
check(sc.carry_goals([{"goals": [g]}], corners) == [] and sc.remap_goals([g], corners) == [],
      "a corner now timed over a shorter stretch isn't compared with the old time")
old = {k: v for k, v in g.items() if k != "win"}
check(len(sc.carry_goals([{"goals": [old]}], corners)) == 1 and len(sc.carry_goals([{"goals": [dict(g, win="x")]}], corners)) == 1,
      "goals saved by an earlier version still load")

r = Run()
hot = [False]
step = r.c.update
def heated(f, now):
    lf = 85.0
    if hot[0] and 0.42 < f.pct < 0.75:
        lf += min(1, (f.pct - 0.42) / 0.06) * 30 * (1 if f.pct < 0.5 else max(0, 1 - (f.pct - 0.5) / 0.2))
    f.tyre_temps, f.brake_temps = [lf, 85.0, 85.0, 85.0], [400.0] * 4
    f.in_pit = pit(f)
    f.lap_invalid = f.laps_done == 7 and 0.85 < f.pct < 0.86
    step(f, now)
pit = lambda f: (f.laps_done == 5 and f.pct > 0.97) or (f.laps_done == 6 and f.pct < 0.03)
r.c.update = heated
r.until(3)
hot[0] = True
r.until(5)
before = len(r.c._heat["laps"])
hot[0] = False
r.until(8)
hot[0] = True
r.until(9)
check(before >= 1 and len(r.c._heat["laps"]) <= 1 and not any("heating" in x for x in r.said),
      f"after a stop the old tyres' laps don't count, even if the first lap out was no good: {before}, {len(r.c._heat['laps'])}")

made = []
sc.Voice._synth_edge = lambda self, text, vid, rate, part: (_ for _ in ()).throw(OSError("cannot connect"))
def kokoro(self, text, vid, rate, part):
    made.append(text)
    open(part, "w").write(text)
sc.Voice._synth_kokoro = kokoro
cfg = sc.load_config()
cfg["voice"] = "kokoro:bm_george"
with contextlib.redirect_stdout(io.StringIO()):
    v = sc.Voice(cfg, enabled=True, log=lambda m: None)
_time.sleep(0.15)
v._sapi = types.SimpleNamespace(Speak=lambda *a: None, WaitUntilDone=lambda ms: True, Volume=0)
v._net_retry["edge"] = clock[0] + 60
v.prefetch("Crew line", "en-US-GuyNeural")
for k in range(40):
    v.prefetch(f"Crew line {k}", "en-US-GuyNeural")
_time.sleep(0.2)
for k in range(3):
    v.prefetch(f"Turn {k + 1}, brake even later than that {random.random()}.")
_time.sleep(0.6)
check(len(made) == 3, f"a voice made on this PC doesn't wait behind an online one that's away: {len(made)} of 3 ready")

asked = []
sc.Voice._synth_edge = lambda self, text, vid, rate, part: (asked.append(text), open(part, "w").write(text))
v._net_retry["edge"] = 0.0
_time.sleep(1.5)
check(len(asked) == 41, f"...and those lines are made once it's back: {len(asked)} of 41")

# --- 10. towed half way round a race lap, damaged settings, an odd answer from GitHub, a sim that can't be read ---------------
r = Run(session="race", race_laps=8)
r.until(2, 0.5)
r.pct, r.cur, r.done, r.lastf = 0.01, 0.0, 3, -1.0            # towed: the lap is counted, with no time
r.kw["position"] = 5
for _ in range(120):
    r.step(speed=0.0)
r.lastf = None
r.until(6)
clean = [h["time"] for h in r.c.history if not h.get("pit") and not h.get("invalid")]
check(min(clean) > 60 and r.c.best_time > 60 and any(h.get("partial") and h.get("pit") for h in r.c.history),
      f"a tow isn't a quick lap: {[(round(h['time'], 1), h.get('pit')) for h in r.c.history]}")

path = os.path.join(tempfile.mkdtemp(), "config.json")
json.dump({"shared_laps": {"a.json": None, "b.json": {"sha": "x", "status": "added"}}}, open(path, "w"))
sc.CONFIG_PATH, was = path, sc.CONFIG_PATH
check(sc.load_config()["shared_laps"] == {"b.json": {"sha": "x", "status": "added"}}, "a damaged record of shared laps is dropped")
sc.CONFIG_PATH = was
get, sc._library_get = sc._library_get, lambda *a, **k: b'{"message": "try later"}'
try:
    sc.list_library()
    check(False, "an answer that isn't a list isn't an empty library")
except ValueError:
    check(True, "an answer that isn't a list isn't an empty library")
sc._library_get = get


class Broken:
    name, n = "ACC", 0

    def connected(self):
        self.n += 1
        if self.n > 30:
            stop.set()
        return True

    def read(self):
        raise OSError("access denied")


class Stop(threading.Event):
    def wait(self, timeout=None):
        return self.is_set()


stop, logs = Stop(), []
r = Run()
r.c.log = logs.append
with contextlib.redirect_stdout(io.StringIO()):
    sc.coach_loop(r.c, [Broken()], stop)
check(sum("Read error" in m for m in logs) == 1 and sum("Connected to" in m for m in logs) == 1, f"a lasting read error is logged once: {logs[:6]}")

# --- 11. a wet race after a dry best: nothing is measured against the dry lap ------------------------------------------------
TIPS = r"tenths? lost|seconds? lost|deeper|brake (?:a little )?later|Carry|sooner|go through here|off your best|isolate"
for new in (False, True):
    store = tempfile.mkdtemp()
    dry = Run(store=store)
    dry.cfg["new_driver"] = new
    dry.until(5)
    dry.c.end_session()
    r = Run(session="race", store=store, race_laps=30, rain=0.0)
    r.cfg["new_driver"], r.cfg["brake_callouts"] = new, "all"
    r.until(4, 0.5)
    r.kw["rain"], r.scale = 0.4, 0.9
    r.until(5, 0.5)
    best, issues = r.c.best_time, json.dumps(r.c.issue_counts)
    n, beeps = len(r.said), len(r.tones)
    r.until(8, 0.5)
    wet = r.said[n:]
    check(not [m for m in wet if re.search(TIPS, m)] and r.c.best_time == best and json.dumps(r.c.issue_counts) == issues and not r.c.focus,
          f"new driver {new}: a wet lap isn't told to brake later: {[m for m in wet if re.search(TIPS, m)][:3]}")
    check(len(r.tones) == beeps and sum("beeps are off" in m for m in r.said) == 1, "the braking beeps, timed for the dry, stop, and it says so once")
    if not new:
        check(sum("in the wet" in m for m in wet) >= 3, f"the lap time says it was wet: {wet[:3]}")
    r.until(9)
    check(all(g["laps"] <= 4 for g in sc.session_goals(r.c)), "wet laps aren't in the goals")
    rows = [x[1] for x in sc.corner_rows(r.c) if x[1] is not None]
    check(rows and sum(rows) < 1.4, f"or in the report's time lost by corner: {rows}")
    r.kw["rain"], r.scale = 0.0, 1.0
    r.until(10, 0.5)
    b2 = len(r.tones)
    r.until(12)
    check(len(r.tones) > b2, "dry again: the beeps are back")
# the first laps ever here are wet: they're compared with each other, and a dry lap then takes over
store = tempfile.mkdtemp()
r = Run(store=store, rain=0.5)
r.scale = 0.88
r.until(4, 0.5)
check(r.c.ref_wet and any(re.search("off your best|quicker", m) for m in r.said), f"wet laps against a wet lap: {r.said[-3:]}")
_time.sleep(0.3)
r2 = Run(store=store, rain=0.5)
r2.until(0, 0.1)
check(r2.c.ref_wet, "a saved wet lap is still known to be wet")
r.kw["rain"], r.scale = 0.0, 1.0
r.until(7)
check(not r.c.ref_wet and r.c.best_time < 70 and all(not h["wet"] or r.c.wet_apart(h["wet"]) for h in r.c.history), "the first dry lap is the new best")

# --- 12. bias written about the rear, and steps for other parts that mention the bias -----------------------------------------
for setting, change, want in (("Rear brake bias", "+1%", ("brake_bias_pct", "delta", -1.0)), ("Rear brake bias", "-0.5%", ("brake_bias_pct", "delta", 0.5)),
                              ("Rear brake bias", "45%", ("brake_bias_pct", "set", 55.0)), ("Rear brake bias", "44 -> 45", ("brake_bias_pct", "set", 55.0)),
                              ("Rear brake bias", "+1% to the front", ("brake_bias_pct", "delta", 1.0)), ("Brake bias", "46% rear bias", ("brake_bias_pct", "set", 54.0)),
                              ("Brake bias", "46 percent rear", ("brake_bias_pct", "set", 54.0)), ("Brake bias", "56:44 -> 54:46", ("brake_bias_pct", "set", 54.0)),
                              ("Brake bias", "56% front / 44% rear -> 55% front / 45% rear", ("brake_bias_pct", "set", 55.0)),
                              ("Rear wing", "10 (more rear aero bias)", ("rear_wing", "set", 10)), ("Rear wing", "Set to 11 (rear bias)", ("rear_wing", "set", 11)),
                              ("Rear dampers", "-1 click to stop the rear bias to oversteer", ("dampers_rear", "delta", -1))):
    x = sc.SetupApplier.parse_items("Brakes" if "bias" in setting.lower() else "Aero", setting, change)[0]
    check((x["key"], x["op"], x["val"]) == want, f"{setting} | {change} -> {want} (got {x['key'], x['op'], x['val']})")

# --- 13. drizzle, a drying track, a safety car, drills and reports in the wet --------------------------------------------------
r = Run(rain=0.0)
r.until(4, 0.5)
r.kw["rain"], r.scale = 0.1, 1.02
r.until(6, 0.5)
check(r.c.ref_wet == 0.0 and r.c.best_time < 67, "a personal best in drizzle is as good as a dry lap")
r.kw["rain"], r.scale = 0.55, 0.88
r.until(7, 0.02)
n, beeps = len(r.said), len(r.tones)
r.until(9, 0.5)
check(not [m for m in r.said[n:] if re.search(TIPS, m)] and len(r.tones) == beeps, f"...so real rain still isn't measured against it: {r.said[n:][:2]}")
for game, laps in (("AMS2", 2), ("ACC", 0)):
    r = Run(rain=0.0)
    step = r.c.update
    r.c.update = lambda f, now, g=game, step=step: (setattr(f, "game", g), step(f, now))
    r.until(4, 0.5)
    r.kw["rain"], r.scale = 0.5, 0.88
    r.until(6, 0.5)
    r.kw["rain"], r.scale = 0.0, 0.9
    r.until(7, 0.5)
    k = len(r.c.history)
    r.until(7 + 2, 0.5)
    after = [bool(h["wet"]) for h in r.c.history[k:]]
    check(sum(after) == laps, f"{game}: the rain has stopped, and the track is still wet {'for a while' if laps else 'only if it says so'}: {after}")
    r.scale = 1.0
    r.until(13, 0.5)
    check(not r.c.history[-1]["wet"], f"{game}: back at the dry pace, it's dry")

r = Run(session="race", race_laps=30)
r.until(4, 0.5)
issues = sc.corner_rows(r.c)
r.kw["flag"], r.scale = "sc", 0.7
r.until(5, 0.6)
r.kw["flag"], r.scale = None, 1.0
n = len(r.said)
r.until(7, 0.5)
big = [m for m in r.said[n:] for x in re.findall(r"[Cc]arry (\d+) more", m) if int(x) > 15]
check(not big, f"the lap behind the safety car isn't what to work on: {big}")
check(max(x[1] for x in sc.corner_rows(r.c)) < 0.8 and all(g["loss"] < 0.8 for g in sc.session_goals(r.c)), "or in the goals and the report")

r = Run(rain=0.0)
r.until(4, 0.5)
check(r.c.start_drill(1, 3).startswith("Drill on"), "a drill in the dry")
r.until(5, 0.5)
done_n = r.c.drill["done"]
r.kw["rain"], r.scale = 0.5, 0.88
r.until(8, 0.5)
check(r.c.drill and r.c.drill["done"] == done_n and sum("waits until the track is dry" in m for m in r.said) == 1, "the drill waits while it's wet")
r.kw["rain"], r.scale = 0.0, 1.0
r.until(11, 0.5)
check(not r.c.drill or r.c.drill["done"] > done_n, "...and goes on once it's dry")
r = Run(rain=0.5)
r.until(3, 0.5)
r.c.ref_wet = 0.0
check("needs a dry track" in r.c.start_drill(1, 3), "no new drill in the wet")
talk_ = r.c.after_race_debrief(r.c.last_frame, clock[0], speak=False)
check(not re.search("on the table|Against the target|pushing your braking", talk_), "no dry optimum or target after a wet race")

r = Run(store=tempfile.mkdtemp(), rain=0.5)
r.until(3, 0.5)
_time.sleep(0.3)
path = r.c._path()
check(json.load(open(path))["wet"] == 0.5 and sc.shareable_lap(path) is None, "a wet lap is saved as one, and isn't shared")
r.kw["rain"] = 0.0
r.scale = 1.05
r.until(5, 0.5)
_time.sleep(0.3)
check("wet" not in json.load(open(path)) and sc.shareable_lap(path) is not None, "a dry one is")

for setting, change, want in (("Rear brake bias", "44.5% -> 45.5%", ("set", 54.5)), ("Brake bias", "45.5% rear -> 46.5% rear", ("set", 53.5)),
                              ("Rear brake bias", "increase by 1%", ("delta", -1.0)), ("Rear brake bias", "1% more", ("delta", -1.0)),
                              ("Rear brake bias", "reduce 1%", ("delta", 1.0)), ("Brakes", "46% rear", ("set", 54.0)), ("Brake bias", "increase by 1%", ("delta", 1.0))):
    x = sc.SetupApplier.parse_items("Brakes", setting, change)[0]
    check((x["key"], x["op"], x["val"]) == ("brake_bias_pct",) + want, f"{setting} | {change} -> {want} (got {x['key'], x['op'], x['val']})")

# --- 14. busy races, flags at one corner, a restart after rain -----------------------------------------------------------------
r = Run(session="race", race_laps=30)
r.until(4, 0.5)
step, seen = r.c.update, []


def held_up(f, now):
    f.gap_ahead = 0.5
    step(f, now)
    seen.append((r.c.lap_no, tuple(r.c.focus)))


r.c.update = held_up
r.scale = 0.985
r.until(9, 0.5)
sc_say = [m for m in r.said if "held up in traffic" in m]
tips = [f for _, f in dict(seen).items()]
check(len(sc_say) >= 3 and len(set(tips)) >= 3, f"in a busy race the tip still follows the driving: {len(sc_say)}, {tips}")

r = Run(session="race", race_laps=30)
r.until(4, 0.5)
k = len(r.c.history)
r.kw["flag"] = "sc"
n, beeps = len(r.said), len(r.tones)
r.until(6, 0.9)
check(not [m for m in r.said[n:] if re.search("deeper|arry|lost", m)] and len(r.tones) == beeps, f"no \"faster here\" and no beeps behind the safety car: {r.said[n:]}")
lo, hi = sc._corner_window(r.c.corners[1])
r = Run()
r.until(4, 0.5)
step2 = r.c.update


def flagged(f, now):
    f.flag = "yellow" if lo <= f.pct * sc.BINS <= hi else None
    step2(f, now)


r.c.update = flagged
k = len(r.c.history)
r.until(8, 0.5)
laps = r.c.history[k + 1:]
check(laps and all(sc.under_yellow(h, r.c.corners[1]) and not sc.under_yellow(h, r.c.corners[3]) for h in laps), "a flag at one corner leaves out that corner alone")
check(len(sc._clean_segs(laps, 3, r.c.corners[3])) == len(laps) and not sc._clean_segs(laps, 1, r.c.corners[1]), "...in the goals too")
check(r.c.start_drill(1, 3).startswith("Drill on"), "a drill")
r.until(9, 0.5)
check(r.c.drill["done"] == 0 and r.c.focus[0][0] == 1 and any("doesn't count for the drill" in m for m in r.said), "a flag at the drill's corner: the lap doesn't count, and it says so")

r = Run(session="race", race_laps=30, rain=0.0)
step3 = r.c.update
r.c.update = lambda f, now: (setattr(f, "game", "AMS2"), step3(f, now))
r.until(4, 0.5)
r.kw["rain"], r.scale = 0.6, 0.88
r.until(5, 0.5)
r.kw["rain"] = 0.0
r.until(5, 0.6)
check(r.c._wet_left > 0.5, "still wet")
r.c._start_new_session(r.c.last_frame)
check(r.c._wet_left == 0, "a restart starts dry")

for setting, change, want in (("Rear brake bias", "increase to 45.5% from 44.5%", ("set", 54.5)), ("Rear brake bias", "down 1%", ("delta", 1.0)),
                              ("Rear brake bias", "decrease by 10%", ("delta", 10.0)), ("Rear brake bias", "1 click more", ("delta", -1.0))):
    x = sc.SetupApplier.parse_items("Brakes", setting, change)[0]
    check((x["key"], x["op"], x["val"]) == ("brake_bias_pct",) + want, f"{setting} | {change} -> {want} (got {x['key'], x['op'], x['val']})")
for change in ("100% power", "95% pressure"):
    check(all(x["key"] != "brake_bias_pct" for x in sc.SetupApplier.parse_items("Brakes", "Brakes", change)), f"Brakes | {change} isn't the bias")

# --- 15. goals after a safety car race, a drill in the rain, a flag clearing just before a braking point ------------------------
r = Run(session="race", race_laps=30)
r.until(1, 0.5)
r.kw["flag"], r.scale = "sc", 0.7
r.until(4, 0.5)
r.kw["flag"], r.scale = None, 1.0
r.until(5, 0.5)
ts = [h["time"] for h in r.c.history]
check(len(ts) >= 3 and r.c._session_entry(min(ts), ts, ts, ts)["goals"] is None, "a race mostly behind the safety car leaves the goals from practice alone")

r = Run(rain=0.0)
r.until(4, 0.5)
r.c.start_drill(1, 5)
r.until(5, 0.5)
n = len(r.said)
r.kw["rain"], r.scale = 0.5, 0.88
r.until(9, 0.5)
wet = [m for m in r.said[n:] if "in the wet" in m]
check(len(wet) >= 3 and not [m for m in r.said[n:] if re.search("deeper|arry|isolate", m)], f"no \"brake deeper\" on a wet track because of a drill: {wet}")

r = Run(rain=0.0, session="race", race_laps=30)
step4 = r.c.update
r.c.update = lambda f, now: (setattr(f, "game", "AMS2"), step4(f, now))
r.until(4, 0.5)
r.c.history[:] = [dict(r.c.history[-1], time=r.c.best_time * 1.6, yellow=b"\1" * sc.BINS)]
r.kw["rain"], r.scale = 0.6, 0.88
r.until(5, 0.5)
r.kw["rain"] = 0.0
r.until(7, 0.5)
check(r.c._wet_left > 0.3 and r.c.history[-1]["wet"], "a lap behind the safety car isn't the dry pace that says a track has dried")

for left in (0.8, 0.4, 0.2):
    r = Run()
    r.cfg["brake_callouts"] = "all"
    r.until(4, 0.5)
    bp = r.c.best_corner[2]["bp"]
    step5, state = r.c.update, {}


    def clears(f, now):
        to = ((bp / sc.BINS - f.pct) % 1.0) * f.track_len / max(1.0, f.speed / 3.6)
        f.flag = "yellow" if left < to < 12 else None
        step5(f, now)


    r.c.update = clears
    n = len(r.tones)
    r.until(5, 0.5)
    ts = [t for t, _ in r.tones[n:]]
    check(len(ts) > 3 and min(b - a for a, b in zip(ts, ts[1:])) > 0.25, f"a flag clearing {left} s before the braking point: no burst of tones")

for setting, change, want in (("Rear brake bias", "down to 44%", ("set", 56.0)), ("Rear brake bias", "increase by one click", ("delta", -1.0)),
                              ("Rear brake bias", "reduce 1", ("delta", 1.0)), ("Brakes", "56% front, 95% pressure", ("set", 56.0)),
                              ("Brakes", "100% power, 55% bias", ("set", 55.0))):
    x = sc.SetupApplier.parse_items("Brakes", setting, change)[0]
    check((x["key"], x["op"], x["val"]) == ("brake_bias_pct",) + want, f"{setting} | {change} -> {want} (got {x['key'], x['op'], x['val']})")
check(all(x["key"] != "brake_bias_pct" for x in sc.SetupApplier.parse_items("Brakes", "Rear brake bias", "increase slightly")), "...no amount: a note")

# --- 16. a wet race in the report, the goal answer with no last session, brake pressure rows -------------------------------------
r = Run(rain=0.0)
r.c.target = lambda: (65.5, True, "gt3")
r.until(4, 0.5)
dry_t = min(h["time"] for h in r.c.history)
check(sc.write_report(r.c, []) and "Pace vs target (" in open(sc.write_report(r.c, []), encoding="utf-8").read(), "a dry session is held against the target")
check(r.c._session_entry(dry_t, [dry_t], [dry_t], [dry_t])["pace_pct"], "...and in the progress table")
r.c.history.clear()
r.kw["rain"], r.scale = 0.6, 0.88
r.until(9, 0.5)
del r.c.history[0]                               # (the lap it started to rain on)
wet_t = min(h["time"] for h in r.c.history)
doc = open(sc.write_report(r.c, []), encoding="utf-8").read()
check(all(h["wet"] for h in r.c.history) and "Pace vs target (" not in doc and "Where you are" not in doc, "a wet race isn't held against the dry target")
check(r.c._session_entry(wet_t, [wet_t], [wet_t], [wet_t])["pace_pct"] is None, "...nor in the progress table")
r = Run()
r.until(3, 0.5)
said_ = sc.Conversation(r.c.cfg, r.c, r.c.voice, types.SimpleNamespace(post=lambda **k: None)).local("what's my goal")
check(said_ and "No goal" in said_ and "last session here" not in said_, f"no reason is made up for having no goal: {said_}")
for change, want in (("100% -> 95% pressure", None), ("from 100% to 95% pressure", None), ("set pressure to 95%", None), ("pressure 95%", None),
                     ("Keep power at 100%", None),
                     ("Pressure 95%, bias 56%", ("set", 56.0)), ("2 clicks forward. Pressure 95%", ("delta", 2.0)), ("56% at 95% pressure", ("set", 56.0)),
                     ("Move bias 1% forward and drop pressure to 95%", ("delta", 1.0)),
                     ("1% rearward to relieve the front pressure", ("delta", -1.0)), ("56% front / 44% rear, pressure 95%", ("set", 56.0))):
    got = [(x["op"], x["val"]) for x in sc.SetupApplier.parse_items("Brakes", "Brakes", change) if x["key"] == "brake_bias_pct"]
    check(got == ([want] if want else []), f"Brakes | {change} -> {want or 'a note'} (got {got})")

done()
