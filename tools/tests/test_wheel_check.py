"""The guided wheel and pedal check on simulated wheels: a good set, and each fault it's there to find. No real wheel."""
import math
import random
import time

from _common import check, done, load

sc = load()
W, T, B = ("Wheel#0", 0), ("Wheel#0", 1), ("Wheel#0", 2)


def run(make, game=None, react=0.6, unseen=False):
    """Play a driver who follows the prompts. make(want) turns {brake, throttle, wheel} into axis values."""
    chk, t, step, since = sc.PedalCheck(), 100.0, None, 0.0
    want = {"brake": 0.0, "throttle": 0.0, "wheel": 0.0}
    touched = set()
    while not chk.done and t < 260:
        if chk.step != step:
            step, since = chk.step, t
        talking = t - since < 2.0
        if t - since > react:
            goal = {"brake": 1.0 if step == "brake" else 0.0, "throttle": 1.0 if step == "throttle" else 0.0,
                    "wheel": -0.2 if step == "left" else 0.0}
            for k, g in goal.items():
                want[k] += max(-0.04, min(0.04, g - want[k]))
                if want[k]:
                    touched.add(k)
        axes = make(want)
        if unseen:                              # a driver that reports 0 for a pedal nobody has touched yet
            axes = {a: (v if k in touched else 0.0) for (a, v), k in zip(axes.items(), ("wheel", "throttle", "brake"))}
        chk.feed(t, axes, talking=talking, game=game(want) if game else None)
        t += 0.02
    return chk, t - 100.0


def std(b=lambda x: x, thr=lambda x: x, w=lambda x: x):
    return lambda q: {W: w(q["wheel"]), T: 2 * thr(q["throttle"]) - 1, B: 2 * b(q["brake"]) - 1}


chk, took = run(std())
check(chk.done and not chk.faults() and chk.axis == {"brake": B, "throttle": T, "wheel": W}, f"a good set passes {chk.results}")
check(took < 60, f"in under a minute ({took:.0f} s)")
check("All good" in chk.summary(), "and it says so")
chk, _ = run(std(), unseen=True)
check(chk.done and not chk.faults(), f"axes that read 0 until touched {chk.faults()}")
chk, _ = run(lambda q: {W: q["wheel"], T: 1 - 2 * q["throttle"], B: 1 - 2 * q["brake"]})
check(not chk.faults(), f"pedals that count down {chk.faults()}")
chk, _ = run(lambda q: {W: q["wheel"], T: q["throttle"], B: q["brake"]})
check(not chk.faults(), f"pedals that use half the axis {chk.faults()}")


def one(what, words, *a, **k):
    chk, _ = run(*a, **k)
    bad = chk.faults()
    check(chk.done and len(bad) == 1 and words in bad[0], f"{what}: {bad}")


one("brake stops at 80 %", "only reached 80 percent", std(b=lambda x: 0.8 * x))
one("throttle stops at 70 %", "Your throttle only reached 70 percent", std(thr=lambda x: 0.7 * x))
one("brake doesn't come back", "doesn't go back to zero", std(b=lambda x: 0.08 + 0.92 * x))
one("throttle doesn't come back", "Your throttle doesn't go back", std(thr=lambda x: 0.1 + 0.9 * x))
one("pedals pressed together", "The throttle moved while you pressed the brake",
    lambda q: {W: q["wheel"], T: 2 * max(q["throttle"], 0.3 * q["brake"]) - 1, B: 2 * q["brake"] - 1})
one("combined pedals", "sharing one signal", lambda q: {W: q["wheel"], T: q["throttle"] - q["brake"]})
rnd = random.Random(3)
one("jumpy brake", "jumping about", std(b=lambda x: min(1.0, max(0.0, x + rnd.uniform(0.0, 0.055)))))
one("wheel the wrong way round", "Turning left reads as right", std(w=lambda x: -x))
one("wheel off centre", "isn't centred", std(w=lambda x: x + 0.2))
one("brake not plugged in", "never saw the brake move", lambda q: {W: q["wheel"], T: 2 * q["throttle"] - 1})
one("no wheel turning", "never saw the wheel turn", lambda q: {T: 2 * q["throttle"] - 1, B: 2 * q["brake"] - 1})
one("the game sees half the brake", "LMU only sees 60 percent", std(),
    game=lambda q: (0.6 * q["brake"], q["throttle"], "LMU"))
