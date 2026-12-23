"""Mixed-class races and what a pit stop costs: the strategist calls a quicker class catching up and slower
traffic ahead, times each race pit stop, and says when the gap behind makes a stop free."""
import threading

from _common import check, done, load

sc = load()

# --- classes ---------------------------------------------------------------------------------------------------
check(sc.known_class("LMU", "Porsche 963") == "proto" and sc.known_class("LMU", "Ferrari 296 GT3") == "gt3",
      "a prototype and a GT3 are recognised")
check(sc.known_class("AC", "some_unknown_mod") is None and sc.car_class("AC", "some_unknown_mod") == "gt3",
      "an unknown car has no known class (even though starter laps treat it as a GT3)")
check(sc.class_gap("LMU", "Ferrari 296 GT3", "Porsche 963") == (-1, "proto"), "a prototype is a quicker class than a GT3")
check(sc.class_gap("LMU", "Porsche 963", "Ferrari 296 GT3")[0] == 1, "a GT3 is a slower class than a prototype")
check(sc.class_gap("LMU", "Ferrari 296 GT3", "Porsche 911 RSR")[0] == 0, "GTE and GT3 count as the same pace")
check(sc.class_gap("AC", "Ferrari 296 GT3", "some_unknown_mod")[0] is None, "an unknown car is never called a class")
check(sc.class_gap("F1 25", "Ferrari SF-25", "McLaren MCL39")[0] is None, "a single-class sim has no class calls")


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


def crew():
    c = dict(sc.DEFAULT_CONFIG)
    c.update(crew_chatter="off", briefing_mode="off", pit_loss={})
    v = V()
    cr = sc.Crew(c, v, sc.NullOverlay(), log=lambda *a: None)
    cr._first_session_today = lambda f: False
    return cr, v, c


def frame(lap, pct, **k):
    kw = dict(fuel=50.0, session="race", position=5, cars=20, race_laps=30, fuel_cap=100.0)
    in_pit = k.pop("in_pit", False)
    speed = k.pop("speed", 150.0)
    game, car = k.pop("game", "LMU"), k.pop("car", "Ferrari 296 GT3")
    kw.update(k)
    return sc.Frame(game, "spa", car, lap, pct, speed, 1, 0, 0, 4, 7000, pct * 100.0, 100.0 if lap else 0.0, in_pit,
                    False, **kw)


# --- multi-class calls ---------------------------------------------------------------------------------------------
cr, v, cfg = crew()
now = 0.0
proto = {"name": "Proto Pete", "position": 2, "car": "Porsche 963", "distance_m": 40}
gt3 = {"name": "Same Sam", "position": 6, "car": "BMW M4 GT3", "distance_m": 30}
gt4 = {"name": "Slow Sid", "position": 4, "car": "Mercedes-AMG GT4", "distance_m": 35}
for i in range(60):                                         # settle in, nobody near
    cr.update(frame(0, i / 400.0), now)
    now += 1.0
n0 = len(v.out)
for i in range(10):                                         # a prototype arrives behind
    cr.update(frame(0, 0.2 + i / 400.0, car_behind=proto, gap_behind=1.4), now)
    now += 1.0
said = v.out[n0:]
check(sum("Faster class behind" in t for t in said) == 1 and any("prototype" in t and "1.4 back" in t for t in said),
      f"a quicker class closing in is called once ({said})")
n0 = len(v.out)
for i in range(10):                                         # then a same-class car behind, and a GT4 ahead
    cr.update(frame(0, 0.3 + i / 400.0, car_behind=gt3, gap_behind=0.9, car_ahead=gt4, gap_ahead=1.2), now)
    now += 1.0
said = v.out[n0:]
check(sum("Slower class ahead" in t for t in said) == 1 and any("G T 4" in t for t in said)
      and not any("Faster class" in t for t in said), f"slower traffic ahead is called, a same-class rival isn't ({said})")
n0 = len(v.out)
for i in range(60):                                         # the prototype is long gone, then laps us again
    cr.update(frame(0, 0.4 + i / 400.0), now)
    now += 1.0
for i in range(5):
    cr.update(frame(0, 0.6 + i / 400.0, car_behind=proto, gap_behind=1.0), now)
    now += 1.0
check(sum("Faster class behind" in t for t in v.out[n0:]) == 1, "the same car is called again when it comes back later")
# a prototype lapping us: not the next car in the order, but physically right behind (driving along +x)
n0 = len(v.out)
for i in range(6):
    x = 1000.0 + i * 50.0
    f = frame(0, 0.65 + i / 400.0, car_behind=gt3, gap_behind=8.0)
    f.pos = (x, 0.0, 0.0)
    f.others_meta = [{"pos": (x - 15.0, 0.0, 1.0), "name": "Lapping Lou", "position": 1, "car": "Toyota GR010"},
                     {"pos": (x + 18.0, 0.0, -1.0), "name": "Ahead Al", "position": 3, "car": "Peugeot 9X8"}]
    cr.update(f, now)
    now += 1.0
