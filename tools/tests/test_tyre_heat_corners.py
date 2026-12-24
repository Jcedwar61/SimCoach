"""Tyre heat by corner: which corners put the temperature into a hot tyre and what the driver does there, over
simulated practice laps. What it says, when it says it again, and when it must stay silent."""
import threading

from _common import check, done, headless_coach, load

sc = load()


class Hot(sc.SimReader):
    """The test ring in practice with a simple tyre model: each tyre drifts back to `base` on the straights and
    picks up `heat[tyre][corner]` degrees through each corner."""

    def __init__(self, laps=9, base=100.0, heat=None, steer=True, spin_at=None, temps=True, grow=None, race_gap=None):
        super().__init__(laps=laps)
        self.base, self.heat, self.steer, self.spin_at = base, heat or {}, steer, spin_at
        self.temps, self.grow, self.race_gap = temps, grow, race_gap
        self.T = [base] * 4

    def new_errors(self):
        self.err = [(0.0, 0.0, 0.0) for _ in self.CORNERS]

    def read(self):
        fr = super().read()
        if fr is None:
            return fr
        fr.session, fr.race_laps, fr.race_over, fr.position = "practice", 0, False, 0
        fr.gap_ahead = fr.gap_behind = fr.car_ahead = fr.car_behind = None
        if self.race_gap is not None:
            fr.session, fr.race_laps, fr.gap_ahead = "race", 99, self.race_gap
        base = self.base + (self.grow[1] if self.grow and self.done >= self.grow[0] else 0.0)
        dt = 1 / sc.LOOP_HZ
        where = None
        for k, (apex, _v) in enumerate(self.CORNERS):
            if apex - 0.03 <= fr.pct < apex + 0.04:
                where = k
        for w in range(4):
            if where is not None:
                self.T[w] += self.heat.get(w, {}).get(where, 0.0) * dt / 2.0     # about two seconds a corner
            self.T[w] += (base - self.T[w]) * 0.25 * dt
        fr.tyre_temps = list(self.T) if self.temps else None
        if not self.steer:
            fr.steer = 0.0
        if self.spin_at is not None and fr.throttle > 0.4 and \
                self.CORNERS[self.spin_at][0] <= fr.pct < self.CORNERS[self.spin_at][0] + 0.04:
            fr.wheel_kmh = [fr.speed, fr.speed, fr.speed * 1.3 + 10, fr.speed * 1.3 + 10]
        return fr


def run(reader, engineer=True, talk=1):
    cfg, voice, coach = headless_coach(sc)
    cfg.update(driver_name="Sam", engineer_on=engineer, strategist_on=False, spotter_on=False, talk_level=talk,
               crew_chatter="off")
    said = []
    voice.log = lambda m: said.append(m)
    sc.coach_loop(coach, [reader], threading.Event(), test=True)
    return coach, [m for m in said if "overheating" in m or "hotter still" in m], said


ONE = {0: {0: 2.0, 1: 2.0, 2: 30.0, 3: 2.0, 4: 2.0}}                     # front left, nearly all of it at turn 3

coach, heat, said = run(Hot(heat=ONE))
check(len(coach.corners) == 5, f"five corners mapped ({len(coach.corners)})")
check(len(heat) == 1, f"said once in nine laps ({len(heat)}): {heat[:1]}")
check(heat and "Front left is overheating. Most of it comes from turn 3: you're carrying a lot of steering on the "
      "throttle there." in heat[0], "names the tyre, the corner and the steering on the throttle")
check(heat and "ENGINEER" in heat[0].upper(), "the engineer says it")
fd = coach.tyre_heat()
check(fd and fd["tyre"] == 0 and fd["corners"] == [2] and fd["share"] > 0.5 and fd["peak"] > sc.TYRE_HOT_C,
      f"the finding: {fd}")
s = coach.summary()["tyre_heat_by_corner"]
check(s and s["tyre"] == "front left" and s["turns"] == [3] and "steering" in s["likely_cause"], "the AI's summary has it")
rep = open(coach.end_session(), encoding="utf-8").read()
check("<strong>Tyre heat:</strong> front left peaks at" in rep and "comes from Turn 3" in rep, "the report has one line on it")

coach, heat, _ = run(Hot(laps=13, heat=ONE, grow=(7, 9.0)))
check(len(heat) == 2 and "Front left is hotter still" in heat[1] and "It's still turn 3" in heat[1],
      f"said again only once it's clearly hotter ({len(heat)}): {heat[1:]}")

coach, heat, _ = run(Hot(heat=ONE, steer=False))
check(len(heat) == 1 and heat[0].rstrip().endswith("Most of it comes from turn 3."),
      f"no steering data: only the tyre and the corner: {heat[:1]}")

