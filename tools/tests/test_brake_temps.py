"""Brake temperatures: every reader that has them reads them from the documented place into Frame.brake_temps (front
left, front right, rear left, rear right, °C), and the engineer says where a hot brake axle gets its heat. What it
says, when it says it again, and when it must stay silent."""
import struct
import threading

from _common import check, done, headless_coach, load

sc = load()
WANT = [612.0, 598.0, 431.0, 425.0]                 # front left, front right, rear left, rear right


def near(got, want=WANT, tol=0.01):
    return got is not None and len(got) == 4 and all(abs(a - b) < tol for a, b in zip(got, want))


# --- the helper every reader goes through --------------------------------------------------------------------------
check(sc._brake_c([0.0] * 4) is None and sc._brake_c([-1.0] * 4) is None, "zeros and -1 mean the sim didn't fill them in")
check(sc._brake_c([float("nan"), 500, 500, 500]) is None and sc._brake_c([5000, 500, 500, 500]) is None
      and sc._brake_c([500, 500, 500]) is None, "nonsense is dropped")
check(near(sc._brake_c([x + 273.15 for x in WANT], kelvin=True)) and sc._brake_c([0.0] * 4, kelvin=True) is None,
      "kelvin is converted, and an empty kelvin block is still empty")
f0 = sc.Frame("AC", "t", "c", 0, 0.5, 100.0, 0.0, 0.0, 0.0, 3, 5000.0, 10.0, 0.0, False, False)
f0.brake_temps, f0.brake_hot = [500.0, 500.0, float("inf"), 400.0], [750.0] * 3
f0 = sc._sane_frame(f0)
check(f0.brake_temps is None and f0.brake_hot is None, "a broken list from any reader never reaches the coach")

# --- Assetto Corsa / ACC / AC Rally: SPageFilePhysics.brakeTemp[4] at 348 ----------------------------------------


def ac_frame(game, brakes, tyres=(80.0, 81.0, 78.0, 79.0)):
    p, g, s = bytearray(800), bytearray(1600), bytearray(1200)
    struct.pack_into("<i", g, 4, 2)
    s[134:140] = "spa".encode("utf-16-le")
    s[68:74] = "car".encode("utf-16-le")
    struct.pack_into("<f", p, 28, 150.0)
    struct.pack_into("<4f", p, 152, *tyres)
    struct.pack_into("<4f", p, 348, *brakes)
    rd = sc.ACReader()
    rd.m, rd._cur_game = [bytes(p), bytes(g), bytes(s)], game
    rd._game = lambda: game
    for name in ("_acc_race", "_acc_cars", "_csp_weather", "_crewchief"):
        setattr(rd, name, lambda *a, **k: None)
    return rd.read()


for game in ("AC", "ACC"):
    fr = ac_frame(game, WANT)
    check(fr is not None and fr.game == game and near(fr.brake_temps), f"{game}: brakes read at 348 ({fr and fr.brake_temps})")
check(ac_frame("AC", [0.0] * 4).brake_temps is None, "AC: a car without a brake temperature model has none")
fr = ac_frame("AC Rally", [x + 273.15 for x in WANT], tyres=(315.2, 315.9, 316.1, 316.6))
check(near(fr.brake_temps) and all(40 < t < 45 for t in fr.tyre_temps), "AC Rally: its kelvin page is converted, brakes too")
check(ac_frame("AC Rally", WANT).brake_temps is None, "AC Rally: no kelvin tyres on the page, so the brakes' unit isn't trusted")

# --- AC EVO: the same physics page ---------------------------------------------------------------------------------


def evo_frame(brakes, tyres=(80.0, 81.0, 78.0, 79.0)):
    p, g, st = bytearray(800), bytearray(4900), bytearray(208)
    struct.pack_into("<i", g, 4, 2)
    st[136:140] = b"spa\x00"
    struct.pack_into("<f", st, 204, 7004.0)
    struct.pack_into("<4f", p, 152, *tyres)
    struct.pack_into("<4f", p, 348, *brakes)
    rd = sc.ACEvoReader()
    rd.m = (bytes(p), bytes(g), bytes(st))
    return rd.read()


fr = evo_frame(WANT)
check(fr is not None and near(fr.brake_temps), f"AC EVO: brakes read at 348 ({fr and fr.brake_temps})")
check(evo_frame([0.0] * 4).brake_temps is None, "AC EVO: an empty field gives none")
check(evo_frame(WANT, tyres=(315.0, 315.0, 316.0, 316.0)).brake_temps is None, "AC EVO: a kelvin page isn't guessed at")

