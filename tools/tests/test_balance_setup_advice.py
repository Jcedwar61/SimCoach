"""Setup advice from the driver's own laps: balance symptoms per corner phase over simulated laps."""
import math

from _common import check, done, headless_coach, load

sc = load()
BINS, L = sc.BINS, 4000.0
DS = L / BINS
# (centre as a fraction of the lap, radius m, apex km/h): six corners, alternating left and right
CORNERS = [(0.10, 40, 80), (0.25, 60, 100), (0.40, 35, 75), (0.55, 70, 110), (0.70, 45, 85), (0.85, 55, 95)]
GAIN = 10.0            # steering (fraction of lock) per unit of curvature: 0.25 of lock in a 40 m corner


def build(faults=None, pos=True, wheels=True, gain=GAIN):
    """One lap as (filled traces, px, pz). faults: {corner index: set of fault names}."""
    faults = faults or {}
    kap, spd, thr, brk = [0.0] * BINS, [220.0] * BINS, [1.0] * BINS, [0.0] * BINS
    lock, spin = [0] * BINS, [0] * BINS
    extra = [1.0] * BINS                      # steering beyond what the path needs
    dip = [None] * BINS                       # steering forced to this fraction of the usual (a correction)
    for ci, (ctr, radius, vmin) in enumerate(CORNERS):
        a = int(ctr * BINS)
        half = 45                             # 90 m either side of the apex is curved
        sign = 1.0 if ci % 2 == 0 else -1.0
        for k in range(a - half, a + half + 1):
            kap[k] = sign * (1.0 / radius) * math.cos(0.5 * math.pi * (k - a) / (half + 1)) ** 0.5
        b0 = a - 75                           # braking starts 150 m out
        for k in range(b0, a):
            fr = (k - b0) / (a - b0)
            spd[k] = 220.0 - (220.0 - vmin) * fr ** 0.7
            brk[k] = 0.85 * (1.0 - fr) + 0.05
            thr[k] = 0.0
        for k in range(a, a + 90):
            fr = (k - a) / 90.0
            spd[k] = vmin + (220.0 - vmin) * fr
            thr[k] = 0.35 if fr < 0.15 else min(1.0, 0.35 + (fr - 0.15) * 2.2)
        f = faults.get(ci, ())
        if "us_mid" in f:                     # more and more lock around the apex, the path stays the same
            for k in range(a - 14, a + 16):
                extra[k] = 1.0 + 0.8 * min(1.0, (k - (a - 14)) / 12.0)
        if "us_exit" in f:                    # lock added on the throttle after the apex
            for k in range(a + 4, a + 34):
                extra[k] = 1.0 + 0.9 * min(1.0, (k - (a + 4)) / 10.0)
        if "os_exit" in f:                    # a snap on the power: opposite lock, a lift, then back
            for k in range(a + 22, a + 26):
                dip[k] = -0.4
            for k in range(a + 22, a + 30):
                thr[k] = 0.2
        if "os_entry" in f:                   # the rear steps out while still on the brakes
            for k in range(a - 30, a - 26):
                dip[k] = -0.3
        if "spin" in f and wheels:
            for k in range(a + 8, a + 20):
                spin[k] = 1
        if "lock" in f and wheels:
            for k in range(a - 60, a - 48):
                lock[k] = 1
        if "full_lock" in f:
            for k in range(a - 20, a + 20):
                extra[k] = 1e9
    steer = []
    for k in range(BINS):
        base = max(-1.0, min(1.0, kap[k] * gain))
        s = base * extra[k] if extra[k] < 1e8 else math.copysign(1.0, base or 1.0)
        if dip[k] is not None:
            s = base * dip[k]
        steer.append(max(-1.0, min(1.0, s)))
    t, px, pz, th, x, z, tt = [], [], [], 0.0, 0.0, 0.0, 0.0
    for k in range(BINS):
        t.append(tt)
        px.append(x)
        pz.append(z)
        tt += DS / (spd[k] / 3.6)
        th += kap[k] * DS
        x += math.cos(th) * DS
        z += math.sin(th) * DS
    filled = {"speed": spd, "thr": thr, "brk": brk, "t": t, "steer": steer, "lock": lock, "spin": spin}
    return filled, (px if pos else None), (pz if pos else None)


