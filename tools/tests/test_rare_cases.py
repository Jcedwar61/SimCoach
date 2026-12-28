"""Rare things a driver can run into: data lost over the line, a long wait on the grid, a sim with no lap clock, a rally
stage whose last metres never arrive, an online voice that hangs, drying tracks, and a pedal that never reads zero."""
import asyncio
import json
import os
import struct
import sys
import threading
import time
import types

from _common import check, done, headless_coach, load

sc = load()
BINS, HZ = sc.BINS, 20
PROFILE = sc.starter_reference("Spa", "gt3")["ref"]
SPA = PROFILE["t"][-1]


def car(coach_cfg=None):
    cfg = sc.load_config()
    cfg.update(starter_laps=False, shared_refs=False, **(coach_cfg or {}))
    _c, voice, coach = headless_coach(sc, cfg)
    said = []
    voice.log = lambda m: said.append(m)
    return coach, said


class Drive:
    """A quick lap of Spa, 20 times a second."""

    def __init__(self, coach, **kw):
        self.c, self.now, self.laps, self.last, self.kw = coach, 100.0, 0, 0.0, dict(session="practice")
        self.kw.update(kw)

    def frame(self, pct, t, speed=None, **over):
        i = min(BINS - 1, max(0, int(pct * BINS)))
        kw = dict(self.kw, **over)
        f = sc.Frame(kw.pop("game", "ACC"), "spa", "porsche_992_gt3_r", kw.pop("laps", self.laps), pct,
                     PROFILE["speed"][i] if speed is None else speed, PROFILE["thr"][i], kw.pop("brk", PROFILE["brk"][i]),
                     PROFILE["steer"][i] if PROFILE.get("steer") else 0.0, 4, 6000.0, t, kw.pop("last", self.last), False, False,
                     fuel=50.0, fuel_cap=100.0, track_len=7004, **kw)
        self.c.update(f, self.now)
        self.now += 1 / HZ

    def lap(self, slow=1.0, a=0.0, b=1.0, clock=True, tell=True, resume=0.0, **over):
        """One lap from a to b of the way round, `slow` times the quick lap; then over the line, `resume` seconds into the next."""
        i = 0
        T = SPA * slow
        for k in range(int(T * HZ)):
            t = k / HZ
            while i < BINS - 1 and PROFILE["t"][i + 1] * slow <= t:
                i += 1
            p = (i + (t / slow - PROFILE["t"][i]) / max(1e-6, (PROFILE["t"][min(BINS - 1, i + 1)] - PROFILE["t"][i]) or 1)) / BINS
            if a <= p < b:
                self.frame(min(0.9999, p), t if clock else 0.0, **over)
            else:
                self.now += 1 / HZ
        self.laps += 1
        self.last = T if tell else 0.0
        self.now += resume
        self.frame(0.0005 + resume / T, resume if clock else 0.0, **over)


# --- the data stops just before the line and comes back after it, and the sim gives no lap time ------------------------
for b, back in ((0.97, 0.5), (0.955, 0.2), (0.985, 1.0)):
    co, said = car()
    d = Drive(co)
    d.lap(1.05, tell=False)
    d.lap(1.05, b=b, tell=False, resume=back)
    t = co.history[-1]["time"]
    check(abs(t - SPA * 1.05) < 0.3, f"data lost from {b:.1%} of the lap: timed to the line, {t:.2f} for {SPA * 1.05:.2f}")
    check(co.best_time > SPA * 1.05 - 0.3, "...and it isn't a best lap that was never driven")
co, said = car()
d = Drive(co)
d.lap(1.05, tell=False)
d.now += 40.0                                    # paused right on the line
d.lap(1.05, tell=False)
check(all(abs(h["time"] - SPA * 1.05) < 0.6 for h in co.history), "a pause on the line doesn't lengthen a lap")

# --- a long wait on the grid, then a first lap that's cut short -------------------------------------------------------
co, said = car()
d = Drive(co, session="race", race_laps=10)
for _ in range(12 * HZ):
    d.frame(0.992, 0.0, speed=0.0)
for k in range(10):
    d.frame(0.992 + 0.0007 * k, k / HZ, speed=40.0)
d.lap(1.05, b=0.86, tell=False)
check(co.ref is None, "a first lap cut at 86 % after a wait on the grid isn't a whole lap")
co, said = car()
d = Drive(co, session="race", race_laps=10)
for _ in range(12 * HZ):
    d.frame(0.992, 0.0, speed=0.0)
for k in range(10):
    d.frame(0.992 + 0.0007 * k, k / HZ, speed=40.0)
d.lap(1.05)
check(co.ref is not None and co.corners, "...and one driven to the end is")