# --- LMU / rFactor 2: TelemWheelV01.mBrakeTemp, kelvin, 24 bytes into each 260-byte wheel ---------------------------


def rf2_frame(brakes_k):
    rd = sc.LMUReader.__new__(sc.LMUReader)
    info, veh, tel = bytearray(1024), bytearray(1024), bytearray(4096)
    for w in range(4):
        wb = 848 + w * 260
        tel[wb + 179] = 33
        struct.pack_into("<d", tel, wb + 24, brakes_k[w])
        struct.pack_into("<d", tel, wb + 136, 273.15 + 85.0)
    return rd._vehicle_frame("LMU", info, veh, tel, False)


fr = rf2_frame([x + 273.15 for x in WANT])
check(near(fr.brake_temps) and all(abs(t - 85.0) < 0.01 for t in fr.tyre_temps),
      f"LMU / rFactor 2: brakes read from each wheel, kelvin to °C ({fr.brake_temps})")
check(rf2_frame([0.0] * 4).brake_temps is None, "LMU / rFactor 2: an empty block gives none")

# --- AMS2: mBrakeTempCelsius[4] at 7184 ---------------------------------------------------------------------------


def ams2_frame(brakes):
    b = bytearray(20700)
    struct.pack_into("<I", b, 8, 2)                 # playing
    struct.pack_into("<ii", b, 20, 0, 1)            # viewing participant 0 of 1
    b[28] = 1
    struct.pack_into("<f", b, 6704, 4000.0)
    b[6576:6580] = b"spa\x00"
    b[6444:6448] = b"car\x00"
    struct.pack_into("<4f", b, 7184, *brakes)
    rd = sc.AMS2Reader()
    rd.m = bytes(b)
    return rd.read()


fr = ams2_frame(WANT)
check(fr is not None and near(fr.brake_temps), f"AMS2: brakes read at 7184 ({fr and fr.brake_temps})")
check(ams2_frame([0.0] * 4).brake_temps is None, "AMS2: an empty field gives none")

# --- RaceRoom: brake_temp[4] at 1856, sixteen bytes a brake: current, optimal, cold, hot ---------------------------


def r3e_frame(brakes, hot=650.0):
    b = bytearray(44024)
    struct.pack_into("<i", b, 0, 3)
    struct.pack_into("<f", b, 736, 4500.0)
    for w in range(4):
        struct.pack_into("<4f", b, 1856 + w * 16, brakes[w], 400.0, 150.0, hot)
    rd = sc.R3EReader()
    rd.m = bytes(b)
    return rd.read()


fr = r3e_frame(WANT)
check(fr is not None and near(fr.brake_temps) and fr.brake_hot == [650.0] * 4,
      f"RaceRoom: brakes and the game's own hot mark ({fr and fr.brake_temps}, {fr and fr.brake_hot})")
fr = r3e_frame([-1.0] * 4, hot=-1.0)
check(fr.brake_temps is None and fr.brake_hot is None, "RaceRoom: -1 is 'not available'")

# --- F1 25: m_brakesTemperature[4], uint16, 22 bytes into the car's telemetry, rear left first ---------------------
rd = sc.F1Reader.__new__(sc.F1Reader)
rd._uid = None
rd.track, rd.track_len = "Monza", 5793.0
rd._new_session()
rd.lap, rd._sess_ok = (80_000, 30_000, 2000.0, 3, 0, 0), True
pkt = bytearray(29 + 22 * 60 + 3)
struct.pack_into("<HBBBBB", pkt, 0, 2025, 25, 1, 0, 1, 6)
pkt[27] = 4                                         # the player's car
o = 29 + 4 * 60
struct.pack_into("<Hfff", pkt, o, 250, 1.0, 0.0, 0.0)
struct.pack_into("<4H", pkt, o + 22, 431, 425, 612, 598)                # rear left, rear right, front left, front right
pkt[o + 34:o + 38] = bytes([90, 91, 100, 101])
fr = rd.parse(bytes(pkt))
check(fr is not None and near(fr.brake_temps) and fr.tyre_temps == [100, 101, 90, 91],
      f"F1 25: brakes reordered to front left first, like the tyres ({fr and fr.brake_temps})")

