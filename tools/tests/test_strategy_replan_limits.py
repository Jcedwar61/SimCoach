"""Mid-race re-planning, the three limits: what a stop costs under caution is measured or worked out (never just
assumed), the pit lane being closed changes the call, and virtual energy limits the stint as well as fuel.
All simulated: 100 s green laps, one frame a second, a pit lane that bypasses a tenth of the lap."""
import struct
import threading

from _common import check, done, load

sc = load()
KEY = "LMU|spa"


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


class Race:
    """Drives a crew round 100 s laps (or `pace` seconds a lap), burning `use` fuel and `euse` energy a lap."""

    def __init__(self, fuel=50.0, energy=None, cfg=None, **kw):
        c = dict(sc.DEFAULT_CONFIG)
        c.update(crew_chatter="off", briefing_mode="off", pit_loss={}, pit_loss_caution={}, pit_lane_frac={},
                 crew_updates="important")
        c.update(cfg or {})
        self.v, self.cfg = V(), c
        self.cr = sc.Crew(c, self.v, sc.NullOverlay(), log=lambda *a: None, coach=None)
        self.cr._first_session_today = lambda f: False
        self.now, self.pos, self.fuel, self.energy = 0.0, 0.0, fuel, energy
        self.cur, self.last = 0.0, 0.0
        self.kw = dict(session="race", position=5, cars=20, race_laps=30, fuel_cap=100.0)
        self.kw.update(kw)

    def step(self, n=1, pace=100.0, use=3.0, euse=0.0, speed=150.0, in_pit=False, move=True, **k):
        for _ in range(n):
            kw = dict(self.kw)
            kw.update(k)
            game, car = kw.pop("game", "LMU"), kw.pop("car", "Ferrari 296 GT3")
            lap = int(self.pos + 1e-9)
            pct = max(0.0, self.pos - lap)
            self.f = sc.Frame(game, "spa", car, lap, pct, speed, 1, 0, 0, 4, 7000, self.cur, self.last, in_pit, False,
                              fuel=self.fuel, energy=self.energy, **kw)
            self.cr.update(self.f, self.now)
            self.now += 1.0
            self.cur += 1.0
            d = 1.0 / pace if move else 0.0
            if int(self.pos + d + 1e-9) > lap:
                self.last, self.cur = self.cur, 0.0
            self.pos += d
            self.fuel -= use * d
            if self.energy is not None:
                self.energy -= euse * d
        return self

    def to(self, pos, **k):
        while self.pos < pos - 1e-9:
            self.step(1, **k)
        return self

    def pit(self, **k):
        """One stop: in at 0.95 of the lap, out at 0.05 of the next, 41 s between the cones with 6 s stationary."""
        self.to(int(self.pos) + 0.95, **k)
        k = {x: y for x, y in k.items() if x != "pace"}
        self.step(18, pace=350.0, speed=60.0, in_pit=True, **k)          # 0.1 of the lap in 35 s at the limiter
        self.step(6, speed=0.0, in_pit=True, move=False, use=0.0, **k)
        self.step(17, pace=350.0, speed=60.0, in_pit=True, **k)
        return self

    def said(self, since=0):
        with self.cr._p_lock:
            pend = [p[2] for p in self.cr.pending]
        return self.v.out[since:] + pend

    def mark(self):
        return len(self.v.out)


def has(lines, *words):
    return any(all(w in t for w in words) for t in lines)


def calls(lines):
    """The strategist's caution calls."""
    return [t for t in lines if any(w in t for w in ("Box this lap", "Box when", "Stay out", "stay out", "Pits are",
                                                     "No saving"))
            and "Last lap of your fuel window" not in t]


# --- 1. what a stop costs under caution ------------------------------------------------------------------------------
# a) nothing known: the fuel-based call, without a word about the cost
r = Race().to(6.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy")
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap", "good to the end") and not has(lines, "cost") and not has(lines, "cheap"),
      f"no stop ever timed here: box for the fuel, no claim that it's cheaper ({lines})")
check(r.cr._caution_stop_cost(r.f, r.now) is None, "and there is no number to give")

# b) an old green-flag cost without the pit lane's share of the lap: still no number, and no waiting for one
r = Race(cfg={"pit_loss": {KEY: 31.0}}).to(6.2)
n0 = r.mark()
r.step(4, pace=290.0, flag="fcy")
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap") and not has(lines, "cost"),
      f"a green cost alone can't be turned into a caution cost: no claim ({lines})")

