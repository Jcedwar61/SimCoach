"""New-driver mode on simulated driving: lessons, plain words, the glossary, why the car spun, the driving aids,
force feedback, where to start and the first race. Everything offline."""
import math
import re
import struct

from _common import check, done, headless_coach, load

sc = load()
BINS, L, DT = sc.BINS, 4000.0, 1 / 60
CORNERS = [(0.12, 90), (0.30, 140), (0.47, 70), (0.66, 160), (0.85, 110)]


class Rec(sc.NullOverlay):
    def __init__(self):
        self.posts = []

    def post(self, **kw):
        self.posts.append(kw)

    def last(self, key):
        return next((p[key] for p in reversed(self.posts) if key in p), None)


class Sim:
    """A driver on a five-corner test track. style changes how they drive it."""

    def __init__(self, new=True, game="AC", car="ks_abarth500", track="Test Ring", **cfg):
        self.ov = Rec()
        c = sc.load_config()
        c.update(driver_name="Sam", new_driver=new, starter_laps=False, shared_refs=False, **cfg)
        self.cfg, self.voice, self.coach = headless_coach(sc, c, self.ov)
        self.said = []
        self.voice.log = self.said.append
        self.game, self.car, self.track = game, car, track
        self.t, self.pct, self.cur, self.last, self.laps, self.v = 1000.0, 0.0, 0.0, 0.0, 0, 100.0
        self.extra = {}
        self.conv = sc.Conversation(self.cfg, self.coach, self.voice, self.ov, log=lambda *_: None)

    def want(self, p, late=False, turn_in_braking=False, snap=False):
        """(speed, throttle, brake, steer) at a place on the lap."""
        v, thr, brk, st = 200.0, 1.0, 0.0, 0.0
        for a, vm in CORNERS:
            bs, be, end = a - 0.045, a - 0.012, a + 0.04
            if bs <= p < be:
                q = (p - bs) / (be - bs)
                v, thr, brk = 200 - (200 - vm) * q, 0.0, 0.85 * (1 - q) ** 0.5 + 0.1
                if turn_in_braking:
                    st = 0.35
            elif be <= p < end:
                q = (p - be) / (end - be)
                v, brk = vm + (200 - vm) * max(0.0, q - 0.35) / 0.65, 0.0
                st = 0.4 * math.sin(math.pi * min(1.0, q * 1.05)) if q < 0.95 else 0.0
                thr = (1.0 if q > 0.35 else 0.0) if snap else max(0.0, min(1.0, (q - 0.3) / 0.35))
                if late and q < 0.45:
                    brk = 0.4
        return v, thr, brk, st

    def frame(self, v, thr, brk, st, **kw):
        k = dict(fuel=30.0, track_len=L, session="practice", wheel_kmh=[v] * 4)
        k.update(self.extra)
        k.update(kw)
        f = sc.Frame(self.game, self.track, self.car, self.laps, self.pct, v, thr, brk, st, 3, 5000.0, self.cur, self.last,
                     k.pop("in_pit", False), k.pop("off_track", False), **k)
        self.coach.update(f, self.t)
        return f

    def step(self, v):
        self.t += DT
        self.cur += DT
        self.pct += v / 3.6 * DT / L
        if self.pct >= 1.0:
            self.pct -= 1.0
            self.laps, self.last, self.cur = self.laps + 1, self.cur, 0.0

    def drive(self, laps=1.0, pace=1.0, off_at=None, **style):
        goal = self.laps + self.pct + laps
        while self.laps + self.pct < goal - 1e-9:
            v, thr, brk, st = self.want(self.pct, **style)
            v *= pace
            self.frame(v, thr, brk, st, off_track=off_at is not None and abs(self.pct - off_at) < 0.01)
            self.step(v)
        return self

    def new(self):
        out, self.said[:] = list(self.said), []
        return " | ".join(out)


# --- greeting, plain words and the lessons ---------------------------------------------------------------------
s = Sim()
s.drive(1.02)
a = s.new()
check("Hello Sam. This is Test Ring" in a and "Lesson 1, a clean lap" in a, f"greeting and the first lesson: {a[:200]}")
check("Lesson 1 done" in a and "Next, lesson 2, braking in a straight line" in a, "a clean lap passes lesson 1")
check((s.ov.last("goal") or "").startswith("Lesson 2 of 5"), f"the lesson is on the Live tab: {s.ov.last('goal')}")
s.drive(1, turn_in_braking=True)
a = s.new()
check("Lesson 2, braking in a straight line" in a and "0 of 5 corners were right" in a and "Turn " in a, f"braking with the wheel turned doesn't pass: {a}")
check(s.cfg["lesson"] == 1, "still on lesson 2")
s.drive(1)
a = s.new()
check("Lesson 2 done" in a and s.cfg["lesson"] == 2, f"straight-line braking passes: {a}")
s.drive(1, late=True)
a = s.new()
check("Lesson 3, finishing your braking" in a and s.cfg["lesson"] == 2, f"braking into the corner doesn't pass lesson 3: {a}")
s.drive(1)
check(s.cfg["lesson"] == 3, "done braking before the turn passes lesson 3")
s.new()
s.drive(1, snap=True)
a = s.new()
check("Lesson 4, squeezing the throttle: 0 of 5" in a and s.cfg["lesson"] == 3, f"stamping on the throttle doesn't pass lesson 4: {a}")
s.drive(1)
check(s.cfg["lesson"] == 4, "a smooth throttle passes lesson 4")
s.new()
s.coach.rookie.streak = []
s.drive(1, pace=0.9)
check("2 more clean laps" in s.new(), "lesson 5 counts the laps")
s.drive(1)
s.new()
s.drive(1)
a = s.new()
check("seconds apart" in a and s.cfg["lesson"] == 4, f"uneven laps don't pass: {a}")
s.drive(1)
a = s.new()
check("Lesson 5 done" in a and "all five lessons" in a and s.cfg["lesson"] == 5, f"three alike pass: {a}")
check(not (s.ov.last("goal") or "").startswith("Lesson"), "the lesson line goes away when they're done")
s.drive(2, pace=0.97)
b = s.new()
everything = " ".join((a, b))
check(not re.search(r"\btenths?\b|\bhundredths\b|delta|apex|rotate|trail|baseline|purple", everything, re.I), f"no racing jargon: {b}")
s2 = Sim(lesson=1)
s2.extra = {}
want0 = s2.want
s2.want = lambda p, **k: want0(p, **k)[:3] + (0.0,)
s2.drive(1.02)
a = s2.new()
check("doesn't tell me how far you turn the wheel" in a and s2.cfg["lesson"] == 3, f"no steering from the sim: {a[-200:]}")
check(s.ov.last("setup_popup") in (None, False), "no setup sheet opens")