# --- DiRT Rally 2.0: floats 51 to 54, rear left, rear right, front left, front right ----------------------------------
v = [0.0] * 66
v[0], v[1], v[2], v[61], v[63], v[37], v[33] = 20.0, 20.0, 500.0, 6000.0, 700.0, 500.0, 3.0
v[51:55] = [431.0, 425.0, 612.0, 598.0]
rd = sc.DR2Reader.__new__(sc.DR2Reader)
rd.stage = sc._StageTracker()
fr = rd.parse(struct.pack("<66f", *v))
check(fr is not None and near(fr.brake_temps), f"DiRT Rally 2.0: brakes reordered to front left first ({fr and fr.brake_temps})")
v[51:55] = [0.0] * 4
check(rd.parse(struct.pack("<66f", *v)).brake_temps is None, "DiRT Rally 2.0: an empty field gives none")

# --- the hot mark --------------------------------------------------------------------------------------------------
check(sc.brake_hot_mark("F1 25", None, [600.0] * 9) == 1000.0, "F1: carbon discs, 1000 degrees")
check(sc.brake_hot_mark("ACC", None, []) == 750.0, "ACC: steel discs, 750 degrees")
check(sc.brake_hot_mark("RaceRoom", [650.0, 640.0], []) == 640.0, "RaceRoom: the game's own mark")
check(sc.brake_hot_mark("LMU", None, [640.0, 650.0]) == 1000.0, "unknown disc, too few laps: only the ceiling")
check(sc.brake_hot_mark("LMU", None, [640.0, 650.0, 645.0, 720.0]) == 710.0, "unknown disc: 60 over the car's normal lap")
check(sc.brake_hot_mark("LMU", None, [400.0] * 5) == 700.0, "...but never below 700")
check(sc.brake_hot_mark("LMU", None, [990.0] * 5) == 1000.0, "...and never above the ceiling")

# --- coaching over simulated laps ----------------------------------------------------------------------------------


class Brakes(sc.SimReader):
    """The test ring in practice with a simple brake model: each brake cools towards `base` on the straights and
    picks up `heat[brake][corner]` degrees through each corner. `grow`: (from lap, degrees) added everywhere."""

    def __init__(self, laps=9, base=300.0, heat=None, game="ACC", grow=None, race_gap=None, drag=False, hot=None,
                 tyres=None):
        super().__init__(laps=laps)
        self.base, self.heat, self.game, self.grow, self.race_gap = base, heat or {}, game, grow, race_gap
        self.drag, self.hot, self.tyres = drag, hot, tyres
        self.T = [base] * 4

    def new_errors(self):
        self.err = [(0.0, 0.0, 0.0) for _ in self.CORNERS]

    def read(self):
        fr = super().read()
        if fr is None:
            return fr
        fr.game = self.game
        fr.session, fr.race_laps, fr.race_over, fr.position = "practice", 0, False, 0
        fr.gap_ahead = fr.gap_behind = fr.car_ahead = fr.car_behind = None
        if self.race_gap is not None:
            fr.session, fr.race_laps, fr.gap_ahead = "race", 99, self.race_gap
        add = self.grow[1] if self.grow and self.done >= self.grow[0] else 0.0
        dt = 1 / sc.LOOP_HZ
        where = None
        for k, (apex, _v) in enumerate(self.CORNERS):
            if apex - 0.045 <= fr.pct < apex:
                where = k
        for w in range(4):
            if where is not None:
                self.T[w] += self.heat.get(w, {}).get(where, 0.0) * dt / 2.6
            self.T[w] += (self.base - self.T[w]) * 0.35 * dt
        fr.brake_temps = [t + add for t in self.T]
        fr.brake_hot = self.hot
        fr.tyre_temps = self.tyres
        if self.drag and fr.throttle > 0.5:
            fr.brake = max(fr.brake, 0.25)
        return fr


def run(reader, engineer=True, talk=1):
    cfg, voice, coach = headless_coach(sc)
    cfg.update(driver_name="Sam", engineer_on=engineer, strategist_on=False, spotter_on=False, talk_level=talk,
               crew_chatter="off")
    said = []
    voice.log = lambda m: said.append(m)
    sc.coach_loop(coach, [reader], threading.Event(), test=True)
    return coach, [m for m in said if "very hot" in m or "hotter still" in m], said


def fronts(d):
    return {0: d, 1: {k: x * 0.97 for k, x in d.items()}, 2: {k: x * 0.4 for k, x in d.items()},
            3: {k: x * 0.4 for k, x in d.items()}}