chk, took = run(lambda q: {W: 0.0})
check(chk.done and len(chk.faults()) == 3 and took < 60, "nothing moves: it still ends, and says so")
check("There is 1 more" in chk.summary(), chk.summary())


# a separate pedal set whose driver reports 0 for every axis until its first message, in any axis order
for order in (("throttle", "brake", "clutch"), ("brake", "throttle", "clutch"), ("clutch", "brake", "throttle"), ("throttle", "brake")):
    awake = []

    def asleep(q, order=order, awake=awake):
        if q["brake"] or q["throttle"]:
            awake.append(1)
        val = {"brake": 2 * q["brake"] - 1, "throttle": 2 * q["throttle"] - 1, "clutch": -1.0}
        return {W: q["wheel"], **{("Pedals#1", i): (val[o] if awake else 0.0) for i, o in enumerate(order)}}
    chk, _ = run(asleep)
    check(chk.done and not chk.faults(), f"pedals that wake up together, {'/'.join(order)}: {chk.faults()}")


def script(plan, make=std()):
    """Like run(), with plan(step, seconds since the request) giving {pedal or wheel: where it should be}."""
    chk, t, step, since = sc.PedalCheck(), 100.0, None, 0.0
    want, asked = {"brake": 0.0, "throttle": 0.0, "wheel": 0.0}, []
    while not chk.done and t < 260:
        if chk.step != step:
            step, since = chk.step, t
        if chk.nag and chk.nag not in asked:
            asked.append(chk.nag)
        goal = plan(step, t - since)
        for k in want:
            g = goal.get(k, 0.0)
            want[k] += max(-0.04, min(0.04, g - want[k]))
        chk.feed(t, make(want), talking=t - since < 2.0)
        t += 0.02
    return chk, asked


FULL = {"brake": 1.0, "throttle": 1.0, "left": -0.2}
HOLD = {"brake_off": ("brake", 1.0), "throttle_off": ("throttle", 1.0), "center": ("wheel", -0.2)}


def slow_to_let_go(wait):
    def plan(step, x):
        if step in FULL:
            return {"wheel" if step == "left" else step: FULL[step]} if x > 1 else {}
        k = HOLD.get(step)
        return {k[0]: k[1]} if k and x < wait else {}
    return plan


for wait in (3, 7, 9, 12):
    chk, asked = script(slow_to_let_go(wait))
    check(chk.done and not chk.faults(), f"letting go {wait} s after the request: {chk.faults()}")
check("Let go of the brake." in asked, "asked again while it's still held")
chk, asked = script(lambda step, x: {"brake": 0.5 if x < 4.5 else 1.0} if step == "brake" and x > 1 else
                    {"throttle": 1.0} if step == "throttle" and x > 1 else {"wheel": -0.2} if step == "left" and x > 1 else {})
check(not chk.faults() and any("Harder" in a for a in asked), f"a brake pressed in two goes: {chk.faults()}")


class FakeControls:
    def __init__(self, axes):
        self.v, self.on = axes, None

    def watch_axes(self, on):
        self.on = on

    def axes(self):
        return self.v


said = []
voice = sc.Voice(sc.load_config(), enabled=False)
voice.log = said.append
voice.idle = lambda now: True
c = FakeControls({})
r = sc.PedalCheckRun.start(c, voice)
check(sc.PedalCheckRun.start(c, voice) is r, "only one check at a time")
end = time.time() + 8
while not r.finished and time.time() < end:
    time.sleep(0.05)
check(r.finished and not r.found and "can't find a wheel" in r.text and c.on is False, "no wheel: says so and stops")
c = FakeControls({W: 0.0, T: -1.0, B: -1.0})
r = sc.PedalCheckRun.start(c, voice)
time.sleep(0.4)
check(any("Take your feet off" in m for m in said), "the request is spoken")
r.stop.set()
r2 = sc.PedalCheckRun.start(c, voice)
time.sleep(0.4)
check(r2 is not r and r.finished and not r2.finished and c.on is True, "closing and starting again gives a fresh check")
c.v = {}
end = time.time() + 9
while not r2.finished and time.time() < end:
    time.sleep(0.05)
check(r2.finished and "lost the wheel" in r2.text, "unplugged half way: says so")
check(math.isfinite(took), "done")
done()
