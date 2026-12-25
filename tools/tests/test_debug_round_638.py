"""Bugs found going through the whole app after 6.38: race crew calls (whole simulated races), setup rows, iRacing pit
requests, voice commands, sharing and the sim readers. The coaching and voice ones are in test_debug_round_638_laps.py."""
import contextlib
import io
import json
import os
import struct
import tempfile
import threading
import types

from _common import REPO, check, done, headless_coach, load

sc = load()


# --- race crew: whole races through Crew.update ----------------------------------------------------------------
class V:
    def __init__(self):
        self.on_straight, self.hold = threading.Event(), threading.Event()
        self.on_straight.set()
        self.out, self.busy_until, self.race = [], 0.0, None

    def say(self, text, now, pri, voice=None, who=None):
        self.out.append((self.race.laps + 1, text))
        self.busy_until = now + len(text) / 15.0

    def idle(self, now):
        return now >= self.busy_until

    def prefetch(self, *a, **k):
        pass


class Race:
    """A car going round at a steady pace; the pit lane runs from pct `entry` over the line to pct `exit`."""

    def __init__(self, game="LMU", lap=100.0, fuel=60.0, use=3.0, cap=100.0, race_laps=0, dur=None, box=0.02, wear=0.0,
                 leader_gap=0.0, cfg=None, session="race", **kw):
        c = dict(sc.DEFAULT_CONFIG)
        c.update(crew_chatter="off", briefing_mode="off", pit_loss={}, pit_loss_caution={}, crew_updates="every")
        c.update(cfg or {})
        self.v = V()
        self.v.race = self
        self.cr = sc.Crew(c, self.v, sc.NullOverlay(), log=lambda *a: None)
        self.cr._first_session_today = lambda f: False
        self.game, self.lap, self.fuel, self.use, self.cap, self.race_laps, self.dur = game, lap, fuel, use, cap, race_laps, dur
        self.box, self.wearu, self.leader_gap, self.session, self.kw = box, wear, leader_gap, session, kw
        self.now, self.t0, self.laps, self.pct, self.in_pit, self.wearv, self.cur, self.last = 0.0, 0.0, 0, 0.0, False, 0.0, 0.0, 0.0
        self.dt, self.over, self.want, self.stop, self.fill, self.flag, self.pace, self.speed = 0.2, False, None, None, 0, None, 1.0, 150.0
        self.f = None

    def frame(self):
        kw = dict(session=self.session, position=5, cars=20, race_laps=self.race_laps, fuel_cap=self.cap, flag=self.flag,
                  race_over=self.over)
        if self.dur:
            tl = self.dur - (self.now - self.t0)
            kw["time_left"] = tl if tl > 0 else None
        if self.wearu:
            kw["tyre_wear"] = [self.wearv] * 3 + [self.wearv + 1]
        kw.update({a: (b(self) if callable(b) else b) for a, b in self.kw.items()})
        return sc.Frame(self.game, "spa", "Ferrari 296 GT3", self.laps, self.pct, self.speed, 1, 0, 0, 4, 7000, self.cur,
                        self.last, self.in_pit, False, fuel=max(0.0, self.fuel), track_len=6000.0, **kw)

    def step(self):
        self.f = self.frame()
        self.cr.update(self.f, self.now)
        self.now += self.dt
        self.cur += self.dt
        if self.stop is not None:
            self.stop -= self.dt
            self.speed = 0.0
            a = min(self.fill, 2.5 * self.dt)
            self.fuel, self.fill = self.fuel + a, self.fill - a
            if self.stop <= 0 and self.fill <= 0:
                self.stop, self.want, self.speed, self.wearv = None, None, 60.0, 0.0
            return
        self.speed = 60.0 if self.in_pit else 150.0
        d = self.dt / self.lap * (0.4 if self.in_pit else 1.0 / self.pace)
        p0, p1 = self.pct, self.pct + d
        self.fuel -= self.use * d
        self.wearv += self.wearu * d
        if self.want and not self.in_pit and p0 < 0.95 <= p1:
            self.in_pit = True
        if p1 >= 1.0:
            p1, p0 = p1 - 1.0, p0 - 1.0
            self.laps, self.last, self.cur = self.laps + 1, self.cur, 0.0
            if (self.race_laps and self.laps >= self.race_laps) or (self.dur and self.now - self.t0 - self.leader_gap >= self.dur):
                self.over = True
        self.pct = p1
        if self.in_pit and self.want and p0 < self.box <= p1:
            self.stop, self.fill = self.want[0], min(self.want[1], self.cap - self.fuel)
        if self.in_pit and not self.want and p0 < 0.05 <= p1:
            self.in_pit = False

    def to(self, lap, pct=0.0):
        while self.laps + self.pct < lap - 1 + pct and not self.over:
            self.step()
        return self

    def pit(self, secs=5.0, fuel=0.0):
        self.want = (secs, fuel)
        return self

    def said(self, *words, since=0):
        return [(lap, t) for lap, t in self.v.out[since:] if any(w in t for w in words)]


r = Race(fuel=70, dur=3600)
r.to(8, 0.3)
r.flag, r.pace, r.use = "sc", 1.9, 1.8
r.to(12, 0.9)
r.flag, r.pace, r.use = None, 1.0, 3.0
r.to(13, 0.5)
ans = r.cr.plan_report(r.f)
check("No more stops" not in ans and "to the end" not in ans, f"after a safety car the stop is still owed: {ans}")
check(2.8 < r.cr.fuel_per_lap() < 3.2 and r.cr.avg_lap() < 110, "...slow safety car laps aren't in the fuel or pace figures")