def rec(faults=None, pos=True, wheels=True, rain=None, gain=GAIN):
    filled, px, pz = build(faults, pos, wheels, gain)
    return sc.balance_lap_record(filled, px, pz, L, wheels=wheels, rain=rain)


def laps_of(faults, n=5, clean=0, **kw):
    """n laps with the fault, then `clean` laps without it."""
    return [rec(faults, **kw) for _ in range(n)] + [rec(None, **kw) for _ in range(clean)]


corners = sc.find_corners(build()[0])
check(len(corners) == len(CORNERS), f"the simulated lap has {len(CORNERS)} corners mapped ({len(corners)})")
F = lambda laps: sc.balance_findings(laps, corners, L)
kinds = lambda rep: {sy["kind"]: sy["corners"] for sy in rep["symptoms"]}
P = sc.SetupApplier.parse_item


def parsed(row):
    r = P(*row)
    return r["key"], r["op"], r["val"]


# --- every wording the feature can put on the sheet is read as one plain change ---------------------------------
for fix, (setting, change, _said, _way) in sc._BAL_FIX.items():
    base = P(sc.BAL_AREA, setting, change)
    check(base["op"] == "delta" and base["key"] != "custom", f"{setting} {change}: read as a change ({base['badge']})")
    for why in sc._BAL_WHY.values():
        for ch in (f"{change} ({why})", f"{change} ({why})".replace(" click", " click more").replace(" %", " % more")):
            acts = sc.SetupApplier.parse_items(sc.BAL_AREA, setting, ch)
            if not (len(acts) == 1 and (acts[0]["key"], acts[0]["op"], acts[0]["val"]) == (base["key"], base["op"], base["val"])):
                check(False, f"wording misread: {setting} | {ch} -> {acts}")
check(P(sc.BAL_AREA, "Front anti-roll bar", "-1 click (mid-corner understeer)")["val"] == -1, "front bar softer is -1")
check(P(sc.BAL_AREA, "Brake bias", "0.5 % forward (oversteer on the brakes)")["val"] == 0.5, "bias forward is +0.5")
check(P(sc.BAL_AREA, "Brake bias", "0.5 % rearward (locking under braking)")["val"] == -0.5, "bias rearward is -0.5")
check(P(sc.BAL_AREA, "TC", "+1 click (wheelspin on exit)")["val"] == 1, "TC up is +1")

# --- a neutral car: nothing --------------------------------------------------------------------------------------
r = F(laps_of(None, 6))
check(r["enough"] and not r["symptoms"] and not r["rows"] and not r["tips"] and r["line"] == "", "neutral car: nothing to say")
check(r["signals"] == {"steering": True, "path": True, "wheels": True}, "signals reported")
r = F(laps_of(None, 6, gain=22.0))
check(r["enough"] and not r["symptoms"], "neutral car with a quicker rack: still nothing")
r = F(laps_of(None, 6, pos=False, wheels=False))
check(r["enough"] and not r["symptoms"] and r["signals"]["path"] is False, "neutral car without path or wheels: nothing")