# c) a real green stop is timed, then a caution: the cost is worked out from this caution's pace
r = Race().to(2.2).pit()
r.to(6.2)
check(abs(r.cr.pit_loss(r.f) - 31.0) < 1.5, f"the green stop is timed at about 31 s ({r.cfg['pit_loss']})")
check(abs(r.cr.pit_lane_frac(r.f) - 0.10) < 0.012, f"and the pit lane's share of the lap is kept ({r.cfg['pit_lane_frac']})")
n0 = r.mark()
r.step(8, pace=290.0, flag="fcy")
check(not calls(r.said(n0)), f"the call waits for the caution's pace to be measured ({calls(r.said(n0))})")
check(r.cr._caution_pace(r.now) is None, "eight seconds in, the pace isn't known yet")
r.step(12, pace=290.0, flag="fcy")
lines = calls(r.said(n0))
pace = r.cr._caution_pace(r.now)
check(pace is not None and abs(pace - 290.0) < 3.0, f"the lap pace under caution is measured ({pace})")
est = r.cr._caution_stop_cost(r.f, r.now)
check(est is not None and est[2] is False and abs(est[0] - 12.0) < 2.0 and abs(est[1] - 31.0) < 1.5,
      f"estimate: 31 - 0.10 x (290 - 100) = 12 s ({est})")
check(len(lines) == 1 and has(lines, "Box this lap", "a stop now costs about", "instead of 31", "good to the end"),
      f"the call says what the stop costs now and what it costs under green ({lines})")
check(has(lines, "about 12 seconds") or has(lines, "about 11 seconds") or has(lines, "about 13 seconds"),
      f"about 12 seconds instead of 31 ({lines})")

# d) the stop is made under that caution: timed against the caution's pace and kept apart from the green cost
n1 = r.mark()
r.pit(pace=290.0, flag="fcy")
r.step(3, pace=290.0, flag="fcy")
cc = r.cr.pit_loss_caution(r.f)
check(cc is not None and abs(cc - 12.0) < 2.0, f"measured: 41 s in the pit lane against 29 s on track = 12 s ({r.cfg['pit_loss_caution']})")
check(abs(r.cr.pit_loss(r.f) - 31.0) < 1.5, f"the green-flag cost is left alone by a caution stop ({r.cfg['pit_loss']})")
check(has(r.said(n1), "Stop done. Under caution that cost about"), f"and it's said at the pit exit ({r.said(n1)[-2:]})")
r.step(200, pace=290.0, flag="fcy")
r.to(int(r.pos) + 3.2)                                      # green again
n2 = r.mark()
r.step(4, pace=290.0, flag="sc")
lines = calls(r.said(n2))
got = r.cr._caution_stop_cost(r.f, r.now)
check(got is not None and got[2] is True, f"the next caution uses the measured cost ({got})")
check(len(lines) == 1 and has(lines, "a stop now costs about", "instead of 31"),
      f"...and says it straight away, without waiting for the pace ({lines})")

# e) a stop that began under green and ended under caution is neither
r = Race().to(2.95)
r.step(18, pace=350.0, speed=60.0, in_pit=True)
r.step(6, speed=0.0, in_pit=True, move=False, use=0.0, flag="fcy")
r.step(17, pace=350.0, speed=60.0, in_pit=True, flag="fcy")
r.step(3, pace=290.0, flag="fcy")
check(r.cr.pit_loss(r.f) is None and r.cr.pit_loss_caution(r.f) is None,
      f"a stop half under green, half under caution isn't taken for either ({r.cfg['pit_loss']}, {r.cfg['pit_loss_caution']})")

# f) the number says there's nothing to gain: a caution run at nearly racing pace
r = Race(cfg={"pit_loss": {KEY: 31.0}, "pit_lane_frac": {KEY: 0.10}}).to(6.2)
n0 = r.mark()
r.step(20, pace=110.0, flag="vsc")
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "No saving under this caution", "Stay out", "by lap") and not has(lines, "Box this lap"),
      f"31 - 0.10 x 10 = 30 s: not cheap, so it isn't called cheap ({lines})")

