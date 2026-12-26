"""The drives in the videos. Last session one corner cost the most time; today it's the goal, gets driven wrong once more
and then right. Everything the crew says about it is SimCoach's own judgement of these laps."""
from drive import SpaReader, ramp

T1, T3, T6, T11, T14 = 395, 2420, 3049, 4913, 6746       # apexes, metres after the line


def fault(at, **k):
    return dict(at=at, **k)


BEFORE = {1: [fault(T1, early=4)], 2: [fault(T1, early=20)], 3: [fault(T1, early=24)], 4: [fault(T1, early=22)],
          5: [fault(T1, early=6), fault(T6, slow=3)]}
RACE = {1: [fault(T1, early=20)], 2: [], 3: []}
L = 6938


def race_reader(sc, track, clock=None, log=None, start=0.30):
    """Lap 2, down the Kemmel straight: a car is caught, runs alongside on the left and is passed."""
    k = 2 * L
    foe = ramp([(0, 260), (k - 3000, 120), (k + 300, 60), (k + 800, 34), (k + 1250, 17), (k + 1560, 5.5), (k + 1690, 1.5), (k + 1830, -1.0), (k + 1960, -7), (k + 2200, -16), (k + 3500, -34), (k + 12000, -80)])
    foe_lat = ramp([(k + 1150, 0), (k + 1400, 1), (k + 2000, 1), (k + 2250, 0)])
    far = ramp([(0, 420), (k, 300), (4 * L, 170)])
    chase = ramp([(0, -150), (k + 1000, -120), (4 * L, -90)])
    line = lambda D, off: float(track.at(track.lat, D + off))

    def foe_at(D):
        g, q = foe(D), foe_lat(D)
        return g, line(D, g) * (1 - q) - 2.7 * q

    def me(D, lat):
        q = foe_lat(D)
        return lat * (1 - q) + 1.7 * q
    return SpaReader(sc, track, RACE, start=start, session="race", clock=clock, me=me, log=log, pace=0.93,
                     rivals=[foe_at, lambda D: (far(D), None), lambda D: (chase(D), None)])


def practice_reader(sc, track, clock=None, log=None):
    return SpaReader(sc, track, BEFORE, start=0.93, session="practice", clock=clock, log=log, pace=0.93)


ASKS = {2 * L + 5250: "how much fuel have I got"}


def seed(sc, track, store, say=lambda who_text, reader: None):
    """Last session, driven at once instead of in real time, so today's has a best lap and a goal."""
    clk, cfg = [0.0], sc.load_config()
    cfg.update(driver_name="Sam", shared_refs=False)
    v = sc.Voice(cfg, enabled=False)
    v.idle = lambda now: now >= v.busy_until
    r = practice_reader(sc, track, clock=lambda: clk[0])
    v.log = lambda m: say(m, r)
    c = sc.Coach(cfg, v, sc.NullOverlay(), store, log=lambda m: None)
    c.crew = sc.Crew(cfg, v, sc.NullOverlay(), coach=c)
    while r.lapn < 6:
        c.update(r.read(), clk[0])
        clk[0] += 1 / 60
    return c, c.end_session()