# --- thin data: silent -------------------------------------------------------------------------------------------
us3 = {0: {"us_mid"}, 2: {"us_mid"}, 4: {"us_mid"}}
r = F(laps_of(us3, 3))
check(not r["enough"] and r["reason"] == "few_laps" and not r["rows"] and r["line"] == "", "three laps: too few, silent")
r = sc.balance_findings(laps_of(us3, 6), [], L)
check(not r["enough"] and r["reason"] == "no_corners", "no corners mapped: silent")
wet = [rec(us3, rain=0.0) for _ in range(3)] + [rec(us3, rain=0.4) for _ in range(3)]
r = F(wet)
check(not r["enough"] and r["reason"] == "wet_changing" and not r["rows"], "track going wet: silent")
r = F([rec(us3, rain=0.4) for _ in range(5)])
check(r["enough"] and r["rows"], "steadily wet laps are still read")
r = F(laps_of(us3, 2, clean=4))
check(r["enough"] and not r["symptoms"], "understeer on 2 laps of 6: a mistake, not the car")

# --- mid-corner understeer at three corners: front bar ----------------------------------------------------------
r = F(laps_of(us3, 5))
check(kinds(r) == {"us_mid": [0, 2, 4]}, f"mid-corner understeer found at turns 1, 3 and 5 ({kinds(r)})")
check(r["rows"] == [(sc.BAL_AREA, "Front anti-roll bar", "-1 click (mid-corner understeer)")], f"front bar row ({r['rows']})")
check("understeering mid-corner at turns 1, 3 and 5" in r["line"] and "softer front anti-roll bar" in r["line"]
      and "looks like" in r["line"], f"line: {r['line']}")
check(not r["tips"], "no driving tip when it's the car")
r = F(laps_of(us3, 4, clean=2))
check(kinds(r) == {"us_mid": [0, 2, 4]}, "still counts on 4 laps of 6")
# understeer only in the fast corners: wing rather than the bar
fast = [(0.10, 150, 170), (0.25, 160, 175), (0.40, 140, 165), (0.55, 170, 180), (0.70, 150, 170), (0.85, 160, 172)]
slow, CORNERS[:] = list(CORNERS), fast
corners_fast = sc.find_corners(build()[0])
r = sc.balance_findings(laps_of(us3, 5), corners_fast, L)
check(len(corners_fast) == 6 and r["rows"] and r["rows"][0][1] == "Rear wing" and parsed(r["rows"][0]) == ("rear_wing", "delta", -1),
      f"fast-corner understeer: a click less rear wing ({r['rows']})")
CORNERS[:] = slow

# --- one-corner problem: driving tip, no setup row --------------------------------------------------------------
r = F(laps_of({2: {"us_mid"}}, 5))
check(kinds(r) == {"us_mid": [2]} and not r["rows"], "one corner: no setup row")
check(len(r["tips"]) == 1 and r["tips"][0].startswith("Turn 3:") and "driving rather than setup" in r["tips"][0]
      and r["line"] == r["tips"][0], f"one corner: driving tip ({r['tips']})")
r = F(laps_of({1: {"os_exit"}, 3: {"os_exit"}}, 5))
check(not r["rows"] and r["tips"] and r["tips"][0].startswith("Turns 2 and 4:"), "two corners of six: still driving")

# --- exit oversteer, wheelspin, lock-ups ------------------------------------------------------------------------
os3 = {1: {"os_exit"}, 3: {"os_exit"}, 5: {"os_exit"}}
r = F(laps_of(os3, 5))
check(kinds(r) == {"os_exit": [1, 3, 5]}, f"exit oversteer at turns 2, 4 and 6 ({kinds(r)})")
check([parsed(x) for x in r["rows"]] == [("arb_rear", "delta", -1)], f"no wheelspin seen: softer rear bar ({r['rows']})")
r = F(laps_of(os3, 5, wheels=False))
check([parsed(x) for x in r["rows"]] == [("tc", "delta", 1)], "exit oversteer, no wheel speeds: TC +1")
r = F(laps_of(os3, 5, pos=False))
check(kinds(r) == {"os_exit": [1, 3, 5]}, "exit oversteer needs no path")
sp3 = {0: {"spin"}, 1: {"spin"}, 2: {"spin"}, 3: {"spin"}}
r = F(laps_of(sp3, 5))
check(kinds(r) == {"spin": [0, 1, 2, 3]} and [parsed(x) for x in r["rows"]] == [("tc", "delta", 1)], f"wheelspin: TC +1 ({r['rows']})")
check("wheelspin" in r["line"] and "traction control" in r["line"], f"line: {r['line']}")
both = {ci: {"spin", "os_exit"} for ci in (1, 3, 5)}
r = F(laps_of(both, 5))
check([parsed(x) for x in r["rows"]] == [("tc", "delta", 1)], f"wheelspin with a slide: one TC row, not two ({r['rows']})")
lk3 = {0: {"lock"}, 2: {"lock"}, 5: {"lock"}}
r = F(laps_of(lk3, 5))
check(kinds(r) == {"lock_front": [0, 2, 5]} and [parsed(x) for x in r["rows"]] == [("brake_bias_pct", "delta", -0.5)],
      f"front lock-ups: bias 0.5 % rearward ({r['rows']})")
