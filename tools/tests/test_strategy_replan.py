"""Mid-race re-planning: the strategist works the plan out again when a caution comes out, fuel use or the race
length drifts, rain arrives or stops, or the car is damaged. It says nothing when the data isn't there."""
import threading

from _common import check, done, load

sc = load()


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


class FakeCoach:
    """Just what the crew reads from the coach."""
    race_finished = False
    applied_setup = None

    class lap:
        invalid = False

    def target(self):
        return None

    def collaborate_race_setup(self, *a, **k):
        return None, None


def crew(coach=None):
    c = dict(sc.DEFAULT_CONFIG)
    c.update(crew_chatter="off", briefing_mode="off", pit_loss={}, crew_updates="important")
    v = V()
    cr = sc.Crew(c, v, sc.NullOverlay(), log=lambda *a: None, coach=coach)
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


class Race:
    """Drives a crew through 100 s laps, one frame a second, burning `use` fuel a lap."""

    def __init__(self, fuel=50.0, coach=None, **kw):
        self.cr, self.v, self.cfg = crew(coach)
        self.now, self.lap, self.s, self.fuel, self.kw = 0.0, 0, 0, fuel, kw

    def step(self, n=1, use=3.0, **k):
        for _ in range(n):
            kw = dict(self.kw)
            kw.update(k)
            self.f = frame(self.lap, self.s / 100.0, fuel=self.fuel, **kw)
            self.cr.update(self.f, self.now)
            self.now += 1.0
            self.s += 1
            self.fuel -= use / 100.0
            if self.s == 100:
                self.s, self.lap = 0, self.lap + 1
        return self

    def laps(self, n, use=3.0, **k):
        """Run until n more start/finish lines have been crossed (and the crew has seen the crossing)."""
        target = self.lap + n
        while self.lap < target or self.s < 1:
            self.step(1, use, **k)
        return self

    def said(self, since=0):
        with self.cr._p_lock:
            pend = [p[2] for p in self.cr.pending]
        return self.v.out[since:] + pend

    def mark(self):
        return len(self.v.out)


def has(lines, *words):
    return any(all(w in t for w in words) for t in lines)


CAUTION = ("Box this lap", "Stay out", "stay out")


def caution_lines(lines):
    return [t for t in lines if any(w in t for w in CAUTION) and "Last lap of your fuel window" not in t]


# --- the plan object ------------------------------------------------------------------------------------------------
r = Race(fuel=50.0).laps(3).step(5)
p = r.cr.race_plan(r.f)
check(p is not None and p.stops == 1 and p.reason == "fuel", f"41 litres with 27 laps at 3 a lap to go: one fuel stop ({p})")
check(p.stop_by == 16 and p.last_lap == 30, f"the stop has to come by lap 16 of 30 ({p.stop_by}, {p.last_lap})")
check(p.fuel_add is not None and 39 <= p.fuel_add <= 42 and p.fits_now is True, f"about 41 litres to add, and it fits now ({p.fuel_add})")
check("One stop to go for fuel, by lap 16" in p.words(), f"the plan in words ({p.words()})")
check(r.cr.plan_report(r.f) == p.words(), "'what's the plan' gives the same plan")

r = Race(fuel=100.0).laps(3).step(5)
p = r.cr.race_plan(r.f)
check(p.stops == 0 and p.stop_by is None and p.reason == "none" and "No more stops" in p.words(), f"a full tank reaches the end: no stop ({p})")

r = Race(fuel=40.0, fuel_cap=60.0, race_laps=60).laps(3).step(5)
p = r.cr.race_plan(r.f)
check(p.stops == 3 and p.fuel_add is None and p.fits_now is False and "3 stops to go" in p.words(),
      f"a small tank over a long race: three stops, fill it each time ({p})")

r = Race(fuel=50.0, fuel_cap=0.0).laps(3).step(5)
p = r.cr.race_plan(r.f)
check(p.stops == 1 and p.fits_now is None, f"with no tank size the plan doesn't claim a stop now reaches the end ({p})")

r = Race(fuel=50.0, game="F1 25", car="Ferrari SF-25").laps(3).step(5)
p = r.cr.race_plan(r.f)
check(p.stops == 0 and p.reason == "save" and p.save > 1.0 and "Save" in p.words(), f"no refuelling: a saving target, not a stop ({p})")

