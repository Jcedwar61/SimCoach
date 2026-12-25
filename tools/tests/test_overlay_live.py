"""The overlay's live data: ABS and traction control cutting in, steering, the proximity radar and the tyre grid.
Every reader is given a memory block or packet built to the documented layout; a sim that doesn't share something
must leave it unknown (None), never "off". Then the pedal meter's history, the radar's geometry and the colours."""
import math
import struct

from _common import check, done, headless_coach, load

sc = load()
F = lambda game="ACC", **k: _frame(game, k)                                     # noqa: E731


def _frame(game, k):
    f = sc.Frame(game, "t", "c", 0, k.pop("pct", 0.5), k.pop("speed", 100.0), k.pop("thr", 0.0), k.pop("brk", 0.0),
                 k.pop("steer", 0.0), k.pop("gear", 3), 5000.0, 10.0, 0.0, False, False)
    for n, v in k.items():
        setattr(f, n, v)
    return f


# --- ACC / Assetto Corsa -------------------------------------------------------------------------------------------
def ac_frame(game, tc=0.0, ab=0.0, zones=None):
    p, g, s = bytearray(800), bytearray(1600), bytearray(1200)
    struct.pack_into("<i", g, 4, 2)
    s[134:140], s[68:74] = "spa".encode("utf-16-le"), "car".encode("utf-16-le")
    struct.pack_into("<f", p, 28, 150.0)
    struct.pack_into("<4f", p, 152, 80.0, 81.0, 78.0, 79.0)
    struct.pack_into("<f", p, 204, tc)
    struct.pack_into("<f", p, 252, ab)
    for k, row in enumerate(zones or ()):
        struct.pack_into("<4f", p, 368 + 16 * k, *row)
    rd = sc.ACReader()
    rd.m, rd._cur_game = [bytes(p), bytes(g), bytes(s)], game
    rd._game = lambda: game
    for name in ("_acc_race", "_acc_cars", "_csp_weather", "_crewchief"):
        setattr(rd, name, lambda *a, **k: None)
    return rd.read()


a, b, c = ac_frame("ACC"), ac_frame("ACC", ab=0.6), ac_frame("ACC", tc=0.3)
check((a.abs_on, a.tc_on) == (False, False) and (b.abs_on, b.tc_on) == (True, False)
      and (c.abs_on, c.tc_on) == (False, True), "ACC: ABS at 252 and TC at 204, each on its own")
a = ac_frame("AC", tc=0.12, ab=0.1, zones=[(90, 91, 92, 93), (80, 81, 82, 83), (70, 71, 72, 73)])
check(a.abs_on is None and a.tc_on is None, "AC: those two fields are slip limits there, so they aren't shown as activity")
check(a.tyre_zones == [(70, 80, 90), (91, 81, 71), (72, 82, 92), (93, 83, 73)],
      f"AC: inner / middle / outer turned into left / middle / right, mirrored on the right-hand side ({a.tyre_zones})")
check(ac_frame("AC").tyre_zones is None, "AC: empty tread temperatures give none")


# --- AC EVO --------------------------------------------------------------------------------------------------------
def evo_frame(tc=0, ab=0, deg=0, steer=0.0):
    p, g, st = bytearray(800), bytearray(4900), bytearray(208)
    struct.pack_into("<i", g, 4, 2)
    st[136:140] = b"spa\x00"
    struct.pack_into("<f", st, 204, 7004.0)
    struct.pack_into("<f", p, 24, steer)
    struct.pack_into("<4f", p, 152, 80.0, 81.0, 78.0, 79.0)
    g[45], g[46] = tc, ab
    struct.pack_into("<i", g, 156, deg)
    rd = sc.ACEvoReader()
    rd.m = (bytes(p), bytes(g), bytes(st))
    return rd.read()


a, b = evo_frame(tc=1, deg=-95, steer=-0.2), evo_frame(ab=1)
check((a.tc_on, a.abs_on, a.steer_deg) == (True, False, -95.0) and (b.tc_on, b.abs_on, b.steer_deg) == (False, True, 0.0),
      "AC EVO: TC at 45, ABS at 46, degrees at 156")