r = F(laps_of(lk3, 5, wheels=False))
check(r["enough"] and not r["symptoms"], "no wheel speeds: no lock-up or wheelspin reading")
r = F(laps_of(sp3, 5, wheels=False))
check(not r["symptoms"], "no wheel speeds: wheelspin not guessed")
oe3 = {0: {"os_entry"}, 1: {"os_entry"}, 4: {"os_entry"}}
r = F(laps_of(oe3, 5))
check(kinds(r) == {"os_entry": [0, 1, 4]} and [parsed(x) for x in r["rows"]] == [("brake_bias_pct", "delta", 0.5)],
      f"entry oversteer on the brakes: bias 0.5 % forward ({kinds(r)} {r['rows']})")

# --- two symptoms: most widespread first, at most two rows, never contradictory ---------------------------------
mix = {0: {"us_mid"}, 1: {"us_mid", "spin"}, 2: {"us_mid"}, 3: {"us_mid", "spin"}, 4: {"spin"}}
r = F(laps_of(mix, 5))
check([parsed(x) for x in r["rows"]] == [("arb_front", "delta", -1), ("tc", "delta", 1)],
      f"understeer at 4 corners then wheelspin at 3: bar first, TC second ({r['rows']})")
check(r["line"].count("I've put") == 1 and " and " in r["line"], f"one line for both: {r['line']}")
clash = {0: {"us_mid"}, 2: {"us_mid"}, 4: {"us_mid"}, 5: {"us_mid"}, 1: {"os_exit"}, 3: {"os_exit"}}
clash[0] = {"us_mid", "os_exit"}
r = F(laps_of(clash, 5))
rows = [parsed(x) for x in r["rows"]]
check(not (("arb_front", "delta", -1) in rows and ("arb_rear", "delta", -1) in rows) and len(rows) <= 2,
      f"never a softer front bar and a softer rear bar together ({rows})")
lots = {ci: {"us_mid", "spin", "lock"} for ci in range(6)}
r = F(laps_of(lots, 5))
check(len(r["rows"]) == 2, f"three widespread symptoms: still only two rows ({r['rows']})")
bias2 = {0: {"lock", "os_entry"}, 1: {"lock", "os_entry"}, 2: {"lock", "os_entry"}, 3: {"lock"}}
r = F(laps_of(bias2, 5))
check([parsed(x) for x in r["rows"]] == [("brake_bias_pct", "delta", -0.5)], f"bias never both ways ({r['rows']})")

# --- missing signals --------------------------------------------------------------------------------------------
r = F(laps_of(us3, 5, pos=False))
check(r["enough"] and r["signals"]["path"] is False and "us_mid" not in kinds(r),
      "no path: lock added around the apex alone is not called understeer")
