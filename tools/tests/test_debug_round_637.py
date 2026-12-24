"""Bugs found going through the whole app before 6.37, one check or more for each: race crew calls, drills, reports,
voice commands, layouts, late packets, the microphone, wheel buttons and new-driver lines."""
import json
import os
import sys
import tempfile
import threading
import time
import types

from _common import check, done, headless_coach, load

sc = load()
SPA = "Ferrari 296 GT3"


class V:
    """A voice that is always free and writes down what it's given."""

    def __init__(self):
        self.on_straight, self.hold = threading.Event(), threading.Event()
        self.on_straight.set()
        self.out, self.busy_until, self.last_text = [], 0, ""

    def say(self, text, now, *a, **k):
        self.out.append((now, text))

    def idle(self, now):
        return True

    def tone(self, *a):
        pass

    def latency(self, *a):
        return 0.2

    def prefetch(self, *a, **k):
        pass


class FakeCoach:
    race_finished, applied_setup, lap = False, None, types.SimpleNamespace(invalid=False)

    def target(self):
        return None

    def collaborate_race_setup(self, *a, **k):
        return None, None


def frame(lap, pct, **k):
    kw = dict(fuel=50.0, session="race", position=5, cars=20, race_laps=30, fuel_cap=100.0)
    game, speed, pit = k.pop("game", "LMU"), k.pop("speed", 150.0), k.pop("in_pit", False)
    ct, lt, off = k.pop("cur_time", pct * 100.0), k.pop("last_time", 100.0 if lap else 0.0), k.pop("off", False)
    kw.update(k)
    return sc.Frame(game, "spa", SPA, lap, pct, speed, 1, 0, 0, 4, 7000, ct, lt, pit, off, **kw)


def crew(coach=None, **c):
    cfg = dict(sc.DEFAULT_CONFIG)
    cfg.update(crew_chatter="off", briefing_mode="off", pit_loss={}, crew_updates="every")
    cfg.update(c)
    v = V()
    cr = sc.Crew(cfg, v, sc.NullOverlay(), log=lambda *a: None, coach=coach or FakeCoach())
    cr._first_session_today = lambda f: False
    return cr, v


def run(cr, v, laps, make, per=100):
    now = 0
    for lap in range(laps):
        for s in range(per):
            f = make(lap, s / per)
            if f is not None:
                cr.update(f, now)
            now += 100 / per
    return [t for _n, t in v.out]


# --- the race crew ------------------------------------------------------------------------------------------------
cr, v = crew(crew_updates="important")
run(cr, v, 4, lambda lap, p: frame(lap, p, fuel=max(0.0, 11.5 - 2.5 * (lap + p)), session="practice", race_laps=0, position=0))
box = [n for n, t in v.out if "Box this lap" in t]
two = [n for n, t in v.out if "Two laps of fuel" in t]
check(box and box[0] == 300 and two and two[0] == 200,
      f"fuel: 'box this lap' on the last lap the tank covers, not on the one it runs dry ({v.out})")

cr, v = crew()


def passed(lap, p):
    done_ = lap > 2 or (lap == 2 and p >= 0.5)
    return frame(lap, p, position=4 if done_ else 5, gap_ahead=9.0 if done_ else 1.5, gap_behind=0.9 if done_ else 6.0,
                 fuel=99 - 2.0 * (lap + p))


said = run(cr, v, 5, passed)
check(not any(w in t for t in said for w in ("closing", "getting away", "catching", "gaining", "pulling")),
      f"gaps to two different cars aren't taken for a trend ({[t for t in said if 'up the road' in t]})")
cr, v = crew()
said = run(cr, v, 4, lambda lap, p: frame(lap, p, gap_behind=3.0 - 0.8 * lap, gap_ahead=5.0, fuel=99 - 2.0 * (lap + p),
                                          car_behind={"name": "Bob", "position": 6}))
check(any("clos" in t for t in said), f"the same car closing is still called ({said})")

cr, v = crew(crew_updates="important")
said = run(cr, v, 8, lambda lap, p: frame(lap, p, fuel=99 - 2.0 * (lap + p), flag="sc" if lap in (4, 5) else None,
                                          last_time=0.0 if not lap else 150.0 if lap in (5, 6) else 100.0,
                                          cur_time=p * (150.0 if lap in (4, 5) else 100.0), tyre_wear=[50 + lap * 0.5] * 4))