# g) a measured caution cost with no green cost to set it against: the number, no comparison
r = Race(cfg={"pit_loss_caution": {KEY: 12.0}}).to(6.2)
n0 = r.mark()
r.step(4, pace=290.0, flag="fcy")
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap", "a stop under caution costs about 12 seconds") and not has(lines, "instead"),
      f"a caution cost alone is said as it is ({lines})")

# h) the pace can't be measured in time (the car is crawling): the call still comes, without a number
r = Race(cfg={"pit_loss": {KEY: 31.0}, "pit_lane_frac": {KEY: 0.10}}).to(6.2)
n0 = r.mark()
r.step(24, flag="fcy", move=False, speed=0.0)
check(not calls(r.said(n0)), "no pace yet: still waiting")
r.step(4, flag="fcy", move=False, speed=0.0)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap") and not has(lines, "cost"), f"after 25 s the call is made without a number ({lines})")

# settings: bad values don't survive loading
c2 = dict(sc.DEFAULT_CONFIG)
c2.update(pit_loss_caution={KEY: 12.0, "bad": "x", "silly": 900, "flag": True}, pit_lane_frac={KEY: 0.1, "big": 0.9, "neg": -1})
sc.real_save_config(c2)
c3 = sc.load_config()
check(c3["pit_loss_caution"] == {KEY: 12.0} and c3["pit_lane_frac"] == {KEY: 0.1},
      f"caution costs and pit lane shares are checked on load ({c3['pit_loss_caution']}, {c3['pit_lane_frac']})")

# --- 2. is the pit lane open? ----------------------------------------------------------------------------------------
r = Race().to(6.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy", pit_open=False)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Pits are closed. Box when they open", "good to the end") and not has(lines, "Box this lap"),
      f"pits closed: the stop is wanted, but not 'box this lap' ({lines})")
r.step(60, pace=290.0, flag="fcy", pit_open=False)
check(len(calls(r.said(n0))) == 1, "nothing more while they stay closed")
r.step(5, pace=290.0, flag="fcy", pit_open=True)
lines = calls(r.said(n0))
check(len(lines) == 2 and has(lines[1:], "Pits are open. Box this lap", "good to the end"), f"they open: box this lap ({lines})")
r.step(120, pace=290.0, flag="fcy", pit_open=True)
r.step(10, pace=290.0, flag="fcy", pit_open=False)
r.step(10, pace=290.0, flag="fcy", pit_open=True)
check(len(calls(r.said(n0))) == 2, f"each part once per caution ({calls(r.said(n0))})")

r = Race().to(6.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy", pit_open=True)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap") and not has(lines, "Pits are"), f"pits known open: box this lap ({lines})")

r = Race().to(6.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy")
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap") and not has(lines, "pits") and not has(lines, "Pits"),
      f"pit state unknown: the wording as it was ({lines})")
r.step(5, pace=290.0, flag="fcy", pit_open=False)
r.step(5, pace=290.0, flag="fcy", pit_open=False)
lines = calls(r.said(n0))
check(len(lines) == 2 and has(lines[1:], "Pits are closed", "box when they open"),
      f"called in, then the pits turn out to be closed: said once ({lines})")
r.step(5, pace=290.0, flag="fcy", pit_open=True)
lines = calls(r.said(n0))
check(len(lines) == 3 and has(lines[2:], "Pits are open. Box this lap"), f"...and the call to box when they open ({lines})")

r = Race(game="iRacing").to(6.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy")
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box when the pits open") and not has(lines, "Box this lap"),
      f"iRacing with no pit state readable: box when the pits open ({lines})")

r = Race(fuel=100.0).to(6.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy", pit_open=False)
r.step(5, pace=290.0, flag="fcy", pit_open=True)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "No stop needed") and not has(lines, "Pits"),
      f"no stop wanted: the pit lane's state isn't mentioned ({lines})")

r = Race(fuel=58.0, fuel_cap=60.0, race_laps=36).to(3.2)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy", pit_open=False)
r.step(5, pace=290.0, flag="fcy", pit_open=True)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Stay out", "too early"), f"staying out: nothing when the pits open ({lines})")

