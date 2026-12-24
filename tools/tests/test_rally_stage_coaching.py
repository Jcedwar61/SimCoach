"""Rally stage coaching on a simulated EA WRC stage (frames built the way EAWRCReader builds them, through
_StageTracker): live splits against the driver's best run (up and down, quiet on the first run, held back while
the driver is busy), the finish line (the section that cost or gained most), hazard calls learned from earlier
runs (heavy braking seen on two runs, a stop on the last run), the two settings, the report table, and circuits
left alone."""
import os

from _common import check, done, headless_coach, load

sc = load()
BINS = sc.BINS
L = 6000.0                       # 4 sections of 1.5 km: splits at 1500, 3000 and 4500 m
DT = 1 / 60

check(sc.stage_sections(6000) == 4 and sc.stage_sections(2500) == 4 and sc.stage_sections(12000) == 8
      and sc.stage_sections(30000) == 8 and sc.stage_sections(None) == 5, "sections: about 1.5 km each, 4 to 8")
G = sc.stage_gap_words
check(G(-0.42) == "4 tenths up" and G(1.21) == "1.2 down" and G(0.02) == "level" and G(0.1) == "a tenth down",
      f"gap words: {G(-0.42)!r}, {G(1.21)!r}, {G(0.02)!r}, {G(0.1)!r}")