r = Race(game="ACC", fuel=61, cap=110, dur=1790)
r.pct, r.pace, r.use = 0.02, 1.7, 2.0                  # the formation lap: the lap counter stays at 0
while r.laps < 1:
    r.step()
r.laps, r.pace, r.use, r.cur, r.last, r.t0 = 0, 1.0, 3.0, 0.0, 0.0, r.now
r.to(2, 0.3)
check(r.cr.fuel_laps and r.cr.fuel_laps[-1] < 3.3 and not r.said("one stop"),
      f"the formation lap's fuel isn't counted into lap 1: {r.cr.fuel_laps}")

r = Race(fuel=80, dur=1790, leader_gap=60, energy=lambda r: max(0.0, 1.0 - r.now / 1950), damage=lambda r: 0.6 if r.now > 1840 else 0.0)
r.to(18, 0.2)
n = len(r.v.out)
r.to(99)
check(not r.said("ox this lap", "Box and", "make a pit stop", since=n), f"no call to pit on the last lap of a timed race: {r.v.out[n:][:4]}")

for tag, kw, upd in (("iRacing, pits closed", dict(game="iRacing", pit_open=lambda r: not r.flag), {}),
                     ("a caution stop saves nothing here", {}, {"pit_loss": {"LMU|spa": 32.0}, "pit_loss_caution": {"LMU|spa": 31.0}})):
    r = Race(fuel=70, race_laps=40, cfg=upd, gap_ahead=lambda r: 1.0 if r.flag else 4.0, gap_behind=lambda r: 1.0 if r.flag else 4.0, **kw)
    r.to(9, 0.3)
    r.flag, r.pace, r.use, n = "fcy", 1.9, 1.8, len(r.v.out)
    r.to(12, 0.9)
    check(not r.said("undercut", since=n), f"no undercut call under a caution ({tag})")

r = Race(fuel=50, dur=2700, wear=1.2)
r.to(16, 0.5).pit(5, 45)
n = len(r.v.out)
r.to(17, 0.5)
check(not r.said("ox this lap", since=n), f"no 'box this lap' when already in the pit lane: {r.v.out[n:]}")
r = Race(game="AC", fuel=17, session="practice")
r.to(4, 0.5).pit(5, 40)
n = len(r.v.out)
r.to(5, 0.5)
check(not r.said("ox this lap", since=n), "...in practice either")

r = Race(fuel=70, cap=110, race_laps=36, energy=lambda r: 1.0 - 0.06 * (r.laps + r.pct))
r.to(9, 0.5)
ans = r.cr.pit_advice(r.f)
check("lap 16" in ans, f"with virtual energy the window ends where the energy does: {ans}")
r = Race(fuel=100, cap=110, race_laps=30, energy=lambda r: 1.0 - 0.05 * (r.laps + r.pct))
r.to(5, 0.5)
check(not r.said("no stop needed"), "fuel to the end but not the energy: 'no stop needed' isn't said")

r = Race(fuel=70, dur=3600, box=0.005)
r.to(16, 0.5).pit(5, 60)
n = len(r.v.out)
r.to(17, 0.3)
check(not r.said("We need one stop", since=n), f"no lap report from halfway through the refuelling: {r.v.out[n:]}")

r = Race(fuel=48, dur=3600, rain=lambda r: 0.0, rain_in_10=lambda r: 0.7 if r.now > 500 else 0.0)
r.to(10)
hold = r.said("Hold the stop")
check(hold and not [x for x in r.said("Good time to make your pit stop") if x[0] >= hold[0][0]], "told to wait for the rain: not told to stop in the dry")

# --- setup rows -------------------------------------------------------------------------------------------------
A = sc.SetupApplier


def acts(area, setting, change):
    return [(x["key"].replace("press_", ""), x["op"], x["val"]) for x in A.parse_items(area, setting, change)]


for setting, change, want in (
        ("Starting fuel", "62 L (incl. 1.5 laps reserve)", [("fuel_load", "set", 62.0)]),
        ("Starting fuel", "62 litres (incl. 1.5 laps reserve)", [("fuel_load", "set", 62.0)])):
    check(acts("Fuel", setting, change) == want, f"{change}: sets that load")