# the readers
# iRacing: the SDK's PitsOpen bool
YAML = b"""---
WeekendInfo:
 TrackName: spa
 TrackDisplayName: Spa
 TrackLength: 6.93 km
SessionInfo:
 Sessions:
 - SessionNum: 0
   SessionLaps: 30
   SessionTime: unlimited
   SessionType: Race
DriverInfo:
 DriverCarIdx: 3
 DriverCarRedLine: 7900.000
 DriverCarFuelMaxLtr: 120.000
 Drivers:
 - CarIdx: 3
   UserName: Sam Driver
   CarScreenName: BMW M4 GT3
   CarIsPaceCar: 0
   IsSpectator: 0
...
"""
BASE = [("Speed", 4, 50.0), ("Throttle", 4, 0.85), ("Brake", 4, 0.0), ("SteeringWheelAngle", 4, 0.0),
        ("SteeringWheelAngleMax", 4, 4.0), ("Gear", 2, 4), ("RPM", 4, 6800.0), ("LapDistPct", 4, 0.4),
        ("LapCompleted", 2, 3), ("LapCurrentLapTime", 4, 61.5), ("LapLastLapTime", 4, 138.25),
        ("OnPitRoad", 1, False), ("PlayerTrackSurface", 2, 3), ("FuelLevel", 4, 42.3), ("PlayerCarPosition", 2, 1),
        ("PlayerCarIdx", 2, 3), ("SessionNum", 2, 0), ("SessionState", 2, 4), ("SessionFlags", 3, 0x4000),
        ("SessionTimeRemain", 5, 1800.0)]
fmt = {1: "?", 2: "i", 3: "I", 4: "f", 5: "d"}
size = {1: 1, 2: 4, 3: 4, 4: 4, 5: 8}


def ir_frame(variables):
    vh_off, n = 112, len(variables)
    off, layout = 0, []
    for name, t, _ in variables:
        layout.append((name, t, off))
        off += size[t]
    yaml_off = vh_off + n * 144
    bufs_off = yaml_off + len(YAML) + 64
    mem = bytearray(bufs_off + off)
    struct.pack_into("<10i", mem, 0, 2, 1, 60, 7, len(YAML), yaml_off, n, vh_off, 1, off)
    struct.pack_into("<4i", mem, 48, 100, bufs_off, 0, 0)
    for i, (name, t, o) in enumerate(layout):
        struct.pack_into("<3i?3x32s", mem, vh_off + i * 144, t, o, 1, False, name.encode())
    mem[yaml_off:yaml_off + len(YAML)] = YAML
    for (name, t, o), (_, _, v) in zip(layout, variables):
        struct.pack_into("<" + fmt[t], mem, bufs_off + o, v)
    rd = sc.IRacingReader()
    rd.m = sc._RawBlock(bytes(mem))
    return rd.read()


f0 = ir_frame(BASE)
check(f0 is not None and f0.flag == "fcy" and f0.pit_open is None, "iRacing without PitsOpen in the SDK: unknown")
check(ir_frame(BASE + [("PitsOpen", 1, False)]).pit_open is False, "iRacing PitsOpen false: pits closed")
check(ir_frame(BASE + [("PitsOpen", 1, True)]).pit_open is True, "iRacing PitsOpen true: pits open")
check(ir_frame(BASE + [("PitsOpen", 2, 1)]).pit_open is None, "a PitsOpen that isn't the SDK's bool isn't trusted")

# rFactor 2 / LMU: ScoringInfoV01.mYellowFlagState
rd = sc.LMUReader.__new__(sc.LMUReader)
tel = bytearray(4096)
for w in range(4):
    tel[848 + w * 260 + 179] = 33


def rf2_pits(state, phase=6, under_yellow=1):
    info, veh = bytearray(1024), bytearray(1024)
    info[108] = phase
    info[109] = state & 0xFF
    veh[505] = under_yellow
    return rd._vehicle_frame("LMU", info, veh, tel, False).pit_open


check(rf2_pits(2) is False and rf2_pits(4) is True, "rFactor 2 / LMU: yellow flag state 2 = pits closed, 4 = pits open")
check(all(rf2_pits(s) is None for s in (-1, 0, 1, 3, 5, 6, 7)),
      "pending, pit lead lap, last lap, resume and the rest say nothing certain: unknown")
check(rf2_pits(2, phase=5, under_yellow=0) is None and rf2_pits(2, phase=5) is None and rf2_pits(4, under_yellow=0) is None,
      "outside a full-course yellow the state isn't read")
check(sc.Frame("F1 25", "spa", "car", 0, 0.0, 100.0, 1, 0, 0, 4, 7000, 0.0, 0.0, False, False).pit_open is None,
      "any other sim: unknown unless its reader says so")