check(not any("make a pit stop" in t or "worn tyres" in t or "fresh" in t for t in said),
      f"slow laps behind the safety car aren't worn tyres ({said})")

cr, v = crew()
T = [100.0, 97.0, 92.0, 99.0, 90.0, 95.0]


def lagging(lap, p):                         # the last-lap time turns up late, as in iRacing; lap three is invalid
    shown = (T[lap - 1] if lap else 0.0) if p > 0.01 else (T[lap - 2] if lap > 1 else 0.0)
    return frame(lap, p, last_time=shown, cur_time=p * T[lap], off=lap == 2 and 0.4 < p < 0.42)


run(cr, v, 6, lagging, per=1000)
check([round(x) for x in cr.lap_times] == [100, 97, 92, 99, 90] and round(cr.best_lap) == 90,
      f"a last-lap time that comes late doesn't shift every lap by one ({cr.lap_times}, best {cr.best_lap})")


def both_late(lap, p):                       # the lap clock keeps showing the finished lap for a moment as well
    f_ = lagging(lap, p)
    if lap and p <= 0.01:
        f_.cur_time = T[lap - 1]
    return f_


cr, v = crew()
run(cr, v, 6, both_late, per=1000)
check([round(x) for x in cr.lap_times] == [100, 97, 92, 99, 90] and round(cr.best_lap) == 90,
      f"...nor when the lap clock is late too ({cr.lap_times}, best {cr.best_lap})")

for en in (None, 1.0):                       # qualifying with fuel (or energy) for the lap out, a flying lap and the lap in
    cr, v = crew(crew_updates="important")
    cr.update(frame(0, 0.0, session="qualifying", race_laps=0, position=0, fuel=6.0, in_pit=True), 0)
    cr.fuel_laps, cr.energy_laps = [2.0 if en is None else 0.5] * 3, [0.1] * 3
    run(cr, v, 3, lambda lap, p: frame(lap, p, session="qualifying", race_laps=0, position=0, fuel=(6.0 if en is None else 40.0)
                                       - (2.0 if en is None else 0.5) * (lap + p), energy=None if en is None else 0.3 - 0.1 * (lap + p)))
    box = [n for n, t in v.out if "Box this lap" in t]
    check(box and min(box) >= 200, f"a flying lap isn't cut short with exactly two laps in the tank ({v.out})")

cr, v = crew(coach=type("C", (FakeCoach,), {"applied_setup": {"pit_stops": 1}})(), crew_updates="important")
said = run(cr, v, 7, lambda lap, p: frame(lap, p, fuel=99 - 2.0 * (lap + p), rain=0.8 if lap >= 5 else 0.0))
check(any("Make it our stop for wets. " in t for t in said) and not any("wets and fuel" in t for t in said),
      f"a stop for wets with fuel to the end doesn't mention fuel ({said})")

cr, v = crew(crew_updates="important")
said = run(cr, v, 5, lambda lap, p: frame(lap, p, race_laps=5, fuel=60 - 2.0 * (lap + p), tyre_wear=[70.0 + 3 * (lap + p)] * 4,
                                          damage=40.0 if lap == 4 and p > 0.5 else 0.0))
late = [t for n, t in v.out if n >= 400]
check(any("damage" in t for t in late) and not any("stop" in t.lower() or "box" in t.lower() for t in late), f"no pit stop is suggested on the last lap ({late})")

cr, v = crew()
news, new_race = [], cr._new_race
cr._new_race = lambda f: (news.append(f), new_race(f))
run(cr, v, 1, lambda lap, p: frame(0, min(p, 0.6), position=10 if p < 0.15 else 6))
news.clear()
cr.update(frame(0, 0.0, position=10, speed=0.0, cur_time=0.0), 200)
check(len(news) == 1, f"a race restarted on lap one starts afresh for the crew too ({len(news)})")

# --- drills, reports, briefing ------------------------------------------------------------------------------------
LEN = 4000.0


def coach_(**c):
    cfg = dict(sc.DEFAULT_CONFIG)
    cfg.update(crew_chatter="off", briefing_mode="off", pit_loss={}, starter_laps=False, shared_refs=False, sheet_autopop=False)
    cfg.update(c)
    v = V()
    return sc.Coach(cfg, v, sc.NullOverlay(), tempfile.mkdtemp(), log=lambda *a: None), v