check(evo_frame(deg=95, steer=-0.2).steer_deg == -95.0, "AC EVO: the side always matches the steering trace")
check(evo_frame(tc=200).tc_on is None, "AC EVO: a byte that isn't a bool means a changed layout: unknown")
check(evo_frame(steer=0.4).steer_deg is None, "AC EVO: 0 degrees with the wheel turned isn't believed")


# --- LMU / rFactor 2 -----------------------------------------------------------------------------------------------
def rf2_frame(cls, game, ab=0, tc=0, rng=540.0):
    rd = cls.__new__(cls)
    info, veh, tel = bytearray(1024), bytearray(1024), bytearray(4096)
    for w in range(4):
        wb = 848 + w * 260
        tel[wb + 179] = 33
        struct.pack_into("<3d", tel, wb + 128, *(273.15 + t + w for t in (80.0, 85.0, 90.0)))
    struct.pack_into("<f", tel, 692, rng)
    tel[746], tel[747] = ab, tc
    return rd._vehicle_frame(game, info, veh, tel, False)


a = rf2_frame(sc.RF2Reader, "rFactor 2")
check(a.abs_on is None and a.tc_on is None, "rFactor 2: no ABS / TC activity shared, so unknown")
check(all(abs(x - y) < 0.01 for x, y in zip(a.tyre_zones[1], (81.0, 86.0, 91.0))) and a.steer_deg == 0.0,
      f"rFactor 2 / LMU: three tread temperatures a tyre, left to right ({a.tyre_zones and a.tyre_zones[1]})")
check(rf2_frame(sc.RF2Reader, "rFactor 2", rng=0.0).steer_deg is None, "...no wheel range: no degrees")


def lmu_flags(ab, tc):
    tel, fr = bytearray(1888), F("LMU")
    tel[746], tel[747] = ab, tc
    rd = sc.LMUReader.__new__(sc.LMUReader)
    rd._ve_car, rd._ve_pct, rd._ve_seen = None, False, False
    rd._lmu_extras(fr, tel)
    return fr.abs_on, fr.tc_on


check(lmu_flags(1, 0) == (True, False) and lmu_flags(0, 1) == (False, True) and lmu_flags(7, 0) == (None, None),
      "LMU: ABS at 746, TC at 747, junk is unknown")


# --- AMS2, RaceRoom -------------------------------------------------------------------------------------------------
def ams2_frame(ab, others=()):
    b = bytearray(20700)
    struct.pack_into("<I", b, 8, 2)
    struct.pack_into("<ii", b, 20, 0, 1 + len(others))
    b[28] = 1
    for k, xyz in enumerate(((100.0, 0.0, 100.0),) + tuple(others)):
        b[28 + k * 100] = 1
        struct.pack_into("<3f", b, 28 + k * 100 + 68, *xyz)
    struct.pack_into("<f", b, 6704, 4000.0)
    b[6576:6580], b[6444:6448] = b"spa\x00", b"car\x00"
    b[6888] = ab
    rd = sc.AMS2Reader()
    rd.m = bytes(b)
    return rd.read()


a = ams2_frame(1, [(103.0, 0.0, 101.0), (100.0, 0.0, 118.0), (100.0, 0.0, 160.0)])
check(a.abs_on is True and ams2_frame(0).abs_on is False and a.tc_on is None, "AMS2: ABS at 6888; traction control isn't shared")
check(len(a.others) == 1 and len(a.around) == 2, f"AMS2: the radar sees further than the spotter ({a.others}, {a.around})")


def r3e_frame(ab, tc, rng=900, marks=(85.0, 60.0, 110.0)):
    b = bytearray(44024)
    struct.pack_into("<i", b, 0, 3)
    struct.pack_into("<f", b, 736, 4500.0)
    struct.pack_into("<f", b, 1524, -0.5)
    struct.pack_into("<iii", b, 1532, rng, ab, tc)
    for w in range(4):
        struct.pack_into("<6f", b, 1744 + w * 24, 80.0 + w, 85.0, 90.0, *marks)
    rd = sc.R3EReader()
    rd.m = bytes(b)
    return rd.read()


