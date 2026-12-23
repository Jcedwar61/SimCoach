"""Penalties: F1 25's time penalties, corner-cutting warnings and drive-through / stop-go penalties reach the
frame, and the engineer calls each new one once."""
import struct
import threading

from _common import check, done, load

sc = load()


def header(pid, me=0):
    h = bytearray(29)
    struct.pack_into("<HBBBBB", h, 0, 2025, 25, 1, 0, 1, pid)
    h[27] = me
    return h


def lap_packet(me, pen=0, cuts=0, dt=0, sg=0, per=57):
    d = header(2, me) + bytearray(22 * per + 2)
    for k in range(22):
        o = 29 + k * per
        struct.pack_into("<II", d, o, 90_000, 30_000)
        struct.pack_into("<f", d, o + 20, 1500.0 + k)
        d[o + 32], d[o + 33] = k + 1, 4                         # position, lap number
    o = 29 + me * per
    d[o + 38], d[o + 40], d[o + 41], d[o + 42] = pen, cuts, dt, sg
    return bytes(d)


def tel_packet(me):
    d = header(6, me) + bytearray(22 * 60 + 3)
    o = 29 + me * 60
    struct.pack_into("<Hfff", d, o, 250, 1.0, 0.0, 0.0)
    struct.pack_into("<b", d, o + 15, 6)
    struct.pack_into("<H", d, o + 16, 11000)
    return bytes(d)


try:
    rd = sc.F1Reader(port=0)
except Exception:
    rd = None
if rd is not None:
    rd._sess_ok, rd.session, rd.track_len = True, "race", 5000.0
    rd.parse(lap_packet(3, pen=5, cuts=2, dt=1, sg=0))
    f = rd.parse(tel_packet(3))
    check(f is not None and f.penalty_s == 5 and f.track_limits == 2 and tuple(f.penalty_stops) == (1, 0),
          f"F1 25 lap data carries penalties to the frame ({f and (f.penalty_s, f.track_limits, f.penalty_stops)})")
    check(f.position == 4, "and the place still reads from the same record")
    rd.close() if hasattr(rd, "close") else None
else:
    check(False, "F1Reader could not be created")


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


c = dict(sc.DEFAULT_CONFIG)
c.update(crew_chatter="off", briefing_mode="off")
v = V()
cr = sc.Crew(c, v, sc.NullOverlay(), log=lambda *a: None)
cr._first_session_today = lambda f: False
state = {"t": 0.0}


def run(secs, session="race", **k):
    for _ in range(int(secs * 4)):
        pct = (state["t"] / 90.0) % 1.0
        f = sc.Frame("F1 25", "Silverstone", "Ferrari", int(state["t"] // 90), pct, 250.0, 1, 0, 0, 6, 11000,
                     pct * 90.0, 90.0, False, False, fuel=40.0, session=session, position=4, cars=20, race_laps=30,
                     fuel_cap=110.0, **k)
        cr.update(f, state["t"])
        state["t"] += 0.25


run(30, penalty_s=0, penalty_stops=(0, 0), track_limits=0)
n0 = len(v.out)
run(10, penalty_s=5, penalty_stops=(0, 0), track_limits=0)
said = v.out[n0:]
check(sum("5 second time penalty" in t for t in said) == 1 and not any("in total" in t for t in said),
      f"a new time penalty is called once ({said})")
n0 = len(v.out)
run(10, penalty_s=15, penalty_stops=(0, 0), track_limits=0)
check(any("10 second time penalty. That's 15 seconds in total." in t for t in v.out[n0:]), "a second one gives the total")
n0 = len(v.out)
run(10, penalty_s=0, penalty_stops=(1, 0), track_limits=0)
check(sum("Drive-through penalty" in t for t in v.out[n0:]) == 1 and not any("time penalty" in t for t in v.out[n0:]),
      "a drive-through is called; a penalty being served isn't a new one")
n0 = len(v.out)
run(10, penalty_s=0, penalty_stops=(1, 1), track_limits=0)
check(sum("Stop-go penalty" in t for t in v.out[n0:]) == 1 and not any("Drive-through" in t for t in v.out[n0:]),
      "a stop-go is called")
n0 = len(v.out)
run(10, penalty_s=0, penalty_stops=(1, 1), track_limits=1)
check(any("Track limits strike" in t for t in v.out[n0:]), "a corner-cutting warning is called as a track-limits strike")

# a penalty already there when SimCoach starts isn't announced as new, and practice never calls one
v2 = V()
cr = sc.Crew(c, v2, sc.NullOverlay(), log=lambda *a: None)
cr._first_session_today = lambda f: False
v = v2
state["t"] = 0.0
run(20, penalty_s=10, penalty_stops=(1, 0), track_limits=3)
check(not any("penalty" in t.lower() for t in v2.out), "a penalty that was already there isn't announced as new")

# a broken frame (replayed or synthetic) is cleaned before the crew sees it
bad = sc.Frame("F1 25", "Silverstone", "Ferrari", 1, 0.5, 250.0, 1, 0, 0, 6, 11000, 45.0, 90.0, False, False,
               session="race", penalty_s=float("nan"), penalty_stops=(1,))
g = sc._sane_frame(bad, 1)
check(g.penalty_s is None and g.penalty_stops is None, "an impossible penalty field is dropped")

done()