class Drive:
    """Laps with slow corners at the given places."""

    def __init__(self, co, corners, track="Test Ring", **kw):
        self.co, self.corners, self.track, self.kw = co, corners, track, kw
        self.now = self.ct = self.p = self.last = 0.0
        self.lap = 0

    def speed(self, p, corners):
        v = 250.0
        for a, low in corners:
            d = p - a
            w = 0.035 if d < 0 else 0.06
            if abs(d) < w:
                v = min(v, low + (250 - low) * abs(d) / w)
        return v

    def step(self, corners=None, off=False, **k):
        cs, dt = corners or self.corners, 1 / 30
        v, ahead = self.speed(self.p, cs), self.speed(min(0.9999, self.p + 0.002), cs)
        kw = dict(fuel=60 - 2.0 * (self.lap + self.p), session="practice", track_len=LEN)
        kw.update(self.kw)
        kw.update(k)
        v = kw.pop("speed", v)
        self.co.update(sc.Frame("ACC", self.track, SPA, self.lap, self.p, v, 0.0 if ahead < v - 1 else 1.0,
                                1.0 if ahead < v - 1 else 0.0, 0.0, 4, 6500, self.ct, self.last, False, off, **kw), self.now)
        self.now += dt
        self.ct += dt
        self.p += v / 3.6 * dt / LEN
        if self.p >= 1.0:
            self.p, self.lap, self.last, self.ct = self.p - 1.0, self.lap + 1, self.ct, 0.0

    def laps(self, n, off_at=None, corners=None):
        to = self.lap + n
        while self.lap < to:
            self.step(corners, off=off_at is not None and abs(self.p - off_at) < 0.01)
        self.step()


C5 = [(0.1, 90), (0.3, 120), (0.5, 80), (0.7, 140), (0.88, 100)]
co, v = coach_()
d = Drive(co, C5)
d.laps(1, off_at=0.2, corners=C5 + [(0.2, 60)])         # a messy first lap: one "corner" too many on the map
co.start_drill(3, 3)
apex = co.corners[3][1]
d.laps(1)
check(len(co.corners) == 5 and co.drill and abs(co.corners[co.drill["ci"]][1] - apex) <= sc.GOAL_APEX_TOL
      and co.focus and co.focus[0][0] == co.drill["ci"],
      f"the corners are mapped again: the drill stays on its corner ({co.drill and co.drill['ci']}, focus {co.focus})")

co, v = coach_()
d = Drive(co, C5)
d.laps(2)
co.start_drill(3, 5)
d.laps(1, off_at=0.4, corners=[(0.1, 60), (0.3, 90), (0.5, 60), (0.7, 140), (0.88, 100)])
check(co.drill and [c[0] for c in co.focus] == [3], f"an invalid lap doesn't move the focus off the drill's corner ({co.focus})")

co, v = coach_()
d = Drive(co, C5, session="race", race_laps=10, position=10, cars=20)
for go in range(2):
    d.p, d.lap = 0.985, 0
    for _ in range(150):
        d.ct = 0.0
        d.step(speed=0.0)
    d.p = 0.0
    while d.p < 0.6:
        d.step()
starts = [t for _n, t in v.out if "after turn one" in t]
check(len(starts) == 2, f"a race restarted on its first lap gets its own start review ({starts})")

co, v = coach_()
Drive(co, C5).laps(1, off_at=0.4)
co.ref_source, co.best_time = "starter", 62.0
html = open(co.end_session(), encoding="utf-8").read()
check("1:02.0" not in html, "the report never gives the starter lap's time as the driver's best")

for ses, want in (("practice", False), ("race", True)):
    co, v = coach_()
    f = frame(0, 0.0, session=ses, speed=0.0, in_pit=True, track_len=7004.0)
    co.last_frame, co.key, co.session = f, (f.game, f.track, f.car), ses
    co.collaborate_race_setup(f, 0.0, speak=True, use_openai=False, show=False)
    txt = " ".join(t for _n, t in v.out) + (co.last_setup_sheet or {}).get("grid", "")
    check(("P5" in txt) == want, f"a grid slot is only spoken of before a race ({ses}: {txt[:120]})")