a, b, c = r3e_frame(5, 1), r3e_frame(0, 5), r3e_frame(-1, -1, rng=-1, marks=(-1.0, -1.0, -1.0))
check((a.abs_on, a.tc_on, b.abs_on, b.tc_on) == (True, False, False, True) and c.abs_on is None and c.tc_on is None,
      "RaceRoom: 5 is 'currently active', -1 'not available'")
check(abs(a.steer_deg + 225.0) < 0.01 and c.steer_deg is None, f"RaceRoom: degrees from the wheel's range ({a.steer_deg})")
check(a.tyre_zones[2] == (82.0, 85.0, 90.0) and a.tyre_marks == [(60.0, 110.0)] * 4 and c.tyre_marks is None,
      f"RaceRoom: tread temperatures and the game's own cold and hot marks ({a.tyre_marks})")

# --- F1 25: cars from the motion packet ----------------------------------------------------------------------------
rd = sc.F1Reader.__new__(sc.F1Reader)
rd._uid = None
rd._new_session()
pkt = bytearray(29 + 22 * 60)
struct.pack_into("<HBBBBB", pkt, 0, 2025, 25, 1, 0, 1, 0)
for k, xyz in enumerate([(50.0, 2.0, 50.0), (52.5, 2.0, 50.0), (50.0, 2.0, 65.0), (50.0, 2.0, 300.0)]):
    struct.pack_into("<3f", pkt, 29 + k * 60, *xyz)
struct.pack_into("<3h", pkt, 29 + 30, 32767, 0, 0)
rd.parse(bytes(pkt))
check(len(rd.others) == 1 and len(rd.around) == 2, "F1 25: the near cars reach the radar")
rd._new_session()
check(rd.around is None, "...and are forgotten with the session")

# --- nothing broken gets through -----------------------------------------------------------------------------------
nan = float("nan")
f = sc._sane_frame(F(steer_deg=nan, tyre_zones=[(1, 2, 3)] * 3, tyre_marks=[(1, nan)] * 4, along=[nan, 3.0],
                     around=[(1.0, nan, 2.0), (1.0, 2.0, 3.0)]))
check(f.steer_deg is None and f.tyre_zones is None and f.tyre_marks is None and f.along == [3.0] and f.around == [(1.0, 2.0, 3.0)],
      "broken numbers from any reader never reach the overlay")

# --- the pedal meter's history --------------------------------------------------------------------------------------
m = sc.PedalMeter()
ref = {k: [0.25] * sc.BINS for k in ("speed", "thr", "brk", "steer")}
m.update(F(steer=0.3), ref, 5000.0, (0, 0))
m.update(F(steer=-0.4), ref, 5000.0, (1, 0), True)
m.update(F(steer=9.0), ref, 5000.0, (1, 0), True)
m.update(F(steer=nan, tc_on=True), ref, 5000.0, (1, 1), True)
h = list(m.hist)
check([q[4] for q in h] == [0.3, -0.4, 1.0, 0.0], "steering kept, within -1 to 1")
check(h[0][5] is None and h[1][5] == 0.25, "the dashed steering line is only your own lap's")
check([q[6] for q in h] == [False, True, False, False] and [q[7] for q in h] == [False, False, False, True],
      "an ABS pulse that came and went between two screen updates is still drawn, once")
cfg, voice, coach = headless_coach(sc)
for k in range(6):
    coach.update(F("AC", pct=0.1 + k * 0.001, abs_on=k in (2, 3), tc_on=None), k / 60)
check((coach.abs_n, coach.tc_n) == (2, 0), f"the coach counts the frames for it ({coach.abs_n}, {coach.tc_n})")