# --- 3. virtual energy ------------------------------------------------------------------------------------------------
def planned(fuel, energy, euse, laps=3.05, **kw):
    r = Race(fuel=fuel, energy=energy, **kw)
    r.to(laps, euse=euse)
    return r, r.cr.race_plan(r.f)


# energy tighter than fuel: the tank reaches the end, the energy doesn't
r, p = planned(100.0, 1.0, 0.05)
check(p is not None and p.stops == 1 and p.limit == "energy" and p.stop_by == 19,
      f"a full tank but 20 laps of energy in a 30 lap race: one stop, by lap 19, for energy ({p})")
check("Energy is the limit, not fuel. We need to stop by lap 19." in r.cr.plan_report(r.f),
      f"asked for the plan: energy is the limit ({r.cr.plan_report(r.f)})")
check(not p.fuel_add, f"no fuel wanted at that stop ({p.fuel_add})")
r.to(5.2, euse=0.05)
lines = [t for t in r.said() if "Energy is the limit, not fuel" in t]
check(len(lines) == 1 and has(lines, "We need to stop by lap"), f"the strategist says it once ({lines})")
r.to(8.2, euse=0.05)
check(len([t for t in r.said() if "Energy is the limit, not fuel" in t]) == 1, "...and only once a stint")

# both run short, energy first
r, p = planned(50.0, 1.0, 0.08)
check(p.limit == "energy" and p.stops == 2 and p.stop_by == 12 and p.fuel_add is None,
      f"fuel to lap 16 but energy to lap 12, and 2.4 allowances needed: two stops, the first by lap 12 ({p})")
check("Energy is the limit, not fuel. 2 stops to go, the next by lap 12" in p.words(), f"in words ({p.words()})")

# fuel tighter than energy
r, p = planned(50.0, 1.0, 0.02)
r0, p0 = planned(50.0, None, 0.0)
check(p.limit == "fuel" and (p.stops, p.stop_by, p.fuel_add, p.reason) == (p0.stops, p0.stop_by, p0.fuel_add, p0.reason),
      f"plenty of energy: the plan is the fuel plan ({p} / {p0})")
check("Energy" not in p.words() and p.words() == p0.words(), f"and it's worded as before ({p.words()})")
r, p = planned(50.0, 1.0, 0.045)                             # energy needs a stop too, but later than fuel
check(p.limit == "fuel" and p.stops == 1 and p.stop_by == 16 and "for fuel" in p.words(),
      f"both need one stop, fuel first (lap 16 against lap 21): fuel is the limit ({p})")

# no energy data
check(p0.limit == "fuel" and p0.efits is None and p0.stops == 1 and p0.stop_by == 16, f"no energy data: fuel only, as before ({p0})")
r, p = planned(100.0, None, 0.0)
check(p.stops == 0 and p.reason == "none", f"...and no stop where fuel reaches the end ({p})")
r, p = planned(50.0, 0.0, 0.0, energy_lap=0.05)
check(p.limit == "fuel" and p.stop_by == 16, f"an energy reading of zero (a class without it) isn't a limit ({p})")
r = Race(fuel=100.0, energy=1.0, energy_lap=0.05)
r.to(0.5, euse=0.05)
check(r.cr.race_plan(r.f) is None, "before a fuel-per-lap figure there is no plan, with or without energy")

# a little short on energy is saved, not stopped for
r, p = planned(100.0, 0.99, 0.0345)
check(p.stops == 0, f"a whisker short on energy to the flag: no stop is planned for it ({p})")

# no refuelling, no energy stop either
r, p = planned(100.0, 1.0, 0.05, game="F1 25")
check(p.stops == 0 and p.limit == "fuel", f"a sim with no refuelling doesn't get an energy stop planned ({p})")

# energy and the caution call
r = Race(fuel=100.0, energy=1.0).to(12.2, euse=0.05)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy", euse=0.05)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap", "No fuel needed, we're good to the end"),
      f"caution with an energy stop owed and one allowance reaching the end: box ({lines})")
r = Race(fuel=100.0, energy=1.0).to(4.2, euse=0.05)
n0 = r.mark()
r.step(15, pace=290.0, flag="fcy", euse=0.05)
lines = calls(r.said(n0))
check(len(lines) == 1 and has(lines, "Stay out", "too early to run to the end on energy"),
      f"too early for one allowance to reach the end: stay out ({lines})")

done()