# --- voice commands -----------------------------------------------------------------------------------------------
cfg, voice, coach = headless_coach(sc)
sc.coach_loop(coach, [sc.SimReader(laps=4)], threading.Event(), test=True)
conv = sc.Conversation(cfg, coach, voice, sc.NullOverlay(), log=lambda m: None)
coach.last_frame.session = coach.session = "practice"
drills = []
coach.start_drill = lambda ci, laps=5: drills.append((ci + 1, laps)) or "drill"
for said_, want in (("work on turn two", [(2, 5)]), ("work on turn to", [(2, 5)]), ("work on turn to for 3 laps", [(2, 3)]),
                    ("practice turn three for ten laps please", [(3, 10)]), ("don't work on turn two", []),
                    ("should i work on turn two", []), ("focus on turn to apex", []), ("how do i practice turn three", []),
                    ("how about we work on turn two", [(2, 5)]), ("do drill turn 3 for five laps", [(3, 5)]),
                    ("when i'm ready, practice turn two", [(2, 5)]), ("is it ok if we practice turn two", [(2, 5)]),
                    ("i never get it right, practice turn three", [(3, 5)]), ("i don't want to work on turn two", []),
                    ("when should i work on turn two", []), ("do i need to work on turn two", [])):
    drills.clear()
    conv.local(said_)
    check(drills == want, f"{said_!r}: drill {want or 'not started'} (got {drills})")
coach.target = lambda: (136.4, False, "gt3")
for q in ("what lap time should i be doing", "what's a good lap time here"):
    check("target is 2 16.4" in (conv.local(q) or ""), f"{q!r}: the target ({conv.local(q)})")
for q in ("how do i improve my lap time", "what's the lap time of the car ahead", "what's the target tyre pressure",
          "what should my target speed be in turn two"):
    a = conv.local(q) or ""
    check(not a.startswith("Last lap") and "The target is" not in a, f"{q!r} isn't answered with a lap time ({a[:80]})")
for q in ("what was my lap time", "was that a good lap time", "is my lap time good", "did my lap time improve",
          "did i improve my lap time"):
    check((conv.local(q) or "").startswith("Last lap"), f"{q!r} still is ({conv.local(q)})")
a = conv.local("how much fuel am i using per lap") or ""
check("a lap." in a, f"fuel per lap is what was asked ({a})")

calls, tries = [], [OSError("timed out"), {"error": "authorization_pending"}, {"access_token": "tok"}]


def gh(*a, **k):
    r = tries.pop(0)
    calls.append(r)
    if isinstance(r, Exception):
        raise r
    return r


keep, sc._gh_call = sc._gh_call, gh
check(sc.github_device_poll("id", {"device_code": "x", "interval": 1}, sleep=lambda s: None) == "tok" and len(calls) == 3,
      "one dropped connection doesn't cancel the GitHub sign-in")
sc._gh_call = keep

# --- layouts ------------------------------------------------------------------------------------------------------
YAML = (" TrackLength: {km} km\n TrackDisplayName: Okayama International Circuit\n TrackConfigName: {cfg}\n TrackCity: Mimasaka\n"
        "DriverInfo:\n DriverCarIdx: 1\n Drivers:\n - CarIdx: 1\n   UserName:\n   CarScreenName: BMW M4 GT3\n")
names = [sc._ir_session_info(YAML.format(km=km, cfg=c))["track"] for km, c in ((3.64, "Full Course"), (1.9, "Short"), (3.64, ""))]
check(names == ["Okayama International Circuit (Full Course)", "Okayama International Circuit (Short)",
                "Okayama International Circuit"], f"iRacing: each layout is its own track ({names})")


def saved_lap(length, best):
    n = sc.BINS
    t = [best * i / n for i in range(n)]
    v = [length / best * 3.6] * n
    return {"ref": {"speed": v, "thr": [1.0] * n, "brk": [0.0] * n, "steer": [0.0] * n, "t": t}, "best_time": best,
            "corners": [], "best_corner": {}, "source": "own", "provisional": False}


co, v = coach_()
was = ("iRacing", "Okayama International Circuit", "BMW M4 GT3")
old = sc.ref_file_path(co.store_dir, was)
with open(old, "w", encoding="utf-8") as fh:
    json.dump(dict(saved_lap(3640.0, 95.0), key=list(was)), fh)
