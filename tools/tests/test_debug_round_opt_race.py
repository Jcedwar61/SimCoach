"""Race calls found wrong while the whole app was gone through: fuel that just reaches the flag, long tracks,
practice sheets, a race ended mid-lap, the grid."""
import time as _time
import types

from _common import check, done, headless_coach, load

sc = load()
clock = [1000.0]
sc.time = types.SimpleNamespace(**{k: getattr(_time, k) for k in dir(_time) if not k.startswith("__")})
sc.time.monotonic = lambda: clock[0]


class Run:
    """The demo driver's laps with fuel, session and length under control; everything the radio says is kept."""

    def __init__(self, game="LMU", track="Test Ring", length=4000.0, fuel=60.0, use=3.0, **k):
        cfg = sc.load_config()
        cfg.update(driver_name="Jo", shared_refs=False, crew_chatter="off")
        self.cfg, self.voice, self.c = headless_coach(sc, cfg)
        self.said, say = [], self.voice.say
        self.voice.say = lambda text, *a, **kw: self.said.append(text)
        self.r = sc.SimReader(laps=10 ** 6)
        self.id, self.length, self.fuel, self.use = (game, track, "Ferrari 296 GT3"), length, fuel, use
        self.kw = dict(session="race", fuel_cap=110.0, position=5, cars=20)
        self.kw.update(k)
        self.done, self.pct, self.cur, self.last = 0, 0.0, 0.0, 0.0
        self.conv = sc.Conversation(self.cfg, self.c, self.voice, sc.NullOverlay())

    def step(self, speed=None, **k):
        v, b, th, st = self.r.state(self.pct)
        v = v if speed is None else speed
        d = v / 3.6 / 30.0 / self.length
        self.pct, self.cur, self.fuel = self.pct + d, self.cur + 1 / 30, self.fuel - d * self.use
        clock[0] += 1 / 30
        if self.pct >= 1.0:
            self.pct, self.done, self.last, self.cur = self.pct - 1.0, self.done + 1, self.cur, 0.0
        self.f = sc.Frame(*self.id, max(0, self.done), self.pct, v, th, b, st, 4, 7000, self.cur, self.last, False, False,
                          fuel=self.fuel, track_len=self.length, max_rpm=8000.0, **dict(self.kw, **k))
        self.c.update(self.f, clock[0])
        return self

    def until(self, lap, pct=0.02):
        while (self.done, self.pct) < (lap, pct):
            self.step()
        return self

    def ask(self, q):
        return self.conv.local(q) or ""

    def heard(self, *words):
        return any(all(w in t for w in words) for t in self.said)


# enough fuel, but less than the usual 0.3 lap in hand: nobody calls a stop, however few laps are left
r = Run(fuel=24.3, race_laps=8).until(7, 0.5)
check(not r.heard("Box this lap") and not r.heard("using more than planned"), "steady use, 0.1 lap spare: never told to stop")
check(r.ask("should i pit").startswith("No stop needed"), "...nor when asked on the last lap")
check("just enough" in r.ask("how much fuel do i need") and "0.00" not in r.ask("what's the plan"), "...and told it's just enough")
r = Run(fuel=24.0, race_laps=8, use=4.2).until(1)
r.use = 2.8
r.until(2, 0.5)
early = r.heard("one stop for fuel")
r.until(7, 0.5)
check(early and not r.heard("Box this lap"), "a stop planned after a thirsty first lap isn't called once the fuel reaches the flag")
r = Run(fuel=15.0, race_laps=8).until(5, 0.0)
check(r.heard("Box this lap"), "a stop that's really needed is still called")

# damage: the answer and the crew say the same, and nobody stops on the last lap
r = Run(fuel=60.0, race_laps=8).until(3, 0.2)
r.step(damage=0.6)
check("Box this lap" in r.ask("should i pit") and "Box" in r.c.crew.damage_report(r.f), "heavy damage with laps to go: box")
r = Run(fuel=60.0, race_laps=3).until(2, 0.4)
r.step(damage=0.6)
check("Nurse" in r.ask("should i pit") and "Nurse" in r.c.crew.damage_report(r.f), "heavy damage on the last lap: bring it home")

# the first sheet for a long track, before any lap
r = Run(game="ACC", track="nurburgring_24h", length=25378.0, race_laps=6).step()
items = {s: c for _a, s, c in r.c.last_setup_sheet["items"]}
check("14.0" in items["Use per lap"] and r.heard("my guess"), "Nurburgring 24h: a guess for 25 km, and said to be one")
check("guess" in r.ask("apply the setup"), "...also when it's put on the car")
r = Run(game="ACC", track="nurburgring_24h", length=25378.0, time_left=3600.0).step()
check(r.heard("8 laps") and not r.heard("40 laps"), "an hour there is 8 laps, not 40")

# a practice clock isn't a race, and one race's stops aren't the next one's
r = Run(session="practice", time_left=3600.0).until(2)
check(not any("stop" in c.lower() for a, _s, c in r.c.last_setup_sheet["items"] if a == "Strategy"), "practice: no race plan from its clock")
r = Run(race_laps=2).step()
r.c.applied_setup = {"pit_stops": 1, "fuel_load": 50}
r.until(2)
check(r.c.race_finished and r.c.applied_setup["pit_stops"] == 1, "a race that's over can be restarted with its planned stop")
r.step(session="practice")
check(r.c.applied_setup == {"pit_stops": 0, "fuel_load": 50}, "...but its stops are done with in the next session")

# the race ends while the car is part way round: that isn't a lap time
r = Run(session="race").until(3, 0.9)
best, n = r.c.best_time, len(r.c.history)
for _ in range(60):
    r.step(race_over=True)
check(r.c.race_finished and r.c.best_time == best and len(r.c.history) == n, "race over at 90 % of a lap: no false best")

# on the grid the sim's lap position is the end of a lap that isn't driven
r = Run(session="practice").until(3)
r.kw.update(session="race", race_laps=10)
r.done, r.pct, r.cur, r.fuel = -1, 0.98, 0.0, 29.0
r.step(speed=0.0)
check(abs(r.c.crew.laps_to_go(r.f) - 10.0) < 0.01, "on the grid: all ten laps still to go")
while r.pct > 0.5:
    r.step()
r.until(0, 0.6)
check(abs(r.c.crew.laps_to_go(r.f) - 9.4) < 0.02, "...and counted from the line after the start")
r = Run(race_laps=12)
r.done, r.pct, r.kw["position"] = 8, 0.3, 8
r.step()
check(r.c.crew.grid_pos is None, "started during a race: the place then isn't the grid place")

# another plan later the same day is said, not "the same plan"
r = Run(session="practice", fuel=40.0).until(2)
n = len(r.said)
r.kw.update(session="race", race_laps=60, rain=0.6)
r.done, r.pct, r.cur, r.fuel = 0, 0.0, 0.0, 100.0
r.step()
new = " ".join(r.said[n:])
check("New plan for this one: wets, one-stop" in new and "Same plan" not in new, "a wet one-stop race after a dry practice")

r.voice.last_text = "Car left."
check(r.ask("say again") == "Car left." and r.ask("what was that lap time") != "Car left.", "'say again' repeats, 'what was that lap time' answers")
done()