check(acts("Brakes", "Brake power", "95 %")[0][0] == "custom", "Brake power 95 % leaves the bias alone")
fl, fr, rl, rr = "fl", "fr", "rl", "rr"
for setting, change, want in (
        ("Cold pressures", "LF 24, RF 48, LR 24, RR 45 psi", [(fl, "set", 24.0), (fr, "set", 48.0), (rl, "set", 24.0), (rr, "set", 45.0)]),
        ("Cold pressures", "FL 26.4 FR 26.4 RL 26.1 RR 26.1 psi", [(fl, "set", 26.4), (fr, "set", 26.4), (rl, "set", 26.1), (rr, "set", 26.1)]),
        ("Cold pressures", "26.4/26.4/26.1/26.1 psi", [(fl, "set", 26.4), (fr, "set", 26.4), (rl, "set", 26.1), (rr, "set", 26.1)]),
        ("Cold pressures", "24 LF, 48 RF, 24 LR, 45 RR psi", [(fl, "set", 24.0), (fr, "set", 48.0), (rl, "set", 24.0), (rr, "set", 45.0)]),
        ("Cold pressures", "FL/FR 26.4 psi, RL/RR 26.1 psi", [(fl, "set", 26.4), (fr, "set", 26.4), (rl, "set", 26.1), (rr, "set", 26.1)]),
        ("Cold pressures", "F 26.4 / R 26.1 psi", [("front", "set", 26.4), ("rear", "set", 26.1)]),
        ("Left front pressure", "24 psi", [(fl, "set", 24.0)]),
        ("Right rear pressure", "+1 psi", [(rr, "delta", 1.0)]),
        ("Left-side pressures", "-1 psi", [("left", "delta", -1.0)]),
        ("Pressures", "Drop the right front by 0.3 psi and the right rear by 0.2 psi", [(fr, "delta", -0.3), (rr, "delta", -0.2)]),
        ("Pressures", "Raise the left front half a psi", [(fl, "delta", 0.5)]),
        ("Pressures", "Lower 0.3 psi to cool the right rear", [("all", "delta", -0.3)]),
        ("Pressures", "-0.4 psi (the right rear overheats)", [("all", "delta", -0.4)]),
        ("Pressures", "Front: 26.4 psi, Rear: 26.1 psi", [("front", "set", 26.4), ("rear", "set", 26.1)]),
        ("Pressures", "-0.3 psi fronts, -0.5 psi rears", [("front", "delta", -0.3), ("rear", "delta", -0.5)])):
    got = acts("Tyres", setting, change)
    check(got == want, f"{setting} | {change}: {got}")
for setting, change, want in (
        ("Pressures", "Keep the left front, drop the right front 0.3 psi", [(fr, "delta", -0.3)]),
        ("Pressures", "FL 24 psi (165 kPa), FR 48 psi (331 kPa)", [(fl, "set", 24.0), (fr, "set", 48.0)]),
        ("Pressures", "+0.3 psi, the left front runs cold", [("all", "delta", 0.3)]),
        ("Pressures", "Front 26.4 psi and rear 26.1 psi, checking the left rear after 3 laps", [("front", "set", 26.4), ("rear", "set", 26.1)]),
        ("Pressures", "Fronts 26.4 psi, right rear 26.8 psi", [("front", "set", 26.4), (rr, "set", 26.8)]),
        ("Pressures", "Left front 26 psi, all others from the sheet", [(fl, "set", 26.0)]),
        ("Pressures", "All 26.4 psi, except the left front at 26.0 psi", [("all", "set", 26.4), (fl, "set", 26.0)]),
        ("Pressures", "Front left +0.3 psi to 26.7 psi", [(fl, "delta", 0.3)]),
        ("Pressures", "Left front from 26.4 to 26.8 psi", [(fl, "set", 26.8)]),
        ("Pressures", "Raise rears 0.3 psi for a clockwise track that loads the left side", [("rear", "delta", 0.3)]),
        ("Pressures (FL/FR/RL/RR)", "26.4 psi front, 26.1 psi rear", [("front", "set", 26.4), ("rear", "set", 26.1)]),
        ("Front left / front right pressures", "24 / 25 psi", [(fl, "set", 24.0), (fr, "set", 25.0)]),
        ("Left front", "Raise from 26.4 to 26.7 psi", [(fl, "set", 26.7)]),
        ("Pressures", "26.5 psi cold, 27.8 psi hot", [("all", "set", 26.5)]),
        ("Pressures (cold/hot)", "LF: 26.0 cold / 27.5 hot, RF: 26.2 cold / 27.7 hot psi", [(fl, "set", 26.0), (fr, "set", 26.2)]),
        ("LF and RF pressures", "26.5 psi for 27.5 psi hot", [(fl, "set", 26.5), (fr, "set", 26.5)]),
        ("LF pressure", "26.0 psi, down from 26.4 psi", [(fl, "set", 26.0)]),
        ("Fronts", "26.7 psi (+0.3 psi)", [("front", "set", 26.7)]),
        ("Front pressures", "Both +0.3 psi", [("front", "delta", 0.3)]),
        ("Pressures", "Add 0.3 psi to both rears", [("rear", "delta", 0.3)]),
        ("Pressures", "L 24 / R 46 psi", [("left", "set", 24.0), ("right", "set", 46.0)]),
        ("Pressures", "0.3 psi off the LF plus the back tyres", [("rear", "delta", -0.3), (fl, "delta", -0.3)]),
        ("Pressures", "Each tyre 27.2 psi", [("all", "set", 27.2)]),
        ("Pressures", "Current - 0.3 psi", [("all", "delta", -0.3)]),
        ("Pressures", "Slightly up, 0.2 psi", [("all", "delta", 0.2)]),
        ("Pressures", "Lower right rear 26.4 -> 26.0 psi", [(rr, "set", 26.0)]),
        ("Pressures", "Raise the left-front 0.3 psi", [(fl, "delta", 0.3)]),
        ("Pressures", "Fronts: 26.7 psi / Rears: 26.5 psi", [("front", "set", 26.7), ("rear", "set", 26.5)]),
        ("Pressures", "Raise fronts by 0.2 psi, rears down 0.1 psi", [("front", "delta", 0.2), ("rear", "delta", -0.1)]),
        ("Pressures", "Front +0.2, rear -0.1 psi", [("front", "delta", 0.2), ("rear", "delta", -0.1)]),
        ("Pressures", "Fronts 26.4 -> 26.7 psi", [("front", "set", 26.7)]),
        ("Pressures", "Fronts 27.4>27.1 psi", [("front", "set", 27.1)]),
        ("Pressures", "FL +0.3 psi (26.7), FR +0.1 psi (26.5)", [(fl, "delta", 0.3), (fr, "delta", 0.1)]),
        ("Pressures", "FL 26.4 psi (cold), FR 26.2 psi (cold)", [(fl, "set", 26.4), (fr, "set", 26.2)]),
        ("Left front", "182 kPa (26.4 psi)", [(fl, "set", 26.4)]),
        ("Pressures", "FL 182 kPa (26.4 psi), FR 180 kPa (26.1 psi)", [(fl, "set", 26.4), (fr, "set", 26.1)]),
        ("RL / RR", "-0.2 / -0.4 psi", [(rl, "delta", -0.2), (rr, "delta", -0.4)]),
        ("LF/LR/RF/RR", "20/20/26/25 psi", [(fl, "set", 20.0), (rl, "set", 20.0), (fr, "set", 26.0), (rr, "set", 25.0)]),
        ("Front tyre pressures", "Left 26.4 psi, right 26.2 psi", [(fl, "set", 26.4), (fr, "set", 26.2)]),
        ("Pressures", "Rears -0.5 psi. The left rear is overheating.", [("rear", "delta", -0.5)]),
        ("Pressures", "Left front +0.5 psi; right front: no change", [(fl, "delta", 0.5)]),
        ("Pressures", "Raise the front left and right rear by 0.3 psi", [(fl, "delta", 0.3), (rr, "delta", 0.3)]),
        ("Pressures", "26.4 psi front left / RR 26.0 psi, set FR to 26.2 psi", [(fl, "set", 26.4), (rr, "set", 26.0), (fr, "set", 26.2)]),
        ("Left/right front pressures", "26.4 psi", [(fl, "set", 26.4), (fr, "set", 26.4)]),
        ("Left front pressure", "24 psi, right front 25 psi", [(fl, "set", 24.0), (fr, "set", 25.0)])):
    got = acts("Tyres", setting, change)
    check(got == want, f"{setting} | {change}: {got}")