co.key, co.track_len = (was[0], names[1], was[2]), 1900.0
check(not co.load() and os.path.exists(old), "a lap saved before layouts had names isn't used on another layout, and is kept")
co.key, co.track_len = (was[0], names[0], was[2]), 3640.0
check(co.load() and co.best_time == 95.0 and os.path.exists(old), "...it moves to the layout it was driven on, and the old file is kept")
os.remove(co._path())
check(not co.load(), "...once: a reference deleted there doesn't come back")
json.dump(dict(saved_lap(4000.0, 95.0), key=list(was)), open(old, "w"))
co.key, co.track_len = (was[0], names[1], was[2]), 4120.0
check(not co.load(), "a layout 3 percent longer (a chicane) isn't given the lap")
co.key, co.track_len = (was[0], names[0], was[2]), 4000.0
check(co.load(), "...and the right one still gets it")

# --- F1: the car's name comes late --------------------------------------------------------------------------------
sc._UDPPort.subscribe = classmethod(lambda c, p, r, primary=True: None)
r = sc.F1Reader()
f = frame(0, 0.1, game="F1 25")
f.car = "F1 car"
r.frame = f
check(r.read() is None, "F1 25: no frames until the car's name is known")
r._car_wait = time.monotonic() - 7
r.frame = f
check(r.read() is f, "...but not for longer than six seconds")
f2 = frame(0, 0.1, game="F1 25", f2=True)
f2.track, f2.car, f2.track_len = "Monza", "ART", 5793.0
co, v = coach_(starter_laps=True)
co.key, co.track_len, co.last_frame = ("F1 25", "Monza", "ART"), 5793.0, f2
check(co.target() is None, "an F2 session isn't measured against a Formula 1 lap")
f2.f2 = False
check(co.target() is not None, "...a Formula 1 session is")
check(sc.benchmark_lap("LMU", "Oreca 07 LMP2", "proto", "LeMans") is None
      and sc.benchmark_lap("LMU", "Ferrari 499P", "proto", "LeMans"), "Le Mans: the Hypercar time isn't an LMP2's target")

st = sc._StageTracker()
for t, p in ((0.0, 0.0), (100.0, 0.5), (238.0, 0.985), (0.0, 0.0)):
    n, last, restart = st.step(t, p, key="stage")
check(n == 0 and restart, "rally: a restart just before the finish isn't a finished run")

# --- microphone, push to talk, wheel ------------------------------------------------------------------------------
sd = types.ModuleType("sounddevice")
sd.query_hostapis = lambda: [{"name": "Windows WASAPI"}]
devs = [{"name": "Webcam", "max_input_channels": 1, "hostapi": 0, "default_samplerate": 48000},
        {"name": "Headset", "max_input_channels": 1, "hostapi": 0, "default_samplerate": 48000}]
sd.query_devices = lambda i=None: devs if i is None else devs[i]
sd.default = types.SimpleNamespace(device=[0, 0])


class Stream:
    def __init__(self, **k):
        if k.get("device") == 1:
            raise RuntimeError("Error opening InputStream: Device unavailable")
        self.device = k.get("device")

    def start(self):
        pass


sd.InputStream, sys.modules["sounddevice"] = Stream, sd
check(sc.open_input({"mic_api": "auto"}, "Headset", None)[0].device in (0, None),
      "a headset that was unplugged: the Windows default microphone is used")


sd._up, sd._bad = True, 0


def sd_stop():
    if not sd._up:
        raise RuntimeError("PortAudio not initialized")
    sd._up = False


def sd_start():
    if sd._bad:
        sd._bad -= 1
        raise RuntimeError("Error initializing PortAudio")
    sd._up = True


sd._terminate, sd._initialize = sd_stop, sd_start
sd._bad = 1
sc._refresh_inputs(sd)
sc._refresh_inputs(sd)
check(sd._up, "PortAudio is started again after a restart that failed once")
Stream.active, Stream.stop, Stream.close = True, lambda s: None, lambda s: None
li, logs = sc.Listener.__new__(sc.Listener), []
li.cfg, li.log, li._stream, li._device_sig, li._api = {"mic": "Headset", "mic_api": "auto"}, logs.append, None, None, None
li._ensure_stream(sd)
check(li._spare and li._stream.device in (0, None) and any("default microphone" in x for x in logs),
      f"a busy headset: the default microphone stands in, and the log says so ({logs})")