# the stop the setup sheet planned is still owed until it has been made
co = FakeCoach()
co.applied_setup = {"pit_stops": 1, "fuel_load": 100}
r = Race(fuel=100.0, coach=co).laps(3).step(5)
p = r.cr.race_plan(r.f)
check(p.stops == 1 and p.reason == "planned" and p.stop_by == 29 and "planned stop" in p.words(), f"a planned stop is owed ({p})")
r.cr.stint = 1
check(r.cr.race_plan(r.f).stops == 0, "and no longer once it has been made")
r.cr.stint = 0
r.cr.key = ("LMU", "monza", "Ferrari 296 GT3")
check(r.cr.race_plan(r.f).stops == 0, "a sheet applied for another track doesn't plan this race")

# nothing to go on
r = Race(fuel=50.0).step(50)
check(r.cr.race_plan(r.f) is None and "lap or two" in r.cr.plan_report(r.f), "no plan before fuel use is known")
r = Race(fuel=0.0).laps(3).step(5)
check(r.cr.race_plan(r.f) is None and "No fuel data" in r.cr.plan_report(r.f), "no plan without a fuel reading")
r = Race(fuel=50.0, race_laps=0).laps(3).step(5)
check(r.cr.race_plan(r.f) is None and "how long the race is" in r.cr.plan_report(r.f), "no plan without a race length")
r = Race(fuel=50.0, session="practice").laps(3).step(5)
check(r.cr.race_plan(r.f) is None and "starts with the race" in r.cr.plan_report(r.f), "no plan in practice")
r = Race(fuel=50.0, game="EA WRC", car="Ford Puma Rally1").laps(3).step(5)
check(r.cr.race_plan(r.f) is None and "rally stage" in r.cr.plan_report(r.f), "no plan on a rally stage")
r = Race(fuel=50.0, race_laps=0, time_left=2000.0).laps(3).step(5, time_left=1700.0)
p = r.cr.race_plan(r.f)
check(p is not None and p.last_lap == 21 and p.stops == 1, f"a timed race: the laps come from the clock and the lap time ({p})")

# --- 1. caution -------------------------------------------------------------------------------------------------------
r = Race(fuel=50.0).laps(6).step(20)
n0 = r.mark()
r.step(1, flag="fcy")
check(not caution_lines(r.said(n0)), "nothing in the first moment of a caution (race control speaks first)")
r.step(12, flag="fcy")
lines = caution_lines(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap", "good to the end") and not has(lines, "cheap") and not has(lines, "costs"),
      f"full-course yellow with a stop owed and room for the fuel: box this lap, no claim about its cost with no number ({lines})")
check(has(lines, "Take 41 litres") or has(lines, "Take 42 litres"), f"and it says how much to take ({lines})")
r.step(150, use=1.0, flag="fcy")
check(len(caution_lines(r.said(n0))) == 1, "one call per caution period")
r.step(30)                                                  # green again
n1 = r.mark()
r.step(20, flag="sc")
check(len(caution_lines(r.said(n1))) == 1, "a new caution later gets a new call")

r = Race(fuel=100.0).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
lines = caution_lines(r.said(n0))
check(len(lines) == 1 and has(lines, "No stop needed", "Stay out"), f"no stop needed to finish: stay out ({lines})")

r = Race(fuel=40.0, fuel_cap=60.0, race_laps=60).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="sc")
lines = caution_lines(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap and fill it up", "still need a second stop"),
      f"safety car, a tank that can't reach the end: box, and a second stop is still needed ({lines})")

r = Race(fuel=58.0, fuel_cap=60.0, race_laps=36).laps(3).step(20)
p = r.cr.race_plan(r.f)
n0 = r.mark()
r.step(15, flag="fcy")
lines = caution_lines(r.said(n0))
check(p.stops == 1 and p.fits_now is False and len(lines) == 1 and has(lines, "Stay out", "too early"),
      f"one stop owed but too early to fuel to the end: stay out ({lines})")

r = Race(fuel=50.0, fuel_cap=0.0).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
lines = caution_lines(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap", "still owe a stop") and not has(lines, "costs") and not has(lines, "to the end"),
      f"no tank size: box for the stop that's owed, no promise about the end ({lines})")

co = FakeCoach()
co.applied_setup = {"pit_stops": 1}
r = Race(fuel=100.0, coach=co).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="vsc")
lines = caution_lines(r.said(n0))
check(len(lines) == 1 and has(lines, "Box this lap", "No fuel needed"), f"a planned stop still owed is taken under caution ({lines})")