BIG = fronts({0: 620.0, 1: 60.0, 2: 60.0, 3: 560.0, 4: 60.0})           # turn 1 and turn 4 are the big stops

coach, hot, said = run(Brakes(heat=BIG))
check(len(coach.corners) == 5, f"five corners mapped ({len(coach.corners)})")
fd = coach.brake_heat()
check(fd and fd["axle"] == 0 and fd["wheel"] is None and fd["corners"] == [0, 3] and fd["mark"] == 750.0
      and fd["peak"] > 750.0 and fd["share"] > 0.5, f"the finding: {fd}")
check(len(hot) == 1, f"said once in nine laps ({len(hot)}): {hot[:1]}")
check(hot and "Front brakes are getting very hot, " in hot[0] and "degrees. Most of it builds into turn 1 and turn 4. "
      "Brake a touch earlier and lighter there, or open the brake ducts." in hot[0],
      "names the axle, the temperature, the corners and what to do")
check(hot and "ENGINEER" in hot[0].upper(), "the engineer says it")
s = coach.summary()
check(s["brake_heat_by_corner"] and s["brake_heat_by_corner"]["brakes"] == "front brakes"
      and s["brake_heat_by_corner"]["turns"] == [1, 4] and len(s["brake_temps_c"]) == 4
      and len(s["brake_peak_temps_last_lap_c"]) == 4, "the AI's summary has it")
ans = sc.Conversation._RE_BRAKE_TEMPS
check(all(ans.search(q) for q in ("how are the brakes", "how hot are my brakes", "brake temps", "brake temperature check",
                                  "are the brakes overheating")), "'how are the brakes' is understood")
check(not any(ans.search(q) for q in ("where should i brake for turn one", "braking tones off", "i brake too early",
                                      "move the brake bias forward", "how are the tyres")), "...and other brake talk isn't")
rep_now = coach.crew.brake_report(coach.last_frame)
check("Front brakes are getting very hot" in rep_now and "turn 1 and turn 4" in rep_now, f"asked, the engineer answers: {rep_now}")
conv = sc.Conversation.__new__(sc.Conversation)
conv.coach, conv.cfg, conv.overlay = coach, coach.cfg, coach.overlay
try:
    heard = conv.local("how are the brakes")
except Exception as e:                              # the radio needs more than this test gives it
    heard = f"{type(e).__name__}: {e}"
check(heard == rep_now, f"...over the radio too: {heard}")
rep = open(coach.end_session(), encoding="utf-8").read()
check("<strong>Brake heat:</strong> front brakes peak at" in rep and "goes in at Turn 1 and Turn 4" in rep
      and "called hot above 750°C" in rep, "the report has one line on it")

coach, hot, _ = run(Brakes(laps=13, heat=BIG, grow=(7, 60.0)))
check(len(hot) == 2 and "Front brakes are hotter still" in hot[1] and "It's still turn 1 and turn 4." in hot[1],
      f"said again only once they're clearly hotter ({len(hot)}): {hot[1:]}")

coach, hot, _ = run(Brakes(heat=BIG), engineer=False)
check(len(hot) == 1 and "ENGINEER" not in hot[0].upper(), "without the engineer the coach says it himself")
coach, hot, _ = run(Brakes(heat=BIG), engineer=False, talk=0)
check(not hot and coach.brake_heat() is not None, "essentials only and no engineer: found, not said")

ONE = {0: {0: 620.0, 3: 560.0}, 1: {0: 480.0, 3: 430.0}, 2: {0: 200.0}, 3: {0: 200.0}}
coach, hot, _ = run(Brakes(heat=ONE))
check(len(hot) == 1 and "Front left brake is getting very hot" in hot[0], f"one brake far hotter than its mate is named alone: {hot[:1]}")

REAR = {2: {0: 620.0, 3: 560.0}, 3: {0: 610.0, 3: 550.0}, 0: {0: 300.0}, 1: {0: 300.0}}
coach, hot, _ = run(Brakes(heat=REAR, game="RaceRoom", hot=[700.0] * 4))
check(len(hot) == 1 and "Rear brakes are getting very hot" in hot[0] and "or move the brake bias forward a touch" in hot[0],
      f"hot rears: bias forward ({hot[:1]})")