for change, want in (("Race distance plus 1.5 laps reserve (4 litres)", [("fuel_load", "delta", 4.0)]),
                     ("Race fuel + 1.5 laps reserve at 2.6 litres/lap", [("fuel_load", "delta", 4.0)]),
                     ("Race distance plus 1.5 laps reserve (62.5 L)", [("fuel_load", "set", 62.5)])):
    check(acts("Fuel", "Starting fuel", change) == want, f"{change}: {acts('Fuel', 'Starting fuel', change)}")
for change in ("26.5 psi all round except the front left (27 psi)", "LF 24 psi, others 26 psi", "Left front +2 clicks", "Left front +26.7 psi",
               "LF 27.5 psi, RF 27.8 psi hot", "Fronts 26.0 psi cold, rears 27.0 psi hot", "RR hot target 27.5 psi, LF 26.0 psi cold",
               "-0.3 psi LF and RR for better front bite", "Inflate LF and RF to 26.5 psi", "Raise fronts 0.4 psi. Deflate LR/RR by 0.1 psi",
               "+0.3 psi FR, keep LR and RR", "LF up, RF down 0.3 psi", "LF 26.5 psi, RF the same", "Drop LF 0.3 psi if the front pushes",
               "LF 0.3 psi higher than RF", "Fronts 26.8 psi, rears 0.4 psi lower", "All four +0.2 psi, RR unchanged", "-0.3 psi after 10 laps",
               "Dry: 26.0 psi, wet: 27.5 psi", "Outside front +0.5 psi", "1.5 psi to LF & LR keeps the RF alive", "-0.3 psi every stop", "-0.2 psi lefts, RF 24.6 psi plus RR", "RF & LR -0.7 psi, now 28.1 psi",
               "0.3 psi up LF as well as the RF", "+0.4 psi FL and FR while the rears stay put", "Nearside front 25.5 psi",
               "Left front 0.3 psi", "Left front +0.3 psi unless the right front needs 0.5 psi", "Don't raise the left front 0.3 psi"):
    check(acts("Tyres", "Pressures", change)[0][0] == "custom", f"not certain, so a note: {change}: {acts('Tyres', 'Pressures', change)}")
rng, words = __import__("random").Random(639), ("FL FR left right front rear rears all four psi +0.3 -0.2 26.4 26.4/26.1 to from ( ) , ; / and the raise lower not except "
                                                "others cold hot kPa -> . : because 3 laps % \u2212 ? é by keep").split(" ")
bad = []
for _ in range(4000):
    text = " ".join(rng.choices(words, k=rng.randint(1, 12)))
    for x in A.parse_items("Tyres", rng.choice(("Pressures", "Left front", "Rears", "FL/FR/RL/RR", "")), text):
        ok = x["key"] == "custom" or not x["key"].startswith("press_") or (abs(x["val"]) <= 10 if x["op"] == "delta" else 10 <= x["val"] <= 60)
        if not ok:
            bad.append((text, x["key"], x["op"], x["val"]))