# silent cases
r = Race(fuel=50.0, session="practice").laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
check(not caution_lines(r.said(n0)), "no caution call in practice")
r = Race(fuel=50.0, session="qualifying").laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
check(not caution_lines(r.said(n0)), "no caution call in qualifying")
r = Race(fuel=50.0, race_laps=0).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
check(not caution_lines(r.said(n0)), "no caution call without a race length")
r = Race(fuel=0.0).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
check(not caution_lines(r.said(n0)), "no caution call without fuel data")
r = Race(fuel=50.0).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="yellow")
r.step(15, flag="blue")
check(not caution_lines(r.said(n0)), "a local yellow or a blue flag isn't a caution")
r = Race(fuel=50.0).laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy", in_pit=True, speed=60.0)
check(not caution_lines(r.said(n0)), "no call when the car is already in the pit lane")
r = Race(fuel=50.0)
r.cr.cfg["strategist_on"] = False
r.laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
check(not caution_lines(r.said(n0)), "no call with the strategist switched off")
r = Race(fuel=50.0, game="EA WRC", car="Ford Puma Rally1").laps(6).step(20)
n0 = r.mark()
r.step(15, flag="fcy")
check(not caution_lines(r.said(n0)), "nothing on a rally stage")

# --- 2. fuel plan drift -------------------------------------------------------------------------------------------------
# 60 laps, 100 litre tank: 3.0 a lap is two stops; 3.6 a lap makes it three
r = Race(fuel=100.0, race_laps=80).laps(5)
p = r.cr.race_plan(r.f)
n0 = r.mark()
r.laps(8, use=4.2)
lines = r.said(n0)
check(p.stops == 2 and has(lines, "Box by lap") and sum("That makes it 3 stops to the end." in t for t in lines) == 1,
      f"fuel use up: the fuel plan moves the window and the re-plan adds the extra stop, once ({lines})")

# use drops: the stop can come later, then isn't needed at all
r = Race(fuel=60.0, race_laps=40).laps(5, use=3.0)
p = r.cr.race_plan(r.f)
n0 = r.mark()
r.laps(6, use=2.4)
lines = r.said(n0)
p2 = r.cr.race_plan(r.f)
check(p.stops == 1 and p.stop_by == 19 and p2.stop_by > 21 and sum("We can now run to lap" in t for t in lines) == 1
      and has(lines, "Fuel use has come down"), f"fuel use down: the stop can come later, said once ({lines})")
check(r.cr.strat["plan"][2] == r.cr._rp["base"].stop_by, "and the pit window the box call uses moves with it")
r = Race(fuel=55.0, race_laps=24).laps(5, use=3.0)
p = r.cr.race_plan(r.f)
n0 = r.mark()
r.laps(8, use=1.5)
lines = r.said(n0)
check(p.stops == 1 and sum("without another fuel stop" in t for t in lines) == 1,
      f"a stop that's no longer needed is called off, once ({lines})")
check(r.cr.strat["plan"] is None and not has(lines, "Box this lap"), "and the old pit window is dropped with it")

# steady running: nothing new to say
r = Race(fuel=50.0).laps(5)
n0 = r.mark()
r.laps(6)
DRIFT = ("We now need", "We're down to", "We can now run", "without another fuel stop", "That makes it", "No need to save")
check(not any(any(w in t for w in DRIFT) for t in r.said(n0)), "a steady stint has no re-plan")

# a timed race that turns out longer
r = Race(fuel=96.0, race_laps=0, time_left=3000.0)
t_left = 3000.0
for _ in range(500):
    r.step(1, time_left=t_left)
    t_left -= 1.0
p = r.cr.race_plan(r.f)
n0 = r.mark()
for _ in range(500):                                        # the clock is put back: 10 more laps
    r.step(1, time_left=t_left + 1000.0)
    t_left -= 1.0
lines = r.said(n0)
p2 = r.cr.race_plan(r.f)
check(p.stops == 0 and p2.stops == 1 and p2.last_lap == p.last_lap + 10 and has(lines, "We need one stop for fuel"),
      f"a longer race that now needs a stop is called by the fuel plan, not twice ({lines})")
check(not any(any(w in t for w in DRIFT) for t in lines), "the re-plan doesn't repeat it")