for _ in range(5):
    li._retry_chosen(sd)
    li._ensure_stream(sd)
check(len(logs) == 2 and li._stream is not None, f"...without filling the log while it waits ({logs})")
busy, Stream.__init__ = Stream.__init__, lambda s, **k: setattr(s, "device", k.get("device"))
li._retry_chosen(sd)
check(not li._spare and li._stream.device == 1, "...and the headset is used again once it works")
Stream.__init__ = busy


class Dev:
    n = 0

    def __init__(self):
        Dev.n += 1
        self.id, self.down, self.gone = Dev.n, set(), False


class Joy:
    def __init__(self, i):
        self.d = plugged[i]

    def init(self):
        pass

    def get_name(self):
        return "Wheel"

    def get_guid(self):
        return "g"

    def get_instance_id(self):
        return self.d.id

    def get_numbuttons(self):
        return 8

    def get_button(self, k):
        return not self.d.gone and k in self.d.down


plugged = [Dev()]
pg = types.ModuleType("pygame")
pg.init, pg.get_init = (lambda: None), (lambda: True)
pg.joystick = types.SimpleNamespace(quit=lambda: None, init=lambda: None, get_count=lambda: len(plugged), Joystick=Joy)
pg.event = types.SimpleNamespace(pump=lambda: None)
sys.modules["pygame"] = pg
ctl = sc.Controls({"buttons": {"mute": {"device": "Wheel", "guid": "g", "index": 0, "button": 3}}}, log=lambda m: None)
hits, got = [], []
ctl.on("mute", lambda: hits.append(1))
time.sleep(0.2)
plugged[0].gone = True                       # out and back in between two looks: one wheel before, one wheel after
plugged[:] = [Dev()]
end = time.monotonic() + 6
while not hits and time.monotonic() < end:
    plugged[0].down.add(3)
    time.sleep(0.05)
    plugged[0].down.discard(3)
    time.sleep(0.05)
check(hits, "wheel buttons work again after the wheel dropped out for a moment")
plugged[0].down.add(5)
time.sleep(0.05)
ctl.capture(got.append, timeout=3)
time.sleep(0.1)
plugged[0].down.discard(5)
time.sleep(0.1)
plugged[0].down.add(5)
time.sleep(0.2)
check(got and got[0] and got[0]["button"] == 5, f"a switch that was on can be bound by turning it off and on ({got})")


class Model:
    def __init__(self, *words):
        self.words = list(words)

    def transcribe(self, *a, **k):
        return [types.SimpleNamespace(text=self.words.pop(0))], None


for words in (("Fuel.", ""), ("Repeat", "you")):
    heard = []
    li = sc.Listener.__new__(sc.Listener)
    li.cfg, li.log, li.events, li.on_text, li.model_name = {}, (lambda m: None), None, heard.append, "small.en"
    li._local_model = lambda m=Model(*words): m
    li._heard([0.0], None)
    check(heard and words[0].strip(".").lower() in heard[0].lower(), f"{words[0]!r} heard once and then nothing: it still counts ({heard})")

# --- new drivers, real life ---------------------------------------------------------------------------------------
cfg, voice, coach = headless_coach(sc)
rk = coach.rookie
f = frame(3, 0.1, session="practice")
coach.last_frame = f
for _ in range(5):
    rk.note_lap(True, 100.0)
one, two_ = rk.aids_answer(), rk.aids_answer()
check(one == two_ and "traction control" in one, f"asked twice: the same aid ({two_})")
rk.next_aid_at = 35
rk.note_lap(False, 100.0)
check(rk.next_aid_at == 5, "after a bad lap the next aid suggestion is five clean laps away, not 35")
for hist, want in (([True], "That lap went off the track"), ([True] * 4 + [False], "1 of your 5 laps was clean."),
                   ([True] * 3, "None of your 3 laps were clean.")):
    coach.history = [{"time": 100.0, "invalid": bad, "pit": False} for bad in hist]
    txt = rk.debrief(f)
    check(want in txt, f"debrief: {want!r} ({txt[:110]})")
check([sc._a(x) for x in ("Oreca 07", "Aston Martin", "Ferrari 499P")] == ["an Oreca 07", "an Aston Martin", "a Ferrari 499P"],
      "an Oreca, an Aston Martin, a Ferrari")
done()