# --- the radar -----------------------------------------------------------------------------------------------------
def drive(heading, cars, swap=False, right=None, gear=3, steps=8, view=None, speed=100.0):
    """Drive a few metres towards `heading` (radians from +z) and look: `cars` are (metres right, metres ahead)."""
    v = view or sc.RadarView()
    fx, fz = math.sin(heading), math.cos(heading)
    rx, rz = fz, -fx
    s_ = -1.0 if gear < 0 else 1.0
    out = None
    for k in range(steps):
        x, z = 500.0 + s_ * fx * k, -200.0 + s_ * fz * k
        around = [(x + a_ * rx + b_ * fx, 3.0, z + a_ * rz + b_ * fz) for a_, b_ in cars]
        out = v.update(F(pos=(x, 3.0, z), around=around, right=right(rx, rz) if right else None, gear=gear, speed=speed), swap)
    return out


def close(got, want):
    return got is not None and len(got) == len(want) and all(math.hypot(p[0] - q[0], p[1] - q[1]) < 0.05 for p, q in zip(got, want))


CARS = [(3.0, 1.0), (-2.0, 12.0), (0.0, -15.0)]
ok = all(close(drive(k * math.pi / 6, CARS)["cars"], CARS) for k in range(12))
check(ok, "cars stay where they are around you whichever way the track goes (12 headings)")
v = drive(0.7, CARS)
check(v["right"] and not v["left"], "a car alongside on the right lights the right-hand side")
v = drive(0.7, CARS, swap=True)
check(v["left"] and not v["right"] and close(v["cars"], [(-x, y) for x, y in CARS]), "the spotter's left / right swap turns the radar too")
check(close(drive(0.7, CARS, gear=-1)["cars"], CARS), "reversing doesn't turn the picture round")

def shunt(moves):
    """Drive along +z in quarter-metre steps, [(gear, steps)], with a car 3 m right and 10 m ahead all the time."""
    v_, z, seen = sc.RadarView(), 0.0, []
    for gear, steps in moves:
        for _ in range(steps):
            z += 0.25 if gear == 1 else -0.25
            got = v_.update(F(pos=(0.0, 0.0, z), around=[(3.0, 0.0, z + 10.0)], gear=0 if gear == "N" else gear, speed=5.0))
            seen.append(got is None or close(got["cars"], [(3.0, 10.0)]))
    return seen


check(all(shunt([(1, 40), (-1, 40), (1, 40)])), "forward, back out, forward again: the picture never turns round")
check(all(shunt([(1, 40), (-1, 20), ("N", 20), (-1, 10)])), "...nor when it rolls on backwards in neutral")
same = drive(1.1, CARS, right=lambda a_, b_: (a_, b_))
check(close(same["cars"], CARS), "F1: the sim's own right-hand direction is used")
check(close(drive(1.1, CARS, right=lambda a_, b_: (-a_, -b_))["cars"], [(-x, y) for x, y in CARS]),
      "...and ahead stays ahead even if that direction points the other way")
r = sc.RadarView()
drive(0.4, CARS, view=r)
check(close(r.update(F(pos=(507 * 1.0, 3.0, -190.0), around=[], speed=0.0))["cars"], []), "stopped: the last direction is kept")
check(sc.RadarView().update(F(pos=(1.0, 1.0, 1.0), around=[(2.0, 1.0, 2.0)])) is None, "not moved yet: no guess about which way is up")
v = drive(0.0, [(0.0, 0.0), (1.0, 25.0), (30.0, 0.0)])
check(v["cars"] == [], "your own car listed twice, or cars out of range, aren't drawn")
r = sc.RadarView()
drive(0.0, [], view=r)
v = r.update(F(pos=(500.0, 3.0, -192.0), around=[(502.0, 11.0, -192.0), (502.0, nan, -192.0)]))
check(v["cars"] == [], "a car on the bridge above isn't beside you, and a broken position is left out")
v = sc.RadarView().update(F("iRacing", side_cars=(True, False), along=[1.5, -12.0, 40.0]))
check(v["cars"] == [(-3.0, 1.5)] and v["bars"] == [-12.0] and v["left"] and not v["right"],
      f"iRacing: beside you on its side, the car behind as a bar with no side claimed ({v})")