coach, hot, _ = run(Brakes(heat=BIG, game="RaceRoom", hot=[700.0] * 4))
check(len(hot) == 1 and "or move the brake bias back a touch" in hot[0], "a sim without brake ducts isn't told to open them")

SPREAD = fronts({k: 520.0 for k in range(5)})
coach, hot, _ = run(Brakes(heat=SPREAD, base=420.0))
fd = coach.brake_heat()
check(len(hot) == 1 and fd and fd["share"] < 0.5 and "Most of it" not in hot[0] and "very hot" in hot[0],
      f"heat spread round the lap: still called, without 'most of it' ({hot[:1]})")

coach, hot, _ = run(Brakes(heat=BIG, drag=True))
check(len(hot) == 1 and "on the brake and the throttle together" in hot[0] and "ducts" not in hot[0],
      f"riding the brake on the throttle is named as the cause ({hot[:1]})")

# silent cases
coach, hot, _ = run(Brakes(heat=fronts({0: 420.0, 1: 60.0, 2: 60.0, 3: 380.0, 4: 60.0})))
check(not hot and coach.brake_heat() is None and coach.brake_peaks() is not None, "steel brakes under 750: nothing to say")
check("Nothing to worry about" in coach.crew.brake_report(coach.last_frame), "asked, the engineer gives the peaks")
rep = open(coach.end_session(), encoding="utf-8").read()
check("Brake heat" not in rep, "and the report has no line")

coach, hot, _ = run(Brakes(heat=BIG, game="F1 25"))
check(not hot and coach.brake_heat() is None, "carbon brakes at 800: normal, nothing is said")
coach, hot, _ = run(Brakes(heat=fronts({0: 1000.0, 1: 60.0, 2: 60.0, 3: 900.0, 4: 60.0}), game="F1 25"))
check(len(hot) == 1 and "or move the brake bias back a touch" in hot[0], "carbon brakes over 1000 are called")

coach, hot, _ = run(Brakes(heat=BIG, game="LMU"))
check(not hot and coach.brake_heat() is None, "unknown disc, 800 from the first lap on: taken for carbon, nothing is said")
coach, hot, _ = run(Brakes(laps=12, heat=fronts({0: 450.0, 1: 60.0, 2: 60.0, 3: 400.0, 4: 60.0}), game="LMU", grow=(7, 90.0)))
fd = coach.brake_heat()
check(len(hot) == 1 and fd and 700.0 <= fd["mark"] < 760.0 and "open the brake ducts" in hot[0],
      f"unknown disc that climbs well above its own normal lap and past 700 is called ({fd and fd['mark']}): {hot[:1]}")
coach, hot, _ = run(Brakes(laps=14, heat=fronts({0: 300.0, 1: 60.0, 2: 60.0, 3: 280.0, 4: 60.0}), game="LMU", grow=(8, 90.0)))
check(not hot, "unknown disc that climbs but stays under 700: nothing is said")

coach, hot, _ = run(Brakes(heat=fronts({0: 420.0, 1: 60.0, 2: 60.0, 3: 380.0, 4: 60.0}), game="RaceRoom", hot=[500.0] * 4))
fd = coach.brake_heat()
check(len(hot) == 1 and fd and fd["mark"] == 500.0, "RaceRoom's own hot mark decides there")

coach, hot, _ = run(Brakes(heat=BIG, race_gap=0.6))
check(not hot and coach.brake_heat() is not None, "not while a car is right there in a race")


class NoBrakes(Brakes):
    def read(self):
        fr = super().read()
        if fr is not None:
            fr.brake_temps = None
        return fr


coach, hot, said = run(NoBrakes(heat=BIG))
check(not hot and coach.brake_heat() is None and coach.summary()["brake_temps_c"] is None, "a sim without brake temperatures: silent")
check(coach.crew.brake_report(coach.last_frame) == "This sim isn't giving me brake temperatures.", "and says so when asked")

# a call about the tyres in the last lap or two: the brakes wait
coach, hot, _ = run(Brakes(heat=BIG), engineer=False, talk=0)
coach._heat = {"corners": list(coach.corners), "laps": [], "said": {}, "last": coach.lap_no - 1, "finding": None}
check(coach._brake_call(None, False) is None, "not straight after a call about the tyres")
coach._heat["last"] = coach.lap_no - 3
check("very hot" in (coach._brake_call(None, False) or ""), "a couple of laps later it is said")
check(coach._brake_call(None, False) is None, "and not twice")
done()