s = Sim()
s.drive(1.02, off_at=0.5)
a = s.new()
check("went off the track" in a and s.cfg["lesson"] == 0, f"a first lap with an off doesn't pass lesson 1: {a[-150:]}")
s.drive(1)
s.new()
s.drive(1, off_at=0.5)
a = s.new()
check("doesn't count" in a and "Lesson" not in a, f"an invalid lap is met with calm: {a}")
s = Sim(new=False)
s.drive(2.02)
a = s.new()
check("Radio check, Sam" in a and "Lesson" not in a and "Clean lap. Well done" not in a, "without new-driver mode nothing changes")

# steering in degrees, or upside down, or missing altogether
base = {k: [] for k in ("speed", "thr", "brk", "t", "steer")}
q = Sim()
t = 0.0
for b in range(BINS):
    v, th, br, st = q.want(b / BINS)
    for k, x in zip(("speed", "thr", "brk", "t", "steer"), (v, th, br, t, st)):
        base[k].append(x)
    t += L / BINS / (v / 3.6)
for name, m in (("degrees", 450.0), ("reversed", -1.0), ("tiny", 0.02)):
    lap = dict(base, steer=[x * m for x in base["steer"]])
    check(sc.lesson_check(1, lap)[0] == 5 and sc.lesson_check(2, lap)[0] == 5, f"lessons with {name} steering")
check(sc.lesson_check(1, dict(base, steer=[0.0] * BINS)) is None, "no steering from the sim: not judged")
check(sc.lesson_check(3, dict(base, thr=[1.0] * BINS)) is None, "never off the throttle: not judged")
shift = list(base["thr"])
for a_, _v in CORNERS:                          # a foot off the throttle for each upshift
    for x in (0.030, 0.038):
        k = int((a_ + x) * BINS)
        while base["t"][k] < base["t"][int((a_ + x) * BINS)] + 0.3:
            shift[k] = 0.0
            k += 1
check(sc.lesson_check(3, dict(base, thr=shift))[:2] == (5, 5), f"lifting to change gear is fine: {sc.lesson_check(3, dict(base, thr=shift))}")
spin = [0] * BINS
for a_, _v in CORNERS:
    for k in range(int(a_ * BINS), int((a_ + 0.02) * BINS)):
        spin[k] = 1
check(sc.lesson_check(3, dict(base, spin=spin))[0] < 3, "wheelspin doesn't pass the throttle lesson")

# --- the glossary ---------------------------------------------------------------------------------------------
names = [n for n, _p, _t in sc.GLOSSARY]
check(len(names) == len(set(names)) and len(names) >= 45, f"{len(names)} terms, none twice")
for n, _p, text in sc.GLOSSARY:
    if sc.explain_term(n) != text:
        check(False, f"asking for {n!r} explains it: {sc.explain_term(n)}")
check(all(t.endswith(".") and t.count(". ") == 0 and len(t) < 175 for _n, _p, t in sc.GLOSSARY), "one sentence each")
s = Sim()
L_ = s.conv.local
s.voice.say("Turn 3, trail the brake to the apex and mind the understeer.", 0.0)
seen = [L_("what does that mean")]
for _ in range(4):
    s.voice.say(seen[-1], 0.0, "answer")
    seen.append(L_("what do you mean by that"))
check(len({*seen}) >= 3 and "Trail braking" in seen[0] and any("Understeer" in x for x in seen) and any("The apex" in x for x in seen)
      and any("all the racing words" in x for x in seen), f"asked again, the next term: {seen}")
for q_, w in (("what does understeer mean", "front tyres"), ("what does the blue flag mean?", "lap you"),
              ("what do the flags mean", "Yellow"), ("what is trail braking", "slowly"), ("what's an undercut", "fresh tyres"),
              ("coach, what does ABS mean", "ABS stops"), ("what does T C mean", "Traction control"),
              ("explain oversteer", "rear tyres"), ("what do you mean by apex", "closest")):
    r = L_(q_)
    check(bool(r) and w in r, f"{q_!r} -> {r}")