check(not bad, f"4,000 garbled pressure rows: no error, nothing out of range: {bad[:3]}")
long = "Fronts 24.2 psi keep the front tyres in their window through the longest corners here, then set both of the rears to 24.6 psi"
row = sc.parse_setup_sheet(json.dumps({"sheet": [{"area": "Tyres", "setting": "Pressures", "change": long}]}))[0][2]
check(len(long) > 120 and long.startswith(row + " "), f"a long row is cut between words, not inside a number: {row[-20:]}")
check(acts("Fuel", "Starting fuel", "58 L + 10 L reserve") == [("fuel_load", "set", 68.0)], "58 L + 10 L reserve: 68")
check(acts("Fuel", "Starting fuel", "58 L + 4 L reserve") == [("fuel_load", "set", 62.0)], "58 L + 4 L reserve: 62")
check(acts("Tyres", "Pressures", "-0.5 psi all round, except the left rear")[0][0] == "custom", "'except the left rear' is a note, not a change to it")
check(acts("Suspension", "Anti-roll bars", "F -1 / R +1 click") == [("arb_front", "delta", -1), ("arb_rear", "delta", 1)], "ARB F -1 / R +1 click: one each way")
check(A.live_commands({"key": "press_rr", "op": "delta", "val": 1.0}) == [(5, 1, 1.0)] and
      A.live_commands({"key": "press_left", "op": "set", "val": 26.0}) == [(2, 2, 26.0), (4, 2, 26.0)], "Assetto Corsa gets the one wheel, or that side")

# --- iRacing pit requests ---------------------------------------------------------------------------------------
sent = []
crew_now = [140.0, 141.0, 140.0, 141.0]


def pit_crew(cmd, val):
    sent.append((cmd, val))
    if cmd in (3, 4, 5, 6):
        crew_now[cmd - 3] = float(val)              # iRacing shows the request where it showed the pressure
    return True


sc.IRacingPit.sender = pit_crew
lf = types.SimpleNamespace(game="iRacing", fuel=60.0, pit_press_kpa=crew_now)
co = types.SimpleNamespace(key=("iRacing", "spa", "GT3"), last_frame=lf, applied_setup=None)


def tick(sheet, rows):
    sent.clear()
    lf.pit_press_kpa = list(crew_now)
    sheet["applied"] = set(rows)
    A.sync(sheet, coach=co, log=None)
    return list(sent)


sheet = {"sim": "iRacing", "title": "x", "applied": set(), "items": [("Tyres", "Rear pressures", "-0.5 psi"), ("Aero", "Rear wing", "+1 click"),
                                                                     ("Brakes", "Brake bias", "0.5 % forward")]}
first = tick(sheet, {0})
rest = [tick(sheet, x) for x in ({0, 1}, {0, 1, 2}, {0, 2})]
tick(sheet, {2})
again = tick(sheet, {0, 2})
check(first == [(5, 137), (6, 138)] and not any(rest), f"-0.5 psi is asked for once, whatever else is ticked: {first} {rest}")
check(again == first, f"unticked and ticked again: the same pressures, not lower ones: {again}")
sheet = {"sim": "iRacing", "title": "x", "applied": set(), "items": [("Fuel", "Fuel load", "60 L"), ("Brakes", "Brake bias", "0.5 % forward")]}
tick(sheet, {0, 1})
lf.fuel = 35.0
check(tick(sheet, {0}) == [], "ticking another row mid-race doesn't change the fuel request")

# --- voice commands ---------------------------------------------------------------------------------------------
with contextlib.redirect_stdout(io.StringIO()):
    cfg, voice, coach = headless_coach(sc)
    sc.coach_loop(coach, [sc.SimReader(laps=5)], threading.Event(), test=True)
posts = []
ov = types.SimpleNamespace(post=lambda **k: posts.append(k))
conv = sc.Conversation(cfg, coach, voice, ov, log=lambda m: None)
coach.last_frame.session = coach.session = "race"
base = dict(cfg)
applied = []
real_apply = A.apply_all
A.apply_all = lambda *a, **k: (applied.append(1), real_apply(*a, **k))[1]


def ask(q):
    cfg.clear()
    cfg.update(base)
    posts.clear()
    applied.clear()
    return str(conv.local(q))


for q in ("i can't load the setup", "the game won't load my setup", "i forgot to load my setup", "after i apply the setup it oversteers",
          "don't apply the setup"):
    ask(q)
    check(not applied, f"'{q}' doesn't change the car")
ask("apply the setup")
check(applied, "...'apply the setup' does")
for q in ("don't close the setup sheet", "don't show the setup"):
    ask(q)
    check(not posts, f"'{q}' leaves the sheet as it is")
for q, lvl in (("no more coaching please", 0), ("no more feedback", 0), ("i don't need more coaching", 1), ("be quiet please", 0), ("coach, be quiet", 0),
               ("shut up coach", 0), ("more coaching", 2)):
    ask(q)
    check(cfg.get("talk_level", 1) == lvl, f"'{q}': talk level {lvl}")
for q, who in (("coach, should i use the exit kerb", None), ("go easy on the exit, coach", None), ("don't use the exit coach", None),
               ("stop using the data coach", None), ("switch from calm coach to exit coach", "perel"), ("switch to data coach", "naujoks"),
               ("set the coach to feel", "bentley"), ("data coach please", "naujoks")):
    ask(q)
    check(cfg["coach_personality"] == (who or base["coach_personality"]), f"'{q}': coach {who or 'unchanged'}")