ux3 = {0: {"us_exit"}, 2: {"us_exit"}, 4: {"us_exit"}}
r = F(laps_of(ux3, 5, pos=False))
k = kinds(r)
check(set(k) <= {"us_mid", "us_exit"} and sorted(set(sum(k.values(), []))) == [0, 2, 4] and r["rows"]
      and parsed(r["rows"][0]) == ("arb_front", "delta", -1), f"no path: lock added on the throttle after the apex is ({k})")
r = F(laps_of(ux3, 5))
check(sorted(set(sum(kinds(r).values(), []))) == [0, 2, 4] and parsed(r["rows"][0]) == ("arb_front", "delta", -1),
      f"with the path: the same ({kinds(r)})")
pad = {ci: {"full_lock"} for ci in range(6)}
r = F(laps_of(pad, 5, pos=False))
check(not r["rows"], f"full lock at every corner (a gamepad): not called understeer ({kinds(r)})")
r = F(laps_of({1: {"full_lock"}, 3: {"full_lock"}, 5: {"full_lock"}}, 5, pos=False))
check(kinds(r).get("us_mid") == [1, 3, 5], f"full lock at three corners of six is ({kinds(r)})")
mixed = laps_of(us3, 3) + laps_of(us3, 3, pos=False)
check(F(mixed)["signals"]["path"] is False, "laps with and without positions: read without")
bad = rec(us3)
bad["kap"] = sc._bal_curvature([0.0] * BINS, [0.0] * BINS, L)
check(bad["kap"] is None, "a frozen position is not used as a path")


# --- end to end: laps through the Coach, the call in the pits, the rows on the sheet ----------------------------
class Car:
    """Frames at 60 Hz from the simulated laps: `plan` gives the faults lap by lap, then the car stops in the pits."""

    def __init__(self, plan, session="practice", pos=True, wheels=True):
        self.plan, self.session, self.pos, self.wheels = plan, session, pos, wheels
        self.lap, self.s, self.cur, self.last = 0, 0.0, 0.0, 0.0
        self.data = build(plan[0], pos, wheels) if plan else None

    def frames(self):
        dt = 1 / 60.0
        while self.lap < len(self.plan):
            fl, px, pz = self.data
            k = min(BINS - 1, int(self.s / DS))
            v = fl["speed"][k]
            wk = None
            if self.wheels:
                wk = [v, v, v, v]
                if fl["lock"][k]:
                    wk = [v * 0.5, v * 0.5, v, v]
                if fl["spin"][k]:
                    wk = [v, v, v * 1.3 + 6, v * 1.3 + 6]
            f = sc.Frame("TEST", "Balance Ring", "Test Car", self.lap, self.s / L, v, fl["thr"][k], fl["brk"][k],
                         fl["steer"][k], 3, 6000.0, self.cur, self.last, False, False, 30.0, L, None, 8000.0, wk,
                         session=self.session)
            if self.pos:
                f.pos = (px[k], 0.0, pz[k])
            yield f
            self.s += v / 3.6 * dt
            self.cur += dt
            if self.s >= L:
                self.s -= L
                self.lap += 1
                self.last, self.cur = self.cur, 0.0
                if self.lap < len(self.plan):
                    self.data = build(self.plan[self.lap], self.pos, self.wheels)

    def parked(self, n=30):
        for _ in range(n):
            yield sc.Frame("TEST", "Balance Ring", "Test Car", self.lap, 0.01, 0.0, 0.0, 0.0, 0.0, 0, 900.0, 0.0,
                           self.last, True, False, 30.0, L, None, 8000.0, [0.0] * 4 if self.wheels else None,
                           session=self.session)


def drive(coach, car, clock, park=True):
    for f in car.frames():
        clock[0] += 1 / 60.0
        coach.update(f, clock[0])
    if park:
        for f in car.parked():
            clock[0] += 1 / 60.0
            coach.update(f, clock[0])


def fresh():
    cfg, voice, coach = headless_coach(sc)
    said = []
    voice.log = lambda m: said.append(m)
    posts = []
    coach.overlay.post = lambda **kw: posts.append(kw)
    return cfg, voice, coach, said, posts