for q_ in ("what's the brake bias", "what's my personal best", "what's the delta", "what are the pressures", "what's the flag",
           "explain the pit window", "explain my consistency", "what's the tc", "what's the ride height", "what happened"):
    r = L_(q_)
    check(r is None or not any(r == t for _n, _p, t in sc.GLOSSARY), f"{q_!r} asks about this car, not for a definition: {r}")
for q_ in ("what's brake bias", "what's a delta", "what's the apex", "explain trail braking", "explain the undercut"):
    check(any(L_(q_) == t for _n, _p, t in sc.GLOSSARY), f"{q_!r} is explained")
check("save fuel" in sc.explain_line("Lift and coast hard.")[1] and "overtake" in sc.explain_line("Virtual safety car. Keep to the delta.")[1],
      "the right term comes first")
for q_ in ("what's the weather like", "what is the best line here", "what does he mean", "what's my pace", "what are you doing"):
    check(not any(r == t for _n, _p, t in sc.GLOSSARY for r in (L_(q_),)), f"{q_!r} isn't taken for a term")

# --- radio commands ---------------------------------------------------------------------------------------------
s = Sim(new=False)
s.drive(0.1)
L_ = s.conv.local
r = L_("i'm new to this")
check(s.cfg["new_driver"] and "one thing at a time" in r and "Lesson 1" in r and s.ov.last("new_driver") is True, f"switched on by voice: {r}")
check("Lesson 1" in L_("what's my lesson") and "Lesson 2" in L_("skip the lesson") and "Lesson 2" in L_("repeat the lesson")
      and "Lesson 1" in L_("start the lessons again"), "lesson commands")
check("is on" in L_("turn beginner mode on"), "beginner mode on, the other way round")
check("off" in L_("turn off new driver mode") and not s.cfg["new_driver"] and s.ov.last("new_driver") is False, "and off")
check("New-driver mode is on. Lesson 1" in L_("next lesson") and s.cfg["new_driver"], "asking for a lesson switches it on")
check("Abarth 500" in L_("where should i start") and "Abarth 500" in L_("what car should i start with"), "where to start")
check("finish" in L_("any tips for my first race") and "Start from the back" in L_("first race tips"), "first race tips")
ran = []
s.conv.pedal_check = lambda: ran.append(1)
check(L_("check my pedals") == "Stop the car first, then ask me again.", "no pedal check at speed")
s.coach.last_frame.speed = 0.0
check(L_("check my wheel and pedals") == "" and ran == [1], "standing still, it starts")
s.coach.last_frame.speed = 100.0
for q_ in ("i am new tyres", "should i turn the fuel down", "what's the lap time", "check my tyres", "check my wheel button",
           "i'm not sure", "turn on the lights", "race strategy", "should i take tc 2", "should i reduce tc in the wet", "is this an easy track", "tips with race fuel", "how much fuel do i need"):
    check(s.conv._new_driver_cmd(q_) is None, f"{q_!r} isn't one of these commands")
check(L_("pit window") and "group of laps" not in (L_("what's the pit window") or ""), "a question about this race isn't a definition")
for cmd in sc.Conversation.AI_COMMANDS:
    check(s.conv.local(cmd.replace("N", "3").replace("M", "5")) is not None or cmd == "after race debrief", f"AI command {cmd!r} works")

# --- why the car spun -------------------------------------------------------------------------------------------


def crash(kind, new=False, no_wheels=False, **cfg):
    """Lap once, then lose it at the third corner. Returns what was said about it."""
    s = Sim(new=new, lesson=5, **cfg)
    s.drive(1.2)
    while s.pct < 0.44:
        v, th, br, st = s.want(s.pct)
        s.frame(v, th, br, st)
        s.step(v)
    s.new()
    v, st, thr, brk = 120.0, 0.35, 0.7, 0.0
    for k in range(int(9 / DT)):
        x = k * DT
        kw = {}
        slide = x > 1.0
        if kind == "lift":
            thr, brk = (0.7 if x < 0.8 else 0.0), 0.0
        elif kind == "brake":
            thr, brk = 0.0, 0.7
        elif kind == "power":
            thr = 0.0 if x < 0.4 else 1.0 if x < 1.6 else 0.0
            kw["wheel_kmh"] = [v, v, v * 1.4 + 6, v * 1.4 + 6] if 0.5 < x < 1.6 else [v] * 4
        elif kind == "lock":
            thr, brk, slide = 0.0, 1.0, False
            kw = {"wheel_kmh": [0.0, 0.0, v, v], "off_track": x > 1.0}
        elif kind == "off":
            thr, slide = 0.2, False
            kw = {"off_track": x > 1.0}
        elif kind == "clean stop":
            thr, brk, slide, st = 0.0, 0.5, False, 0.0
        elif kind in ("wall", "contact"):
            slide = False
            if kind == "contact":
                kw = {"others": [(2.0, 0.0, 1.0)], "pos": (0.0, 0.0, 0.0)}
        elif kind == "unclear":
            thr = 0.4
        steer = (0.35 if x < 1.05 else -0.5 if x < 1.6 else 0.5 if x < 2.2 else 0.0) if slide or x <= 1.0 and kind not in ("clean stop",) else st
        if slide and x < 2.6 and "wheel_kmh" not in kw and kind in ("lift", "brake", "unclear"):
            kw["wheel_kmh"] = [v * 0.6] * 4       # sideways: the wheels turn slower than the car moves
        if no_wheels:
            kw["wheel_kmh"] = None
        if kind in ("wall", "contact"):
            v = 120.0 if x < 1.0 else max(0.0, 20.0 - 20 * (x - 1.0))
        elif x > 1.0 or brk:
            v = max(0.0, v - 45 * DT)
        s.frame(v, thr, brk, steer, **kw)
        s.step(v)
    return s, s.new()