# a timed race with a stop owed gets longer: one more stop, and the window hasn't moved
def timed(fuel, cap, t0, laps_a, shift, laps_b):
    r = Race(fuel=fuel, fuel_cap=cap, race_laps=0, time_left=t0)
    t = t0
    for _ in range(laps_a * 100 + 1):
        r.step(1, time_left=t)
        t -= 1.0
    p = r.cr.race_plan(r.f)
    n0 = r.mark()
    for _ in range(laps_b * 100):
        r.step(1, time_left=t + shift)
        t -= 1.0
    return r, p, r.said(n0)


r, p, lines = timed(60.0, 60.0, 3000.0, 5, 1500.0, 4)
p2 = r.cr.race_plan(r.f)
check(p.stops == 1 and p2.stops == 2 and sum("We now need 2 stops, the next by lap" in t for t in lines) == 1
      and has(lines, "The race is 15 laps longer than we thought."), f"a longer race: the second stop is called once ({lines})")
r, p, lines = timed(40.0, 60.0, 5000.0, 5, -2500.0, 4)
p2 = r.cr.race_plan(r.f)
check(p.stops == 2 and p2.stops == 1 and sum("We're down to one stop, by lap" in t for t in lines) == 1
      and has(lines, "shorter than we thought"), f"a shorter race: down to one stop, said once ({lines})")

# silent: practice, and caution laps (which use little fuel) don't change the plan
r = Race(fuel=100.0, race_laps=80, session="practice").laps(5)
n0 = r.mark()
r.laps(8, use=4.2)
check(not any(any(w in t for w in DRIFT) for t in r.said(n0)), "no re-plan in practice")
r = Race(fuel=62.0, race_laps=22).laps(5, use=3.0)
n0 = r.mark()
r.laps(4, use=1.0, flag="fcy")
r.laps(1, use=3.0)
check(not any(any(w in t for w in DRIFT) for t in r.said(n0)), "slow laps behind the safety car don't call the stop off")

# --- 3. rain -------------------------------------------------------------------------------------------------------------
r = Race(fuel=50.0, rain=0.0, rain_in_10=0.0, rain_in_30=0.0).laps(4).step(50)
n0 = r.mark()
r.laps(2, rain=0.0, rain_in_10=0.4, rain_in_30=0.4)
lines = r.said(n0)
check(sum("Rain expected in the next ten minutes" in t for t in lines) == 1, "the weather call itself is still made once")
check(sum("Hold the stop until the rain arrives, then take wets" in t for t in lines) == 1,
      f"rain in ten minutes with a stop owed and fuel to wait: hold the stop ({lines})")
i_w = next(i for i, t in enumerate(lines) if "Rain expected" in t)
i_p = next(i for i, t in enumerate(lines) if "Hold the stop" in t)
check(i_p > i_w, "the plan follows the weather call")
n1 = r.mark()
r.laps(2, rain=0.5, precip=0.5, rain_in_10=0.5, rain_in_30=0.5)
lines = r.said(n1)
check(sum("for wets." in t for t in lines) == 1 and sum("Make it our stop for wets and fuel" in t for t in lines) == 1
      and has(lines, "good to the end"), f"rain arrives: the wets stop is made the fuel stop ({lines})")
r.cr.stint = 1                                             # that stop is made; the plan now has none left
r.fuel = 90.0
r.laps(2, rain=0.5, precip=0.5)
n2 = r.mark()
r.laps(2, rain=0.0, precip=0.0)
lines = r.said(n2)
check(has(lines, "Good time to pit for slicks") and not has(lines, "Make it our stop"),
      f"rain stops with no stop owed: only the weather call ({lines})")

r = Race(fuel=50.0, rain=0.5, precip=0.5).laps(4)
n0 = r.mark()
r.laps(2, rain=0.0, precip=0.0)
lines = r.said(n0)
check(sum("Make it our stop for slicks and fuel" in t for t in lines) == 1, f"rain stops with a stop owed: slicks and fuel together ({lines})")

r = Race(fuel=18.0, rain=0.0, rain_in_10=0.0).laps(2).step(50)
n0 = r.mark()
r.laps(1, rain=0.0, rain_in_10=0.4)
lines = r.said(n0)
check(has(lines, "can't wait for the rain on fuel") and has(lines, "second stop for wets"),
      f"rain in ten minutes but the fuel runs out first ({lines})")

