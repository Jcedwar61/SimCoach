"""iRacing: the spotter from the game's own CarLeftRight variable, and setup sheet rows sent as pit service requests
(fuel, tyre pressures) through a fake sender. All simulated: a synthetic SDK memory image, no game."""
import struct
import types

from _common import check, done, headless_coach, load

sc = load()
YAML = """---
WeekendInfo:
 TrackName: spa
 TrackDisplayName: Spa
 TrackLength: 6.93 km
SessionInfo:
 Sessions:
 - SessionNum: 0
   SessionLaps: unlimited
   SessionTime: 600.0000 sec
   SessionType: Practice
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
        ("PlayerCarIdx", 2, 3), ("SessionNum", 2, 0), ("SessionState", 2, 4), ("SessionFlags", 3, 0),
        ("SessionTimeRemain", 5, 1800.0)]
SPOT = [("CarLeftRight", 2, 1)]
COLD = [("dpLFTireColdPress", 4, 150.0), ("dpRFTireColdPress", 4, 151.0), ("dpLRTireColdPress", 4, 140.0),
        ("dpRRTireColdPress", 4, 141.0)]
fmt = {1: "?", 2: "i", 3: "I", 4: "f", 5: "d"}
size = {1: 1, 2: 4, 3: 4, 4: 4, 5: 8}


def build(variables, over={}):
    vh_off, n = 112, len(variables)
    off, layout = 0, []
    for name, t, _ in variables:
        layout.append((name, t, off))
        off += size[t]
    yaml = YAML.encode("latin-1")
    yaml_off = vh_off + n * 144
    bufs_off = yaml_off + len(yaml) + 64
    mem = bytearray(bufs_off + off)
    struct.pack_into("<10i", mem, 0, 2, 1, 60, 7, len(yaml), yaml_off, n, vh_off, 1, off)
    struct.pack_into("<4i", mem, 48, 100, bufs_off, 0, 0)
    for i, (name, t, o) in enumerate(layout):
        struct.pack_into("<3i?3x32s", mem, vh_off + i * 144, t, o, 1, False, name.encode())
    mem[yaml_off:yaml_off + len(yaml)] = yaml
    for (name, t, o), (_, _, v) in zip(layout, variables):
        struct.pack_into("<" + fmt[t], mem, bufs_off + o, over.get(name, v))
    return bytes(mem)


def frame(variables=BASE + SPOT + COLD, **over):
    r = sc.IRacingReader()
    r.m = sc._RawBlock(build(variables, over))
    return r.read()


# ── reader ──
want = {0: (False, False), 1: (False, False), 2: (True, False), 3: (False, True), 4: (True, True), 5: (True, False),
        6: (False, True)}
check(all(frame(CarLeftRight=k).side_cars == v for k, v in want.items()), "CarLeftRight 0..6 -> (left, right)")
check(frame(CarLeftRight=9).side_cars is None, "an unknown CarLeftRight value leaves the spotter off")
f0 = frame(BASE)
check(f0 is not None and f0.side_cars is None and f0.pit_press_kpa is None, "no CarLeftRight / pit pressures in the SDK: both stay off")
check(frame().pit_press_kpa == [150.0, 151.0, 140.0, 141.0], "pit service cold pressures read in kPa")
check(frame(BASE + SPOT + COLD[:3]).pit_press_kpa is None, "one pit pressure missing: none used")
check(frame().pos is None and frame().others is None and frame().tyre_temps is None and frame().tyre_wear is None,
      "no car positions and no tyre temperature or wear claimed")


# ── spotter ──
def drive(seq, cfg_edit=None, variables=BASE + SPOT, **over):
    """seq: [(seconds, CarLeftRight)] run at 60 Hz through the crew. Returns the spotter's lines."""
    cfg, voice, coach = headless_coach(sc)
    if cfg_edit:
        cfg_edit(cfg)
    said = []
    real = voice.say

    def say(text, now, kind="tip", **kw):
        if kind == "spot":
            said.append(text)
        return real(text, now, kind, **kw)
    voice.say = say
    t = 0.0
    for secs, lr in seq:
        fr = frame(variables, CarLeftRight=lr, **over) if ("CarLeftRight", 2, 1) in variables else frame(variables, **over)
        for _ in range(int(secs * 60)):
            coach.update(fr, t)
            coach.crew.update(fr, t)
            t += 1 / 60
    return said, voice