for kind, words in (("lift", "you lifted off mid-corner. Next time, keep a little throttle"), ("brake", "braking hard with the wheel turned"),
                    ("power", "rear wheels spun"), ("lock", "locked the front wheels"), ("off", "went off the edge of the track"),
                    ("contact", "contact with another car"), ("unclear", "can't see a clear cause"), ("wall", "You hit something")):
    s, a = crash(kind)
    check(a.count(words) == 1, f"{kind}: {a[-230:]}")
    check(words in s.conv.local("why did i spin") and "In turn 3" in s.conv.local("why did i crash"), "  and asked again, with the corner")
s, a = crash("clean stop")
check("rear" not in a and "hit" not in a and "haven't seen a spin" in s.conv.local("why did i spin"), f"just stopping isn't a spin: {a}")
s, a = crash("lift", spin_explainer=False)
check("lifted off" not in a and "lifted off" in s.conv.local("why did i spin"), "switched off: only when asked")
s, a = crash("lift", new=True)
s.drive(1)
b = s.new()
check("Clean lap" not in b and "got going again" in b, f"a lap with a spin isn't called clean: {b}")
s = Sim(new=False)
s.drive(1.5)
s.new()
s.pct, v = 0.01, 0.0                           # put back in the pits by the game
for _ in range(180):
    s.frame(0.0, 0.0, 0.0, 0.0, in_pit=True)
    s.step(0.0)
check(s.coach.rookie.last_spin is None, "going back to the pits isn't a crash")
s = Sim(new=False, game="F1 25", car="Ferrari")
s.drive(1.1)
for k in range(300):                           # the hardest braking there is: 6 g
    v = max(60.0, 330.0 - 6 * 9.81 * 3.6 * k * DT)
    s.frame(v, 0.0, 1.0, 0.0)
    s.step(v)
check(s.coach.rookie.last_spin is None, "Formula 1 braking isn't a crash")

# ordinary driving that must not be called a spin or a crash


def seg(s, secs, v, steer=lambda x: 0.0, **kw):
    """Drive for a while: v and steer are functions of the seconds passed."""
    for k in range(int(secs / DT)):
        x = k * DT
        s.frame(max(0.0, v(x)), kw.get("thr", 0.0), kw.get("brk", 0.0), steer(x), off_track=kw.get("off", lambda x: False)(x))
        s.step(max(0.0, v(x)))


def flick(x):
    return 0.35 if x < 0.6 else -0.35


def fresh(wheels=True, **ex):
    s = Sim(new=False)
    s.extra = dict(ex) if wheels else dict(ex, wheel_kmh=None)
    s.drive(1.91)
    seg(s, 1.5, lambda x: 200 - 60 * x, brk=0.5)
    return s


for wheels in (True, False):
    w = "" if wheels else " (no wheel speeds)"
    for dec in (20, 30, 45):
        s = fresh(wheels)
        seg(s, 1.2, lambda x: 110, flick, thr=0.4)
        seg(s, 8, lambda x: 110 - dec * x, brk=0.5)
        check(s.coach.rookie.last_spin is None, f"a chicane, then a stop at {dec} km/h a second{w}")
    s = fresh(wheels)
    seg(s, 8, lambda x: 110 - 20 * x, lambda x: 0.05, brk=0.35, off=lambda x: x > 2)
    check(s.coach.rookie.last_spin is None, f"parking on the grass{w}")
    s = Sim(new=False)
    s.extra = {"session": "race", "position": 5, "cars": 10, "race_laps": 5, **({} if wheels else {"wheel_kmh": None})}
    s.pct = 0.5
    seg(s, 40, lambda x: 90, lambda x: 0.2 * math.sin(4.4 * x), thr=0.3)
    seg(s, 8, lambda x: 90 - 25 * x, brk=0.3)
    check(s.coach.rookie.last_spin is None, f"weaving on the formation lap, then stopping on the grid{w}")
s = Sim(new=False)
seg(s, 10, lambda x: min(110, 20 + 12 * x), lambda x: 0.015 * math.sin(5.6 * x), thr=0.6)
seg(s, 6, lambda x: 110 - 30 * x, lambda x: 0.015 * math.sin(5.6 * x), brk=0.5)
check(s.coach.rookie.last_spin is None, "only tiny corrections so far, then a stop")
s = Sim(new=False)
s.drive(1.05)
s.frame(0.0, 0.0, 0.0, 0.0)                    # one bad frame
s.drive(0.1)
s.pct -= 0.015                                 # rewound 60 m, slower
s.cur -= 3.0
seg(s, 3, lambda x: 90 + 20 * x, thr=1.0)
check(s.coach.rookie.last_spin is None, "one bad frame and a rewind aren't a crash")
s, a = crash("lift", no_wheels=True)
check("lifted off" in a, f"without wheel speeds a lift-off spin still shows: {a}")

# a spin, then back to the pits: the next clean lap is clean
s, a = crash("lift", new=True)
s.pct, s.cur = 0.98, 0.0
for _ in range(120):
    s.frame(0.0, 0.0, 0.0, 0.0, in_pit=True, restart=_ == 0)
    s.step(0.0)
s.drive(1.05)
s.new()
s.drive(1)
a = s.new()
check("got going again" not in a and "lean" in a, f"the next clean lap: {a}")