# --- a sim that never sends a lap clock ---------------------------------------------------------------------------------
co, said = car()
d = Drive(co)
for _ in range(3):
    d.lap(1.05, clock=False)
check(co.ref is None, "no lap clock: no reference with every corner timed at zero")
check(sum("lap clock" in m for m in said) <= 1 and not any("map the corners on the next" in m for m in said), "...and at most one word about it")

# --- rally: the last metres never arrive ----------------------------------------------------------------------------------
DR2, WRC = object.__new__(sc.DR2Reader), None
DR2.stage = sc._StageTracker()


def dr2(t, dist, speed, length=5000.0):
    v = [0.0] * 66
    v[0], v[1], v[2], v[7], v[33], v[37], v[61], v[63] = t + 5, t, dist, speed, 4, 500.0, length, 800.0
    return DR2.parse(struct.pack("<66f", *v))


def stage(end, speed=30.0, after=0, crash=False):
    DR2.stage = sc._StageTracker()
    x, t, f = 0.0, 0.0, None
    while x < end:
        x, t = x + speed / 60, t + 1 / 60
        f = dr2(t, min(x, end), speed)
    if crash:
        for k in range(120):
            t += 1 / 60
            f = dr2(t, end, max(0.0, speed - k))
    for k in range(after):
        f = dr2(t, end, 20.0)
    return f, dr2(0.0, 0.0, 0.0), t


f, g, t = stage(4980.0)
check(g.laps_done == 1 and not g.restart and abs(g.last_time - (t + 20 / 30)) < 0.1, "DiRT Rally 2.0: data lost 20 m before the finish, the run still counts")
f, g, t = stage(4980.0, after=30)
check(f.laps_done == 1 and abs(f.last_time - t) < 0.1, "...and it's known at once when the clock stops there")
f, g, t = stage(4900.0)
check(g.laps_done == 0 and g.restart, "...a restart 100 m before the finish isn't a finish")
f, g, t = stage(4985.0, crash=True)
check(f.laps_done == 0, "...nor is stopping just short of it with the clock running")
f, g, t = stage(5001.0)
check(g.laps_done == 1 and abs(g.last_time - t) < 0.1, "...a normal finish is as before")

# --- how wet is too wet to compare ----------------------------------------------------------------------------------------
co, said = car()
for ref, wet, apart in ((0.0, 0.05, False), (0.0, 0.2, True), (0.27, 0.5, True), (0.27, 0.3, False), (0.5, 0.6, False), (0.5, 0.9, True), (0.12, 0.2, False)):
    co.ref_wet = ref
    check(co.wet_apart(wet) == apart, f"a lap at {wet} against one at {ref}: {'not ' if apart else ''}comparable")

# one slow dry lap (a spin, traffic) before the rain doesn't make a soaked track "as quick as in the dry"
co, said = car()
d = Drive(co, game="AMS2")
d.lap(1.02)
d.lap(1.02)
co.history = [dict(co.history[0], time=SPA * 1.25)]
co._wet_left, co.last_frame.rain = 0.45, 0.0
d.lap(1.18)
check(co._wet_left > 0.3, f"after one slow dry lap, a lap 16 % off the best is still a wet one ({co._wet_left:.2f})")
d.lap(1.03)
check(co._wet_left == 0.0, "...and one as quick as the dry says it has dried")

# --- lesson 4 with a brake pedal that never reads zero ------------------------------------------------------------------
lap = {k: list(v) for k, v in PROFILE.items() if isinstance(v, list)}
lap.setdefault("steer", [0.0] * BINS)
plain = sc.lesson_check(3, lap)
rest = sc.lesson_check(3, dict(lap, brk=[max(0.14, x) for x in lap["brk"]]))
check(plain is not None and rest is not None and rest[1] >= plain[1] - 1, f"a brake resting at 14 %: the throttle lesson is still judged ({plain} / {rest})")

# --- an online voice that never answers, on a PC with no Windows voice -------------------------------------------------
v = sc.Voice(sc.load_config(), enabled=False)
gate = threading.Event()
v._sapi, v._synth_edge = None, lambda *a: gate.wait(60)
real, sc.time = sc.time, types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("__")})
t0 = time.monotonic()
sc.time.monotonic = lambda: t0 + (time.monotonic() - t0) * 20           # twenty times as fast
try:
    v._synth_wait("Turn three, brake a little later.", None, False)
    check(False, "gives up")
except RuntimeError as e:
    check(time.monotonic() - t0 < 2 and "no answer" in str(e), "an online voice that hangs doesn't silence the coach for good")
finally:
    gate.set()
    sc.time = real

fake = types.ModuleType("edge_tts")


class Communicate:
    def __init__(self, *a, **k):
        pass

    async def save(self, path):
        import asyncio
        await asyncio.sleep(60)