said = v.out[n0:]
check(sum("Faster class behind" in t for t in said) == 1 and not any("Slower class" in t for t in said),
      f"a lapping prototype right behind is called from its position; a prototype ahead isn't traffic ({said})")
cr.cfg["strategist_on"] = False
n0 = len(v.out)
proto2 = dict(proto, name="Other Proto")
for i in range(5):
    cr.update(frame(0, 0.7 + i / 400.0, car_behind=proto2, gap_behind=1.0), now)
    now += 1.0
check(not any("class" in t for t in v.out[n0:]), "no class calls with the strategist switched off")

# --- pit stop cost ---------------------------------------------------------------------------------------------------
cr, v, cfg = crew()
now = 0.0
for lap in range(4):                                        # 100 s laps
    for s in range(100):
        cr.update(frame(lap, s / 100.0), now)
        now += 1.0
check(cr.pit_loss(frame(4, 0.0)) is None, "no pit stop cost before one has been timed")
# pit lane from 0.95 of lap 4 to 0.05 of lap 5: 10 % of the lap (10 s at racing speed), but it takes 38 s
cr.update(frame(3, 0.95, in_pit=True, speed=60.0), now)
now += 1.0
for i in range(7):
    cr.update(frame(3, 0.95 + i * 0.005, in_pit=True, speed=60.0), now)
    now += 1.0
for i in range(22):                                         # stationary in the box, refuelling
    cr.update(frame(3, 0.99, in_pit=True, speed=0.0, fuel=20.0 + i * 2.0), now)
    now += 1.0
for i in range(7):
    cr.update(frame(4, 0.01 + i * 0.005, in_pit=True, speed=60.0, fuel=64.0), now)
    now += 1.0
now += 1.0
cr.update(frame(4, 0.05, fuel=64.0), now)
loss = cr.pit_loss(frame(4, 0.05))
check(loss is not None and abs(loss - 28.0) < 2.5, f"a 38 s pit visit over 10 s of track costs about 28 s (measured {loss})")
check(any("Stop done. That cost about" in t for t in v.out), "the strategist says what the stop cost")
check(cfg["pit_loss"].get("LMU|spa") == loss, "the cost is kept for this sim and track")
f = frame(6, 0.5, gap_behind=40.0)
check(cr._free_stop(f)[1] is True and "free stop" in cr._free_stop(f)[0], "a 40 s gap behind makes the next stop free")
f = frame(6, 0.5, gap_behind=12.0)
check(cr._free_stop(f)[1] is False and "come out behind" in cr._free_stop(f)[0], "a 12 s gap doesn't")
check(cr._free_stop(frame(6, 0.5)) is None, "no claim without a gap")

# back to the garage and out again isn't a pit stop
cr, v, cfg = crew()
now = 0.0
for lap in range(3):
    for s_ in range(100):
        cr.update(frame(lap, s_ / 100.0), now)
        now += 1.0
for i in range(25):                                         # teleported to the box, sitting there
    cr.update(frame(3, 0.97, in_pit=True, speed=0.0), now)
    now += 1.0
for i in range(8):
    cr.update(frame(3, 0.97 + i * 0.003, in_pit=True, speed=60.0), now)
    now += 1.0
cr.update(frame(4, 0.02), now)
check(cr.pit_loss(frame(4, 0.02)) is None, "a jump back to the garage isn't timed as a pit stop")

# a drive-through (never stationary) and a practice stop aren't timed
cr, v, cfg = crew()
now = 0.0
for lap in range(3):
    for s in range(100):
        cr.update(frame(lap, s / 100.0), now)
        now += 1.0
for i in range(20):
    cr.update(frame(3, 0.9 + i * 0.005, in_pit=True, speed=60.0), now)
    now += 1.0
cr.update(frame(4, 0.02), now)
check(cr.pit_loss(frame(4, 0.02)) is None, "a drive-through isn't taken for a pit stop")

# --- config and the radio question --------------------------------------------------------------------------------------
c2 = dict(sc.DEFAULT_CONFIG)
c2["pit_loss"] = {"LMU|spa": 27.5, "bad": "x", "silly": 900, "neg": -3}
sc._sane_config(c2) if hasattr(sc, "_sane_config") else None
R = sc.Conversation._RE_PIT_COST
check(all(R.search(t) for t in ("how long is a pit stop", "what does a stop cost", "pit stop loss", "how much time does a stop cost"))
      and not R.search("should i pit this lap"), "'how long is a pit stop' is recognised, 'should I pit' still goes to pit advice")