check("Your best is" not in ask("what's the best time to pit"), "best time to pit: not a lap time")
check("target" not in ask("how far off the leader am i").lower(), "how far off the leader: not the target time")
check(ask("what's my fastest lap time").startswith("Your best"), "fastest lap time: the best one")
check("Last lap" not in ask("where did i lose time last lap"), "where did I lose time last lap: not just the lap time")
check(ask("what was my last lap").startswith("Last lap"), "...the last lap still is")
coach.last_frame.race_laps, coach.last_frame.laps_done, coach.last_frame.pct = 10, 9, 0.5
check(ask("is this the last lap").startswith("Yes"), "is this the last lap: yes")
check(ask("am i on my last lap").startswith("Yes"), "am I on my last lap: yes, not the last lap's time")
coach.last_frame.laps_done = 6
check(ask("are we on the last lap") == "No, 3 more after this one.", f"...no, with the number: {ask('are we on the last lap')}")
coach.crew.fuel_laps, coach.crew.fuel_last = [3.0, 3.0, 2.6], 2.6
check(ask("how much fuel did i use last lap") == "2.6 litres on the last lap.", "fuel used last lap")
check("laps" not in ask("how much fuel should i put in").split(".")[0] or "spare" in ask("how much fuel should i put in"), "how much fuel should I put in: what's needed")
check("last lap" not in ask("is this my last lap before the pit stop"), "the last lap before the stop isn't the race's")
check("on the last lap" not in ask("how much time did i lose last lap"), "time lost last lap: not the fuel")
coach.crew.fuel_last = None
check("couldn't measure" in ask("how much fuel did i use last lap"), "fuel used last lap, after a stop: says it couldn't be measured")
for q in ("why can't i apply the setup", "you didn't load the setup"):
    check("haven't touched" not in ask(q) and not applied, f"'{q}': doesn't claim nothing was changed")
for q, who in (("i don't like this coach, switch to the data coach", "naujoks"), ("don't switch to the data coach", None),
               ("i don't want you to switch to the data coach", None), ("i didn't ask you to switch to the calm coach", None),
               ("i don't think we should switch to the data coach", None), ("switch to the data coach, i don't like this one", "naujoks"), ("never go to the data coach", None)):
    ask(q)
    check(cfg["coach_personality"] == (who or base["coach_personality"]), f"'{q}': coach {who or 'unchanged'}")
for q in ("hey coach, teach me to drive", "i'm new to this, teach me", "will you teach me to drive"):
    ask(q)
    check(cfg.get("new_driver"), f"'{q}' starts the lessons")
ask("that'll teach me")
check(not cfg.get("new_driver"), "'that'll teach me' doesn't start the lessons")
ask("teach me please")
check(cfg.get("new_driver"), "...'teach me please' does")

# --- sharing ----------------------------------------------------------------------------------------------------
best, refs = tempfile.mkdtemp(), tempfile.mkdtemp()
lap = json.load(open(os.path.join(REPO, "references", sorted(x for x in os.listdir(os.path.join(REPO, "references")) if x.endswith(".json") and "__" in x)[0]), encoding="utf-8"))
name = sc.library_file_name(lap["key"])
own = {k: v for k, v in lap.items() if k != "source"}
json.dump(own, open(os.path.join(best, name), "w"))
json.dump(own, open(os.path.join(refs, name), "w"))
check(sc.laps_to_auto_share(best, refs, {}) == [name], "a new best lap is shared")
json.dump(dict(own, source="library"), open(os.path.join(refs, name), "w"))
check(sc.laps_to_auto_share(best, refs, {}) == [], "a deleted lap whose place a library lap took isn't")
long = dict(own, key=["x" * 95, "y" * 95, "z" * 95])
check(sc.inbox_lap_problem(own, name, None) is None, f"(the lap itself may go in: {sc.inbox_lap_problem(own, name, None)})")
check(sc.inbox_lap_problem(long, sc.library_file_name(long["key"]), None), "a lap whose file name wouldn't fit on a disk is refused")
check(sc.inbox_lap_problem(dict(own, saved="buy my stuff at example.com"), name, None), "a lap with words where the date goes is refused")
check(sc.inbox_lap_problem(dict(own, corners=[], best_corner={}), name, None), "a lap with no corners is refused")

# --- readers ----------------------------------------------------------------------------------------------------
P = struct.pack_into
sc._UDPPort.subscribe = classmethod(lambda *a, **k: None)


def tel(i, x, z, v, clock):
    t = bytearray(1888)
    P("<i", t, 0, i), P("<d", t, 12, clock), P("<3d", t, 160, x, 0, z), P("<3d", t, 184, 0, 0, -v), P("<i", t, 352, 5), P("<d", t, 356, 7000.0)
    P("<d", t, 388, 1.0), P("<d", t, 524, 50.0), P("<d", t, 532, 8000.0), P("<d", t, 608, 100.0)
    t[32:36] = b"GT3x"
    for w in range(4):
        t[848 + w * 260 + 179] = 33
        P("<d", t, 848 + w * 260 + 40, v / 0.33)
    return bytes(t)


def veh(i, me, z, pits):
    v = bytearray(584)
    P("<i", v, 0, i), P("<h", v, 100, 3), P("<d", v, 104, z), P("<d", v, 464, 20.0)
    v[4:6], v[196], v[198], v[199], v[506] = b"Me", me, pits, 3, 2
    return bytes(v)