fake.Communicate, sys.modules["edge_tts"] = Communicate, fake
real_wait = sc.asyncio.wait_for
sc.asyncio.wait_for = lambda c, limit: real_wait(c, limit / 100)
v2, t0 = sc.Voice(sc.load_config(), enabled=False), time.monotonic()
try:
    v2._synth_edge("Box this lap.", "en-GB-RyanNeural", 0, "x")
    check(False, "times out")
except Exception as e:
    check(isinstance(e, TimeoutError) and time.monotonic() - t0 < 5, f"...and its request is dropped in the end ({type(e).__name__})")
sc.asyncio.wait_for = real_wait

# --- SimHub starts while SimCoach has the port -------------------------------------------------------------------------
hub = sc._UDPPort(20999)
calls = []


def manage(now):
    calls.append(time.monotonic())
    hub.wait_until = now + 15.0
    if len(calls) >= 3:
        hub._closed = True


hub._manage = manage
th = threading.Thread(target=hub._run, daemon=True)
t0 = time.monotonic()
th.start()
th.join(6)
check(len(calls) >= 3 and calls[2] - t0 < 2.5, f"while SimHub takes the port, it's looked at twice a second ({calls[-1] - t0:.1f} s for 3)")

# --- a gap that rounds to nothing is never shown as -0.00 ---------------------------------------------------------------
co, said = car()
d = Drive(co)
d.lap(1.05)
d.lap(1.02)
shown = []
co.overlay.post = lambda **kw: shown.append((kw["delta"], kw["delta_color"])) if "delta" in kw else None
half = BINS // 2
for off in (-0.004, 0.004, -0.2, 0.2):
    d.now += 0.2
    d.frame((half + 0.5) / BINS, co.ref["t"][half] + off)
check([x[0] for x in shown] == ["+0.00", "-0.20", "+0.20"], f"the live delta: {[x[0] for x in shown]}")
check([x[1] for x in shown] == ["#66bb6a", "#66bb6a", "#ef5350"], "...level or quicker is green, slower is red")
best = min(co.history, key=lambda h: h["time"])
best["time"] = co.best_time - 0.0004                  # the best lap is kept to the thousandth, the lap list isn't
page = open(sc.write_report(co, []), encoding="utf-8").read()
check("<td>+0.00</td>" in page and "-0.00" not in page, "the Coach Report's best lap is +0.00 behind itself")

# --- the Windows backup voice speaks English, whatever language Windows is in --------------------------------------------


class Tok:
    def __init__(self, name, lang):
        self.name, self.lang = name, lang

    def GetAttribute(self, what):
        if self.lang is None:
            raise OSError("no such attribute")
        return self.lang

    def GetDescription(self):
        return self.name


def windows(*voices):
    """SimCoach's Windows voice on a PC with these voices, the first being the PC's default."""
    sapi = types.SimpleNamespace(Voice=voices[0], GetVoices=lambda: list(voices), Volume=0, Speak=lambda *a: None, WaitUntilDone=lambda ms: True)
    names = ("pythoncom", "win32com", "win32com.client")
    kept = {n: sys.modules.get(n) for n in names}
    client = types.SimpleNamespace(Dispatch=lambda n: sapi)
    sys.modules.update({"pythoncom": types.SimpleNamespace(CoInitialize=lambda: None), "win32com": types.SimpleNamespace(client=client),
                        "win32com.client": client})
    logs = []
    v = sc.Voice(sc.load_config(), enabled=False, log=logs.append)
    v.enabled, real_sys = True, sc.sys
    sc.sys = types.SimpleNamespace(**{k: getattr(sys, k) for k in dir(sys) if not k.startswith("__")})
    sc.sys.platform = "win32"
    try:
        v._init_audio()
    finally:
        sc.sys = real_sys
        for n, m in kept.items():
            sys.modules.pop(n) if m is None else sys.modules.__setitem__(n, m)
    return (v._sapi.Voice.name if v._sapi is not None else None), " ".join(logs)


elsa, zira, hazel = Tok("Elsa (Italian)", "410"), Tok("Zira (US)", "409"), Tok("Hazel (British)", "809;9")
check(windows(elsa, zira, hazel)[0] == "Hazel (British)", "Windows in Italian with English voices: the British one speaks")
check(windows(elsa, zira)[0] == "Zira (US)", "...or the American one when that's all there is")
check(windows(zira, hazel, elsa)[0] == "Zira (US)", "an English default is left as the driver set it")
check(windows(Tok("Both", "410;409"), zira)[0] == "Zira (US)", "a Windows voice that also speaks Italian isn't used")
none, log = windows(elsa)
check(none is None and "Add voices" in log, "no English voice in Windows: the Italian one never speaks, and the log says how to add one")
check(windows(Tok("Odd", None))[0] == "Odd", "a voice that doesn't say its language is kept when it's the only one")