# --- found in review -------------------------------------------------------------------------------------------------
check(sc.class_gap("LMU", "Ferrari 296 LMGT3", "Ferrari 499P") == (-1, "proto"), "LMU's LMGT3 names are GT3 cars")
check(sc.class_gap("LMU", "Oreca 07", "Ferrari 499P")[0] == -1 and sc.class_gap("LMU", "Ferrari 499P", "Oreca 07")[0] == 1
      and sc.class_gap("LMU", "Ligier JS P320", "Oreca 07")[0] == -1, "a Hypercar is quicker than an LMP2, an LMP2 than an LMP3")


def near_frame(i, x, **k):
    f = frame(0, 0.2 + i / 400.0, **k)
    f.pos = (x, 0.0, 0.0)
    f.others_meta = [{"pos": (x - 15.0, 0.0, 1.0), "name": "Lapping Lou", "position": 1, "car": "Toyota GR010"},
                     {"pos": (x + 18.0, 0.0, -1.0), "name": "Slow Sid", "position": 9, "car": "Mercedes-AMG GT4"}]
    return f


for what, kw in (("in the pit lane", dict(in_pit=True, speed=60.0)), ("behind the safety car", dict(flag="sc")),
                 ("under yellow", dict(flag="yellow"))):
    cr, v, cfg = crew()
    now = 0.0
    for i in range(40):
        cr.update(frame(0, i / 400.0), now)
        now += 1.0
    n0 = len(v.out)
    for i in range(8):
        cr.update(near_frame(i, 1000.0 + i * 17.0, **kw), now)
        now += 1.0
    check(not any("class" in t for t in v.out[n0:]), f"no class calls {what}")
cr, v, cfg = crew()
now = 0.0
for i in range(40):
    cr.update(frame(0, i / 400.0), now)
    now += 1.0
n0 = len(v.out)
for i in range(8):                                          # a GT4 24 m to the side: another piece of road
    x = 1000.0 + i * 50.0
    f = frame(0, 0.2 + i / 400.0)
    f.pos = (x, 0.0, 0.0)
    f.others_meta = [{"pos": (x + 10.0, 0.0, 24.0), "name": "Pit Pat", "position": 9, "car": "Mercedes-AMG GT4"}]
    cr.update(f, now)
    now += 1.0
check(not any("class" in t for t in v.out[n0:]), "a car well off to the side isn't traffic")

# a pause in the middle of a stop: nothing is stored or said
cr, v, cfg = crew()
now = 0.0
for lap in range(4):
    for s_ in range(100):
        cr.update(frame(lap, s_ / 100.0), now)
        now += 1.0
for i in range(8):
    cr.update(frame(3, 0.95 + i * 0.005, in_pit=True, speed=60.0), now)
    now += 1.0
for i in range(10):
    cr.update(frame(3, 0.99, in_pit=True, speed=0.0), now)
    now += 1.0
now += 60.0                                                 # paused
for i in range(10):
    cr.update(frame(3, 0.99, in_pit=True, speed=0.0), now)
    now += 1.0
for i in range(7):
    cr.update(frame(4, 0.01 + i * 0.005, in_pit=True, speed=60.0), now)
    now += 1.0
cr.update(frame(4, 0.05), now)
check(cr.pit_loss(frame(4, 0.05)) is None and not any("Stop done" in t for t in v.out), "a stop with a pause in it isn't timed")

# one long repair stop doesn't become the track's number
cfg["pit_loss"] = {"LMU|spa": 28.0}
cr._pit_visit = {"t": now - 95.0, "at": 4.95, "stopped": True, "ok": True, "seen": now - 1.0}
cr._on_track = True
cr.update(frame(5, 0.05), now)
check(cfg["pit_loss"]["LMU|spa"] == 28.0, f"a 85 s repair stop leaves the usual cost alone ({cfg['pit_loss']})")

# the window opens with the car close behind, later the gap is big: the free stop is still announced
cr, v, cfg = crew()
cfg["pit_loss"] = {"LMU|spa": 28.0}
cr.strat["plan"] = ("stop", 3, 9)
cr.strat["said"] = set()
cr._check_pit_opportunity(frame(2, 0.6, gap_behind=3.0), 0.0, 3)
cr._check_pit_opportunity(frame(4, 0.6, gap_behind=45.0), 200.0, 5)
allsaid = " ".join(v.out) + " ".join(p[2] for p in cr.pending)
check("come out behind it" in allsaid and "free stop" in allsaid, f"a stop that becomes free later is still called ({allsaid[:200]})")

R = sc.Conversation._RE_PIT_COST
check(not R.search("when is my pit stop time") and not R.search("stop time") and R.search("pit stop cost"),
      "only a clear cost question gets the cost answer")

done()