def rf2(clock, scored, pits=0, mine=0, z=1000.0):
    s = bytearray(560)
    s[12:21] = b"Test Ring"
    P("<i", s, 76, 10), P("<d", s, 80, scored), P("<d", s, 100, 5000.0), P("<i", s, 116, 2), P("<i", s, 96, 30)
    s[120], s[127] = 5, 1
    rd = sc.RF2Reader()
    rd.s = sc._RawBlock(bytes(s) + veh(1, 1, z, mine) + veh(2, 0, 1000.0, pits))
    rd.t = sc._RawBlock(bytes(12) + struct.pack("<i", 2) + tel(1, 0, 1000.0, 60.0, clock) + tel(2, 5.5, 1000.0, 20.0, clock))
    return rd.read()


f = rf2(50.15, 50.0)
check(abs(f.pct * 5000.0 - 1009.0) < 0.1 and abs(f.cur_time - 20.15) < 0.001, f"rFactor 2: position carried on to the telemetry's clock: {f.pct * 5000:.1f} m")
check(rf2(50.15, 50.0, z=4995.0).pct < 1.0 and rf2(50.15, 50.0, z=4995.0).pct > 0.99, "...but not over the line before the lap is counted")
check(abs(rf2(90.0, 50.0).pct * 5000.0 - 1000.0) < 0.1, "...and left alone when the clocks don't belong together")
check(rf2(50.0, 50.0).others and not rf2(50.0, 50.0, pits=1).others, "a car in the pit lane isn't alongside")
check(rf2(50.0, 50.0, pits=1).around and rf2(50.0, 50.0, pits=1, mine=1).others, "...it is still on the radar, and alongside when you're both in there")


def f1(mine, his):
    def hdr(pid, n):
        d = bytearray(n)
        P("<HBBBBB", d, 0, 2025, 25, 1, 0, 1, pid)
        d[7:15], d[28] = b"ABCDEFGH", 255
        return d
    rd = sc.F1Reader(20777)
    s = hdr(1, 900)
    s[35], s[36] = 15, 7
    P("<H", s, 33, 5891)
    rd.parse(bytes(s))
    d = hdr(2, 31 + 22 * 57)
    for k, (pos, pit) in enumerate(((3, mine), (9, his))):
        o = 29 + k * 57
        d[o + 32], d[o + 33], d[o + 34] = pos, 5, pit
        P("<f", d, o + 20, 300.0 + k)
    rd.parse(bytes(d))
    m = hdr(0, 29 + 22 * 60)
    P("<3f", m, 29, 100.0, 0.0, 100.0), P("<3h", m, 59, 32767, 0, 0), P("<3f", m, 89, 105.5, 0.0, 101.0)
    rd.parse(bytes(m))
    return rd.others


check(f1(0, 0) and not f1(0, 1) and f1(1, 1), "F1 25: the same for a car that is pitting")