v = sc.RadarView().update(F("iRacing", side_cars=(False, False), along=[]))
check(v == {"cars": [], "bars": [], "left": False, "right": False, "near": None}, "iRacing: nobody near is an empty radar, not a missing one")
v = sc.RadarView().update(F("iRacing", side_cars=(True, True), along=[4.0, -4.5, 13.0]))
check(v["cars"] == [(-3.0, 0.0), (3.0, 0.0)] and v["bars"] == [13.0], f"iRacing, three wide: no guess about who is on which side ({v})")
v = sc.RadarView().update(F("iRacing", side_cars=(True, False), along=[]))
check(v["near"] is None and sc.RadarView().update(F("iRacing", side_cars=(False, False), along=[12.0]))["near"] == 12.0,
      "iRacing: no distance is made up for a car alongside")
check(sc.RadarView().update(F("EA WRC")) is None, "a sim without other cars gives none")

# --- tyre colours --------------------------------------------------------------------------------------------------


def rgb(t, marks=None):
    return tuple(int(sc.tyre_colour(t, marks)[k:k + 2], 16) for k in (1, 3, 5))


check(rgb(30)[2] > rgb(30)[0] and rgb(85)[1] > max(rgb(85)[0], rgb(85)[2]) and rgb(115)[0] > 2 * rgb(115)[2],
      "blue when cold, green in the window, red when too hot")
check(sc.tyre_colour(105) == sc.tyre_colour(130, (90, 130)) and sc.tyre_colour(-500) and sc.tyre_colour(9999),
      "the sim's own marks move the colours; silly numbers still give a colour")

# --- settings ------------------------------------------------------------------------------------------------------
import json                                                             # noqa: E402
import os                                                               # noqa: E402


def cfg_from(d):
    os.makedirs(os.path.dirname(sc.CONFIG_PATH), exist_ok=True)
    json.dump(d, open(sc.CONFIG_PATH, "w"))
    c_ = sc.load_config()
    return [c_[k] for k in ("overlay_steer", "overlay_radar", "overlay_tyres")]


check(cfg_from({}) == [True] * 3 and cfg_from({"overlay_pedals": True}) == [True] * 3, "the new parts are on")
check(cfg_from({"overlay_pedals": False}) == [False] * 3 and cfg_from({"overlay_pedals": False, "overlay_radar": True})
      == [False, True, False], "...unless the driver had cut the overlay down to the delta, or has chosen")
cfg_from({"radar_pos": "junk", "radar_size": "huge", "tyres_pos": [1], "tyres_size": 7})
c_ = sc.load_config()
check(c_["radar_pos"] is c_["tyres_pos"] is None and c_["radar_size"] == c_["tyres_size"] == "medium", "damaged settings go back to the defaults")
cfg_from({"radar_pos": [-900, 400], "radar_size": "large"})
c_ = sc.load_config()
check(c_["radar_pos"] == [-900, 400] and c_["radar_size"] == "large", "good ones are kept, on a second monitor too")
if sc._np is not None:                  # a steep reference line stays there wherever the dashes fall
    class Pic:
        def __init__(self, **k):
            self.data = b""

        def configure(self, data=b"", **k):
            self.data = data
    P = sc.TracePicture(type("Tk", (), {"PhotoImage": Pic}), 330, 60, "#101418", (0.0, 30.0), "#202830")
    n, seen = 120, []
    for at in range(40, 80):
        P.draw(n, [("ref_brk", [0.0] * at + [1.0] * (n - at), "#b85a5a", 1.6, True, 0, None)])
        body = sc._np.frombuffer(P.img.data.split(b" 255\n", 1)[1], sc._np.uint8).reshape(60, 330, 3)
        seen.append(int((body[15:45, :, 0] > 120).any(axis=1).sum()))
    check(min(seen) >= 28, f"the reference's braking edge is drawn top to bottom in every frame: {min(seen)} of 30 rows")
check({"radar", "tyres"} <= set(dict(sc.BUTTON_ACTIONS)), "wheel buttons can show and hide the radar and the tyres")
done()