# --- only voices that speak English and nothing else --------------------------------------------------------------------
check(all(sc._speaks_english(x) for _n, x in sc.VOICES) and all(sc._speaks_english(x) for _r, _l, x in sc.CREW_ROLES),
      "every voice on offer speaks only English")
os.makedirs(os.path.dirname(sc.CONFIG_PATH), exist_ok=True)
kept = open(sc.CONFIG_PATH, encoding="utf-8").read() if os.path.exists(sc.CONFIG_PATH) else None
for bad in ("it-IT-DiegoNeural", "en-AU-WilliamNeural", "en-US-AndrewMultilingualNeural", "kokoro:if_sara", "google:it-IT", "elevenlabs:x"):
    with open(sc.CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump({"voice": bad, "spotter_voice": bad, "engineer_voice": "kokoro:bf_emma", "strategist_voice": "google:en-IE"}, fh)
    c = sc.load_config()
    check((c["voice"], c["spotter_voice"], c["engineer_voice"], c["strategist_voice"])
          == ("en-GB-RyanNeural", "en-IE-ConnorNeural", "kokoro:bf_emma", "google:en-IE"), f"{bad} saved in the settings: the default speaks instead, the English ones stay")
if kept is None:
    os.remove(sc.CONFIG_PATH)
else:
    with open(sc.CONFIG_PATH, "w", encoding="utf-8") as fh:
        fh.write(kept)

# --- the voice that was chosen is the only one heard ---------------------------------------------------------------------
Closed = type("ConnectionClosedBeforeAudio", (Exception,), {})
real_edge = sys.modules.get("edge_tts")


def service(plan):
    """Microsoft's voice service answering each request in turn: "ok", "drop" (no audio), "slow" or "offline"."""
    asked, plan = [], iter(plan)

    class Talk:
        def __init__(self, text, voice, **k):
            self.voice = voice

        async def save(self, part):
            asked.append(self.voice)
            what = next(plan, "ok")
            if what == "drop":
                raise Closed("The service closed the connection before sending any audio (close code 1006).")
            if what == "offline":
                raise OSError("Name or service not known")
            if what == "slow":
                await asyncio.sleep(60)
            with open(part, "wb") as fh:
                fh.write(what.encode())
    sys.modules["edge_tts"] = types.SimpleNamespace(Communicate=Talk)
    return asked


def one_line(*plan, voice="en-US-AndrewNeural"):
    v = sc.Voice(sc.load_config(), enabled=False, log=lambda m: None)
    asked, t0 = service(plan), time.monotonic()
    try:
        path = v._synth("Box this lap.", voice)
        got = open(path, "rb").read() == b"ok" and not [f for f in os.listdir(os.path.dirname(path)) if ".part" in f]
    except Exception as e:
        got = type(e).__name__
    return got, asked, time.monotonic() - t0


A = "en-US-AndrewNeural"
check(one_line("drop", "drop", "ok")[:2] == (True, [A] * 3), "a line Microsoft drops is asked for again, in the same voice")
got, asked, took = one_line("slow", "ok")
check(got is True and asked == [A] * 2 and took < 4, f"...and so is a slow one, without waiting for it ({took:.1f} s)")
check(one_line(*["drop"] * 9)[:2] == ("ConnectionClosedBeforeAudio", [A] * 5), "...and it's never handed to another voice")
check(one_line("offline")[:2] == ("OSError", [A]), "no internet: it isn't asked again and again")

for bad_voice in ("google:en-GB", "kokoro:bf_emma", A):
    v = sc.Voice(sc.load_config(), enabled=False, log=lambda m: None)
    said, tried = [], []

    def no(text, vid, *a, tried=tried):
        tried.append(vid)
        raise RuntimeError("away")
    v._synth_edge = v._synth_google = v._synth_kokoro = no
    v.enabled = v._mixer = True
    v._sapi = types.SimpleNamespace(Speak=lambda t, f: said.append(t), WaitUntilDone=lambda ms: True)
    kept_pg, sys.modules["pygame"] = sys.modules.get("pygame"), types.SimpleNamespace(mixer=None)
    v._speak("Box this lap.", bad_voice)
    if kept_pg is None:
        del sys.modules["pygame"]
    else:
        sys.modules["pygame"] = kept_pg
    check(not said and len(tried) == 1, f"{bad_voice} is away: neither the Windows voice nor another one speaks ({tried}, {said})")
if real_edge is None:
    sys.modules.pop("edge_tts", None)
else:
    sys.modules["edge_tts"] = real_edge
done()