src = open(os.path.join(REPO, "tools", "tests", "test_iracing.py"), encoding="utf-8").read()
g = {"__name__": "x", "__file__": os.path.join(REPO, "tools", "tests", "test_iracing.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(src[:src.index("r = sc.IRacingReader()")], g)
ir = g["sc"]
g["VARS"].append(("IsOnTrack", 1, 1, True))


def iracing(yaml=None, **over):
    if yaml:
        g["YAML"] = yaml
    rd = ir.IRacingReader()
    rd.m = ir._RawBlock(g["build"](values_override=over))
    return rd.read()


check(iracing(PlayerTrackSurface=-1, IsOnTrack=False, OnPitRoad=False, Speed=0.0).in_pit, "iRacing: in the garage is in the pits, not on the grid")
check(not iracing(PlayerTrackSurface=3, IsOnTrack=True, OnPitRoad=False).in_pit, "...on the track isn't")
full = iracing().fuel_cap
half = iracing(g["YAML"].replace(" DriverCarFuelMaxLtr:", " DriverCarMaxFuelPct: 0.500\n DriverCarFuelMaxLtr:")).fuel_cap
check(full > 0 and abs(half - full / 2) < 0.01, f"iRacing: the series' fuel limit counts: {full} -> {half}")

# --- AI errors --------------------------------------------------------------------------------------------------
import anthropic      # noqa: E402
import openai         # noqa: E402


def err(mod, cls, status, text, body):
    rq = types.SimpleNamespace(headers={})
    resp = types.SimpleNamespace(status_code=status, headers={}, request=rq, history=[], next_request=None)
    return getattr(mod, cls)(text, response=resp, body=body)


e = err(anthropic, "BadRequestError", 400, "Your credit balance is too low to access the Anthropic API.", None)
check("out of credit" in sc.openai_problem(e, "anthropic") and sc._ai_transient(e), "Claude account out of credit: says so, and the other provider is tried")
e = err(openai, "BadRequestError", 400, "Error code: 400", [{"error": {"message": "API key not valid."}}])
check("API key" in sc.openai_problem(e, "gemini"), "Gemini's bad key in a list reply: says it's the key")
e = err(openai, "RateLimitError", 429, "You exceeded your current quota: generate_content_free_tier_requests. Please retry in 12.4s.", None)
check("rate limiting" in sc.openai_problem(e, "gemini"), "Gemini's free limit per minute: wait, not top up")
e = err(openai, "RateLimitError", 429, "Rate limit reached for requests per min (RPM): Limit 3. Please try again in 20s. Check your plan and billing.",
        {"code": "rate_limit_exceeded"})
check("rate limiting" in sc.openai_problem(e, "openai"), "OpenAI's limit per minute: wait, not top up")
e = err(openai, "RateLimitError", 429, "Quota exceeded: GenerateRequestsPerDayPerProjectPerModel-FreeTier, free_tier_requests", None)
check("tomorrow" in sc.openai_problem(e, "gemini"), "Gemini's free limit for the day: says when it's back")

# --- sharing ----------------------------------------------------------------------------------------------------


class W:
    v = None

    def set(self, v):
        self.v = v

    def configure(self, **k):
        self.v = k.get("text")


def share_label(laps):
    c = dict(sc.DEFAULT_CONFIG, auto_share=True, github_token="", github_login="", shared_laps=laps)
    a = types.SimpleNamespace(cfg=c, auto_share_var=W(), best_lbl=W(), gh_btn=W(), _gh_client_id=lambda: "id")
    a._gh_token = lambda: sc.App._gh_token(a)
    sc.App._gh_label(a)
    return c["auto_share"], a.best_lbl.v or ""


sc.save_config = lambda c: None
check(share_label({"a.json": {"sha": "x", "status": "proposed", "via": "inbox"}})[0], "shared without an account in 6.38: automatic sharing stays on")
on, told = share_label({})
check(not on and "signed out" not in told, f"...set up with a sign-in that is gone: off, and says how to go on: {told}")
c = dict(sc.DEFAULT_CONFIG, auto_share=True, github_token="t", github_login="sam", shared_laps={"a.json": {"sha": "x", "via": "inbox"}})
a = types.SimpleNamespace(cfg=c, auto_share_var=W(), best_lbl=W(), gh_btn=W(), _gh_client_id=lambda: "id", _gh_token=lambda: c["github_token"])
sc.App._gh_label(a)
c.update(github_token="", github_login="")
sc.App._gh_label(a)
check(not c["auto_share"], "agreed to with a sign-in, then signed out: asks again")
flat = {"speed": [300.0] * sc.BINS, "thr": [1.0] * sc.BINS, "brk": [0.0] * sc.BINS, "t": [51.36 * i / sc.BINS for i in range(sc.BINS)]}
lap = {"key": ["iRacing", "talladega", "Next Gen Chevrolet"], "ref": flat, "best_time": 51.36, "corners": [], "best_corner": {}, "saved": "2026-12-24 10:00"}
check(sc.inbox_lap_problem(lap, sc.library_file_name(lap["key"]), None) is None, "an oval lap that is flat all the way round is accepted")

# --- race crew, part two ----------------------------------------------------------------------------------------
r = Race(fuel=60, dur=3600)
r.flag, r.pace, r.use = "sc", 1.9, 1.8
r.to(2, 0.1)
early = [t for _l, t in r.v.out] + [str(r.cr.plan_report(r.f)), str(r.cr.pit_advice(r.f)), str(r.cr.fuel_need(r.f))]
r.flag, r.pace, r.use = None, 1.0, 3.0
r.to(4, 0.1)
check(not any("no stop needed" in t.lower() for t in early) and r.cr.fuel_laps and 2.9 < r.cr.fuel_per_lap() < 3.1 and r.cr.avg_lap() < 110,
      f"a start behind the safety car: no plan from its laps, and the first green lap replaces them: {r.cr.fuel_laps}")
r = Race(fuel=70, dur=3600)
r.to(6, 0.3)
r.flag, r.pace, r.use = "sc", 1.9, 1.8
r.to(8, 0.2)
check(1.7 < r.cr.fuel_last < 1.9 and 2.9 < r.cr.fuel_per_lap() < 3.1, "fuel used last lap is the last lap's, also behind the safety car")
r = Race(fuel=70, cap=110, race_laps=36, energy=lambda r: 1.0 - 0.06 * (r.laps + r.pct))
r.to(16, 0.3)
check("energy window" in r.cr.pit_advice(r.f), f"asked at the end of the energy window: {r.cr.pit_advice(r.f)}")
r.to(16, 0.9)
boxes = r.said("ox this lap")
check(len({lap for lap, _t in boxes}) == len(boxes) and not r.said("fuel window"), f"...one call to box a lap, for energy: {boxes}")
r = Race(fuel=48, dur=3600, rain=lambda r: 0.0, rain_in_10=lambda r: 0.7 if r.now > 500 else 0.0)
r.to(10, 0.3)
check("rain" in r.cr.pit_advice(r.f), f"in the window with rain coming: hold: {r.cr.pit_advice(r.f)}")
r = Race(fuel=48, dur=3600, rain=lambda r: 0.0, rain_in_10=lambda r: 0.7 if 500 < r.now < 800 else 0.0)
r.to(11, 0.3)
check("rain" not in (r.cr.pit_advice(r.f) or ""), "...and not once the rain has gone from the forecast")
for change in ("Both rears 27.4>27.1 psi and recheck the back tyres after a 5-lap run",
               "Let 0.3 psi out of the whole set and recheck rear tyres after a 5-lap run"):
    check(acts("Tyres", "Pressures", change)[0][0] == "custom", f"{change}: a note, not the old value or the rears alone")
done()