r = Race(fuel=100.0, rain=0.0, rain_in_10=0.0).laps(4).step(50)
n0 = r.mark()
r.laps(2, rain=0.0, rain_in_10=0.4)
lines = r.said(n0)
check(has(lines, "Rain expected") and not has(lines, "Hold the stop") and not has(lines, "can't wait"),
      f"rain coming with no stop owed: the weather call only ({lines})")
r = Race(fuel=50.0, rain=0.0, rain_in_10=0.0, session="practice").laps(4).step(50)
n0 = r.mark()
r.laps(2, rain=0.0, rain_in_10=0.4)
check(not has(r.said(n0), "Hold the stop"), "no rain plan in practice")
r = Race(fuel=50.0).laps(6)
check(not any("rain" in t.lower() or "wets" in t for t in r.said()), "a sim with no weather data gets no rain plan")

# --- 4. damage -------------------------------------------------------------------------------------------------------------
r = Race(fuel=50.0, damage=0.0).laps(5).step(20)
n0 = r.mark()
r.step(30, damage=0.4)
lines = r.said(n0)
check(sum("we owe a stop anyway" in t for t in lines) == 1 and has(lines, "box this lap for repairs", "good to the end"),
      f"damage with a stop owed: bring the stop forward ({lines})")
r.laps(3, damage=0.4)
check(sum("we owe a stop anyway" in t for t in r.said(n0)) == 1 and not has(r.said(n0), "Damage is costing us lap time"),
      "said once, and the later pit-for-damage call isn't stacked on top")

r = Race(fuel=50.0, damage=0.0).laps(5).step(20)
n0 = r.mark()
r.step(30, damage=0.6)
lines = r.said(n0)
check(has(lines, "Heavy damage. Box and get it fixed.") and sum("Make the repair stop our planned stop too" in t for t in lines) == 1,
      f"heavy damage the engineer already called: the plan is added to it ({lines})")

r = Race(fuel=50.0, damage_parts=[0, 0, 0, 0, 0]).laps(5).step(20)
n0 = r.mark()
r.step(30, damage_parts=[20.0, 0, 0, 0, 0])
check(has(r.said(n0), "we owe a stop anyway"), "per-part damage (AC style) counts the same way")

r = Race(fuel=100.0, damage=0.0).laps(5).step(20)
n0 = r.mark()
r.step(30, damage=0.4)
check(not has(r.said(n0), "owe a stop") and not has(r.said(n0), "repair stop"), "damage with no stop owed: no re-plan")
r = Race(fuel=50.0, damage=0.0).laps(5).step(20)
n0 = r.mark()
r.step(30, damage=0.2)
check(not has(r.said(n0), "owe a stop"), "light damage doesn't move the stop")
r = Race(fuel=50.0, damage=0.0, session="practice").laps(5).step(20)
n0 = r.mark()
r.step(30, damage=0.4)
check(not has(r.said(n0), "owe a stop"), "no damage plan in practice")
r = Race(fuel=50.0, damage=0.0, game="EA WRC", car="Ford Puma Rally1").laps(5).step(20)
n0 = r.mark()
r.step(30, damage=0.4)
check(not has(r.said(n0), "owe a stop"), "no damage plan on a rally stage")

# --- the radio question -------------------------------------------------------------------------------------------------
R = sc.Conversation._RE_PLAN
check(all(R.search(t) for t in ("what's the plan", "what is the strategy", "what's our plan", "race strategy",
                                "strategy update", "how many more stops", "what's the fuel plan"))
      and not any(R.search(t) for t in ("should i pit this lap", "how long is a pit stop", "pit strategy", "plan a drill")),
      "'what's the plan' is recognised; pit questions still go where they went")
check(sc.Conversation._RE_PIT.search("pit strategy") and sc.Conversation._RE_PIT_COST.search("how long is a pit stop"),
      "the pit and pit-cost questions are untouched")

from _common import headless_coach  # noqa: E402

cfg, voice, coach = headless_coach(sc)
conv = sc.Conversation(cfg, coach, voice, sc.NullOverlay(), log=lambda *a: None)
rr = Race(fuel=50.0).laps(3).step(5)
coach.crew, coach.last_frame = rr.cr, rr.f
ans = conv.local("what's the plan")
check(ans == rr.cr.race_plan(rr.f).words(), f"asked over the radio, the strategist gives the plan ({ans})")
ans = conv.local("what's the strategy")
check(ans and "One stop to go" in ans, f"'what's the strategy' too ({ans})")

done()