cfg, voice, coach, said, posts = fresh()
conv = sc.Conversation(cfg, coach, voice, sc.NullOverlay())
clock = [100.0]
check("clean lap" in conv.local("how's the balance"), "asked before any lap: asks for laps")
drive(coach, Car([us3] * 6), clock, park=False)
check(len(coach.corners) == 6 and len(coach._bal_laps) >= 4, f"laps kept for the reading ({len(coach._bal_laps)})")
check(not any("understeer" in m for m in said), "nothing said about the balance while on track")
existing = {"title": "Balance Ring · Test Car", "sim": "TEST", "race": "Practice", "conditions": "Dry", "grid": "",
            "items": [("Tyres", "Pressures", "27.5 psi hot"), ("Aero", "Rear wing", "+1 click"), ("Fuel", "Start fuel", "40 L")],
            "strategist": "s", "coach": "c", "source": "Built-in advisor", "made": "now",
            "key": (coach.key, coach.session_id), "applied": {1}}
coach._publish_setup_sheet(existing, popup="never")
before = list(coach.last_setup_sheet["items"])
for f in Car([us3]).parked():
    clock[0] += 1 / 60.0
    coach.update(f, clock[0])
line = [m for m in said if "understeering mid-corner" in m]
check(len(line) == 1 and "turns 1, 3 and 5" in line[0] and "setup sheet" in line[0], f"one line in the pits: {line}")
sheet = coach.last_setup_sheet
check(sheet["items"][:3] == before and sheet["applied"] == {1}, "existing rows, their order and their ticks untouched")
check(sheet["items"][3:] == [(sc.BAL_AREA, "Front anti-roll bar", "-1 click (mid-corner understeer)")],
      f"row added at the end under '{sc.BAL_AREA}' ({sheet['items'][3:]})")
check(3 not in sheet["applied"], "the new row is unticked")
check(sc.SetupApplier.row_acts(sheet, 3)[0]["key"] == "arb_front", "the sheet reads the new row")
check(any(p.get("setup_sheet") is sheet for p in posts), "the sheet was sent to the overlay again")
check("FROM YOUR LAPS" in sc.setup_sheet_text(sheet), "it's in the written sheet")
n_said = len(said)
for f in Car([us3]).parked(120):
    clock[0] += 1 / 60.0
    coach.update(f, clock[0])
check(len(said) == n_said and len(sheet["items"]) == 4, "sitting in the pits: said once, added once")
ans = conv.local("what should i change on the setup")
check("understeering mid-corner" in ans and "I already have" in ans and len(coach.last_setup_sheet["items"]) == 4,
      f"asked again: same answer, no second row ({ans})")
html = open(coach.end_session(), encoding="utf-8").read()
check("<h2>Car balance</h2>" in html and "Understeering mid-corner" in html and "Front anti-roll bar" in html,
      "report has the Car balance section")

# the driver applies it and goes out again: old laps are dropped, a fixed car says nothing more
cfg, voice, coach, said, posts = fresh()
conv = sc.Conversation(cfg, coach, voice, sc.NullOverlay())
clock = [100.0]
car = Car([us3] * 6)
drive(coach, car, clock)
ours = lambda c: [it for it in (c.last_setup_sheet or {}).get("items", []) if it[0] == sc.BAL_AREA]
check(any("understeering mid-corner" in m for m in said)
      and ours(coach) == [(sc.BAL_AREA, "Front anti-roll bar", "-1 click (mid-corner understeer)")]
      and coach.last_setup_sheet["items"][-1][0] == sc.BAL_AREA, "the session's own sheet gets the row at the end")