# --- driving aids ----------------------------------------------------------------------------------------------
s = Sim(game="ACC", car="BMW M4 GT3", lesson=5)
s.extra = {"tc_level": 4, "abs_level": 3}
s.drive(3.02)
check("First give me five clean laps" in s.conv.local("can i turn the traction control down"), "not before five clean laps")
s.new()
s.drive(4)
a = s.new()
check(a.count("Turn traction control down from 4 to 3") == 1, f"offered once it's steady: {a}")
s.extra["tc_level"] = 3
s.drive(0.5)
s.coach.rookie.spins, s.coach.rookie.aid["spins"] = 1, 1
s.drive(0.6)
check("put it back up one step" in s.new(), "spins afterwards: put it back")
s.coach.rookie.streak = [80.0] * 5
s.coach.last_frame.session = "practice"
check("A B S down from 3 to 2" in s.conv.local("should i turn the abs down"), "the other one next time")
s.extra = {"tc_level": 0, "abs_level": 0}
s.drive(0.05)
check("without traction control" in s.conv.local("can i turn the tc down"), "both already off")
s = Sim(new=False)
s.drive(7)
check("one step" not in s.new(), "not offered unasked outside new-driver mode")
check("If you're using traction control" in s.conv.local("am i ready to turn down the traction control"), "asked, in a sim that doesn't show the setting")

# --- force feedback --------------------------------------------------------------------------------------------


def ffb(vals, game="AC"):
    s = Sim(new=False, game=game)
    for k in range(60 * 40):
        s.extra = {"ffb": vals(k) if vals else None}
        s.frame(120.0, 0.5, 0.0, 0.1)
        s.step(120.0)
    return s.conv.local("is my force feedback ok")


check("too strong" in ffb(lambda k: 1.4 * math.sin(k / 20)), "clipping")
check("set well" in ffb(lambda k: 0.8 * math.sin(k / 20)), "good")
check("quite weak" in ffb(lambda k: 0.2 * math.sin(k / 20)), "weak")
check("almost nothing" in ffb(lambda k: 0.0), "off")
check("can't read" in ffb(lambda k: 12.0 * math.sin(k / 20)), "newton metres, not a share: says it can't tell")
check("LMU doesn't tell me" in ffb(None, "LMU"), "a sim that doesn't report it")
check("Drive for a minute" in Sim().conv.local("check my force feedback"), "before driving")

# --- the crew, in plain words ----------------------------------------------------------------------------------
s = Sim()
s.drive(0.1)
crew = sc.Crew(s.cfg, s.voice, s.ov, s.coach) if s.coach.crew is None else s.coach.crew
JARGON = re.compile(r"\bbox\b|undercut|stint|window|lift and coast|short-shift|\bP\d|tenth|\d\.\d|slicks|nurse|strike", re.I)
for line in ("Fuel's critical. Lift and coast hard or we won't make the flag.", "Box this lap or you'll run dry.",
             "Box this lap or you'll run out of energy.", "Two laps of fuel left. Box soon.", "Last lap. Bring it home.",
             "Box this lap, box this lap. Last lap of your fuel window.", "P4. Up a place. Next ahead is Smith, 2.4 up the road.",
             "P12, lost 2 places. Smith is 1.2 ahead.", "Drive-through penalty. Come through the pit lane in the next few laps, no stopping.",
             "Stop-go penalty. Box in the next few laps and serve it.", "5 second time penalty. We need that gap to the car behind.",
             "Track limits strike. That's 2 now. Keep it inside the white lines.", "Heavy damage. Box and get it fixed.",
             "Water temp's critical, 121 degrees. Get out of the tow and short-shift, or you'll cook the engine.",
             "Front left is nearly gone, 85 percent worn. Think about a stop.", "Virtual safety car. Keep to the delta, no overtaking.",
             "It's getting wet out there. Good time to make a pit stop this lap for wets.",
             "Rain's stopped and the line is drying. Good time to pit for slicks.",
             "Car behind is Smith, 0.8 back and closing. Watch your mirrors."):
    got = crew._for_rookie(line)
    check(bool(got) and not JARGON.search(got.replace("pit box", "")), f"{line[:40]!r} -> {got}")
for line in ("Pit window is open and you're losing time in traffic. Good time to make a pit stop this lap for the undercut.",
             "Fuel update. We can now run to lap 14 before the stop.", "Good stint out there. Best lap was 1:27.2. Bring her back to the pits.",
             "Energy's the limit this stint, not fuel. About 4 laps of energy.", "Front left is at 50 percent wear."):
    check(crew._for_rookie(line) is None, f"left out: {line[:50]!r}")

# --- where to start, and the first race -------------------------------------------------------------------------
for g in sc.FIRST_DRIVES:
    car, track = sc.FIRST_DRIVES[g]
    check(sc.hard_start(g, track, car) is None, f"{g}: {car} at {track} isn't called hard")
check("Nordschleife" in (sc.hard_start("AC", "ks_nordschleife", "ks_abarth500") or "") and
      "Formula 1" in (sc.hard_start("AC", "monza", "ks_ferrari_sf15t") or "") and
      all(sc.hard_start("AC", "monza", x) for x in ("lotus_exos_125", "rss_formula_hybrid_2022", "ks_lotus_72d")) and
      sc.hard_start("AMS2", "monza", "Formula Vee") is None and sc.hard_start("AC", "monza", "tatuusfa1 f4") is None and
      sc.hard_start("F1 25", "Austria", "Ferrari") is None and sc.hard_start("ACC", "nurburgring", "BMW M4 GT3") is None, "hard cars and tracks")