said, voice = drive([(2, 1), (1, 2), (1, 1), (1, 3), (1, 1), (1, 4), (1, 1)])
check(said == ["Car left.", "Clear left.", "Car right.", "Clear right.", "Three wide, you're in the middle.",
               "Clear all round."], f"calls from the game's side state: {said}")
said, _ = drive([(2, 1), (1, 5), (1, 1), (1, 6), (1, 0)])
check(said == ["Car left.", "Clear left.", "Car right.", "Clear right."], f"two cars on a side, then off: {said}")
said, _ = drive([(2, 1), (6, 2)])
check(said == ["Car left.", "Still there."], f"still alongside after a while: {said}")
said, _ = drive([(2, 1), (1, 2), (1, 4), (1, 3), (1, 1)])
check(said == ["Car left.", "Three wide, you're in the middle.", "Clear left.", "Clear right."], f"left, both, right, clear: {said}")
said, _ = drive([(2, 1), (1, 2), (1, 1)], cfg_edit=lambda c: c.update(spotter_on=False))
check(said == [], "spotter switched off: silent")
said, _ = drive([(2, 1), (1, 2), (1, 1)], cfg_edit=lambda c: c.update(spotter_swap=["iRacing", "AC"]))
check(said == ["Car left.", "Clear left."], f"the swap setting can't turn iRacing's own left into right: {said}")
said, _ = drive([(2, 1), (1, 2), (1, 1)], OnPitRoad=True)
check(said == [], "in the pit lane: silent")
said, _ = drive([(2, 1), (1, 2), (1, 1)], Speed=8.0)
check(said == [], "below 40 km/h: silent")
said, _ = drive([(2, 1), (1, 2), (1, 1)], variables=BASE)
check(said == [], "SDK without CarLeftRight: silent, no crash")
cfg, voice, coach = headless_coach(sc)
cfg["briefing_mode"] = "always"                  # the full intros, whatever ran earlier today
intro = []
coach.update(frame(), 0.0)
coach.crew.say = lambda who, text, now, *a, **k: intro.append((who, text))
coach.crew.intros(frame(), 0.0)
check(("spotter", "Spotter's up in the stand. I'll call cars alongside.") in intro, "spotter introduces himself in iRacing")
intro.clear()
coach.crew.key = None
coach.crew.intros(frame(BASE), 0.0)
check(not any(w == "spotter" for w, _ in intro), "no spotter intro when the SDK gives no side state")

# ── pit service ──
check(sc.IRacingPit._win_send(2, 5) is False or sc.sys.platform == "win32", "no Windows: the real sender does nothing")
sent = []


def use_sender(ok=True):
    sent.clear()
    sc.IRacingPit.sender = lambda cmd, val: (sent.append((cmd, val)), ok)[1]


def sheet_for(items):
    return {"sim": "iRacing", "title": "Spa · BMW M4 GT3", "items": items, "applied": set()}


def coach_at(fr):
    return types.SimpleNamespace(key=("iRacing", "Spa", "BMW M4 GT3"), last_frame=fr, applied_setup=None)


def kpa(psi):
    return int(round(psi * 6.894757))


T = sc.SetupApplier.toggle_item
ITEMS = [("Fuel", "Fuel load", "60 L"), ("Fuel", "Fuel load", "+10 L"), ("Tyres", "Front pressures", "24.5 psi"),
         ("Tyres", "Rear pressures", "+0.5 psi"), ("Aero", "Rear wing", "+1 click"), ("Fuel", "Fuel", "-5 L"),
         ("Fuel", "Fuel load", "30 L")]
use_sender()
sh, co = sheet_for(ITEMS), coach_at(frame())          # 42.3 L in the car
res = T(sh, 0, True, coach=co, log=None)
check(sent == [(2, 18)], f"fuel 'set 60' with 42.3 in the car asks for 18 L (rounded up): {sent}")
check("next stop" in res["status"] and "Nothing changes on the car until you pit" in res["status"] and "18 L" in res["status"],
      f"status says it is a request for the next stop: {res['status']}")