at = len(coach.last_setup_sheet["items"]) - 1
check(at not in coach.last_setup_sheet["applied"], "unticked")
coach.last_setup_sheet["applied"].add(at)
n_said = len(said)
car2 = Car([None] * 12)
car2.lap = 6
car2.plan = [None] * 12
drive(coach, car2, clock)
check(not any("understeer" in m or "balance" in m for m in said[n_said:]), "fixed car after the change: silent")
check(len(ours(coach)) == 1, "no more rows")
check("reads neutral" in conv.local("how is the car balance"), "asked: reads neutral")
car3 = Car([us3] * 18)
car3.lap = 12
drive(coach, car3, clock)
items = ours(coach)
check(len(items) == 2 and items[1] == (sc.BAL_AREA, "Front anti-roll bar", "-1 click more (mid-corner understeer)")
      and coach.last_setup_sheet["applied"] == {at}, f"still understeering after the applied click: one more step ({items})")

# a race: nothing said in a pit stop; one corner only: a tip and no sheet; a neutral car: silence
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
drive(coach, Car([us3] * 6, session="race"), clock)
check(not any("understeer" in m for m in said) and not ours(coach), "race pit stop: no balance call")
check("understeering mid-corner" in sc.Conversation(cfg, coach, voice, sc.NullOverlay()).local("how's the balance"),
      "but the question is answered in a race")
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
drive(coach, Car([{2: {"us_mid"}}] * 6), clock)
check(any(m.count("Turn 3: you're understeering mid-corner") for m in said) and not ours(coach),
      "one corner: the tip is said, nothing goes on a sheet")
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
drive(coach, Car([None] * 6), clock)
check(not any("it looks like" in m or "rather than setup" in m for m in said) and not ours(coach),
      "neutral car: silent in the pits")
check("<h2>Car balance</h2>" not in open(coach.end_session(), encoding="utf-8").read(),
      "neutral car: no Car balance section in the report")
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
car = Car([sp3] * 6, pos=False)
drive(coach, car, clock, park=False)
coach.last_setup_sheet = None                 # no sheet at all (the briefing is off, or it never ran)
for f in car.parked():
    clock[0] += 1 / 60.0
    coach.update(f, clock[0])
check(any("wheelspin" in m and "traction control" in m for m in said) and coach.last_setup_sheet is not None
      and coach.last_setup_sheet["source"] == "From your laps" and not coach.last_setup_sheet["applied"]
      and [parsed(x) for x in coach.last_setup_sheet["items"]] == [("tc", "delta", 1)],
      f"wheelspin through real wheel speeds, no positions, no sheet yet: a sheet with just TC +1 ({[m for m in said if 'wheelspin' in m][:1]})")
html = open(coach.end_session(), encoding="utf-8").read()
check("<h2>Car balance</h2>" in html and "Getting wheelspin on the way out" in html and "Suggested: TC +1 click" in html,
      "wheelspin is in the report's Car balance section")
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
drive(coach, Car([os3] * 6, session="race"), clock, park=False)
html = open(coach.end_session(), encoding="utf-8").read()
check("<h2>Car balance</h2>" in html and "Catching the rear on the way out" in html,
      "the report reads the laps even when nobody asked")
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
drive(coach, Car([us3] * 3), clock)
check(not any("understeer" in m for m in said), "two flying laps: silent")
# asked on track, then the change is made in the pits: the laps from before it don't count
cfg, voice, coach, said, posts = fresh()
clock = [100.0]
drive(coach, Car([us3] * 7), clock, park=False)
check("understeer" in sc.Conversation(cfg, coach, voice, sc.NullOverlay()).local("how's the balance"), "asked on track")
for f in Car([us3]).parked():
    clock[0] += 1 / 60.0
    f.laps_done = 7
    coach.update(f, clock[0])
n, fixed = len(said), Car([None] * 11)
fixed.lap = 7
drive(coach, fixed, clock)
check(not any("understeer" in m for m in said[n:]) and len(coach._bal_laps) <= 4, f"after the stop only the new laps count: {len(coach._bal_laps)}")
done()