coach, heat, _ = run(Hot(heat={2: {0: 2.0, 1: 30.0, 2: 2.0, 3: 2.0, 4: 2.0}}, steer=False, spin_at=1))
check(len(heat) == 1 and "Rear left is overheating. Most of it comes from turn 2: you're spinning the rears on the way out."
      in heat[0], f"wheelspin on the exit heats a rear: {heat[:1]}")

coach, heat, _ = run(Hot(heat={0: {0: 2.0, 1: 16.0, 2: 2.0, 3: 16.0, 4: 2.0}}))
check(len(heat) == 1 and "Most of it comes from turn 2 and turn 4: at turn" in heat[0], f"two corners share it: {heat[:1]}")

coach, heat, said = run(Hot(heat=ONE), engineer=False)
check(len(heat) == 1 and "ENGINEER" not in heat[0].upper() and "Front left is overheating" in heat[0],
      f"engineer off: the coach says it with the lap ({len(heat)})")
check(not any("Tyres are running hot" in m and "overheating" in m for m in said), "and not the general hot-tyres line on top")

# --- silent ---
coach, heat, _ = run(Hot(base=40.0, heat=ONE))
check(not heat and coach.tyre_heat() is None, "cold tyres: silent")
coach, heat, _ = run(Hot(base=104.0, heat={0: {k: 8.0 for k in range(5)}}))
check(coach.lap_no >= 8 and not heat and coach.tyre_heat() is None, "hot, but the heat comes from every corner: silent")
coach, heat, _ = run(Hot(laps=3, heat=ONE))
check(not heat and coach.tyre_heat() is None, "too few laps: silent")
coach, heat, _ = run(Hot(heat=ONE, temps=False))
check(not heat and coach.tyre_heat() is None and not coach._heat["laps"], "a sim with no tyre temperatures: silent")
coach, heat, _ = run(Hot(heat=ONE), engineer=False, talk=0)
check(not heat and coach.tyre_heat() is not None and not coach._heat["said"], "everyone muted: silent, and not counted as said")
coach, heat, _ = run(Hot(heat=ONE, race_gap=0.5))
check(not heat and not coach._heat["said"], "a car right ahead in a race: it waits")

# --- the pieces ---
lap = sc.Lap()
for i in (10, 11, 12, 13):
    sc._heat_sample(lap, i, [80.0 + i] * 4)
sc._heat_sample(lap, 11, [70.0] * 4)
check(sorted(lap.heat) == [10, 11] and lap.heat[11][0] == 70.0, "a rewind drops what was ahead of it")
corners = [(100, 130, 160), (500, 530, 560), (900, 930, 960), (1300, 1330, 1360)]


def one_lap(peak, rises, cause=None):
    return {"peak": peak, "rise": {ci: [r, 0.0, 0.0, 0.0] for ci, r in enumerate(rises)},
            "cause": {ci: (cause, None) for ci in range(len(rises))}}


good = one_lap([110.0, 90, 90, 90], [1.0, 6.0, 1.0, 1.0], "lock")
check(sc.tyre_heat_finding([good] * 2, 4) is None, "two laps are not enough")
fd = sc.tyre_heat_finding([good] * 3, 4)
check(fd and fd["corners"] == [1] and fd["cause"] == "lock" and "locking the fronts on the way in" in sc.tyre_heat_text(fd),
      "three laps that agree: a finding, with a lock-up as the cause")
other = one_lap([110.0, 90, 90, 90], [6.0, 1.0, 1.0, 1.0])
check(sc.tyre_heat_finding([good, other, good, other], 4) is None, "laps that disagree about the corner: nothing")
check(sc.tyre_heat_finding([one_lap([110.0, 90, 90, 90], [0.2, 0.9, 0.1, 0.1])] * 4, 4) is None,
      "a rise too small to mean anything: nothing")
check(sc.tyre_heat_finding([one_lap([104.0, 90, 90, 90], [1.0, 6.0, 1.0, 1.0])] * 4, 4) is None, "under the hot mark: nothing")
samples = {b: (90.0 + (8.0 if 520 <= b else 0.0), 90.0, 90.0, 90.0) for b in range(0, sc.BINS, 2)}
rec = sc.tyre_heat_lap(samples, corners)
check(rec and rec["rise"][1][0] == 8.0 and rec["rise"][0][0] == 0.0 and rec["peak"][0] == 98.0, "rise through each corner")
check(sc.tyre_heat_lap({}, corners) is None and sc.tyre_heat_lap(samples, []) is None, "no samples or no corners: nothing")
rec = sc.tyre_heat_lap({b: v for b, v in samples.items() if not 480 < b < 600}, corners)
check(rec and 1 not in rec["rise"] and 0 in rec["rise"], "a corner the sim didn't show is left out")
done()