def car(d, pace):
    """(km/h, throttle, brake, steer) at d metres: flat out at 140 with a long corner over split 1 and one big
    stop for a hairpin at 3000 m. `pace` (per section) scales the speed outside the braking zone."""
    v = 140.0 * pace[min(3, int(d // 1500))]
    if 1450 <= d < 1600:
        return v, 0.8, 0.0, 0.6
    if 2900 <= d < 3000:
        return v - (v - 60.0) * (d - 2900) / 100.0, 0.0, 0.9, 0.1
    if 3000 <= d < 3060:
        return 60.0, 0.3, 0.0, 0.5
    if 3060 <= d < 3200:
        return 60.0 + (v - 60.0) * (d - 3060) / 140.0, 1.0, 0.0, 0.1
    return v, 1.0, 0.0, 0.0


class Sim:
    def __init__(self, game="EA WRC", track="Monte Carlo - Test Stage", name="Test Rally Car", **cfg_over):
        cfg = sc.load_config()
        cfg.update(driver_name="Sam", starter_laps=False, shared_refs=False, **cfg_over)
        self.cfg, self.voice, self.coach = headless_coach(sc, cfg)
        self.game, self.track, self.name = game, track, name
        self.said = []                   # (text, metres into the run, steer, brake) when it was said
        self.d = self.steer = self.brake = 0.0
        self.voice.log = lambda m: self.said.append((m, self.d, self.steer, self.brake))
        self.tracker = sc._StageTracker()
        self.now = 0.0
        self.laps = 0

    def frame(self, d, t, v, thr, brk, steer, last=0.0):
        self.d, self.steer, self.brake = d, steer, brk
        if self.game in sc.RALLY_GAMES:
            pct = max(0.0, min(0.99999, d / L))
            runs, last, restart = self.tracker.step(t, pct, 1, finished=d >= L)
            f = sc.Frame(self.game, self.track, self.name, runs, pct, v, thr, brk, steer, 3, 5000.0, t, last,
                         False, False, 0.0, L, None, 8000.0, [v] * 4, None, restart)
        else:
            f = sc.Frame(self.game, self.track, self.name, self.laps, (d % L) / L, v, thr, brk, steer, 3, 5000.0,
                         t, last, False, False, fuel=40.0, fuel_cap=100.0, track_len=L, session="practice")
        self.coach.update(f, self.now)
        self.now += DT

    def run(self, pace=(1.0, 1.0, 1.0, 1.0), stop_at=None):
        """One run of the stage; returns what was said during it (and just after the finish). stop_at: the car
        hits something there, sits for two seconds, and the driver restarts the stage."""
        n0 = len(self.said)
        d = t = 0.0
        for _ in range(60):              # on the start line
            self.frame(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        while d < L:
            v, thr, brk, steer = car(d, pace)
            if stop_at is not None and d >= stop_at:
                for _ in range(120):
                    t += DT
                    self.frame(d, t, 0.0, 0.0, 0.0, 0.0)
                return self.said[n0:]
            self.frame(d, t, v, thr, brk, steer)
            t += DT
            d += v / 3.6 * DT
        for _ in range(240):             # over the line, rolling to a stop: the clock has stopped
            self.frame(L, t, 30.0, 0.0, 0.3, 0.0)
        return self.said[n0:]

    def lap(self, pace=(1.0, 1.0, 1.0, 1.0)):
        """The same road as a circuit lap (the lap counter and clock roll over at the line)."""
        n0 = len(self.said)
        d = t = 0.0
        last = getattr(self, "_last", 0.0)
        while d < L:
            v, thr, brk, steer = car(d, pace)
            self.frame(d, t, v, thr, brk, steer, last)
            t += DT
            d += v / 3.6 * DT
        self.laps += 1
        self._last = t
        return self.said[n0:]


def texts(said, word):
    return [m for m, *_ in said if word in m]


# --- splits ---------------------------------------------------------------------------------------------------
s = Sim()
r1 = s.run()
check(not texts(r1, "Split "), "first run: no best yet, no split calls")
check(not texts(r1, "Heavy braking") and not texts(r1, "Care here"), "first run: nothing learned yet, no hazard calls")
check(any("baseline set" in m and "Stage splits start on your next run." in " ".join(texts(r1, "")) for m, *_ in r1),
      "first run: the coach sets the baseline and says splits start next run")

r2 = s.run(pace=(1.0, 0.93, 1.0, 1.0))                # slower through section 2
sp = texts(r2, "Split ")
check(len(sp) == 3 and sp[0].endswith("Split 1, level."), f"second run: three splits, level at the first: {sp}")
check("down." in sp[1] and "down." in sp[2] and sp[1].startswith("COACH: Split 2, ") and sp[2].startswith("COACH: Split 3, "),
      f"second run: down at splits 2 and 3: {sp[1:]}")
at = {m.split(",")[0][-1]: (d, steer, brk) for m, d, steer, brk in r2 if "Split " in m}
check(1600 <= at["1"][0] < 1800 and abs(at["1"][1]) < 0.35,
      f"split 1 falls mid-corner: held until the wheel is straight ({at['1'][0]:.0f} m, mark at 1500)")
check(at["2"][0] >= 3060 and at["2"][2] < 0.5 and abs(at["2"][1]) < 0.35,
      f"split 2 falls in the hairpin: held until it's done ({at['2'][0]:.0f} m, mark at 3000)")
fin = [m for m, d, *_ in r2 if d >= L]
check(any("off your best" in m for m in fin), f"finish: stage time and gap to best: {fin[:1]}")
check(any("Section 2 cost you most" in m for m in fin), f"finish: the section that cost most: {fin[-1:]}")
check(not texts(r2, "Heavy braking"), "second run: braking seen on one run only, not called yet")
check(any("1 hazard call ready for the next run." in m for m in fin), "finish: says a hazard call is ready")

r3 = s.run(pace=(1.0, 1.0, 1.04, 1.04))               # quicker through sections 3 and 4
sp = texts(r3, "Split ")
check(len(sp) == 3 and sp[2].endswith("up.") and "Split 3" in sp[2], f"third run: up at split 3: {sp}")
fin = [m for m, d, *_ in r3 if d >= L]
check(any("New personal best" in m for m in fin) and any("Biggest gain, section" in m for m in fin),
      f"finish on a best run: the section that gained most: {fin[-1:]}")

# --- hazards --------------------------------------------------------------------------------------------------
hb = [(m, d) for m, d, *_ in r3 if "Heavy braking in" in m]
check(len(hb) == 1, f"third run: heavy braking learned from two runs, called once: {hb}")
if hb:
    ahead = 2900 - hb[0][1]
    stated = int(hb[0][0].rstrip(".").split()[-1])
    check(100 <= ahead <= 260, f"called {ahead:.0f} m before the braking point")
    check(stated in (100, 150, 200) and abs(stated - ahead) <= 60, f"distance said ({stated}) fits where it was said")
check(os.path.exists(s.coach._stage.path) and s.coach._stage.path.endswith(".stage"), "stage notes saved next to the reference")
check(len(s.coach._stage.runs) == 3 and all(len(r["brakes"]) == 1 for r in s.coach._stage.runs),
      "three runs stored, one heavy braking point each")

r4 = s.run(stop_at=5000.0)                            # hits something at 5 km and restarts
check(not texts(r4, "Care here"), "fourth run: no trouble call before the trouble")
r5 = s.run()
care = [(m, d) for m, d, *_ in r5 if "Care here" in m]
check(len(care) == 1 and "you came to a stop last time" in care[0][0], f"fifth run: warned about the stop: {care}")
if care:
    check(80 <= 5000 - care[0][1] <= 300, f"warned {5000 - care[0][1]:.0f} m before it")
check(len(texts(r5, "Heavy braking in")) == 1, "fifth run: the braking call is still made")
r6, r7 = s.run(), s.run()
check(len(texts(r6, "Care here")) == 1 and "before" in texts(r6, "Care here")[0], f"next run: 'before', not 'last time': {texts(r6, 'Care here')}")
check(not texts(r7, "Care here"), "clean through there twice: the warning is dropped")

H = sc.stage_hazards
runs = [{"end": BINS - 1, "brakes": [[400 + 3 * k, 150, 80], [1200, 120, 45], [1500 + k, 170, 110]], "inc": []} for k in range(3)]
runs.append({"end": 900, "brakes": [[402, 150, 80]], "inc": [[880, "end", 0.0]]})
runs.append({"end": BINS - 1, "brakes": [], "inc": [[1700, "loss", 3.2], [600, "off", 0.0]]})
hz = H(runs, 8000.0)
check([h[1] for h in hz] == ["brake", "off", "end", "brake", "brake", "loss"], f"hazards in stage order: {[(h[0], h[1]) for h in hz]}")
check(hz[1][2] == "Care here, you went off last time." and hz[2][2] == "Care here, a run ended here before."
      and hz[5][2] == "Care here, you lost 3 seconds last time.", f"trouble wording: {[h[2] for h in hz if h[2]]}")
many = [{"end": BINS - 1, "brakes": [[100 + 150 * j, 150, 60 + j] for j in range(12)], "inc": []} for _ in range(2)]
check(len(H(many, 8000.0)) == sc.STAGE_MAX_HAZARDS and H(many, 8000.0)[-1][0] == 100 + 150 * 11,
      "a handful at most, the biggest stops first")
check(H([runs[0]], 8000.0) == [], "one run alone: no braking calls")

# a second session on the same stage reads the stored notes
s2 = Sim()
s2.coach.store_dir = s.coach.store_dir
q = s2.run()
hz2 = s2.coach._stage.hazards
check(len(texts(q, "Split ")) >= 2 and [h[1] for h in hz2] == ["brake"] and abs(hz2[0][0] - 2900 / L * BINS) <= 3,
      "new session, same stage: best run and hazards are remembered (the opening radio talk may cover a call)")
q = s2.run()
check(len(texts(q, "Split ")) == 3 and len(texts(q, "Heavy braking in") + texts(q, "Turn 1, brake")) == 1,
      f"and on the next run every split, and one warning for the big stop: {texts(q, 'Heavy') + texts(q, 'Turn 1')}")

# --- settings -------------------------------------------------------------------------------------------------
check(sc.DEFAULT_CONFIG["stage_splits"] is True and sc.DEFAULT_CONFIG["stage_hazards"] is True, "both settings on by default")
off = Sim(stage_splits=False, stage_hazards=False)
quiet = off.run() + off.run() + off.run()
check(not texts(quiet, "Split ") and not texts(quiet, "Heavy braking") and not texts(quiet, "Section "),
      "both settings off: no stage calls")
off.cfg["stage_hazards"] = True
check(len(texts(off.run(), "Heavy braking in")) == 1, "hazards switched on later: already learned")
old = Sim(split_callouts=True)
both = old.run() + old.run()
check(len(texts(both, "Split ")) == 3 and not [m for m, *_ in both if m.startswith(("COACH: Up ", "COACH: Down ", "COACH: Matching"))],
      "rally stage: stage splits replace the 1/3 and 2/3 split deltas")

# --- report and debrief ---------------------------------------------------------------------------------------
path = s.coach.end_session()
html = open(path, encoding="utf-8").read() if path else ""
check("<h2>Stage sections</h2>" in html and html.count("<td>Section ") == 4 and "0.0–1.5 km" in html,
      "Coach Report has the Stage sections table")
deb = s.coach.after_race_debrief(s.coach.last_frame, s.now, speak=False)
check("stage debrief" in deb and "hazard call" in deb, "the spoken stage debrief mentions the hazard calls")
s.cfg["stage_hazards"] = True
slow = s.run(pace=(1.0, 1.0, 0.9, 1.0))
deb = s.coach.after_race_debrief(s.coach.last_frame, s.now, speak=False)
check("section 3 of 4 cost you most" in deb, "the spoken stage debrief names the section that cost most")

# --- circuits are left alone ----------------------------------------------------------------------------------
c = Sim(game="ACC", track="spa", name="Porsche 911 GT3 R (992)", split_callouts=True)
laps = c.lap() + c.lap() + c.lap(pace=(1.0, 0.93, 1.0, 1.0)) + c.lap()
check(not texts(laps, "Split ") and not texts(laps, "Heavy braking") and not texts(laps, "Care here")
      and not texts(laps, "hazard"), "circuit: no stage calls")
check(any(m.startswith(("COACH: Up ", "COACH: Down ", "COACH: Matching")) for m, *_ in laps), "circuit: split deltas as before")
check(getattr(c.coach, "_stage", None) is None and not [n for n in os.listdir(c.coach.store_dir) if n.endswith(".stage")],
      "circuit: no stage tracker, no stage notes")
path = c.coach.end_session()
check(bool(path) and "Stage sections" not in open(path, encoding="utf-8").read(), "circuit report: no Stage sections table")
done()