check(0 in res["applied"] and res["pit"]["ok"] and res["live"] is None, "the row stays ticked")
sent.clear()
res = T(sh, 1, True, coach=co, log=None)
check(sent == [(2, 28)], f"a +10 L row on top asks for 28 L: {sent}")
sent.clear()
res = T(sh, 4, True, coach=co, log=None)
check(sent == [] and 4 in res["applied"] and res["status"].startswith("Applied in iRacing"), "a wing row sends nothing and is recorded as before")
res = T(sh, 1, False, coach=co, log=None)
check(sent == [(2, 18)], f"unticking the +10 row goes back to 18 L: {sent}")
sent.clear()
res = T(sh, 0, False, coach=co, log=None)
check(sent == [(11, 0)] and "cleared" in res["status"] and "fuel" in res["status"], f"unticking the last fuel row clears fuel: {sent} {res['status']}")
sent.clear()
res = T(sh, 5, True, coach=co, log=None)
check(sent == [] and 5 not in res["applied"] and "only add fuel" in res["status"], f"taking fuel out is not sent: {res['status']}")
res = T(sh, 6, True, coach=co, log=None)
check(sent == [] and 6 in res["applied"] and "already has that much" in res["status"], f"enough fuel on board: no request: {res['status']}")

use_sender()
sh = sheet_for(ITEMS)
res = T(sh, 2, True, coach=co, log=None)
check(sent == [(3, kpa(24.5)), (4, kpa(24.5))] and kpa(24.5) == 169, f"front 24.5 psi -> LF and RF at 169 kPa: {sent}")
check("change tyres" in res["status"] and "LF 169 kPa" in res["status"] and "until you pit" in res["status"], res["status"])
sent.clear()
res = T(sh, 3, True, coach=co, log=None)
check(sent == [(5, 143), (6, 144)], f"rear +0.5 psi from 140 / 141 kPa cold: {sent}")
sent.clear()
res = T(sh, 2, False, coach=co, log=None)
check(sent == [(7, 0), (5, 143), (6, 144)], f"unticking the fronts clears tyres, then asks for the rears again: {sent}")
sent.clear()
res = T(sh, 3, False, coach=co, log=None)
check(sent == [(7, 0)] and "cleared" in res["status"] and "tyres" in res["status"], f"unticking the last pressure row clears tyres: {sent}")
check(sh["applied"] == set(), "nothing left ticked")

use_sender()
sh, co2 = sheet_for(ITEMS), coach_at(frame(BASE))      # SDK without the pit pressure variables
res = T(sh, 3, True, coach=co2, log=None)
check(sent == [] and 3 not in res["applied"] and "can't be worked out" in res["status"], f"a pressure change without the cold pressures is skipped, plainly: {res['status']}")
res = T(sh, 2, True, coach=co2, log=None)
check(sent == [(3, 169), (4, 169)] and 2 in res["applied"], "a pressure given as a value still goes")

use_sender()
sh = sheet_for(ITEMS)
res = T(sh, 0, True, coach=coach_at(None), log=None)
check(sent == [] and 0 not in res["applied"] and "fuel level" in res["status"], f"fuel 'set' with no iRacing frame is skipped: {res['status']}")
res = T(sh, 1, True, coach=coach_at(None), log=None)
check(sent == [(2, 10)] and 1 in res["applied"], "a plain +10 L needs no frame")

use_sender(ok=False)
sh = sheet_for(ITEMS)
res = T(sh, 0, True, coach=co, log=None)
check(res["pit"]["ok"] is False and 0 not in res["applied"] and "Not sent" in res["status"] and "ir_pit" not in sh,
      f"iRacing didn't take the message: row unticked, said so: {res['status']}")
sc.IRacingPit.sender = None
sh = sheet_for(ITEMS)
res = T(sh, 0, True, coach=co, log=None)
check(res["pit"]["ok"] is False and 0 not in res["applied"], "no iRacing running (real sender): not sent, row unticked")

use_sender()
sh = sheet_for([("Tyres", "Pressures", "Fronts +0.3 psi, rears -0.2 psi"), ("Fuel", "Fuel load", "60 L")])
res = sc.SetupApplier.apply_all(sh, True, coach=co, log=None)
check(sorted(sent) == sorted([(2, 18), (3, 152), (4, 153), (5, 139), (6, 140)]), f"apply all: fuel and all four tyres: {sent}")
sent.clear()
res = sc.SetupApplier.apply_all(sh, False, coach=co, log=None)
check(sorted(sent) == [(7, 0), (11, 0)], f"revert all clears both requests: {sent}")

use_sender()
sh = {"sim": "ACC", "title": "Spa · BMW", "items": ITEMS, "applied": set()}
res = T(sh, 0, True, coach=None, log=None)
check(sent == [] and res["pit"] is None, "other sims never send iRacing pit requests")
sc.IRacingPit.sender = None
done()