s = Sim(track="ks_nordschleife", car="ks_ferrari_sf15t")
s.drive(0.05)
a = s.new()
check("hard place to start" in a and "Abarth 500" in a, f"warned: {a[-300:]}")
s2 = Sim(track="ks_nordschleife", car="ks_ferrari_sf15t", hard_warned=s.cfg["hard_warned"])
s2.drive(0.05)
check("hard place" not in s2.new(), "only once")

s = Sim(lesson=1)
s.v = 0.0
s.pct = 0.985
s.extra = {"session": "race", "position": 12, "cars": 12, "race_laps": 2, "others": [(30.0, 0.0, 30.0)], "pos": (0.0, 0.0, 0.0),
           "right": (1.0, 0.0)}
for _ in range(60 * 50):
    s.frame(0.0, 0.0, 0.0, 0.0)
    s.step(0.0)
a = s.new()
check("Your aim in a first race is to finish" in a and "lights go out" in a and "Lesson" not in a, f"first race: {a}")
check("Strategist" not in a and "Fuel" not in a, "no setup or strategy talk")
s.extra["flag"] = "yellow"
s.drive(0.1)
s.extra["flag"] = None
s.drive(0.2)
s.extra["flag"] = "blue"
s.drive(0.05)
s.extra["flag"] = None
a = s.new()
check("something has happened just ahead" in a and "about to be lapped" in a, f"flags explained the first time: {a}")
s.extra["flag"] = "yellow"
s.drive(0.2)
s.extra["flag"] = None
check("something has happened" not in s.new(), "and only the first time")
s.drive(2.5)
s.extra["race_over"] = True
for _ in range(60 * 8):
    s.frame(0.0, 0.0, 0.0, 0.0)
    s.t += DT
a = s.new()
check("first race finished" in a and "Well done, Sam" in a and s.cfg["races_finished"] == 1, f"the end: {a[-400:]}")
check("You finished 12th out of 12" in a and "tenths" not in a, "a plain debrief")
s = Sim(game="TEST")
s.extra = {"session": "race", "position": 5, "cars": 12, "race_laps": 1}
s.drive(1.2)
check(s.cfg["races_finished"] == 0, "the demo isn't a first race")
s = Sim(races_finished=3)
s.extra = {"session": "race", "position": 5, "cars": 12, "race_laps": 5}
s.drive(0.2)
check("Your aim in a first race" not in s.new(), "after three races it stops")

# --- second review: spins that went unexplained, and answers about the wrong one --------------------------------
s, a = crash("power")
check(s.coach.rookie.smax < 0.45, f"a spin's own opposite lock isn't normal steering: {s.coach.rookie.smax}")
check("last one was on lap" not in s.conv.local("why did i spin"), "a fresh spin")
for _ in range(120):
    s.frame(0.0, 0.0, 0.0, 0.0, in_pit=True, restart=_ == 0)
    s.step(0.0)
s.pct, s.cur = 0.98, 0.0
s.drive(3.05)
check("last one was on lap" in s.conv.local("why did i spin"), "an old spin is answered with its lap")
check("rear" not in (s.conv.local("why did i go off") or ""), "and isn't the reason for going off now")
for v0, dec, words in ((84, 18, "still braking"), (134, 22, "still braking")):
    s = fresh()
    seg(s, 1.5, lambda x: v0, lambda x: 0.05, brk=0.6)
    seg(s, 9, lambda x: v0 - dec * x, lambda x: 0.05, brk=0.6, off=lambda x: True)
    check(s.coach.rookie.last_spin and words in s.coach.rookie.last_spin["text"], f"off at {v0} km/h, slowed by grass: {s.coach.rookie.last_spin}")
s = fresh()                                    # frozen hands: no opposite lock, but the rear wheels show it was sideways
for k in range(int(6 / DT)):
    v = max(0.0, 110.0 - 25 * k * DT)
    s.frame(v, 0.0, 0.0, 0.35, wheel_kmh=[v * 0.6, v * 0.6, v * 0.5, v * 0.5])
    s.step(v)
check(s.coach.rookie.last_spin is not None, "a spin with no correction")
crew = Sim().coach.crew
for said, want in (("Box this lap or you'll run dry.", "nearly out of fuel"), ("Box this lap. We still owe a stop.", "good time for your pit stop"),
                   ("Pits are open. Box this lap. We still owe a stop.", "good time for your pit stop"),
                   ("Pits are closed. Box when they open. We still owe a stop.", "pits are closed for now"),
                   ("Pits are closed. Hold the stop and box when they open.", "pits are closed for now"),
                   ("Box when the pits open. We still owe a stop.", "when they open")):
    check(want in (crew._for_rookie(said) or ""), f"{said} -> {crew._for_rookie(said)}")
slow = {"thr": [0.8] * sc.BINS, "t": [k * 0.04 for k in range(sc.BINS)], "brk": [0.0] * sc.BINS, "speed": [100.0] * sc.BINS, "steer": [0.1] * sc.BINS}
s = Sim(lesson=3)
s.drive(1.05)
s.coach.cfg["lesson"] = 3
got = s.coach.rookie._lesson_lap(slow)
check(got and "never pressed the throttle all the way" in got[0], f"lesson 4 never at full throttle: {got}")

# --- readers ---------------------------------------------------------------------------------------------------
f = sc.Frame("AC", "t", "c", 0, 0.5, 100.0, 0, 0, 0, 1, 1.0, 1.0, 0.0, False, False, ffb=float("nan"), tc_level=500, abs_level=2)
f = sc._sane_frame(f)
check(f.ffb is None and f.tc_level is None and f.abs_level == 2, "impossible values are dropped")
check("SteeringWheelPctTorque" in sc.IRacingReader.WANT, "iRacing's steering force is read")
r = sc.RF2Reader()
r.t = r.s = b"\0" * 64
r.ff = struct.pack("<IId", 4, 4, -0.62)
r._versions = lambda s_, t_: (1, 1)
r._read = lambda s_, t_: sc.Frame("rFactor 2", "t", "c", 0, 0.5, 100.0, 0, 0, 0, 1, 1.0, 1.0, 0.0, False, False)
check(abs(r.read().ffb + 0.62) < 1e-9, "rFactor 2's force value")
cfg = sc._sane_config({**sc.DEFAULT_CONFIG, "lesson": "x", "races_finished": -3, "hard_warned": [1, "a"], "new_driver": "yes"}) or None


# the cause of a spin, however quickly the driver catches it, with and without wheel speeds from the sim
def ramp(t, pts):
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if a <= t <= b:
            return x + (y - x) * (t - a) / (b - a) if b > a else y
    return pts[-1][1]


def spun(kind, react, wheels, panic=None):
    s = Sim(new=False, lesson=5)
    s.drive(1.2)
    while s.pct < 0.43 or s.want(s.pct)[0] > 91:
        v, th, br, st = s.want(s.pct)
        s.frame(v, th, br, st)
        s.step(v)
    s.new()
    v, t0, go, back = 90.0, 2.0, 2.15, 2.15 + react
    for k in range(9 * 60):
        x, brk = k / 60, 0
        if kind == "power":
            thr = ramp(x, [(0, 0), (t0, 0), (t0 + 0.15, 1), (back + 0.2, 1), (back + 0.3, 0), (9, 0)])
        elif kind == "lift":
            thr = ramp(x, [(0, 0.7), (t0, 0.7), (t0 + 0.05, 0), (9, 0)])
        else:
            thr = ramp(x, [(0, 0.6), (t0 - 0.1, 0.6), (t0 - 0.05, 0), (9, 0)])
            brk = ramp(x, [(0, 0), (t0, 0), (t0 + 0.05, 0.8), (9, 0.8)])
        if panic is not None and x > go + panic:      # a stamp on the brake once the car is already sliding
            thr, brk = 0, 0.9
        w = [v, v, v * 1.4 + 6, v * 1.4 + 6] if kind == "power" and go < x < back + 0.3 else [v * (0.6 if x > go + 0.1 else 1)] * 4
        if x > go + 0.1:
            v = max(0, v - 40 / 60)
        elif kind == "brake" and x > t0:
            v -= 30 / 60
        s.frame(v, thr, brk, ramp(x, [(0, 0.0), (0.4, 0.35), (back, 0.35), (back + 0.25, -0.5), (back + 0.8, -0.5), (back + 1.1, 0), (9, 0)]),
                wheel_kmh=w if wheels else None)
        s.step(v)
    ls = s.coach.rookie.last_spin
    return ls and ls["what"]


for kind in ("power", "lift", "brake"):
    got = [spun(kind, x / 10, True) for x in range(1, 7)]
    check(got == [kind] * 6, f"a spin from {kind}, caught after 0.1 to 0.6 s: {got}")
for kind in ("power", "lift"):
    got = [spun(kind, hands, True, foot) for hands in (0.35, 0.45, 0.6) for foot in (0.2, 0.3, 0.4)]
    check(got == [kind] * 9, f"a spin from {kind}, then a foot on the brake: {got}")

# iRacing shares no wheel speeds: the throttle has to tell a power spin from a lift
for kind in ("power", "lift"):
    got = [spun(kind, x / 10, False) for x in range(1, 7)]
    check(got == [kind] * 6, f"no wheel speeds, a spin from {kind}: {got}")
got = [spun("power", hands, False, foot) for hands in (0.35, 0.45, 0.6) for foot in (0.2, 0.3, 0.4)]
check(set(got) <= {"power", None}, f"...then a foot on the brake: called power or not named, never the brakes: {got}")


def braked_in(lift_to_brake, straight, hands):
    """Flat out, off the throttle, brake in a straight line, turn in still braking: the rear goes."""
    s = Sim(new=False, lesson=5)
    s.drive(1.2)
    while s.pct < 0.40:
        v, th, br, st = s.want(s.pct)
        s.frame(v, th, br, st)
        s.step(v)
    s.new()
    v, t_brk = 200.0, 1.5 + lift_to_brake
    turn = t_brk + straight
    go, back = turn + 0.3, turn + 0.3 + hands
    for k in range(8 * 60):
        x = k / 60
        brk = 0.8 if x > t_brk else 0
        w = [v * (0.6 if x > go + 0.1 else 1)] * 4
        v = max(0, v - (45 if brk else 0) / 60)
        s.frame(v, 1.0 if x < 1.5 else 0.0, brk, ramp(x, [(0, 0.0), (turn, 0.0), (turn + 0.2, 0.35), (back, 0.35), (back + 0.25, -0.5), (back + 0.8, -0.5),
                                                          (back + 1.1, 0), (9, 0)]), wheel_kmh=w)
        s.step(v)
    ls = s.coach.rookie.last_spin
    return ls and ls["what"]


def braked_twice(dip, blip):
    """Off the throttle with the wheel already turned, hard on the brake, the rear steps out; the pedal is eased for a moment
    and pressed again, with or without a blip of the throttle for a downshift."""
    s = Sim(new=False, lesson=5)
    s.drive(1.2)
    while s.pct < 0.40:
        v, th, br, st = s.want(s.pct)
        s.frame(v, th, br, st)
        s.step(v)
    s.new()
    v = 190.0
    for k in range(7 * 60):
        x = k / 60
        brk = 0.0 if x < 1.55 else 0.1 if dip <= x < dip + 0.1 else 0.85
        gas = 1.0 if x < 1.5 else 0.6 if blip and 1.75 <= x < 1.85 else 0.0
        w = [v, v, v * 0.6, v * 0.6] if x > 1.95 else [v * 0.97] * 4
        v = max(0, v - (45 if brk > 0.5 else 0) / 60)
        s.frame(v, gas, brk, ramp(x, [(0, 0.0), (1.1, 0.0), (1.4, 0.35), (2.15, 0.35), (2.4, -0.5), (3.0, -0.5), (3.4, 0), (9, 0)]), wheel_kmh=w)
        s.step(v)
    ls = s.coach.rookie.last_spin
    return ls and ls["what"]


got = [braked_twice(a, b) for a in (2.0, 2.1, 2.2) for b in (False, True)]
check(got == ["brake"] * 6, f"braking hard in a bend is a braking spin, also when the pedal is eased or the throttle blipped: {got}")


def floored_out(trail, press):
    """Brake, turn in, too much throttle on the way out: the rears spin up, and then a foot goes to the brake."""
    s = Sim(new=False, lesson=5)
    s.drive(1.2)
    while s.pct < 0.40:
        v, th, br, st = s.want(s.pct)
        s.frame(v, th, br, st)
        s.step(v)
    s.new()
    v = 170.0
    for k in range(7 * 60):
        x = k / 60
        gas, foot, late = 1.0 if x < 0.5 or 2.1 < x < 2.5 else 0.0, 2.5 + press, x > 2.6
        brk = 0.8 if 0.6 < x < 1.4 else 0.35 if trail and 1.4 <= x < 1.9 else 0.9 if x > foot else 0.0
        w = [v, v, v * 1.4, v * 1.4] if 2.2 < x < 2.8 else [v] * 4
        v = max(0, v - (60 if brk > 0.5 else 15 if brk else 0) / 60)
        s.frame(v, gas, brk, ramp(x, [(0, 0.0), (1.3, 0.0), (1.6, 0.35), (2.6, 0.35), (2.8, -0.5), (3.4, -0.5), (3.8, 0), (9, 0)]), wheel_kmh=w)
        s.step(v)
    ls = s.coach.rookie.last_spin
    return ls and ls["what"]


got = [floored_out(a, b) for a in (False, True) for b in (0.05, 0.2)]
check(got == ["power"] * 4, f"too much throttle and then a foot on the brake is a throttle spin: {got}")
got = [braked_in(a, b, c) for a in (0.05, 0.25) for b in (0.0, 0.4, 0.9) for c in (0.2, 0.4)]
check(got == ["brake"] * 12, f"braking on the straight and on into the corner is a braking spin, not a lift: {got}")
got = [spun("power", x / 10, False) for x in range(1, 7)]
check(not set(got) & {"lift", "brake"}, f"no wheel speeds: too much throttle is never called a lift: {got}")


# lesson 4 with downshift blips in the throttle: they're not the exit
def exits(on_s, blip, trail=0.0):
    A, k = [[0.0] * BINS for _ in range(5)], 0
    spd, thr, brk, t, steer = A
    now = 0.0
    for k in range(BINS):
        p = k / BINS
        c = next((c for c, _ in CORNERS if c - 0.03 <= p < c + 0.09), None)
        spd[k], thr[k], brk[k], steer[k] = 180.0, 1.0, 0.0, 0.0
        if c is not None:
            d = (p - c) * L
            spd[k] = 90.0
            if d < 0:
                thr[k], brk[k] = (blip if -80 < d < -72 or -40 < d < -32 else 0.0), 0.8
            elif d < 40:
                thr[k], steer[k] = 0.0, 0.3
            else:
                thr[k] = min(1.0, 0.02 + (d - 40) / 25.0 / on_s)
                brk[k] = 0.3 * max(0.0, 1 - (d - 40) / 25.0 / trail) if trail else 0.0
                steer[k] = max(0.0, 0.3 - (d - 40) / 600)
        now += L / BINS / (spd[k] / 3.6)
        t[k] = now
    return sc.lesson_check(3, dict(speed=spd, thr=thr, brk=brk, t=t, steer=steer, lock=[0] * BINS, spin=[0] * BINS))


for blip in (0.0, 0.5, 0.95):
    a, b = exits(1.2, blip), exits(0.1, blip)
    check(a[0] == a[1] >= 4 and b[0] == 0 and b[1] >= 4, f"lesson 4 with downshift blips of {blip:.0%}: smooth {a}, stamped {b}")
for trail in (0.3, 0.6, 1.0):
    a, b = exits(0.6, 0.0, trail), exits(0.1, 0.0, trail)
    check(a[0] == a[1] >= 4 and b[0] == 0, f"lesson 4, the left foot still coming off the brake for {trail} s: smooth {a}, stamped {b}")
done()
