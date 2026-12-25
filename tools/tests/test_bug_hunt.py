"""Regression checks for the bugs found in the whole-app bug hunt: setup items read the wrong way, voice
commands firing on ordinary sentences, fuel calls from a stale plan, settings lost to a locked or odd config
file, a lagging last-lap time, and a few more. No game, network or audio needed."""
import builtins
import json
import os
import tempfile
import threading

from _common import check, done, load

sc = load()
P = sc.SetupApplier.parse_item

# --- setup sheet items ---------------------------------------------------------------------------------------
d = P("Brakes", "Brake bias", "0.8 % forward (the rears are locking)")
check(d["key"] == "brake_bias_pct" and d["val"] == 0.8, "bias 'forward (the rears are locking)' moves forward")
check(P("Brakes", "Brake bias", "0.8 % rearward (the fronts are locking)")["val"] == -0.8, "bias rearward stays rearward")
check(P("Brakes", "Brake bias", "Move 1% to the rear")["val"] == -1.0, "bias 'to the rear' moves rearward")
d = P("Strategy", "Plan", "One-stop, about 150 litres for the race")
check(d["key"] == "pit_stops" and d["val"] == 1, "a one-stop plan is a pit-stop count, not 150 litres of fuel")
d = P("Strategy", "Plan", "No refuelling: lift and coast to make the distance")
check(d["key"] == "pit_stops" and d["val"] == 0, "'No refuelling' doesn't set a fuel load")
d = P("Tyres", "Cold pressures", "26.5-27.5 psi")
check(d["op"] == "set" and d["val"] == 27.0, "a pressure range is its middle, not minus 27.5")
check(P("Tyres", "Front pressures", "+0.3 psi") == {"key": "press_front", "op": "delta", "val": 0.3, "badge": "+0.3 PSI ✓"},
      "a signed pressure change still works")
check(P("Tyres", "Hot pressures", "27.0 to 27.4 psi on slicks")["key"] == "custom", "a hot pressure target isn't set as the cold pressure")
check(P("Aero", "Rear wing", "Add 1-2 clicks")["val"] == 1, "'1-2 clicks' of wing adds, never removes")
check(P("Aero", "Rear wing", "Trim 2 clicks")["val"] == -2, "trimming wing still removes")
check(P("Other", "Driving", "Switch to a later apex in turn 3")["key"] == "custom", "'switch' isn't traction control")
check(P("Electronics", "TC", "-1 click") == {"key": "tc", "op": "delta", "val": -1, "badge": "TC -1 ✓"}, "TC rows still work")
check(P("Suspension", "Bump stop rate", "+2 clicks")["key"] == "custom", "a bump stop isn't a pit stop or a damper")
check(P("Fuel", "Fuel load", "Fuel for 22 laps plus 1 formation lap")["key"] == "custom", "'fuel for 22 laps' isn't 22 litres")
check(P("Fuel", "Fuel load", "60 litres for 22 laps")["val"] == 60.0, "litres with a lap count still sets the litres")

# --- AC live sync: a refused revert, and an item that was already set ------------------------------------------
car = {7: 3.0, 1: 60.0}
in_pits = [True]


def fake_send(cmds, timeout=1.5):
    out = []
    for kind, op, val in cmds:
        before = car[kind]
        if not in_pits[0]:
            out.append((kind, 4, before, before))
            continue
        after = val if op == 2 else before + val
        car[kind] = after
        out.append((kind, 3 if after == before else 1, before, after))
    return {"flags": 2 if in_pits[0] else 0, "results": out}


real_send, sc.CSPSetupLink.send = sc.CSPSetupLink.send, staticmethod(fake_send)
sheet = {"items": [("Aero", "Rear wing", "+2 clicks")]}
sc.SetupApplier._live_sync(sheet, {0}, log=None)
in_pits[0] = False
r = sc.SetupApplier._live_sync(sheet, set(), log=None)
check(car[7] == 5.0 and r.get("reticked") == {0} and 0 in sheet["live"], "a revert the game refuses stays ticked")
in_pits[0] = True
sc.SetupApplier._live_sync(sheet, {0}, log=None)
check(car[7] == 5.0, "...so ticking it again doesn't add the change twice")
sheet = {"items": [("Fuel", "Fuel load", "60 litres")]}
sc.SetupApplier._live_sync(sheet, {0}, log=None)
sc.SetupApplier._live_sync(sheet, set(), log=None)
car[1] = 30.0
sc.SetupApplier._live_sync(sheet, {0}, log=None)
check(car[1] == 60.0, "an 'already set' item is sent again after the driver changed the car")
sc.CSPSetupLink.send = real_send

# --- voice commands ------------------------------------------------------------------------------------------


class Stub:
    history, last_setup_sheet, last_frame, crew, last_setup_briefing, best_time, last_text = [], None, None, None, None, None, ""

    def post(self, **k):
        pass


conv = sc.Conversation.__new__(sc.Conversation)
conv.cfg = {"talk_level": 0, "coach_personality": "apex", "brake_callouts": "all", "driver_name": ""}
conv.coach, conv.overlay, conv.voice, conv.log = Stub(), Stub(), Stub(), print


def local(t):
    try:
        return conv.local(t)
    except AttributeError:          # went past the instant commands into parts the stub doesn't have
        return None


check(local("am i back on pace") is None and conv.cfg["talk_level"] == 0, "'am I back on pace' doesn't unmute")
check(local("coach back on") == "Copy, normal coaching." and conv.cfg["talk_level"] == 1, "'coach back on' unmutes")
check(local("i keep missing the brake markers") is None and conv.cfg["brake_callouts"] == "all",
      "mentioning brake markers doesn't change the tones")
check(local("braking tones on") and conv.cfg["brake_callouts"] == "focus", "'braking tones on' still works")
check(local("how does it feel coach") is None and conv.cfg["coach_personality"] == "apex", "a question doesn't switch the coach")
check(not sc.Conversation._RE_SETUP_APPLY.search("apply the setup") is None
      and sc.Conversation._RE_NEGATED.search("don't apply the setup yet")
      and sc.Conversation._RE_QUESTION.search("should i load the race setup"), "negations and questions don't apply the setup")
check("thanks" in sc.HALLUCINATIONS and "okay" in sc.HALLUCINATIONS, "'Thanks.' and 'Okay.' from silence are ignored")

# --- settings file ---------------------------------------------------------------------------------------------
os.makedirs(sc.APP_DIR, exist_ok=True)
with open(sc.CONFIG_PATH, "w", encoding="utf-8-sig") as fh:
    json.dump({"driver_name": "Jo", "ai_tasks": {"chat": ["openai"], "banter": "deepseek"}}, fh)
cfg = sc.load_config()
check(cfg["driver_name"] == "Jo" and cfg["ai_tasks"] == {"banter": "deepseek"},
      "a settings file with a BOM and a damaged ai_tasks entry loads")
real_open, locked = builtins.open, [True]


def lock_open(path, *a, **k):
    mode = a[0] if a else k.get("mode", "r")
    if locked[0] and os.path.abspath(str(path)) == os.path.abspath(sc.CONFIG_PATH) and "w" not in mode:
        raise PermissionError(13, "locked")
    return real_open(path, *a, **k)


builtins.open, real_sleep, sc.time.sleep = lock_open, sc.time.sleep, (lambda s: None)
try:
    blank = sc.load_config()
    sc.real_save_config(blank)
    with real_open(sc.CONFIG_PATH, encoding="utf-8-sig") as fh:
        kept = json.load(fh)["driver_name"]
    check(blank["driver_name"] == "" and kept == "Jo", "a locked settings file isn't overwritten with defaults")
    locked[0] = False
    sc.real_save_config(blank)
    copies = [f for f in os.listdir(sc.APP_DIR) if ".unread-" in f]
    check(len(copies) == 1, "...and a copy is kept before the first save once the lock is gone")
finally:
    builtins.open, sc.time.sleep = real_open, real_sleep
for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)
check(sc.ai_any_key({"ai_provider": "openai", "ai_fallback": False, "ai_tasks": {"banter": "deepseek"}, "deepseek_api_key": "k"}),
      "a job's own provider key counts with fallback off")

# --- starter-lap car classes -------------------------------------------------------------------------------------
check(sc.car_class("AC", "mclaren_mp412c_gt3") == "gt3" and sc.car_class("AMS2", "McLaren F1 GTR") == "gt3",
      "McLaren MP4-12C GT3 and F1 GTR aren't Formula 1 cars")
check(sc.car_class("AC", "ks_ferrari_sf70h") == "f1" and sc.car_class("ACC", "Porsche 991 II GT3 Cup") == "cup",
      "F1 and Cup cars keep their class")
check(sc.car_class("iRacing", "Porsche 919 Hybrid") == "proto" and sc.car_class("iRacing", "Dallara P217") == "proto",
      "the 919 and P217 are prototypes")

# --- iRacing field size, AMS2 time left --------------------------------------------------------------------------
YAML = """---
SessionInfo:
 Sessions:
 - SessionNum: 0
   SessionType: Practice
   ResultsFastestLap:
   - CarIdx: 255
     FastestLap: 0
 - SessionNum: 1
   SessionType: Race
   ResultsFastestLap:
   - CarIdx: 255
     FastestLap: 0
DriverInfo:
 DriverCarIdx: 1
 Drivers:
 - CarIdx: 0
   UserName: Pace Car
   CarScreenName: Pace
   CarIsPaceCar: 1
   IsSpectator: 0
 - CarIdx: 1
   UserName: Me
   CarScreenName: GT3 A
   CarIsPaceCar: 0
   IsSpectator: 0
 - CarIdx: 2
   UserName: Them
   CarScreenName: GT3 B
   CarIsPaceCar: 0
   IsSpectator: 0
"""
info = sc._ir_session_info(YAML)
check(info["cars"] == 2 and sorted(info["drivers"]) == [0, 1, 2], "iRacing counts drivers, not fastest-lap entries")
ams = sc.AMS2Reader.__new__(sc.AMS2Reader)
ams._tl = ams._tl_scale = None
ams._time_left(1_200_000.0, 1, 0.0)
ams._time_left(1_199_000.0, 1, 1.0)
ams._time_left(1_198_500.0, 1, 601.5)           # a long pause
check(ams._tl_scale is None, "AMS2: a pause doesn't fix the time-left unit")
for i in range(1, 6):
    left = ams._time_left(1_198_500.0 - i * 1000.0, 1, 601.5 + i)
check(ams._tl_scale == 0.001 and abs(left - 1193.5) < 0.01, "AMS2: milliseconds are recognised after the pause")

# --- strategist and engineer fuel calls --------------------------------------------------------------------------


class V:
    def __init__(self):
        self.on_straight, self.out = threading.Event(), []
        self.on_straight.set()

    def say(self, text, now, pri, voice=None, who=None):
        self.out.append((who, pri, text))

    def idle(self, now):
        return True

    def prefetch(self, *a, **k):
        pass


def race(use, **over):
    c = dict(sc.DEFAULT_CONFIG)
    c.update(crew_chatter="off", briefing_mode="off", **over)
    v = V()
    crew = sc.Crew(c, v, sc.NullOverlay(), log=lambda *a: None)
    crew._first_session_today = lambda f: False
    now, fuel = 0.0, 27.0
    for lap in range(10):
        per = use(lap)
        for s in range(100):
            f = sc.Frame("ACC", "spa", "gt3", lap, s / 100.0, 150.0, 1, 0, 0, 4, 7000, float(s), 100.0 if lap else 0.0,
                         False, False, fuel=fuel - per * s / 100.0, session="race", position=5, cars=20,
                         race_laps=10, fuel_cap=60.0)
            crew.update(f, now)
            now += 1.0
        fuel -= per
    return [t for _w, _p, t in v.out]


said = race(lambda lap: 3.0 if lap == 0 else 2.4)
check(any("one stop" in t for t in said) and not any("Box this lap" in t for t in said),
      "an early one-stop call isn't followed by 'Box this lap' once the fuel reaches the flag")
said = race(lambda lap: 2.5, strategist_on=False)
check(not any("laps of fuel" in t or "three more laps" in t or "run dry" in t for t in said),
      "no practice-style fuel warnings in a race the fuel finishes")

# --- coach: lagging last-lap time, drill into a race ---------------------------------------------------------------


class Sim(sc.SimReader):
    session = "practice"

    def read(self):
        fr = super().read()
        if fr is not None and self.session != "race":
            fr.session, fr.race_laps, fr.race_over, fr.position = self.session, 0, False, 0
        return fr


def coach():
    c = sc.load_config()
    c["shared_refs"] = c["starter_laps"] = False
    voice = sc.Voice(c, enabled=False)
    voice.idle = lambda now, v=voice: now >= v.busy_until
    return sc.Coach(c, voice, sc.NullOverlay(), tempfile.mkdtemp(), log=lambda m: None)


c, s, now = coach(), Sim(laps=50), 0.0
true, shown, lag, seen = [], 0.0, 0, 0
while s.done < 5:
    f = s.read()
    now += 1 / sc.LOOP_HZ
    if f.laps_done != seen:
        true.append(f.last_time)
        seen, lag = f.laps_done, 40
    if lag > 0:
        lag, f.last_time = lag - 1, shown
    else:
        shown = f.last_time
    c.update(f, now)
got = [h["time"] for h in c.history]
check(len(got) == len(true) and all(abs(a - b) < 0.1 for a, b in zip(got, true)),
      f"a last-lap time that updates late isn't recorded a lap behind ({[round(x, 2) for x in got]})")

c, s, now = coach(), Sim(laps=50), 0.0
started = False
while s.done < 5:
    f = s.read()
    now += 1 / sc.LOOP_HZ
    if s.done == 2 and not started:
        started = True
        c.start_drill(2, laps=5)
    if s.done >= 3:
        s.session = "race"
    if f.session == "race":
        f.race_over, f.race_laps = False, 40
    c.update(f, now)
check(started and c.drill is None and c.session == "race", "a practice drill ends when the race starts")

# --- report: analysis for a session that has ended --------------------------------------------------------------
path = os.path.join(tempfile.mkdtemp(), "r.html")
with open(path, "w", encoding="utf-8") as fh:
    fh.write(f"<p>focus</p>{sc._AI_MARK[0]}{sc._AI_MARK[1]}<p>rest</p>")
ok = sc.add_analysis_to_report(path, {"headline": "Tidy session.", "strengths": ["Smooth"], "time_loss": [], "plan": ["Brake later"]})
with open(path, encoding="utf-8") as fh:
    page = fh.read()
check(ok and "Tidy session." in page and page.endswith("<p>rest</p>"), "the analysis can be added to a finished session's report")

# --- round two: saved laps and history files -------------------------------------------------------------------
import glob  # noqa: E402
import time  # noqa: E402


def lap_file(key, best):
    n = 200
    ref = {"t": [best * i / n for i in range(n + 1)], "v": [150.0] * (n + 1), "thr": [1.0] * (n + 1),
           "brk": [0.0] * (n + 1), "gear": [4] * (n + 1), "steer": [0.0] * (n + 1)}
    return {"key": list(key), "ref": ref, "best_time": best, "corners": [], "best_corner": {}, "source": "own"}


def frame(g, t, c, **k):
    return sc.Frame(g, t, c, 0, 0.01, 150.0, 1, 0, 0, 4, 7000, 1.0, 0.0, False, False, **k)


KA, KB = ("Assetto Corsa", "鈴鹿サーキット", "mazda_mx5"), ("Assetto Corsa", "筑波", "mazda_mx5")
c = coach()
os.makedirs(c.store_dir, exist_ok=True)
c.key = KA
path = c._path()
c.key = KB
same = c._path() == path
with open(path, "w", encoding="utf-8") as fh:
    json.dump(lap_file(KA, 95.0), fh)
loaded = c.load()
own = c._path()
check(same and not loaded and c.ref is None and own != path,
      "a second track whose name comes out as the same file name gets its own file")
d = lap_file(KB, 99.0)
c.ref, c.best_time, c.corners, c.best_corner, c.ref_source = d["ref"], 99.0, [], {}, "own"
c.save()
time.sleep(1.0)
with open(path, encoding="utf-8") as fh:
    first = json.load(fh)
with open(own, encoding="utf-8") as fh:
    second = json.load(fh)
check(first["best_time"] == 95.0 and second["key"] == list(KB) and c._path() == own,
      "...and both tracks keep their own saved lap")
c2 = coach()
c2.store_dir, c2.key = c.store_dir, KA
check(c2._path() == path, "...while the first track still uses the plain file name")

c = coach()
c.key = ("ACC", "spa", "gt3")
os.makedirs(c.store_dir, exist_ok=True)
with open(c._sessions_path(), "w", encoding="utf-8") as fh:
    json.dump([{}, {"date": "2026-11-01", "best": None, "laps": 4}, {"best": 138.2, "laps": "x"},
               {"date": "d", "best": 137.0, "laps": 3, "goals": [{"ci": 0, "apex": 10, "avg": 0.3}]}], fh)
past = c.past_sessions()
check([x["best"] for x in past] == [138.2, 137.0] and past[0]["date"] == "" and past[0]["laps"] == 0,
      "damaged session-history entries are skipped")
check(sc.carry_goals(past, [(0, 10, 20)]) == [], "a goal without its loss isn't carried")
real_open2 = builtins.open


def locked2(pth, *a, **k):
    if os.path.abspath(str(pth)) == os.path.abspath(c._sessions_path()):
        raise PermissionError(13, "locked")
    return real_open2(pth, *a, **k)


builtins.open = locked2
try:
    empty = c.past_sessions()
finally:
    builtins.open = real_open2
check(empty == [] and c._sess_unread == c._sessions_path(), "a locked history file is remembered as unreadable, not empty")

# --- round two: telemetry -----------------------------------------------------------------------------------------
crew = sc.Crew(dict(sc.DEFAULT_CONFIG), V(), sc.NullOverlay(), log=lambda *a: None)
f = frame("LMU", "spa", "gt3")
f.tyre_wear, f.tyre_wear_frac = [0.45] * 4, True
first = crew._wear_pct(f)
f.tyre_wear = [1.0] * 4
check(abs(first[0] - 55.0) < 1e-6 and crew._wear_pct(f) == [0.0] * 4, "worn tyres at the start don't flip the wear reading")

# --- fixes to the fixes ---------------------------------------------------------------------------------------------
d = P("Tyres", "Starting pressures", "+0.5 psi, for 27.0 to 27.5 psi hot by lap two")
check(d["key"] == "press_all" and d["op"] == "delta" and d["val"] == 0.5, "'+0.5 psi, for 27.0 to 27.5 psi hot' is still +0.5")
check(P("Tyres", "Front pressures", "+0.3 psi front, 26.5-27.0 psi target")["op"] == "delta", "a change beside a range is the change")
d = P("Strategy", "Fuel load", "62 litres")
check(d["key"] == "fuel_load" and d["val"] == 62.0, "a Strategy row for the fuel load still sets fuel")
conv.cfg["talk_level"] = 0
check(local("back on") == "Copy, normal coaching.", "'back on' alone unmutes")
conv.cfg["brake_callouts"] = "off"
check(local("coach, braking tones") and conv.cfg["brake_callouts"] == "focus", "'coach, braking tones' turns them on")
conv.cfg["brake_callouts"] = "off"
check(local("i need the braking tones") and conv.cfg["brake_callouts"] == "focus", "'i need the braking tones' turns them on")

# --- round three ----------------------------------------------------------------------------------------------------
conv.cfg["brake_callouts"] = "off"
check(local("i need better brake markers") is None and conv.cfg["brake_callouts"] == "off",
      "'i need better brake markers' doesn't switch the tones on")
c = coach()
c.key = ("ACC", "Spa", "Porsche")
os.makedirs(c.store_dir, exist_ok=True)
with open(c._path(), "w", encoding="utf-8") as fh:
    json.dump(lap_file(("acc", "spa", "porsche"), 95.0), fh)
c.load()
check(c._ref_keep is None, "a saved lap whose name differs only in capitals isn't taken for another car's")

# --- rFactor 2 / LMU: local yellow in the driver's own sector ------------------------------------------------------
rd = sc.LMUReader.__new__(sc.LMUReader)
tel = bytearray(4096)
for w in range(4):
    tel[848 + w * 260 + 179] = 33


def rf2_flag(m_sector, flags, phase=5):
    info, veh = bytearray(1024), bytearray(1024)
    info[108] = phase
    info[110:113] = bytes(flags)                # yellow in sector 1, 2, 3
    veh[102] = m_sector                         # the game counts 0 = sector 3, 1 = sector 1, 2 = sector 2
    return rd._vehicle_frame("LMU", info, veh, tel, False).flag


check(rf2_flag(1, [1, 0, 0]) == "yellow" and rf2_flag(2, [0, 1, 0]) == "yellow" and rf2_flag(0, [0, 0, 1]) == "yellow",
      "LMU / rFactor 2: a local yellow in the driver's sector is a yellow")
check(rf2_flag(1, [0, 1, 1]) is None and rf2_flag(0, [1, 1, 0]) is None, "...and one in another sector isn't")
check(rf2_flag(1, [1, 0, 0], phase=8) is None, "...nor is a leftover flag once the session isn't green")

# --- round four --------------------------------------------------------------------------------------------------------
def item(area, setting, change):
    r = sc.SetupApplier.parse_item(area, setting, change)
    return r["key"], r["op"], r["val"]


for row, want in (
        (("Suspension", "Rear ARB", "+1 click"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear ARB", "Soften 1 click"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear dampers", "-2 clicks"), ("dampers_rear", "delta", -2)),
        (("Suspension", "Rear ride height", "Lower 2 mm"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Ride height", "+2 mm"), ("rake_mm", "delta", 2.0)),
        (("Aero", "Rear ride height", "-2 mm"), ("rake_mm", "delta", -2.0)),
        (("Electronics", "TC", "Drop 1 click"), ("tc", "delta", -1)),
        (("Electronics", "ABS", "1 click less"), ("abs", "delta", -1)),
        (("Electronics", "TC", "+1 click"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Reduce 2 clicks"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "2 clicks off"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "+2 clicks"), ("rear_wing", "delta", 2)),
        (("Tyres", "Pressures", "1 psi lower"), ("press_all", "delta", -1.0)),
        (("Tyres", "Pressures", "Reduce by 0.5 psi"), ("press_all", "delta", -0.5)),
        (("Tyres", "Pressures", "27.5 psi"), ("press_all", "set", 27.5)),
        (("Fuel", "Fuel load", "Add 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "+5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "3 litres less"), ("fuel_load", "delta", -3.0)),
        (("Fuel", "Fuel load", "45 litres"), ("fuel_load", "set", 45.0)),
        (("Electronics", "ABS", "+2 for the wet"), ("abs", "delta", 2)),
        (("Suspension", "Anti-roll bars", "Soften both for the wet"), ("arb_both", "delta", -1)),
        (("Tyres", "Compound", "Slicks (wets if heavy rain is close)"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Wets"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Tyres", "Pressures", "Lower slightly"), ("Brakes", "Brake pressure", "95%"), ("Fuel", "Fuel load", "Full tank"),
            ("Other", "Driving", "Brake earlier into turn 1"), ("Suspension", "Camber", "-3.2 front"),
            ("Suspension", "Front springs", "1 click softer"), ("Electronics", "Engine map", "Map 2"),
            ("Electronics", "Engine brake", "Level 4"), ("Brakes", "Brake pads", "Compound 2"),
            ("Aero", "Front splitter", "-1 click")):
    check(item(*row)[0] == "custom", f"setup item {row} is a note, not a change to another setting (got {item(*row)})")

check(sc.tidy_speech("radio check. radio check.").lower().count("radio check") == 1, "a sentence heard twice is kept once")
check(sc.car_class("AC", "mclaren_mp412c") != "f1" and sc.car_class("AC", "McLaren MP4-12C") != "f1"
      and sc.car_class("AC", "McLaren MP4/4") == "f1", "the McLaren 12C road car isn't a Formula 1 car; the MP4/4 is")
check(sc.known_class("AC", "Dodge Challenger SRT") != "cup" and sc.known_class("AC", "Ferrari 488 Challenge Evo") == "cup",
      "a Challenger isn't a Challenge cup car")
check(sc.class_gap("AMS2", "McLaren 720S GT3", "Ligier JS P4")[0] is None and sc.class_gap("AMS2", "McLaren 720S GT3", "Radical SR3")[0] is None,
      "small prototypes aren't called a faster class")

# round five: the reason for a change never decides its direction, and a total is never read as a change
for row, want in (
        (("Aero", "Rear wing", "Add 1 click (reduce high-speed oversteer)"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "Increase by 1 click to reduce oversteer"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "1 click more for stability when you lift off"), ("rear_wing", "delta", 1)),
        (("Electronics", "TC", "Raise 2 clicks, less wheelspin"), ("tc", "delta", 2)),
        (("Electronics", "ABS", "Up 1 click to reduce lock-ups"), ("abs", "delta", 1)),
        (("Suspension", "Rear ride height", "Raise 3 mm so it doesn't bottom down the hill"), ("rake_mm", "delta", 3.0)),
        (("Suspension", "Ride height", "2 mm higher at the rear (less understeer)"), ("rake_mm", "delta", 2.0)),
        (("Fuel", "Fuel load", "No-stop - 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "60 - 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "62 litres (extra 4 litres for the formation lap)"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "62 litres, 2 litres more than last race"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "More fuel: 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "45 litres (less weight than a full 60 litres)"), ("fuel_load", "set", 45.0)),
        (("Fuel", "Fuel load", "\u22125 litres"), ("fuel_load", "delta", -5.0)),
        (("Tyres", "Front pressures", "26 psi up front"), ("press_front", "set", 26.0)),
        (("Tyres", "Pressures", "27 psi (1 psi lower than usual)"), ("press_all", "set", 27.0)),
        (("Tyres", "Starting pressures", "Raise starting pressures 1.0 PSI"), ("press_all", "delta", 1.0)),
        (("Tyres", "Rear pressures", "Drop rear cold pressures 0.4 PSI"), ("press_rear", "delta", -0.4)),
        (("Brakes", "Brake bias", "Reduce 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "+0.5%"), ("brake_bias_pct", "delta", 0.5)),
        (("Brakes", "Front brakes", "1 % forward, the fronts run cool temps"), ("brake_bias_pct", "delta", 1.0)),
        (("Other", "Rubber", "Full wet"), ("tyre_compound", "set", "wet")),
        (("From the radio", "", "Bolt on the wet compound"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Other", "Tyre wear", "Expect high rear wear, look after them"), ("Other", "Tyre temps", "Keep the fronts under 90 C"),
            ("Tyres", "Tyre set", "New set")):
    check(item(*row)[0] == "custom", f"setup item {row} is a note, not a tyre change (got {item(*row)})")

check(sc.class_gap("RaceRoom", "BMW Alpina B6 GT3", "Radical SR9 AER")[0] == -1
      and sc.class_gap("RaceRoom", "BMW Alpina B6 GT3", "Radical SR3")[0] is None,
      "the Radical SR9 is a Le Mans prototype; the SR3 isn't ranked")

# round six: the reason after the instruction never decides, and nothing is moved that wasn't asked for
for row, want in (
        (("Electronics", "TC", "1 click to reduce wheelspin"), ("tc", "delta", 1)),
        (("Electronics", "ABS", "1 click, less front locking"), ("abs", "delta", 1)),
        (("Aero", "Rear wing", "2 clicks to reduce oversteer"), ("rear_wing", "delta", 2)),
        (("Aero", "Rear wing", "More top speed: drop 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Pick up top speed with 1 click less"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rear ride height", "2 mm to reduce understeer"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Front ARB", "Raise 1 click"), ("arb_front", "delta", 1)),
        (("Suspension", "Front ARB", "1 click softer for the wet"), ("arb_front", "delta", -1)),
        (("Suspension", "Front bump", "Reduce 2 clicks"), ("dampers_front", "delta", -2)),
        (("Suspension", "Rear rebound", "Down 1 click"), ("dampers_rear", "delta", -1)),
        (("Brakes", "Brake bias", "0.8 % forward, the rears are locking"), ("brake_bias_pct", "delta", 0.8)),
        (("Brakes", "Brake bias", "1 % forward to stop the rears locking"), ("brake_bias_pct", "delta", 1.0)),
        (("Brakes", "Brake bias", "+0.5 % (rears locking)"), ("brake_bias_pct", "delta", 0.5)),
        (("Brakes", "Brake bias", "-1 % (more front rotation)"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Move back 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "1 % to the rear"), ("brake_bias_pct", "delta", -1.0)),
        (("Fuel", "Fuel load", "Reduce by 5 litres"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "Take 5 litres out"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "5 more litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "An extra 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "Top up 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "Add 5 litres to make 62 litres"), ("fuel_load", "set", 62.0)),
        (("Tyres", "Pressures", "1-2 psi lower"), ("press_all", "delta", -1.0)),
        (("Tyres", "Pressures", "Up 1 to 2 psi"), ("press_all", "delta", 1.0)),
        (("Tyres", "Rear pressures", "Reduce by 1 psi, the rears are running hot"), ("press_rear", "delta", -1.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Suspension", "Front ride height", "Lower 2 mm"), ("From the radio", "", "Drop the front ride height 2 mm"),
            ("Suspension", "Rear ride height", "68 mm"),
            ("Fuel", "Pit stop", "+30 litres at lap 15"), ("Strategy", "Fuel", "Add 30 litres at the stop")):
    check(item(*row)[0] == "custom", f"setup item {row} is a note (got {item(*row)})")

for row, want in (
        (("From the radio", "", "Go up on top speed by trimming the rear wing 1 click"), ("rear_wing", "delta", -1)),
        (("Other", "Tyres", "Wet weather tyres"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Set", "Fresh softs"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Cold pressures", "26.5"), ("press_all", "set", 26.5)),
        (("Fuel", "Starting fuel", "Add 62 litres"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

check(item("Other", "Driving", "Stay on the inters until the line is dry")[0] == "custom", "driving advice isn't a tyre choice")
check(item("Tyres", "Pressures", "Take 1 psi out") == ("press_all", "delta", -1.0) and item("Tyres", "Pressures", "-0.5") == ("press_all", "delta", -0.5)
      and item("Tyres", "Pressures", "Up 0.5") == ("press_all", "delta", 0.5), "short pressure changes are changes")

# round seven: the instruction can come after a run-up, and a heading can carry the direction
for row, want in (
        (("From the radio", "", "I want you to drop the rear wing two clicks"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "On a dry track, drop 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Less rear wing: 2 clicks"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "For more top speed, take 1 click off"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "At Monza, drop 2 clicks"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "Up to you"), ("rear_wing", "delta", 0)),
        (("From the radio", "", "We need to move the brake bias one percent rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "On entry, 1 % rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Rearward: 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Shift 1 % to rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("Electronics", "TC", "Lower: 2 clicks"), ("tc", "delta", -2)),
        (("Electronics", "TC", "Turn down 1"), ("tc", "delta", -1)),
        (("Electronics", "TC", "Raise 1 level"), ("tc", "delta", 1)),
        (("Tyres", "Hot pressures", "Running hot, drop 1 psi"), ("press_all", "delta", -1.0)),
        (("Fuel", "Fuel load", "62 litres, no refuelling"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "62 litres, no pit stop needed"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "40 litres, add 30 at the stop"), ("fuel_load", "set", 40.0)),
        (("From the radio", "", "Fill 62 litres with no refuelling"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
check(item("Suspension", "Rear ride height", "Raise to 72 mm")[0] == "custom" and item("Electronics", "TC", "Level 5") == ("tc", "set", 5),
      "a value to set isn't an amount to add")

check(item("Other", "Start", "Full wets") == ("tyre_compound", "set", "wet") and item("Other", "Conditions", "Track is wet in sector 2")[0] == "custom"
      and item("Other", "Lines", "Use the wet line")[0] == "custom", "a tyre choice under any heading; conditions and lines are notes")

# round eight: numbers in the reason (turns, laps, times) aren't the amount, and a row is about what it says it is
for row, want in (
        (("Aero", "Rear wing", "Slow in sector 3, drop 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "On a 20 lap race, lower 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "You lose 0.3 s on the straight, so 1 click less"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "Fronts locking into turn 1, 0.8 % rearward"), ("brake_bias_pct", "delta", -0.8)),
        (("Brakes", "Brake bias", "Rears locked 3 times \u2014 0.5 % forward"), ("brake_bias_pct", "delta", 0.5)),
        (("Electronics", "ABS", "No lock-ups in 10 laps, lower 1 click"), ("abs", "delta", -1)),
        (("Electronics", "TC", "Wheelspin out of turn 2, up 1 click"), ("tc", "delta", 1)),
        (("Suspension", "Rear ARB", "Understeer in turn 3, up 1 click"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear dampers", "Hopping over the turn 2 kerb, down 2 clicks"), ("dampers_rear", "delta", -2)),
        (("Suspension", "Rear ride height", "Bottoming at T6 - lower 2 mm"), ("rake_mm", "delta", -2.0)),
        (("Differential", "Preload", "For turn 3, drop 1 click"), ("diff_preload", "delta", -1)),
        (("Tyres", "Pressures", "Too hot after 5 laps - drop 0.5 psi"), ("press_all", "delta", -0.5)),
        (("Aero", "Rear wing", "-1 click (helps fuel use)"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "0.5 % rearward as the fuel burns off"), ("brake_bias_pct", "delta", -0.5)),
        (("Electronics", "TC", "+1 click with a heavy fuel load"), ("tc", "delta", 1)),
        (("Fuel", "Starting fuel", "62 litres (2.9 litres per lap)"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "58 litres, 2.9 per lap over 20 laps"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Fuel per lap", "2.9 litres"), ("fuel_per_lap", "set", 2.9)),
        (("Suspension", "Rear anti-roll bar", "+2"), ("arb_rear", "delta", 2)),
        (("Suspension", "Front dampers", "-2"), ("dampers_front", "delta", -2)),
        (("Tyres", "Compound", "Hard, the mediums grain after 8 laps"), ("tyre_compound", "set", "hard")),
        (("Tyres", "Compound", "Wets, then slicks when it dries"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Soft, not the hard"), ("tyre_compound", "set", "slick")),
        (("Electronics", "TC", "+1"), ("tc", "delta", 1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Differential", "Preload", "80 Nm"), ("Differential", "Preload", "Reduce to 50 Nm")):
    check(item(*row)[0] == "custom", f"setup item {row} is a value to set: a note (got {item(*row)})")

check(item("Electronics", "Traction control", "Level 5 (down from 7)") == ("tc", "set", 5)
      and item("Aero", "Rear wing", "+1 click (was 2 clicks lower at Monza)") == ("rear_wing", "delta", 1),
      "what's in brackets is never the instruction")

# round nine
for row, want in (
        (("Differential", "Preload", "Lower (2 clicks)"), ("diff_preload", "delta", -2)),
        (("Electronics", "TC", "Down (2 clicks)"), ("tc", "delta", -2)),
        (("Suspension", "Rear anti-roll bar", "Softer, worth 2 % more traction"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "Up 1 to save 2 % rear wear"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Lower to gain 5 kph"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Less wing, 2 clicks"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "Monza has 4 long straights, so drop 2 clicks"), ("rear_wing", "delta", -2)),
        (("From the radio", "", "It's a 20 lap race so drop the rear wing one click"), ("rear_wing", "delta", -1)),
        (("From the radio", "", "You've got wheelspin out of turn two so bump TC up one click"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "No change \u2014 top speed matters more"), ("rear_wing", "delta", 0)),
        (("Aero", "Rear wing", "-2"), ("rear_wing", "delta", -2)),
        (("Brakes", "Brake bias", "Rearward, 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Rearward, the fronts lock at 2 % slip"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake ducts", "+1"), ("brake_ducts", "delta", 1)),
        (("Aero", "Rear wing", "-1 click to save 2 litres"), ("rear_wing", "delta", -1)),
        (("Tyres", "Starting pressures", "-0.3 psi (62 litres of fuel adds heat)"), ("press_all", "delta", -0.3)),
        (("Fuel", "Consumption", "2.9 L/lap"), ("fuel_per_lap", "set", 2.9)),
        (("Fuel", "Burn rate", "2.9 litres a lap"), ("fuel_per_lap", "set", 2.9)),
        (("Fuel", "Fuel load", "-5"), ("fuel_load", "delta", -5.0)),
        (("Differential", "Preload", "+10 Nm"), ("diff_preload", "delta", 1)),
        (("Differential", "Preload", "10 Nm lower"), ("diff_preload", "delta", -1)),
        (("Suspension", "Rear ride height", "-2"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Rear ride height", "Raise for the 30 mm kerbs"), ("rake_mm", "delta", 1.0)),
        (("Tyres", "Compound", "Wets if it rains, otherwise slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "No wets, stay on slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Wets instead of slicks"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Hard because the medium grains"), ("tyre_compound", "set", "hard")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Brakes", "Brake bias", "No change"), ("Suspension", "Rear anti-roll bar", "Baseline"), ("Suspension", "Rear dampers", "No change"),
            ("Suspension", "Rake", "No change"), ("Electronics", "TC", "No change"), ("Suspension", "Rear anti-roll bar", "5"),
            ("Differential", "Power lock", "+5 %"),
            ("Electronics", "Engine map", "Lean (saves 0.2 litres a lap)")):
    check(item(*row)[0] == "custom", f"setup item {row} changes nothing on the car (got {item(*row)})")

for row, want in (
        (("Brakes", "Brake bias", "Reduce front bias 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Take 1 % off the front"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "1 % to the rear"), ("brake_bias_pct", "delta", -1.0)),
        (("From the radio", "", "When the fronts lock move brake bias 1 percent rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("Aero", "Rear wing", "Take 1 click out"), ("rear_wing", "delta", -1)),
        (("Tyres", "Pressures", "Front 26.5, rear 25.5 psi"), ("press_front", "set", 26.5)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

check(item("Brakes", "Brake bias", "1 % back to the front") == ("brake_bias_pct", "delta", 1.0)
      and item("Brakes", "Brake bias", "Move back 1 %") == ("brake_bias_pct", "delta", -1.0), "'back to the front' is forward")

# round ten
for row, want in (
        (("Brakes", "Brake bias", "0.5 % rearward: front lock-ups at T1"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "0.8 % forward: rear locking at turn 10"), ("brake_bias_pct", "delta", 0.8)),
        (("Brakes", "Brake bias", "+0.5 %: rear locking into turn 1"), ("brake_bias_pct", "delta", 0.5)),
        (("Differential", "Preload", "-1 click: more rotation at turn 3"), ("diff_preload", "delta", -1)),
        (("Suspension", "Rear ride height", "Lower 2 mm: more stability at turn 9"), ("rake_mm", "delta", -2.0)),
        (("Electronics", "TC", "+1 click: wheelspin off turn 3"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "1 click less: more speed before turn 1"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Stiffen 1 click: less understeer at turn 3"), ("arb_rear", "delta", 1)),
        (("Aero", "Rear wing", "Drop, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Lower the wing, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Drop the wing - 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Trim it so the car is faster, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Take 1 click of wing out"), ("rear_wing", "delta", -1)),
        (("Differential", "Preload", "Drop, 2 clicks"), ("diff_preload", "delta", -2)),
        (("Brakes", "Brake bias", "Move it rearward, 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "To the rear, 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Decrease - 0.5 %"), ("brake_bias_pct", "delta", -0.5)),
        (("Fuel", "Fuel load", "3 litres more for safety"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "5 litres less, the race is shorter"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Starting fuel", "20 laps at 3.1 litres per lap = 62 litres"), ("fuel_load", "set", 62.0)),
        (("Tyres", "Compound", "Wets since the slicks have no grip"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Hard since the medium grains"), ("tyre_compound", "set", "hard")),
        (("Tyres", "Compound", "Switch to wets"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round eleven
for row, want in (
        (("Suspension", "Rear anti-roll bar", "Rear is too stiff, soften it, 1 click"), ("arb_rear", "delta", -1)),
        (("Brakes", "Brake bias", "Fronts are locking, move it rearward, 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "Rears are locking, move it forward, 1 %"), ("brake_bias_pct", "delta", 1.0)),
        (("Aero", "Rear wing", "Less oversteer needed, raise it, 2 clicks"), ("rear_wing", "delta", 2)),
        (("Aero", "Rear wing", "More top speed needed, drop the wing, 1 click"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "More drive needed, lower it, 1 click"), ("tc", "delta", -1)),
        (("Aero", "Rear wing", "Turn 8 oversteer: more wing"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "20 lap race: lower it"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "Lock-ups into turn 1: rearward"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "Rear locking at T10: forward"), ("brake_bias_pct", "delta", 0.5)),
        (("Aero", "Rear wing", "1 click (lower)"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "1 %, rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("Brakes", "Brake bias", "0.5 % - rearward"), ("brake_bias_pct", "delta", -0.5)),
        (("Electronics", "TC", "1 click (down)"), ("tc", "delta", -1)),
        (("Brakes", "Brake bias", "Take 1 % out of the front"), ("brake_bias_pct", "delta", -1.0)),
        (("Suspension", "Rear anti-roll bar", "Take 2 clicks of stiffness out"), ("arb_rear", "delta", -2)),
        (("Fuel", "Fuel load", "Take 5 litres of fuel out"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "Run 5 litres less"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "For safety, 2 litres more"), ("fuel_load", "delta", 2.0)),
        (("Fuel", "Fuel load", "Add 3 more litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "3 litres more than the calculated 58 litres"), ("fuel_load", "delta", 3.0)),
        (("Tyres", "Compound", "Change from wets to slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Swap the softs for mediums"), ("tyre_compound", "set", "medium")),
        (("Tyres", "Compound", "Go for softs as the hards are too slow"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Switch to wets since the slicks have no grip"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Dry race so hards"), ("tyre_compound", "set", "hard")),
        (("Tyres", "Compound", "Slicks, hard compound"), ("tyre_compound", "set", "hard")),
        (("Tyres", "Compound", "Wets to avoid aquaplaning on slicks"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for row, want in (
        (("Tyres", "Compound", "Too cold for hards so softs"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Too hot for softs: mediums"), ("tyre_compound", "set", "medium")),
        (("Tyres", "Compound", "Too early for slicks: stay on inters"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Over to wets"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round twelve
for row, want in (
        (("Aero", "Rear wing", "Drop the wing, more top speed, 1 click"), ("rear_wing", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "Stiffen the front, less roll, 1 click"), ("arb_front", "delta", 1)),
        (("Brakes", "Brake bias", "Move it rearward, the fronts lock, 0.5 %"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "Move it forward, rears are locking, 0.5 %"), ("brake_bias_pct", "delta", 0.5)),
        (("Suspension", "Rear ride height", "Raise the rear, less understeer, 2 mm"), ("rake_mm", "delta", 2.0)),
        (("Aero", "Rear wing", "More top speed needed, drop the wing, 1 click"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Rear is too stiff, soften it, 1 click"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Stiff rear, 1 click, softer"), ("arb_rear", "delta", -1)),
        (("Fuel", "Fuel load", "62 litres, 3 extra litres for safety"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "55 litres, 5 fewer litres than last race"), ("fuel_load", "set", 55.0)),
        (("Fuel", "Fuel load", "Down 5 litres"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "Short race - 5 litres less"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "Rain expected so 3 litres less"), ("fuel_load", "delta", -3.0)),
        (("Fuel", "Fuel load", "Start with 5 litres less"), ("fuel_load", "delta", -5.0)),
        (("Brakes", "Brake bias", "0.5 %, to the rear"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "0.5 % (rear)"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "0.5 % (towards the rear)"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "1 %: rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("Aero", "Rear wing", "-1 click for the 1-stop"), ("rear_wing", "delta", -1)),
        (("Tyres", "Compound", "Mediums for the one-stop"), ("tyre_compound", "set", "medium")),
        (("Tyres", "Rear pressures", "-0.3 psi for the long 1-stop stints"), ("press_rear", "delta", -0.3)),
        (("Electronics", "TC", "+1 to save the rears for the no-stop run"), ("tc", "delta", 1)),
        (("Strategy", "Plan", "1-stop"), ("pit_stops", "set", 1)),
        (("Electronics", "TC", "1 (up)"), ("tc", "delta", 1)),
        (("Electronics", "TC", "2 (down)"), ("tc", "delta", -2)),
        (("Differential", "Preload", "1 (lower)"), ("diff_preload", "delta", -1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

check(item("Aero", "Rear wing", "Rear wing \u2014 drop two clicks") == ("rear_wing", "delta", -2), "a setting name before a dash is not a direction")

# round thirteen
for row, want in (
        (("Aero", "Rear wing", "Drop the wing, more speed on the back straight, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Trim the wing, more speed on the run to turn 1, 1 click"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "Move it forward, more stability into the back chicane, 0.5 %"), ("brake_bias_pct", "delta", 0.5)),
        (("Brakes", "Brake bias", "Move it rearward, front tyres take too much load, 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Suspension", "Rear ride height", "Raise the rear, less understeer at the back chicane, 2 mm"), ("rake_mm", "delta", 2.0)),
        (("Aero", "Rear wing", "Bring it down, more speed on the back straight, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Back straight is long, 1 click, lower"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Long back straight: 1 click, lower"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Rears go off late in the stint, 1 click, up"), ("rear_wing", "delta", 1)),
        (("Electronics", "TC", "Rears go off quickly, 1 click, up"), ("tc", "delta", 1)),
        (("Fuel", "Fuel load", "88 litres to avoid a pit stop"), ("fuel_load", "set", 88.0)),
        (("Fuel", "Fuel load", "88 litres so we don't have to refuel"), ("fuel_load", "set", 88.0)),
        (("Fuel", "Fuel load", "88 kg so we can skip the splash"), ("fuel_load", "set", 88.0)),
        (("Fuel", "Fuel load", "Wet race, add 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "Rain is coming, so add 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "Short race, remove 5 litres"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Fuel load", "Sprint race - drop 10 litres"), ("fuel_load", "delta", -10.0)),
        (("Fuel", "Fuel load", "62 litres, add 3 for safety"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
check(item("Fuel", "Fuel load", "30 litres at the pit stop")[0] == "custom", "fuel for a stop is still a note")

# round fourteen
for row, want in (
        (("Aero", "Rear wing", "We should lower it, more speed on the straights, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "I'd drop it, more top speed, 1 click"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "We should raise it, less wheelspin, 1 click"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Try lowering it, more speed on the back straight, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Drop the wing, more speed on the back straight, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Rears go off late in the stint, 1 click, up"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "We need to drop it, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Try to lower it, 1 click"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "We need to move it rearward, 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Aero", "Rear wing", "-1 click to reduce drag"), ("rear_wing", "delta", -1)),
        (("Fuel", "Fuel load", "88 litres to avoid a pit stop"), ("fuel_load", "set", 88.0)),
        (("Fuel", "Fuel load", "88 litres so we don't have to refuel"), ("fuel_load", "set", 88.0)),
        (("Fuel", "Fuel load", "88 kg so we can skip the splash"), ("fuel_load", "set", 88.0)),
        (("Fuel", "Fuel load", "Please add 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "We should add 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "I'd remove 4 litres"), ("fuel_load", "delta", -4.0)),
        (("Fuel", "Fuel load", "Try removing 4 litres"), ("fuel_load", "delta", -4.0)),
        (("Fuel", "Fuel load", "You can drop 5 litres"), ("fuel_load", "delta", -5.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Pit stop fuel", "40 litres to save time"), ("Fuel", "Refuelling", "38 litres instead of a full tank"),
            ("Fuel", "Fuel load", "40 litres at the pit stop to save time"), ("Fuel", "Fuel load", "60 litres at the stop to avoid a second one"),
            ("Fuel", "Fuel load", "Refuel 40 litres at the stop but don't change tyres"), ("Fuel", "Fuel load", "40 litres at lap 20"),
            ("Fuel", "Fuel load", "Add 40 litres at lap 18"), ("Fuel", "Fuel load", "Save fuel, refuel 40 litres at lap 20"),
            ("Fuel", "Fuel load", "Save fuel early, then 40 litres at the stop"), ("Fuel", "Fuel at pit stop", "40 litres so we don't lose track position")):
    check(item(*row)[0] == "custom", f"fuel for a stop stays a note: {row} (got {item(*row)})")

# round fifteen
for row, want in (
        (("Fuel", "Starting fuel", "45 litres with 1 pit stop"), ("fuel_load", "set", 45.0)),
        (("Fuel", "Starting fuel", "45 litres - pit stop window lap 18 to 22"), ("fuel_load", "set", 45.0)),
        (("Fuel", "Starting fuel", "45 litres to get to the pit stop at lap 20"), ("fuel_load", "set", 45.0)),
        (("Fuel", "Starting fuel", "45 litres because we refuel mid-race"), ("fuel_load", "set", 45.0)),
        (("Fuel", "Fuel load", "50 litres with 1 pit stop"), ("fuel_load", "set", 50.0)),
        (("Fuel", "Fuel load", "50 litres - 1 pit stop"), ("fuel_load", "set", 50.0)),
        (("Fuel", "Race fuel", "62 litres at the start with a pit stop on lap 20"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "You need to add 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "You should add 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "Add about 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "Remove around 5 litres"), ("fuel_load", "delta", -5.0)),
        (("Suspension", "Rear anti-roll bar", "Stiffen 3 steps"), ("arb_rear", "delta", 3)),
        (("Suspension", "Rear dampers", "2 steps softer"), ("dampers_rear", "delta", -2)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Fuel load", "30 litres at the first stop"), ("Fuel", "Fuel load", "30 litres at each stop"),
            ("Fuel", "Fuel load", "Add 30 litres when you pit"), ("Fuel", "Fuel load", "Add 30 litres on lap 20"),
            ("Fuel", "Fuel load", "30 litres at the pit stop"), ("Fuel", "Pit stop fuel", "40 litres")):
    check(item(*row)[0] == "custom", f"fuel for a stop stays a note: {row} (got {item(*row)})")

# round sixteen
for row, want in (
        (("Suspension", "Rear anti-roll bar", "Softer, the rear at turn 3 steps out"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "The rear at turn 3 steps out: -1 click"), ("arb_rear", "delta", -1)),
        (("Aero", "Rear wing", "The rear at turn 8 steps out, +1 click"), ("rear_wing", "delta", 1)),
        (("Suspension", "Rear dampers", "Rear at turn 6 steps out, soften 1 click"), ("dampers_rear", "delta", -1)),
        (("Aero", "Rear wing", "One step at a time, start with -1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "2 step change, -2 clicks"), ("rear_wing", "delta", -2)),
        (("Electronics", "TC", "Up 1, the rear at turn 5 steps out"), ("tc", "delta", 1)),
        (("Differential", "Preload", "Rear at turn 5 steps out, lower 1 click"), ("diff_preload", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Stiffen 3 steps"), ("arb_rear", "delta", 3)),
        (("Fuel", "Fuel load", "52 litres with a stop on lap 15"), ("fuel_load", "set", 52.0)),
        (("Fuel", "Fuel load", "52 litres with a pit stop at lap 15"), ("fuel_load", "set", 52.0)),
        (("Fuel", "Fuel load", "62 litres to be safe at lap 22"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "60 litres for the stop-free strategy"), ("fuel_load", "set", 60.0)),
        (("Fuel", "Fuel load", "62"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Fuel strategy", "1 stop"), ("Fuel", "Fuel saving", "Lift and coast into turn 1"),
            ("Fuel", "Fuel saving", "Lift and coast from lap 10"), ("Fuel", "Fuel map", "2"), ("Fuel", "Fuel mix", "Mix 2 for the race"),
            ("Fuel", "Fuel load", "Add 30 litres on lap 20"), ("Fuel", "Fuel load", "40 litres at lap 20")):
    check(item(*row)[0] in ("custom", "pit_stops"), f"not a fuel load: {row} (got {item(*row)})")

# round seventeen
for row, want in (
        (("Suspension", "Rear anti-roll bar", "Soften 1 click, allowing better rotation"), ("arb_rear", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "+1 click, following the understeer you reported"), ("arb_front", "delta", 1)),
        (("Suspension", "Rear dampers", "Soften 1 click, allowing the tyre to follow the kerbs"), ("dampers_rear", "delta", -1)),
        (("Differential", "Preload", "-1 click, allowing more rotation"), ("diff_preload", "delta", -1)),
        (("Electronics", "TC", "-1 click, allowing more slip on exit"), ("tc", "delta", -1)),
        (("Electronics", "ABS", "+1 when following closely"), ("abs", "delta", 1)),
        (("Aero", "Rear wing", "1 click reduction"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "-1 click for drag reduction"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "+1, it is difficult on cold tyres"), ("tc", "delta", 1)),
        (("Electronics", "ABS", "+1, carbon discs are cold on lap 1"), ("abs", "delta", 1)),
        (("Electronics", "TC", "+1 for low downforce trim"), ("tc", "delta", 1)),
        (("Suspension", "Rear dampers", "-1 click to stop the rear bias to oversteer"), ("dampers_rear", "delta", -1)),
        (("Aero", "Rear wing", "Take 3 steps out"), ("rear_wing", "delta", -3)),
        (("Suspension", "Rear anti-roll bar", "Take 2 steps out of the rear bar"), ("arb_rear", "delta", -2)),
        (("Aero", "Rear wing", "3 step change down"), ("rear_wing", "delta", -3)),
        (("Suspension", "Rear anti-roll bar", "Softer, the rear at turn 3 steps out"), ("arb_rear", "delta", -1)),
        (("Fuel", "Starting fuel", "18 laps at 3.2 litres a lap, so 58 litres"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Starting fuel", "18 laps x 3.2 litres: 58 litres"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Starting fuel", "3.2 litres x 18 laps, 58 litres"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Starting fuel", "20 laps times 2.9 litres plus 3 litres spare is 61 litres"), ("fuel_load", "set", 61.0)),
        (("Fuel", "Starting fuel", "58 litres (20 laps x 2.9 litres)"), ("fuel_load", "set", 58.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for row, want in (
        (("Electronics", "TC", "1 step reduction"), ("tc", "delta", -1)),
        (("Brakes", "Brake bias", "1 % reduction"), ("brake_bias_pct", "delta", -1.0)),
        (("Suspension", "Rear ride height", "2 mm reduction"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Rear ride height", "+2 mm, allowing more rotation"), ("rake_mm", "delta", 2.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round eighteen: which setting a row is about
for row, want in (
        (("Suspension", "Balance", "Rear wing: +1 click"), ("rear_wing", "delta", 1)),
        (("Electronics", "Traction", "Diff preload: -1 click"), ("diff_preload", "delta", -1)),
        (("Other", "Traction", "Rear anti-roll bar: soften 1 click"), ("arb_rear", "delta", -1)),
        (("Other", "Balance", "Brake bias: 1 % rearward"), ("brake_bias_pct", "delta", -1.0)),
        (("From the radio", "", "Raise TC 1 click to cover the low wing"), ("tc", "delta", 1)),
        (("From the radio", "", "Raise TC 1 click because the diff is spinning the inside wheel"), ("tc", "delta", 1)),
        (("From the radio", "", "Soften the rear anti-roll bar 1 click so the wing can stay where it is"), ("arb_rear", "delta", -1)),
        (("From the radio", "", "Go up 1 click on ABS because the brake bias is forward"), ("abs", "delta", 1)),
        (("From the radio", "", "Stiffen the rear anti-roll bar 1 click to work with the higher rake"), ("arb_rear", "delta", 1)),
        (("From the radio", "", "Raise the rear ride height 2 millimetres to help the wing work"), ("rake_mm", "delta", 2.0)),
        (("From the radio", "", "Lower diff preload 1 click to help the car rotate without touching the anti-roll bars"), ("diff_preload", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Soften 1 click with the higher rear wing"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Soften 1 click instead of adding wing"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "+1 click now the wing is lower"), ("tc", "delta", 1)),
        (("Electronics", "ABS", "+1 with the forward brake bias"), ("abs", "delta", 1)),
        (("Differential", "Preload", "Up 1 click with the softer rear ARB"), ("diff_preload", "delta", 1)),
        (("Brakes", "Brake bias", "1 % rearward rather than opening the ducts"), ("brake_bias_pct", "delta", -1.0)),
        (("Suspension", "Rear anti-roll bar", "Soften 1 click, rears peaked at 28.5 psi"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "+1 click, rear pressures hit 28.4 psi"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Reduction of 1 click"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake bias", "Reduction of 1 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Electronics", "TC", "+1 click, ABS is fine"), ("tc", "delta", 1)),
        (("Electronics", "ABS", "-1 click, TC stays"), ("abs", "delta", -1)),
        (("Brakes", "Brake ducts", "Reduce by 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Lower 2 clicks"), ("brake_ducts", "delta", -2)),
        (("Brakes", "Brake ducts", "Open 1 click"), ("brake_ducts", "delta", 1)),
        (("Suspension", "Rear ride height", "-2 clicks"), ("rake_mm", "delta", -2.0)),
        (("Brakes", "ABS", "+1 click"), ("abs", "delta", 1)),
        (("Suspension", "Diff preload", "-1 click"), ("diff_preload", "delta", -1)),
        (("Differential", "TC", "+1 click"), ("tc", "delta", 1)),
        (("Suspension", "Rear bar", "-1 click, the wing is fine"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear bar", "Soften 1 click to help the dampers"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC / ABS", "+1 click"), ("tc_abs", "delta", 1)),
        (("Tyres", "Cold pressures", "Fronts 26.5 psi"), ("press_front", "set", 26.5)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
check(item("Fuel", "Starting fuel", "20 laps x 3.1 litres + 2 litres reserve")[0] == "custom", "a fuel sum with no total is a note")

check(item("Tyres", "Compound", "As is")[0] == "custom" and item("Tyres", "Compound", "n/a")[0] == "custom", "a compound row naming no tyre changes nothing")
check(item("Tyres", "Compound", "Soft") == ("tyre_compound", "set", "slick"), "soft is the default slick")

check(item("Tyres", "Compound", "Track is drying so slicks") == ("tyre_compound", "set", "slick"), "slicks named after a reason")

# round nineteen
for row, want in (
        (("Tyres", "Rear PSI", "Drop 0.4 psi"), ("press_rear", "delta", -0.4)),
        (("Tyres", "Front PSI", "26.5 psi"), ("press_front", "set", 26.5)),
        (("Brakes", "Brake ducts", "Lower brake temps: 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Cool the brakes down, 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Reduce by 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Reduce 1 click to keep heat in the brakes"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Reduce opening by 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "1 click less open"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Down 1 click, they're too open"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Open 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Close 2 clicks"), ("brake_ducts", "delta", -2)),
        (("Aero", "Rear wing", "3 more clicks"), ("rear_wing", "delta", 3)),
        (("Suspension", "Rear ride height", "3 more mm"), ("rake_mm", "delta", 3.0)),
        (("Suspension", "Rear anti-roll bar", "2 more clicks"), ("arb_rear", "delta", 2)),
        (("Electronics", "TC", "2 fewer clicks"), ("tc", "delta", -2)),
        (("Aero", "Rear wing", "2 fewer clicks"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "Dial back 1 click"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "Cut 1 click"), ("tc", "delta", -1)),
        (("Tyres", "Compound", "Ultrasoft"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Semislicks"), ("tyre_compound", "set", "slick")),
        (("Suspension", "Shocks", "+1 click"), ("dampers_both", "delta", 1)),
        (("Aero", "Rear wing", "Keep at 6 clicks"), ("rear_wing", "delta", 0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Suspension", "Rear anti-roll bar", "Keep current"), ("Suspension", "Rear anti-roll bar", "Do not change"),
            ("Suspension", "Rear anti-roll bar", "Same"), ("Suspension", "Rear anti-roll bar", "N/A"), ("Suspension", "Rear anti-roll bar", "-"),
            ("Electronics", "TC", "Do not change"), ("Electronics", "ABS", "Default"), ("Brakes", "Brake bias", "Keep the same"),
            ("Suspension", "Rear ride height", "Do not change"), ("Suspension", "Dampers", "Keep the same"),
            ("Suspension", "Rear anti-roll bar", "Keep at 4 clicks"), ("Electronics", "TC", "Hold at 3 clicks"),
            ("Brakes", "Brake ducts", "Keep at 3 clicks"), ("Differential", "Preload", "Keep at 6 clicks"),
            ("From the radio", "", "The anti-roll bars stay where they are"), ("Fuel", "Fuel pressure", "+1 click"),
            ("Fuel", "Starting fuel", "20 laps x 2.9 litres + 4 litres reserve"),
            ("Fuel", "Fuel load", "20 laps at 2.9 litres a lap plus a 3 litre margin")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")
check(item("Fuel", "Starting fuel", "18 laps at 3.2 litres a lap, so 58 litres") == ("fuel_load", "set", 58.0), "a fuel sum with its total")

check(item("Brakes", "Brake ducts", "1 click less cooling") == ("brake_ducts", "delta", -1), "less cooling closes the ducts")
check(item("Electronics", "TC", "Too much cut in turn 3, drop 1") == ("tc", "delta", -1), "TC cut is not a count")
check(item("From the radio", "", "Soften the rear anti-roll bar for the wets")[0] != "tyre_compound", "soften is not a soft tyre")

# round twenty
D = ("Brakes", "Brake ducts")
for row, want in (
        ((*D, "1 click more in the heat"), 1), ((*D, "Add 1 click in the heat"), 1), ((*D, "Increase 1 click with higher temps"), 1),
        ((*D, "Open 1 click with more heat expected"), 1), ((*D, "More heat expected: open 1 click"), 1),
        ((*D, "Keep brake temps down: open 1 click"), 1), ((*D, "More open by 1 click with track temp at 40"), 1),
        ((*D, "Decrease cooling by 1 click"), -1), ((*D, "Drop cooling 1 click"), -1), ((*D, "Take 1 click of cooling off"), -1),
        ((*D, "Cooling down 1 click"), -1), ((*D, "Reduce 1 click on a cool day"), -1), ((*D, "1 click less in cooler conditions"), -1),
        ((*D, "Down 1 click with brake temps too low"), -1), ((*D, "Lower brake temps: 1 click"), 1), ((*D, "Bring temps down 1 click"), 1),
        ((*D, "Take the heat down with 1 click"), 1), ((*D, "Bring brake temps up 1 click"), -1), ((*D, "Add 1 click of tape"), -1),
        ((*D, "1 click to reduce temps"), 1), ((*D, "-1 click"), -1), ((*D, "+1 click"), 1),
):
    check(item(*row) == ("brake_ducts", "delta", want), f"setup item {row} -> {want} (got {item(*row)})")
for row, want in (
        (("Suspension", "Rear anti-roll bar", "Stiffen 1 click and dial out the mid-corner push"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Dial out understeer with 1 click stiffer"), ("arb_rear", "delta", 1)),
        (("Aero", "Rear wing", "Dial out the oversteer with more wing"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "Dial out the oversteer: 1 click"), ("rear_wing", "delta", 1)),
        (("Electronics", "ABS", "Fewer lockups with more ABS"), ("abs", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Stiffen 1 click and reduce the mid-corner push"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Take 2 clicks of stiffness out"), ("arb_rear", "delta", -2)),
        (("Suspension", "Front anti-roll bar", "Less stiff by 1 click"), ("arb_front", "delta", -1)),
        (("Aero", "Rear wing", "Dial back 1 click"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rear ride height", "+2 mm, front stays at 55 mm"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Rear anti-roll bar", "Soften 1 click, front stays at 4"), ("arb_rear", "delta", -1)),
        (("Aero", "Rear wing", "-1 click to stay at 280 kph"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "Up 1 click to stay on 2 stops"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Lower a click to keep the same balance"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Stiffen a click to maintain the platform"), ("arb_rear", "delta", 1)),
        (("Differential", "Preload", "Lower to maintain the rotation"), ("diff_preload", "delta", -1)),
        (("Suspension", "Front dampers", "Softer, do not adjust the rears"), ("dampers_front", "delta", -1)),
        (("Electronics", "TC", "Back to default: -2 clicks"), ("tc", "delta", -2)),
        (("Suspension", "Rear ride height", "Back to default: -2 mm"), ("rake_mm", "delta", -2.0)),
        (("Brakes", "Brake bias", "Back to default: +1 %"), ("brake_bias_pct", "delta", 1.0)),
        (("Differential", "Preload", "Back to default: -2 clicks"), ("diff_preload", "delta", -2)),
        (("Fuel", "Starting fuel", "40 laps x 2.9 litres with 1 stop: start on 60 litres"), ("fuel_load", "set", 60.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round twenty-one
for row, want in (
        (("From the radio", "", "Drop rear cold pressures 0.4 PSI to keep the hots under 27.5 PSI"), ("press_rear", "delta", -0.4)),
        (("Tyres", "Cold pressures", "Lower them 0.4 PSI to settle at 27.3 PSI"), ("press_all", "delta", -0.4)),
        (("Tyres", "Cold pressures", "Drop 0.4 PSI front and rear"), ("press_all", "delta", -0.4)),
        (("Suspension", "Anti-roll bars", "Soften 2 clicks front and rear for the wet"), ("arb_both", "delta", -2)),
        (("Suspension", "Dampers", "Soften 2 clicks front and rear"), ("dampers_both", "delta", -2)),
        (("Suspension", "Rear anti-roll bar", "Soften 1 click, front and rear are too stiff"), ("arb_rear", "delta", -1)),
        (("Brakes", "Brake ducts", "Increase opening by 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Remove 1 click of tape"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Take 1 click of tape off"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Decrease the opening 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Smaller opening: 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Add 1 click of tape"), ("brake_ducts", "delta", -1)),
        (("Electronics", "TC", "Dial back TC 1 click"), ("tc", "delta", -1)),
        (("Electronics", "TC", "Dial back slightly"), ("tc", "delta", -1)),
        (("Aero", "Rear wing", "Dial back the wing 1 click"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "Dial TC back 1 click"), ("tc", "delta", -1)),
        (("Electronics", "TC", "1 click fewer"), ("tc", "delta", -1)),
        (("Aero", "Rear wing", "2 clicks fewer"), ("rear_wing", "delta", -2)),
        (("Suspension", "Rear anti-roll bar", "Stiffen 1 click and dial out the mid-corner push"), ("arb_rear", "delta", 1)),
        (("Aero", "Rear wing", "No change - stay at 4 clicks"), ("rear_wing", "delta", 0)),
        (("Aero", "Rear wing", "More wing would cost top speed - no change"), ("rear_wing", "delta", 0)),
        (("Suspension", "Front dampers", "Softer, do not adjust the rears"), ("dampers_front", "delta", -1)),
        (("Suspension", "Rear ride height", "+2 mm, front stays at 55 mm"), ("rake_mm", "delta", 2.0)),
        (("Aero", "Rear wing", "Lower a click to keep the same balance"), ("rear_wing", "delta", -1)),
        (("Fuel", "Starting fuel", "Add 3 litres for the formation lap"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Add another 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Starting fuel", "Up 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Starting fuel", "5 litres fewer"), ("fuel_load", "delta", -5.0)),
        (("Fuel", "Starting fuel", "Add 62 litres"), ("fuel_load", "set", 62.0)),
        (("Electronics", "TC", "Up"), ("tc", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Softer"), ("arb_rear", "delta", -1)),
        (("Brakes", "Brake bias", "Rearward"), ("brake_bias_pct", "delta", -0.5)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Electronics", "TC", "No change - stay at 4 clicks"), ("Brakes", "Brake ducts", "No change - stay at 4 clicks"),
            ("Brakes", "Brake bias", "No change, keep at 5"), ("Brakes", "Brake bias", "Good balance, hold at 4"),
            ("Suspension", "Rear anti-roll bar", "No change, keep at 5"), ("Suspension", "Rear ride height", "Any lower risks bottoming - no change"),
            ("Suspension", "Rear anti-roll bar", "Keep the current setting"), ("Suspension", "Front dampers", "Leave at default"),
            ("Suspension", "Rear ride height", "Stick with current"), ("Brakes", "Brake bias", "Keep the current setting"),
            ("Electronics", "TC", "Already optimal"), ("Electronics", "TC", "Stay"), ("Suspension", "Rear anti-roll bar", "Same as practice")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")

check(item("Aero", "Rear wing", "Baseline +1 click") == ("rear_wing", "delta", 1), "baseline +1 click is a change")
check(item("Aero", "Rear wing", "Maintain the balance with -1 click") == ("rear_wing", "delta", -1), "maintain ... with -1 click is a change")
check(item("Aero", "Rear wing", "Trim it, keep the same front") == ("rear_wing", "delta", -1), "trim it, keep the same front is a change")

# round twenty-two
for row, want in (
        (("Suspension", "Anti-roll bars", "Soften the rear 1 click for front and rear balance"), ("arb_rear", "delta", -1)),
        (("Suspension", "ARB", "Rear -1 click for a better front/rear balance"), ("arb_rear", "delta", -1)),
        (("Suspension", "Dampers", "Front +1 click, improves front/rear platform control"), ("dampers_front", "delta", 1)),
        (("Tyres", "Cold pressures", "Rears -0.3 psi to even out front and rear temps"), ("press_rear", "delta", -0.3)),
        (("From the radio", "", "Soften the rear anti-roll bar one click to balance front and rear grip"), ("arb_rear", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Soften 2 clicks front and rear for the wet"), ("arb_both", "delta", -2)),
        (("Fuel", "Starting fuel", "Add 62 litres including formation lap"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Add 62 litres for safety"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Add 62 litres, no more"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Add 45 litres, more than enough for 15 laps"), ("fuel_load", "set", 45.0)),
        (("Fuel", "Starting fuel", "Add another 20 litres"), ("fuel_load", "delta", 20.0)),
        (("Brakes", "Brake ducts", "Less cooling needed so add 1 click of tape"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Add 1 click of tape - brakes are well off their window"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Brakes are off temperature so tape 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Close 1 click - take the tape route if still cold"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Opening down 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Remove 1 click of tape"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Take 1 click of tape off"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Remove tape: 1 click"), ("brake_ducts", "delta", 1)),
        (("Electronics", "TC", "Dial the traction control back 1 click"), ("tc", "delta", -1)),
        (("Aero", "Rear wing", "Dial the rear wing back 1 click"), ("rear_wing", "delta", -1)),
        (("Differential", "Preload", "Dial preload back 1 click"), ("diff_preload", "delta", -1)),
        (("Electronics", "TC", "Dial back the power-on oversteer with 1 click"), ("tc", "delta", 1)),
        (("Electronics", "TC", "Dial back the traction-zone wheelspin with 1 click"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Dial back the fast-corner instability with 1 click"), ("rear_wing", "delta", 1)),
        (("Electronics", "TC", "Dial back TC 1 click"), ("tc", "delta", -1)),
        (("Aero", "Rear wing", "Dial back 1 click for the understeer"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Same as the front: softer"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "Same as practice, just a click more"), ("tc", "delta", 1)),
        (("Brakes", "Brake bias", "Keep it stable, move rearward"), ("brake_bias_pct", "delta", -0.5)),
        (("Tyres", "Starting pressures", "Target 27.0 psi hot: raise 0.5 psi"), ("press_all", "delta", 0.5)),
        (("Tyres", "Starting pressures", "Hot pressures hit 28.1 psi - drop 0.4 psi"), ("press_all", "delta", -0.4)),
        (("Electronics", "TC", "Bump it a notch"), ("tc", "delta", 1)),
        (("Differential", "Preload", "Lower 10 newton metres"), ("diff_preload", "delta", -1)),
        (("Differential", "Preload", "Lower 10 Nm"), ("diff_preload", "delta", -1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Tyres", "Cold pressures", "Hots are at 28.2 psi"), ("From the radio", "", "The hots were peaking at 28.2 PSI"),
            ("Aero", "Rear wing", "No change, top speed matters more")):
    check(item(*row)[0] == "custom" or item(*row)[2] == 0, f"nothing to change: {row} (got {item(*row)})")

check(item("Tyres", "Cold pressures", "26.4 PSI so the hots settle around 27.3 PSI") == ("press_all", "set", 26.4), "cold figure before the hots is the setting")

# round twenty-three
for row, want in (
        (("Aero", "Rear wing", "Dial some wing back in: 1 click"), ("rear_wing", "delta", 1)),
        (("Electronics", "TC", "Dial some TC back in: 1 click"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Dial it back in 1 click"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "Dial the rear wing back 1 click"), ("rear_wing", "delta", -1)),
        (("Brakes", "Brake ducts", "Take off 1 click of tape"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Take 1 click of tape out"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Remove 1 click of duct tape"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Remove 2 clicks of front tape"), ("brake_ducts", "delta", 2)),
        (("Brakes", "Brake ducts", "Reduce tape by 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Tape: remove 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Less cooling needed so add 1 click of tape"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Brake ducts", "Close 1 click - take the tape route if still cold"), ("brake_ducts", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Soften front and rear 1 click to save the rear tyres"), ("arb_both", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Stiffen front and rear 1 click, front tyres are overheating"), ("arb_both", "delta", 1)),
        (("Suspension", "Anti-roll bars", "Soften front and rear 1 click for rearward balance"), ("arb_both", "delta", -1)),
        (("Tyres", "Cold pressures", "Front and rear down 0.2 psi (fronts peaked at 28.4)"), ("press_all", "delta", -0.2)),
        (("Suspension", "Anti-roll bars", "Soften the rear 1 click for front and rear balance"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Same as the front: softer"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "Same as practice, just a click more"), ("tc", "delta", 1)),
        (("Electronics", "TC", "Bump it a notch"), ("tc", "delta", 1)),
        (("Fuel", "Starting fuel", "Go up 5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Fuel load", "Go down 4 litres"), ("fuel_load", "delta", -4.0)),
        (("Fuel", "Starting fuel", "62 litres"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Suspension", "Rear anti-roll bar", "No change - a click softer made the rear lazy in practice"),
            ("Suspension", "Rear anti-roll bar", "No change, we already went a click stiffer"),
            ("Electronics", "TC", "Leave as is - a click lower cost us traction"), ("Electronics", "TC", "Leave it alone, a click is too much"),
            ("Brakes", "Brake bias", "No change, a click rearward locks the rears"),
            ("Suspension", "Dampers", "Bump and rebound are fine"), ("Suspension", "Dampers", "Bump is fine"),
            ("Suspension", "Dampers", "Standard bump and rebound"), ("Electronics", "TC", "Not a bit of change needed"),
            ("Fuel", "Reserve", "3 litres"), ("Fuel", "Safety margin", "1 lap, about 3 litres"), ("Fuel", "Formation lap", "2 litres")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")

# round twenty-four
for row, want in (
        (("Fuel", "Fuel (incl. reserve)", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel + reserve", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel with 1 lap reserve", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel (race + formation lap)", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Electronics", "TC", "Dial back on the TC by 1 click"), ("tc", "delta", -1)),
        (("Electronics", "TC", "Dial it back in the dry"), ("tc", "delta", -1)),
        (("Aero", "Rear wing", "Dial it back on the straights, 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "Dial some wing back in: 1 click"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "Dial it back in 1 click"), ("rear_wing", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Same as the front, a click softer to help traction"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Baseline, soften it a click"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Baseline: softer by a click"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "Baseline, then a click softer"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "Same as practice, go up a click for the start"), ("tc", "delta", 1)),
        (("Electronics", "TC", "Baseline, raise it a click"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Baseline, a click less for the straights"), ("rear_wing", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Front and rear roll is uneven, so stiffen the front 1 click"), ("arb_front", "delta", 1)),
        (("Suspension", "Anti-roll bars", "Front and rear feel disconnected, stiffen the rear 1 click"), ("arb_rear", "delta", 1)),
        (("Suspension", "Dampers", "Front and rear tyres overheat over the kerbs, soften the rear 2 clicks"), ("dampers_rear", "delta", -2)),
        (("Suspension", "Anti-roll bars", "Soften front and rear 1 click to save the rear tyres"), ("arb_both", "delta", -1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Reserve", "3 litres"), ("Fuel", "Fuel reserve", "3 litres"), ("Fuel", "Safety margin", "1 lap, about 3 litres"),
            ("Electronics", "TC", "No change, a click more only if it rains"),
            ("Suspension", "Rear anti-roll bar", "Leave it - a click softer if the rear starts to slide"),
            ("Suspension", "Rear anti-roll bar", "No change - a click softer made the rear lazy in practice")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")

# round twenty-five
for row, want in (
        (("Electronics", "TC", "Dial it back in for the start"), ("tc", "delta", 1)),
        (("Electronics", "TC", "Dial a click back in for the start"), ("tc", "delta", 1)),
        (("Aero", "Rear wing", "Dial it back in again, 1 click"), ("rear_wing", "delta", 1)),
        (("Aero", "Rear wing", "Dial some wing back in: 1 click"), ("rear_wing", "delta", 1)),
        (("Electronics", "TC", "Dial it back in the dry"), ("tc", "delta", -1)),
        (("Electronics", "TC", "Dial back in the dry by 1 click"), ("tc", "delta", -1)),
        (("Electronics", "TC", "Dial back on the TC by 1 click"), ("tc", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Front and rear, 1 click softer to protect the rear tyres"), ("arb_both", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Front and rear - soften 1 click, the rear is snappy"), ("arb_both", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Front and rear, lower 2 clicks for the rear tyres"), ("arb_both", "delta", -2)),
        (("Suspension", "Dampers", "Front and rear, soften 2 clicks so the rear rides the kerbs"), ("dampers_both", "delta", -2)),
        (("Suspension", "Anti-roll bars", "Front and rear roll stiffness is mismatched, soften the front 1 click"), ("arb_front", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Front and rear feel disconnected, stiffen the rear 1 click"), ("arb_rear", "delta", 1)),
        (("Fuel", "Fuel (incl. reserve)", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel (1 lap margin)", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel with 1 lap reserve", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Suspension", "Rear anti-roll bar", "Same as the front, a click softer to help traction"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "Same as practice, go up a click for the start"), ("tc", "delta", 1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Electronics", "TC", "No change, lower on exit would spin the rears"), ("Electronics", "TC", "No change - lower for the race is too risky"),
            ("Suspension", "Rear anti-roll bar", "No change, stiffer on this surface snaps"),
            ("Suspension", "Rear anti-roll bar", "Leave it, stiffer at the rear makes it snappy"),
            ("Suspension", "Dampers", "No change, softer over the kerbs unsettles it"),
            ("Fuel", "Fuel safety margin", "3 litres"), ("Fuel", "1 lap reserve", "3 litres"), ("Fuel", "Fuel - reserve", "3 litres"),
            ("Fuel", "Extra reserve", "3 litres"), ("Fuel", "Fuel for formation lap", "3 litres"),
            ("Suspension", "Front anti-roll bar", "Set to 5"), ("Suspension", "Rear anti-roll bar", "Go to 6"),
            ("Suspension", "Rear anti-roll bar", "Setting 6 of 8"), ("Suspension", "Dampers", "Set to 8")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")

# round twenty-six
for row, want in (
        (("Suspension", "Anti-roll bars", "Soften the rear for more traction"), ("arb_rear", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Stiffen the rear to reduce understeer"), ("arb_rear", "delta", 1)),
        (("Suspension", "Anti-roll bars", "Rear softer, more traction"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "A click softer for more traction"), ("arb_rear", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "Stiffen it a touch to reduce oversteer"), ("arb_front", "delta", 1)),
        (("Suspension", "Dampers", "Stiffen the front to reduce dive"), ("dampers_front", "delta", 1)),
        (("Suspension", "Dampers", "Soften them for more compliance"), ("dampers_both", "delta", -1)),
        (("Brakes", "Brake bias", "Move it rearward for more rotation"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "Move it forward to reduce understeer"), ("brake_bias_pct", "delta", 0.5)),
        (("From the radio", "", "Stiffen the rear anti-roll bar to reduce mid-corner understeer"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Baseline too stiff, soften a click"), ("arb_rear", "delta", -1)),
        (("Electronics", "TC", "Lower it in stint 2, 1 click"), ("tc", "delta", -1)),
        (("Electronics", "TC", "Lower it at turn 1, 2 clicks"), ("tc", "delta", -2)),
        (("Aero", "Rear wing", "Lower it in sector 2, 1 click"), ("rear_wing", "delta", -1)),
        (("Fuel", "Fuel, 1 lap spare", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel 1 lap reserve", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Suspension", "Front anti-roll bar", "Set to 3 (softer)"), ("arb_front", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "Set to 5, stiffer"), ("arb_front", "delta", 1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "1 lap reserve", "3 litres"), ("Fuel", "Fuel - reserve", "3 litres"), ("Fuel", "Fuel for formation lap", "3 litres"),
            ("Suspension", "Front anti-roll bar", "Set to 5")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")

# round twenty-seven
for row, want in (
        (("Brakes", "Brake bias", "Move it to the rear for more rotation"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "A touch to the rear for more rotation"), ("brake_bias_pct", "delta", -0.5)),
        (("Brakes", "Brake bias", "Move it to the front to reduce oversteer on entry"), ("brake_bias_pct", "delta", 0.5)),
        (("Electronics", "TC", "For less wheelspin: add a click"), ("tc", "delta", 1)),
        (("Electronics", "ABS", "Less rear slide: raise it a click"), ("abs", "delta", 1)),
        (("Aero", "Rear wing", "Less understeer: more wing"), ("rear_wing", "delta", 1)),
        (("Differential", "Preload", "More stability: lower it"), ("diff_preload", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "More front grip - softer"), ("arb_front", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "Lower temps expected, stiffer"), ("arb_front", "delta", 1)),
        (("Brakes", "Brake bias", "More front grip - move it rearward"), ("brake_bias_pct", "delta", -0.5)),
        (("Aero", "Rear wing", "The rear steps out at turn 3, add a click"), ("rear_wing", "delta", 1)),
        (("Electronics", "TC", "Another click to reduce wheelspin"), ("tc", "delta", 1)),
        (("Electronics", "ABS", "Another click to reduce lock-ups"), ("abs", "delta", 1)),
        (("Electronics", "TC", "2 (down)"), ("tc", "delta", -2)),
        (("Aero", "Rear wing", "Less wing: 2 clicks"), ("rear_wing", "delta", -2)),
        (("Suspension", "Rear anti-roll bar", "Softer, worth 2 % more traction"), ("arb_rear", "delta", -1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for row, want in (
        (("Tyres", "Starting pressures", "-0.3 psi because the rear is loose"), ("press_all", "delta", -0.3)),
        (("Tyres", "Starting pressures", "+0.5 psi so the rear stays planted"), ("press_all", "delta", 0.5)),
        (("Tyres", "Starting pressures", "Hot rears: drop 0.5 psi"), ("press_all", "delta", -0.5)),
        (("Tyres", "Starting pressures", "-0.3 psi for the rears"), ("press_rear", "delta", -0.3)),
        (("Tyres", "Starting pressures", "Drop the rears 0.3 psi"), ("press_rear", "delta", -0.3)),
        (("Suspension", "Anti-roll bars", "Hot rears: stiffen the front 1 click"), ("arb_front", "delta", 1)),
        (("Suspension", "Anti-roll bars", "Soften 1 click (rear)"), ("arb_rear", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Soften the front and the rear 1 click"), ("arb_both", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Front softer for more grip, rear as is"), ("arb_front", "delta", -1)),
        (("Suspension", "Anti-roll bars", "Keep the fronts, soften the rear 1 click"), ("arb_rear", "delta", -1)),
        (("Other", "Balance", "Rear anti-roll bar - soften 1 click"), ("arb_rear", "delta", -1)),
        (("Suspension", "Balance", "Rear ARB \u2014 soften 1 click"), ("arb_rear", "delta", -1)),
        (("Suspension", "Dampers", "2 clicks softer (more front bite)"), ("dampers_both", "delta", -2)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

check(item("Tyres", "Starting pressures", "26.5 psi (hot rears)") == ("press_all", "set", 26.5), "hot rears is a reason, not a hot pressure")
check(item("Tyres", "Starting pressures", "0.2 psi higher \u2014 the rears run hot") == ("press_all", "delta", 0.2), "the rears run hot is a reason")
check(item("Tyres", "Cold pressures", "26.5 psi (27.5 hot)")[0] == "custom" or item("Tyres", "Cold pressures", "26.5 psi (27.5 hot)") == ("press_all", "set", 26.5), "cold with hot target")
check(item("Tyres", "Hot pressures", "27.5 psi")[0] == "custom", "a hot target is a note")
check(item("Aero", "Rear wing", "Lower temps expected, increase it")[2] >= 0, "increase it after a reason")

check(item("Tyres", "Target hot pressure", "27.4 psi by lap 3")[0] == "custom", "target hot pressure is a note")

# round twenty-eight (the reviewer's rows, with the result each must give)
for a_, s_, c_, e_ in (
        ('Tyres', 'Starting pressures', 'Rears: -0.3 psi', 'press_rear/d/-0.3'),
        ('Tyres', 'Starting pressures', 'Fronts: +0.2 psi', 'press_front/d/0.2'),
        ('Tyres', 'Pressures', 'Rears: drop 0.3 psi', 'press_rear/d/-0.3'),
        ('Tyres', 'Pressures', '-0.3 psi, rear only', 'press_rear/d/-0.3'),
        ('Tyres', 'Pressures', '-0.3 psi - rears', 'press_rear/d/-0.3'),
        ('Tyres', 'Pressures', 'Front only, +0.3 psi', 'press_front/d/0.3'),
        ('Suspension', 'Anti-roll bars', '+1 click, rear only', 'arb_rear/d/1'),
        ('Suspension', 'Anti-roll bars', 'Soften 1 click - rear', 'arb_rear/d/-1'),
        ('Suspension', 'Anti-roll bars', '1 click softer, rear only', 'arb_rear/d/-1'),
        ('Suspension', 'Anti-roll bars', 'Rear only, soften 1 click', 'arb_rear/d/-1'),
        ('Suspension', 'Anti-roll bars', 'Rears: 1 click softer', 'arb_rear/d/-1'),
        ('Suspension', 'Dampers', 'Fronts: +1 click', 'dampers_front/d/1'),
        ('Suspension', 'Dampers', '+1 click - front', 'dampers_front/d/1'),
        ('Suspension', 'Anti-roll bars', 'Just the rear, 1 click softer', 'arb_rear/d/-1'),
        ('Aero', 'Rear wing', 'Lower the wing: more top speed', 'rear_wing/d/-1'),
        ('Aero', 'Rear wing', 'Add wing: less oversteer', 'rear_wing/d/1'),
        ('Aero', 'Rear wing', 'Drop a click: more top speed', 'rear_wing/d/-1'),
        ('Suspension', 'Rear anti-roll bar', 'Soften the bar: more traction', 'arb_rear/d/-1'),
        ('Suspension', 'Rear anti-roll bar', 'Soften a click: more traction', 'arb_rear/d/-1'),
        ('Suspension', 'Rear anti-roll bar', 'Stiffen the bar: less understeer', 'arb_rear/d/1'),
        ('Suspension', 'Anti-roll bars', 'Soften the rear: more traction', 'arb_rear/d/-1'),
        ('Differential', 'Preload', 'Drop the preload: more rotation', 'diff_preload/d/-1'),
        ('Brakes', 'Brake bias', 'Shift bias rearward: more rotation', 'brake_bias_pct/d/-0.5'),
        ('Brakes', 'Brake bias', 'Move it to the rear: more rotation', 'brake_bias_pct/d/-0.5'),
        ('Electronics', 'TC', 'Turn it down: more drive', 'tc/d/-1'),
        ('Suspension', 'Ride height', 'Lower the car: more grip', 'rake_mm/d/-1'),
        ('Tyres', 'Hot tyre pressures', '27.5 psi', 'note'),
        ('Tyres', 'Hot tyre pressures', '27.0 to 27.4 psi on slicks', 'note'),
        ('Tyres', 'Pressures', '27.5 psi once the tyres are hot', 'note'),
        ('Tyres', 'Pressures', 'Target 27.3 psi when the tyres are hot', 'note'),
        ('Tyres', 'Pressures', '27.5 psi on hot tyres', 'note'),
        ('Tyres', 'Pressures', 'Target 27.5 psi after 3 hot laps', 'note'),
        ('Electronics', 'TC', 'Add a click - less wheelspin out of turn 2', 'tc/d/1'),
        ('Electronics', 'TC', 'Add a click, less wheelspin out of turn 2', 'tc/d/1'),
        ('Electronics', 'TC', 'Raise a click, more stability in turns 3 and 4', 'tc/d/1'),
        ('Electronics', 'ABS', 'Lower a click - more feel into turn 1', 'abs/d/-1'),
        ('Aero', 'Rear wing', 'Take a click off - more top speed on lap 1', 'rear_wing/d/-1'),
        ('Differential', 'Preload', 'Lower it a click - less wheelspin out of turn 2', 'diff_preload/d/-1'),
        ('Brakes', 'Brake bias', 'Forward a touch - less rear locking into turn 4', 'brake_bias_pct/d/0.5'),
        ('Suspension', 'Ride height', 'Raise it a touch - less bottoming at turn 3', 'rake_mm/d/1'),
        ('Tyres', 'Pressures', 'Cold - 26.5 psi', 'press_all/s/26.5'),
        ('Tyres', 'Starting pressures', 'Fronts - 26.5 psi', 'press_front/s/26.5'),
        ('Tyres', 'Starting pressures', 'Wet track - 28.0 psi', 'press_all/s/28'),
        ('Tyres', 'Starting pressures', 'Cold track - 0.2 psi higher', 'press_all/d/0.2'),
):
    r_ = item(a_, s_, c_)
    got_ = 'note' if r_[0] == 'custom' else f"{r_[0]}/{'d' if r_[1] == 'delta' else 's'}/{r_[2]:g}" if isinstance(r_[2], (int, float)) else f"{r_[0]}/s/{r_[2]}"
    check(got_ == e_, f"setup item {(a_, s_, c_)} -> {e_} (got {got_})")

check(item("Differential", "Preload", "To add stability: lower it") == ("diff_preload", "delta", -1), "reason with a verb, then a bare instruction")
check(item("Electronics", "TC", "To add stability: down a click") == ("tc", "delta", -1), "reason with a verb, then down a click")
check(item("Other", "Driving", "Lift and coast into turn 1 to save 2 litres")[0] == "custom", "a driving note is not a fuel load")

# round twenty-nine
for row, want in (
        (("Aero", "Rear wing", "- 1 click"), ("rear_wing", "delta", -1)),
        (("Aero", "Rear wing", "\u20131 click"), ("rear_wing", "delta", -1)),
        (("Electronics", "TC", "- 1 click"), ("tc", "delta", -1)),
        (("Suspension", "Rake", "\u20131 mm"), ("rake_mm", "delta", -1.0)),
        (("Suspension", "Rear anti-roll bar", "+ 1 click"), ("arb_rear", "delta", 1)),
        (("Brakes", "Brake bias", "\u20130.5 %"), ("brake_bias_pct", "delta", -0.5)),
        (("Fuel", "Starting fuel", "\u20133 litres"), ("fuel_load", "delta", -3.0)),
        (("Aero", "Rear wing", "1\u20132 clicks"), ("rear_wing", "delta", 1)),
        (("Tyres", "Starting pressures", "All four - 26.5 psi"), ("press_all", "set", 26.5)),
        (("Tyres", "Starting pressures", "Stint 1 - 26.5 psi"), ("press_all", "set", 26.5)),
        (("Tyres", "Starting pressures", "Baseline - 0.2 psi"), ("press_all", "delta", -0.2)),
        (("Tyres", "Starting pressures", "Cold - 26.5 psi"), ("press_all", "set", 26.5)),
        (("Tyres", "Pressures", "26.5 psi on a hot track"), ("press_all", "set", 26.5)),
        (("Tyres", "Pressures", "26.5 psi when the track is hot"), ("press_all", "set", 26.5)),
        (("Suspension", "Rear ride height", "-1 mm"), ("rake_mm", "delta", -1.0)),
        (("Suspension", "Ride height", "Rear: -1 mm"), ("rake_mm", "delta", -1.0)),
        (("Suspension", "Ride height", "-1 mm"), ("rake_mm", "delta", -1.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Suspension", "Ride height", "Front: -1 mm"), ("Suspension", "Ride height", "-1 mm (front)"),
            ("Suspension", "Ride height", "-1 mm, front only"), ("Suspension", "Ride height", "Fronts: -1 mm"),
            ("From the radio", "", "Front ride height: -1 mm"), ("Tyres", "Pressures", "27.5 psi once the tyres are hot"),
            ("Tyres", "Pressures", "27.5 psi on hot tyres"), ("Tyres", "Hot tyre pressures", "27.5 psi")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")

check(item("Suspension", "Ride height", "More front bite: +1 mm") == ("rake_mm", "delta", 1.0), "a benefit heading does not name the end")
check(item("Tyres", "Pressures", "All four - 0.3 psi") == ("press_all", "delta", -0.3), "all four - 0.3 psi is a drop")

# round thirty
for row, want in (
        (("Tyres", "Starting pressures", "Raise pressures - 0.3 psi"), ("press_all", "delta", 0.3)),
        (("Tyres", "Starting pressures", "Cold pressures - 0.3 psi higher"), ("press_all", "delta", 0.3)),
        (("Tyres", "Starting pressures", "Baseline - 0.2 psi"), ("press_all", "delta", -0.2)),
        (("Suspension", "Rake", "Raise 1-2 mm"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Rake", "+1-2 mm"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Rear ride height", "1-2 mm higher"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Rake", "Lower 1-2 mm"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Ride height", "Rear - lower 2 mm"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Ride height", "Rear, lower 2 mm"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Ride height", "Rear - raise 3 mm"), ("rake_mm", "delta", 3.0)),
        (("Suspension", "Ride height", "Rear - 3 mm lower"), ("rake_mm", "delta", -3.0)),
        (("Fuel", "Starting fuel", "\u201362 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "\u2013 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "\u20133 litres"), ("fuel_load", "delta", -3.0)),
        (("Aero", "Rear wing", "- 2 clicks"), ("rear_wing", "delta", -2)),
        (("Tyres", "Pressures", "26.5 psi when the track is hot"), ("press_all", "set", 26.5)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Tyres", "Pressures", "27.5 psi once the tires are hot"), ("Tyres", "Pressures", "27.5 psi when all four are hot"),
            ("Tyres", "Pressures", "27.5 psi once the slicks are hot"), ("Tyres", "Pressures", "27.5 psi once the tyres are hot")):
    check(item(*row)[0] == "custom", f"a hot target is a note: {row} (got {item(*row)})")

# round thirty-one
for row, want in (
        (("Suspension", "Rake", "-1-2 mm"), ("rake_mm", "delta", -2.0)),
        (("Suspension", "Rear ride height", "-2-3 mm"), ("rake_mm", "delta", -3.0)),
        (("Suspension", "Rake", "+1-2 mm"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Rake", "Raise 1-2 mm"), ("rake_mm", "delta", 2.0)),
        (("Brakes", "Brake bias", "+0.5-1 %"), ("brake_bias_pct", "delta", 1.0)),
        (("Fuel", "Fuel load", "Add 2-3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "Add 2 to 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "Take out 2-3 litres"), ("fuel_load", "delta", -3.0)),
        (("Fuel", "Fuel load", "Add 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "- 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "- 3 litres"), ("fuel_load", "delta", -3.0)),
        (("Brakes", "Brake cooling", "Open 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake cooling", "Close 1 click"), ("brake_ducts", "delta", -1)),
        (("Brakes", "Cooling", "Open 1 click"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake bias", "+0.5 %"), ("brake_bias_pct", "delta", 0.5)),
        (("Tyres", "Pressures", "Baseline - 0.3 psi for more grip"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Baseline - 0.3 psi (more grip)"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Raise pressures - 0.3 psi"), ("press_all", "delta", 0.3)),
        (("Tyres", "Pressures", "Cold pressures - 0.3 psi higher"), ("press_all", "delta", 0.3)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round thirty-two
for row, want in (
        (("Fuel", "Fuel load", "Reduce 64 to 60 litres"), ("fuel_load", "set", 60.0)),
        (("Fuel", "Fuel load", "Increase 58 to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "Add 2 to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "+3 to 65 litres"), ("fuel_load", "set", 65.0)),
        (("Fuel", "Fuel load", "Add 2-3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "Add 5-10 litres"), ("fuel_load", "delta", 10.0)),
        (("Fuel", "Fuel load", "Add two to three litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "+2 to +3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "-1 to -2 litres"), ("fuel_load", "delta", -2.0)),
        (("Fuel", "Fuel load", "Safety margin: +3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "Wet race: +5 litres"), ("fuel_load", "delta", 5.0)),
        (("Fuel", "Starting fuel", "Race: 62 litres"), ("fuel_load", "set", 62.0)),
        (("Suspension", "Rake", "-1\u20132 mm"), ("rake_mm", "delta", -2.0)),
        (("Brakes", "Brake bias", "-0.5\u20131 %"), ("brake_bias_pct", "delta", -1.0)),
        (("Suspension", "Rake", "Lower 1\u20132 mm"), ("rake_mm", "delta", -2.0)),
        (("Strategy", "Pit stops", "1"), ("pit_stops", "set", 1)),
        (("Strategy", "Pit stops", "Two"), ("pit_stops", "set", 2)),
        (("Strategy", "Pit stops", "1 pit stop"), ("pit_stops", "set", 1)),
        (("Strategy", "Plan", "1 pit stop, lap 14"), ("pit_stops", "set", 1)),
        (("Strategy", "Pit stops", "One stop"), ("pit_stops", "set", 1)),
        (("Strategy", "Pit stops", "None"), ("pit_stops", "set", 0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round thirty-three
for row, want in (
        (("Strategy", "Pit stop", "4 tyres and fuel"), ("custom", "set", "4 tyres and fuel")),      # no stop count given: a note
        (("Strategy", "Stop 1", "4 tyres and 40 litres"), ("custom", "set", "4 tyres and 40 litres")),      # no stop count given: a note, not "0 stops"
        (("Strategy", "Pit stop lap", "8"), ("custom", "set", "8")),      # no stop count given: a note, not "0 stops"
        (("Strategy", "Pit stop window", "8-10"), ("custom", "set", "8-10")),      # no stop count given: a note, not "0 stops"
        (("Strategy", "Pit stops", "4 tyres and fuel"), ("custom", "set", "4 tyres and fuel")),      # no stop count given: a note
        (("Strategy", "Pit stops", "1"), ("pit_stops", "set", 1)),
        (("Strategy", "Pit stops", "1 (lap 14)"), ("pit_stops", "set", 1)),
        (("Strategy", "Number of stops", "2"), ("pit_stops", "set", 2)),
        (("Strategy", "Stops", "One"), ("pit_stops", "set", 1)),
        (("Strategy", "Plan", "1 pit stop, lap 14"), ("pit_stops", "set", 1)),
        (("Fuel", "Starting fuel", "Increase by 3 litres to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Add 3 litres to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "+3 litres, so 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Reduce by 4 litres to 60 litres"), ("fuel_load", "set", 60.0)),
        (("Fuel", "Starting fuel", "59 litres \u2192 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "+1 lap of margin (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Add 1 lap of fuel (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Add 1 lap of margin: 3 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "One extra lap of fuel (+3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Add 2 laps of fuel (6 litres)"), ("fuel_load", "delta", 6.0)),
        (("Fuel", "Starting fuel", "20 laps (62 litres)"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "62 litres"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round thirty-four
for row, want in (
        (("Fuel", "Fuel load", "Carry 5 laps of fuel (14 litres)"), ("fuel_load", "set", 14.0)),
        (("Fuel", "Qualifying fuel", "+1 lap: 12 litres"), ("fuel_load", "set", 12.0)),
        (("Fuel", "Starting fuel", "Add 5 laps of fuel (14 litres)"), ("fuel_load", "set", 14.0)),
        (("Fuel", "Starting fuel", "62 litres, so 20 litres lighter than qualifying"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "62 litres, so 40 litres at the stop"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "62 litres to 18 litres at the stop"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Add 3 litres to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "+3 litres, so 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Raise from 59 litres to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Fuel load", "Add a lap of fuel (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "An extra lap of margin (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Fuel load", "+1.5 laps of margin (4 litres)"), ("fuel_load", "delta", 4.0)),
        (("Fuel", "Starting fuel", "1 lap of margin (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "+1 lap of margin (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "+3 litres on top of 59 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Add 3 litres to the 59 litres we planned"), ("fuel_load", "delta", 3.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
check(item("Fuel", "Starting fuel", "Add 3 laps of margin at 2.9 litres per lap")[:2] != ("fuel_load", "delta"), "laps at a per-lap figure is not that many litres")
check(item("From the radio", "", "Four tyres and fuel to the end")[0] != "fuel_load", "four tyres is not four litres")
steps_ = [x for x in sc._radio_steps("Increase the rear wing by one click and reduce traction control by one.")]
check(len(steps_) == 2, f"'and reduce' starts a second step (got {steps_})")

# round thirty-five
for row, want in (
        (("Fuel", "Starting fuel", "62 litres, up 3 litres from the 59 litres calculated"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "62 litres: +3 litres over the 59 litres needed"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Remove 4 litres, so 58 litres"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Starting fuel", "Take out 4 litres, so 58 litres"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Starting fuel", "Add another 3 litres to 65 litres"), ("fuel_load", "set", 65.0)),
        (("Fuel", "Starting fuel", "Plus 3 litres, so 65 litres"), ("fuel_load", "set", 65.0)),
        (("Fuel", "Fuel load", "Reduce fuel 4 litres to 58 litres"), ("fuel_load", "set", 58.0)),
        (("Fuel", "Starting fuel", "Short-fill 5 litres to 57 litres"), ("fuel_load", "set", 57.0)),
        (("Fuel", "Starting fuel", "62 litres, so 20 litres lighter than qualifying"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Allow 1 lap of margin (3 litres)"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Carry 2 laps of margin (6 litres)"), ("fuel_load", "delta", 6.0)),
        (("Fuel", "Starting fuel", "+1 lap of margin (12 litres)"), ("fuel_load", "delta", 12.0)),
        (("Fuel", "Fuel load", "Carry 5 laps of fuel (14 litres)"), ("fuel_load", "set", 14.0)),
        (("Fuel", "Starting fuel", "Drop 3 litres from the 62 litres"), ("fuel_load", "delta", -3.0)),
        (("Fuel", "Starting fuel", "Take 3 litres off the 62 litres"), ("fuel_load", "delta", -3.0)),
        (("Fuel", "Starting fuel", "Add 3 litres on top of the calculated 59 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "3 litres on top of 59 litres"), ("fuel_load", "delta", 3.0)),
        (("Fuel", "Starting fuel", "Add 3 litres to 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Fuel for 20 racing laps: 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Starting fuel", "Sixty-two litres"), ("fuel_load", "set", 62.0)),
        (("Differential", "Preload", "Loosen 1 click"), ("diff_preload", "delta", -1)),
        (("Differential", "Preload", "Open 1 click"), ("diff_preload", "delta", -1)),
        (("Differential", "Preload", "Tighten 1 click"), ("diff_preload", "delta", 1)),
        (("Differential", "Preload", "+1 click"), ("diff_preload", "delta", 1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Starting fuel", "1 extra lap of fuel"), ("Fuel", "Starting fuel", "Race distance plus 1 formation lap"),
            ("Fuel", "Starting fuel", "Enough for 2 stints"), ("From the radio", "", "For four tyres and 25 litres"),
            ("From the radio", "", "then one stop on lap 15 for 30 litres")):
    check(item(*row)[0] == "custom", f"not a fuel load: {row} (got {item(*row)})")
for line_, n_ in (("Raise TC one click to reduce wheelspin and increase traction.", 1),
                  ("Soften the rear anti-roll bar one click to reduce wheelspin and increase traction out of the hairpin.", 1),
                  ("Raise the rear wing two clicks to reduce oversteer and increase downforce.", 1),
                  ("Increase the rear wing by one click and reduce traction control by one.", 2),
                  ("Raise the rear wing one click and reduce diff preload one click.", 2)):
    got_ = list(sc._radio_steps(line_))
    check(len(got_) == n_, f"{line_!r} is {n_} step(s) (got {got_})")

# round thirty-six
def steps_(line):
    return [(st, item("From the radio", "", st)) for st in sc._radio_steps(line)]
for line_, want_ in (
        ("Reduce the rear wing two clicks and increase brake bias 0.4 percent to steady the rear under braking.",
         [("rear_wing", "delta", -2), ("brake_bias_pct", "delta", 0.4)]),
        ("Lower the rear wing one click and increase the rake 1.5 mm.", [("rear_wing", "delta", -1), ("rake_mm", "delta", 1.5)]),
        ("Pack 62 litres and bring the pressures up 0.3 PSI.", [("fuel_load", "set", 62.0), ("press_all", "delta", 0.3)]),
        ("Start with 64 litres and leave the pressures at 26.5 PSI cold.", [("fuel_load", "set", 64.0), ("press_all", "set", 26.5)]),
        ("Raise TC one click to reduce wheelspin and increase traction.", [("tc", "delta", 1)]),
        ("Raise TC one click to protect the rears and reduce traction loss.", [("tc", "delta", 1)]),
        ("Increase the rear wing by one click and reduce traction control by one.", [("rear_wing", "delta", 1), ("tc", "delta", -1)]),
        ("Start with 60 litres and pit around lap 14 for fresh mediums.", [("fuel_load", "set", 60.0)]),
        ("Mediums and 60 litres for the start.", [("tyre_compound", "set", "medium"), ("fuel_load", "set", 60.0)]),
        ("Softs and 48 kilos for the first stint.", [("tyre_compound", "set", "slick"), ("fuel_load", "set", 48.0)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom"]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Fuel", "Qualifying fuel", "Drop to 8 litres"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Qualifying fuel", "8 litres plus the out lap"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Starting fuel", "8 litres, no margin"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Starting fuel", "9.5 litres including 1 litre reserve"), ("fuel_load", "set", 9.5)),
        (("Fuel", "Fuel load", "8 kg (5 laps + 1 lap reserve)"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Qualifying fuel", "Run 8 litres, less weight is lap time"), ("fuel_load", "set", 8.0)),
        (("Aero", "Rear wing", "-two clicks"), ("rear_wing", "delta", -2)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("From the radio", "", "For four tyres and 25 litres"), ("From the radio", "", "then one stop on lap 15 for 30 litres"),
            ("Fuel", "Starting fuel", "1 extra lap of fuel")):
    check(item(*row)[0] == "custom", f"not a fuel load: {row} (got {item(*row)})")

# round thirty-seven
for line_, want_ in (
        ("Soften the rear anti-roll bar one click to settle the rear and increase traction out of turn 4.", [("arb_rear", "delta", -1)]),
        ("Raise the rear wing one click to reduce understeer in turn 3 and increase traction out of turn 4.", [("rear_wing", "delta", 1)]),
        ("Lower the wing one click for top speed and increase diff lock out of turn 2.", [("rear_wing", "delta", -1)]),
        ("Reduce the rear wing two clicks and increase brake bias 0.4 percent to steady the rear under braking.",
         [("rear_wing", "delta", -2), ("brake_bias_pct", "delta", 0.4)]),
        ("Fuel is 60 litres with one stop on lap 15.", [("fuel_load", "set", 60.0), ("pit_stops", "set", 1)]),
        ("Take 58 litres and pit on lap 14.", [("fuel_load", "set", 58.0)]),
        ("Start on the medium compound at 26.5 PSI cold.", [("tyre_compound", "set", "medium"), ("press_all", "set", 26.5)]),
        ("Trim the rear wing one click for the long straight and keep TC where it is to protect the rears.", [("rear_wing", "delta", -1)]),
        ("Fuel for the race distance with 3 litres spare.", []),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom"]
    check(got_ == want_ or (line_.startswith("Fuel is") and got_[:1] == want_[:1]), f"{line_!r} -> {want_} (got {steps_(line_)})")
for row in (("Fuel", "Fuel load", "Race distance with 3 litres spare"), ("Fuel", "Fuel load", "3 litres for the formation lap"),
            ("Fuel", "Fuel load", "Top up with 3 litres"), ("Fuel", "Fuel load", "Set the reserve to 3 litres"),
            ("Electronics", "TC", "Keep where it is to protect the rears"), ("Brakes", "Brake bias", "Keep where it is to protect the fronts"),
            ("Other", "Driving", "Lift and coast to save 2 litres"), ("From the radio", "", "Pit on lap 14 for 30 litres")):
    check(item(*row)[0] == "custom", f"nothing to change: {row} (got {item(*row)})")
for row, want in (
        (("Fuel", "Qualifying fuel", "Drop to 8 litres"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Starting fuel", "8 litres, no margin"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Starting fuel", "9.5 litres including 1 litre reserve"), ("fuel_load", "set", 9.5)),
        (("Electronics", "TC", "+1 click for turn 4"), ("tc", "delta", 1)),
        (("From the radio", "", "Increase traction out of turn 4"), ("tc", "delta", 1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round thirty-eight
for line_, want_ in (
        ("Pack 8 litres to save weight.", [("fuel_load", "set", 8.0)]),
        ("Start with 60 litres, pit on lap 15 and take 40 litres.", [("fuel_load", "set", 60.0)]),
        ("Start with 60 litres, pit on lap 15 and add 40 litres.", [("fuel_load", "set", 60.0)]),
        ("Pit on lap 15 and take 40 litres.", []),
        ("Raise the rear wing two clicks for stability and leave the front splitter alone.", [("rear_wing", "delta", 2)]),
        ("Raise the rear wing two clicks to settle the rear and leave the front splitter alone.", [("rear_wing", "delta", 2)]),
        ("Lower the rear wing one click for top speed and leave the front splitter where it is.", [("rear_wing", "delta", -1)]),
        ("Raise TC one click to reduce wheelspin and increase traction.", [("tc", "delta", 1)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Fuel", "Starting fuel", "8 litres to save weight"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Starting fuel", "Only 8 litres to save weight"), ("fuel_load", "set", 8.0)),
        (("Brakes", "Brake bias", "Keep where it is, then 0.5 % forward if the rears lock"), ("brake_bias_pct", "delta", 0.5)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Brakes", "Brake bias", "Keep where it is, the fronts are fine"), ("Brakes", "Brake bias", "Hold it, the fronts are fine"),
            ("Brakes", "Brake bias", "Keep the bias where it is, the fronts are fine"), ("Brakes", "Brake bias", "Keep where it is - the rears are stable"),
            ("Electronics", "TC", "Keep TC where it is, the rears are coping"), ("Suspension", "Rake", "Keep where it is, the rear is stable"),
            ("Suspension", "Front anti-roll bar", "Hold where it is, the front is fine"),
            ("Other", "Driving", "Lift and coast to save 2 litres")):
    got = item(*row)
    check(got[0] == "custom" or got[2] == 0, f"nothing to change: {row} (got {got})")

# round thirty-nine
for line_, want_ in (
        ("Start on 62 litres with one stop around lap 15, and add 0.3 PSI to the cold pressures.", [("fuel_load", "set", 62.0), ("press_all", "delta", 0.3)]),
        ("Start with 62 litres and pit on lap 15, put the brake ducts open one click.", [("fuel_load", "set", 62.0), ("brake_ducts", "delta", 1)]),
        ("One stop around lap 18, fuel is 58 litres.", [("pit_stops", "set", 1), ("fuel_load", "set", 58.0)]),
        ("Move brake bias 0.5 percent rearward to stop the fronts locking every lap, and add one click of rear wing.",
         [("brake_bias_pct", "delta", -0.5), ("rear_wing", "delta", 1)]),
        ("Box on lap 15 and take 40 litres.", []),
        ("Pit at the end of lap 15 and take 40 litres.", []),
        ("Pack 60 litres, box on lap 15 and take 40 litres.", [("fuel_load", "set", 60.0)]),
        ("Start with 60 litres, pit on lap 15 and take 40 litres.", [("fuel_load", "set", 60.0)]),
        ("Tighten the front anti-roll bar one click.", [("arb_front", "delta", 1)]),
        ("Go one click harder on the rear anti-roll bar.", [("arb_rear", "delta", 1)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Suspension", "Rear anti-roll bar", "1 click harder"), ("arb_rear", "delta", 1)),
        (("Suspension", "Front anti-roll bar", "2 clicks harder"), ("arb_front", "delta", 2)),
        (("Suspension", "Rear anti-roll bar", "1 click tighter"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "Soften 1 click to brake harder into turn 1"), ("arb_rear", "delta", -1)),
        (("Suspension", "Front anti-roll bar", "Soften 1 click for the tighter corners"), ("arb_front", "delta", -1)),
        (("Fuel", "Starting fuel", "8 litres to save weight"), ("fuel_load", "set", 8.0)),
        (("Fuel", "Starting fuel", "62 litres"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Fuel saving", "3 litres saved over the race"), ("Fuel", "Fuel saving", "Lift and coast, 3 litres saved"),
            ("Fuel", "Starting fuel", "5 litres saved by short-shifting"), ("Fuel", "Fuel saving", "2 litres per stint")):
    check(item(*row)[0] == "custom", f"not a fuel load: {row} (got {item(*row)})")

# round forty
for line_, want_ in (
        ("We're going to pit on lap 16 and take 45 litres.", []),
        ("Pack 70 litres, the plan is to pit on lap 16 and take 45 litres.", [("fuel_load", "set", 70.0)]),
        ("Pack 70 litres, expect to pit around lap 16, add 45 litres.", [("fuel_load", "set", 70.0)]),
        ("Pitting on lap 16, take 45 litres.", []),
        ("Loosen the rear anti-roll bar one click to make it harder to spin.", [("arb_rear", "delta", -1)]),
        ("Start with 92 litres and aim for 27.5 PSI hot.", [("fuel_load", "set", 92.0)]),
        ("Pack 92 litres with hot pressures around 27.5 PSI.", [("fuel_load", "set", 92.0)]),
        ("Rear anti-roll bar two clicks stiffer and front anti-roll bar one click softer.", [("arb_rear", "delta", 2), ("arb_front", "delta", -1)]),
        ("Front pressures down 0.2 PSI and rear pressures up 0.3 PSI.", [("press_front", "delta", -0.2), ("press_rear", "delta", 0.3)]),
        ("TC up one click and ABS down one click.", [("tc", "delta", 1), ("abs", "delta", -1)]),
        ("One stop around lap 15, take 62 litres.", [("pit_stops", "set", 1), ("fuel_load", "set", 62.0)]),
        ("We box after lap 14 with 60 litres at the start.", [("fuel_load", "set", 60.0)]),
        ("Soften the front and rear anti-roll bars one click.", [("arb_both", "delta", -1)]),
        ("Start with 60 litres, pit on lap 15 and take 40 litres.", [("fuel_load", "set", 60.0)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Suspension", "Rear anti-roll bar", "Loosen 1 click, the rear is working harder"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "1 click out, harder to spin"), ("arb_rear", "delta", -1)),
        (("Suspension", "Rear anti-roll bar", "1 click harder"), ("arb_rear", "delta", 1)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Fuel", "Fuel saving", "2 litres"), ("Fuel", "Fuel saving", "2 litres (lift and coast)"), ("Strategy", "Fuel saving", "3 litres")):
    check(item(*row)[0] == "custom", f"not a fuel load: {row} (got {item(*row)})")

for line_, want_ in (
        ("Pack 60 litres, one stop around lap 15 and take 40 litres there.", [("fuel_load", "set", 60.0), ("pit_stops", "set", 1)]),
        ("Thirty laps, one stop around lap 15, take 62 litres.", [("pit_stops", "set", 1), ("fuel_load", "set", 62.0)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")

# round forty-one
for line_, want_ in (
        ("Pack 62 litres and expect to finish with 3 litres.", [("fuel_load", "set", 62.0)]),
        ("Drop diff preload one click and expect TC to work less.", [("diff_preload", "delta", -1)]),
        ("Shift brake bias 0.5 percent rearward and expect less ABS.", [("brake_bias_pct", "delta", -0.5)]),
        ("Start with 92 litres and aim for 27.5 PSI hot.", [("fuel_load", "set", 92.0)]),
        ("Rear pressures down 0.3 PSI and traction control works 10 percent less.", [("press_rear", "delta", -0.3)]),
        ("Rear wing up two clicks and TC stays down at 2.", [("rear_wing", "delta", 2)]),
        ("Rear wing up one click and ABS no more than 3.", [("rear_wing", "delta", 1)]),
        ("TC up one click and ABS down one click.", [("tc", "delta", 1), ("abs", "delta", -1)]),
        ("Front pressures down 0.2 PSI and rear pressures up 0.3 PSI.", [("press_front", "delta", -0.2), ("press_rear", "delta", 0.3)]),
        ("Twenty laps in dry conditions, pack 62 litres for a no-stop run, you should finish with 3 litres in hand.",
         [("fuel_load", "set", 62.0), ("pit_stops", "set", 0)]),
        ("Pack 62 litres, leaving 3 litres at the flag.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you'll burn 58 litres over the distance.", [("fuel_load", "set", 62.0)]),
        ("Rear anti-roll bar one click harder to help the car rotate.", [("arb_rear", "delta", 1)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_ or (line_.startswith("Twenty") and got_[:1] == want_[:1] and len(got_) <= 2), f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Suspension", "Rear anti-roll bar", "1 click harder to help rotation"), ("arb_rear", "delta", 1)),
        (("Suspension", "Rear anti-roll bar", "1 click out, harder to spin"), ("arb_rear", "delta", -1)),
        (("Differential", "Preload", "Loosen 1 click to go with the stiffer front bar"), ("diff_preload", "delta", -1)),
        (("Tyres", "Front pressures", "Drop 0.3 psi, they ran 0.5 psi higher than target"), ("press_front", "delta", -0.3)),
        (("Tyres", "Starting pressures", "Raise 0.3 psi, the cold track means 1 psi less build-up"), ("press_all", "delta", 0.3)),
        (("Tyres", "Rear pressures", "Raise 0.2 psi, rears were 0.3 psi down"), ("press_rear", "delta", 0.2)),
        (("Tyres", "Starting pressures", "0.5 psi lower"), ("press_all", "delta", -0.5)),
        (("Fuel", "Starting fuel", "62 litres, expect to finish with 3 litres"), ("fuel_load", "set", 62.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for line_, want_ in (
        ("Two clicks more rear wing and leave the fuel at 62 litres.", [("rear_wing", "delta", 2), ("fuel_load", "set", 62.0)]),
        ("Stiffen the front anti-roll bar one click and expect a softer rear by comparison.", [("arb_front", "delta", 1)]),
        ("Pressures down 0.3 PSI all round and the rears will run 3 degrees lower.", [("press_all", "delta", -0.3)]),
        ("Rear wing up two clicks and TC up 1.", [("rear_wing", "delta", 2), ("tc", "delta", 1)]),
        ("Soften the front and rear anti-roll bars one click.", [("arb_both", "delta", -1)]),
        ("Raise the front and rear pressures 0.2 PSI.", [("press_all", "delta", 0.2)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")

# round forty-two
for line_, want_ in (
        ("Copy Strategist, you'll want two clicks less rear wing for the straights.", [("rear_wing", "delta", -2)]),
        ("With the rain coming, you should raise the rear wing two clicks.", [("rear_wing", "delta", 2)]),
        ("In the wet, you'll need TC up two clicks.", [("tc", "delta", 2)]),
        ("Twenty laps in the dry, starting P5, you'll need 62 litres on board.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps, dry track, aim for 62 litres at the start.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, put 62 litres in to finish with a lap of margin.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, you need 62 litres to finish.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, use 62 litres of fuel.", [("fuel_load", "set", 62.0)]),
        ("Fuel for the race is 62 litres leaving a small margin.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres and expect to finish with 3 litres.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you should finish with 3 litres.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres. You'll burn 58 litres over the distance.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, leaving 3 litres at the flag.", [("fuel_load", "set", 62.0)]),
        ("Your fronts ran 0.5 PSI higher than target, so drop them 0.3 PSI.", [("press_front", "delta", -0.3)]),
        ("Drop the rear pressures 0.2 PSI and front pressures up 0.2 PSI.", [("press_rear", "delta", -0.2), ("press_front", "delta", 0.2)]),
        ("Stiffen the rear anti-roll bar two clicks and front anti-roll bar one click softer.", [("arb_rear", "delta", 2), ("arb_front", "delta", -1)]),
        ("Soften the front and rear anti-roll bars one click.", [("arb_both", "delta", -1)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Starting pressures", "They ran 0.5 psi higher, drop 0.3 psi"), ("press_all", "delta", -0.3)),
        (("Tyres", "Rear pressures", "Rears were 0.3 psi down, raise 0.2 psi"), ("press_rear", "delta", 0.2)),
        (("Tyres", "Starting pressures", "Cooler track means 1 psi less build-up, so raise 0.3 psi"), ("press_all", "delta", 0.3)),
        (("Tyres", "Starting pressures", "Run 0.5 psi higher"), ("press_all", "delta", 0.5)),
        (("Tyres", "Starting pressures", "0.5 psi lower"), ("press_all", "delta", -0.5)),
        (("Tyres", "Front pressures", "Drop 0.3 psi, they ran 0.5 psi higher than target"), ("press_front", "delta", -0.3)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for line_, want_ in (
        ("Pack 62 litres, that covers the 58 litres you will burn.", [("fuel_load", "set", 62.0)]),
        ("Put 62 litres in which leaves 3 litres at the flag.", [("fuel_load", "set", 62.0)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")

# round forty-three
for line_, want_ in (
        ("Twenty laps in the dry, you'll need 62 litres to finish.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, you'll need 62 litres with a lap of margin.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps, dry, aim to start on 62 litres.", [("fuel_load", "set", 62.0)]),
        ("Copy Strategist, you'll want one click less rear wing to find time on the straights.", [("rear_wing", "delta", -1)]),
        ("Copy Strategist, you should raise TC one click to use the kerbs with confidence.", [("tc", "delta", 1)]),
        ("Copy Strategist, expect understeer in the fast stuff so soften the front anti-roll bar one click.", [("arb_front", "delta", -1)]),
        ("Twenty laps in the dry, you'll use 2.9 litres a lap so pack 62 litres.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres and expect to finish with 3 litres.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you should finish with 3 litres.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you'll burn 58 litres over the distance.", [("fuel_load", "set", 62.0)]),
        ("Soften the front anti-roll bar two clicks and the rear one click.", [("arb_front", "delta", -2), ("arb_rear", "delta", -1)]),
        ("Soften the front anti-roll bar one click and the rear two.", [("arb_front", "delta", -1), ("arb_rear", "delta", -2)]),
        ("Raise the front pressures 0.3 PSI and the rears 0.2 PSI.", [("press_front", "delta", 0.3), ("press_rear", "delta", 0.2)]),
        ("Soften the front and rear anti-roll bars one click.", [("arb_both", "delta", -1)]),
        ("Shift brake bias 0.5 percent rearward and expect less ABS.", [("brake_bias_pct", "delta", -0.5)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Pressures", "Hots are 0.5 psi higher than target, drop 0.3 psi"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Pressures rose 0.5 psi more than expected, drop 0.3 psi"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Currently 0.5 psi higher than target, drop 0.3 psi"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Wet track means 1 psi higher"), ("press_all", "delta", 1.0)),
        (("Tyres", "Pressures", "Fronts were hot so 0.3 psi lower"), ("press_front", "delta", -0.3)),
        (("Tyres", "Starting pressures", "Run 0.5 psi higher"), ("press_all", "delta", 0.5)),
        (("Tyres", "Starting pressures", "They ran 0.5 psi higher, drop 0.3 psi"), ("press_all", "delta", -0.3)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("Tyres", "Pressures", "They ran 0.5 psi higher than target"), ("From the radio", "", "The rears were 0.3 PSI down")):
    check(item(*row)[0] == "custom", f"only an observation: {row} (got {item(*row)})")

for row, want in (
        (("Tyres", "Pressures", "0.3 psi lower, they ran 0.5 psi higher than target"), ("press_all", "delta", -0.3)),
        (("Tyres", "Starting pressures", "0.3 psi lower because they ran 0.5 psi higher than target"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Start running 0.3 psi lower"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "They ran 0.5 psi higher than target, so set 26.5 psi cold"), ("press_all", "set", 26.5)),
        (("Tyres", "Front pressures", "0.2 psi higher than the rears"), ("press_front", "delta", 0.2)),
        (("Tyres", "Pressures", "Fronts run 0.5 psi higher than the rears, drop 0.3 psi"), ("press_front", "delta", -0.3)),
        (("From the radio", "", "Go 0.3 PSI lower on cold pressures because the fronts were running 0.5 PSI higher"), ("press_all", "delta", -0.3)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
for row in (("From the radio", "", "The cooler track means 0.5 PSI less build-up"), ("From the radio", "", "The heat gives you 0.5 PSI more growth"),
            ("From the radio", "", "The pressures built 1 PSI more than we planned")):
    check(item(*row)[0] == "custom", f"only an observation: {row} (got {item(*row)})")

# round forty-four
for line_, want_ in (
        ("Twenty laps in the dry, you'll need 62 litres plus a lap of margin.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, you'll need 62 litres for the finish.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, you should start with 62 litres for a lap in hand.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you should finish with 3 litres.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you'll have 5 litres left at the flag.", [("fuel_load", "set", 62.0)]),
        ("Soften the front anti-roll bar two clicks and the rear one click to calm the car over kerbs.", [("arb_front", "delta", -2), ("arb_rear", "delta", -1)]),
        ("Drop the front pressures 0.3 PSI and the rears 0.2 PSI to keep them in the window.", [("press_front", "delta", -0.3), ("press_rear", "delta", -0.2)]),
        ("Start the cold pressures 0.3 PSI lower than last time because the hots ran 0.5 PSI higher than target.", [("press_all", "delta", -0.3)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Cold pressures", "0.3 psi lower than the baseline, hots were 0.5 psi higher than target"), ("press_all", "delta", -0.3)),
        (("Tyres", "Starting pressures", "0.4 psi higher than usual, pressures were 0.5 psi lower than target in the cold"), ("press_all", "delta", 0.4)),
        (("Tyres", "Front pressures", "0.3 psi higher than the rears, the fronts ran 0.4 psi lower than target"), ("press_front", "delta", 0.3)),
        (("Tyres", "Pressures", "Hots are 0.5 psi higher than target, drop 0.3 psi"), ("press_all", "delta", -0.3)),
        (("Tyres", "Pressures", "Fronts run 0.5 psi higher than the rears, drop 0.3 psi"), ("press_front", "delta", -0.3)),
        (("Tyres", "Starting pressures", "The pressures ran 0.5 psi higher than target, so start 0.3 psi lower"), ("press_all", "delta", -0.3)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round forty-five
for line_, want_ in (
        ("Pack 62 litres, you'll have 3 litres in the tank at the end.", [("fuel_load", "set", 62.0)]),
        ("Pack 62 litres, you'll have 3 litres when you finish.", [("fuel_load", "set", 62.0)]),
        ("Twenty laps in the dry, you'll need 62 litres plus a lap of margin.", [("fuel_load", "set", 62.0)]),
        ("Raise cold pressures 0.5 PSI for 27.0 to 27.5 PSI hot.", [("press_all", "delta", 0.5)]),
        ("Drop rear cold pressures 0.4 PSI to keep them in the 27.0 to 27.5 PSI window.", [("press_rear", "delta", -0.4)]),
        ("Twenty laps in the dry, start with 62 litres and cold pressures at 26.5 PSI.", [("fuel_load", "set", 62.0), ("press_all", "set", 26.5)]),
        ("Pack 62 litres with cold pressures at 26.5 PSI.", [("fuel_load", "set", 62.0), ("press_all", "set", 26.5)]),
        ("Move brake bias 0.5 percent rearward, the bias is too far forward.", [("brake_bias_pct", "delta", -0.5)]),
        ("Add two clicks of rear wing, the wing is too low for sector two.", [("rear_wing", "delta", 2)]),
        ("Lower TC one click, TC is too high for the dry.", [("tc", "delta", -1)]),
        ("Raise diff preload one click, the diff is too open on exit.", [("diff_preload", "delta", 1)]),
        ("The rear is too loose so soften the rear anti-roll bar one click.", [("arb_rear", "delta", -1)]),
        ("Pack 62 litres, with a 3 litre buffer.", [("fuel_load", "set", 62.0)]),
        ("Pack 60 litres, box on lap 15, and fill up with 35 litres.", [("fuel_load", "set", 60.0)]),
        ("Start with 60 litres and pit around lap 14.", [("fuel_load", "set", 60.0)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Cold pressures", "Drop the fronts 0.3 psi to stay in the 27.0 to 27.4 psi window"), ("press_front", "delta", -0.3)),
        (("Tyres", "Cold pressures", "Lower all four 0.3 psi (target 27.0-27.4 psi hot)"), ("press_all", "delta", -0.3)),
        (("Tyres", "Cold pressures", "27.0 to 27.5 psi"), ("press_all", "set", 27.2)),
        (("Brakes", "Brake ducts", "Open 1 click, the ducts are too closed"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Open 1 click, no tape"), ("brake_ducts", "delta", 1)),
        (("Brakes", "Brake ducts", "Close 1 click"), ("brake_ducts", "delta", -1)),
        (("Aero", "Rear wing", "2 clicks for less drag"), ("rear_wing", "delta", -2)),
        (("Aero", "Rear wing", "2 clicks for more downforce"), ("rear_wing", "delta", 2)),
        (("Suspension", "Rake", "Lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Raise the rear 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Reduce rake 1 mm"), ("rake_mm", "delta", -1.0)),
        (("Suspension", "Anti-roll bars", "Front (turn-in): soften 1 click"), ("arb_front", "delta", -1)),
        (("Tyres", "Pressures", "Rears (hot): -0.3 psi"), ("press_rear", "delta", -0.3)),
        (("Tyres", "Compound", "Track is wet but drying: start on slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Track is wet"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round forty-six
for line_, want_ in (
        ("TC is too high, lower it one click.", [("tc", "delta", -1)]),
        ("The wing is too low, add two clicks.", [("rear_wing", "delta", 2)]),
        ("Bias is too far forward, move it 0.5 percent rearward.", [("brake_bias_pct", "delta", -0.5)]),
        ("The front anti-roll bar is too stiff, soften it two clicks.", [("arb_front", "delta", -2)]),
        ("Copy, TC is too high for the dry, so lower it one click.", [("tc", "delta", -1)]),
        ("Lower TC one click, TC is too high for the dry.", [("tc", "delta", -1)]),
        ("62 litres in the tank and 26.5 PSI cold.", [("fuel_load", "set", 62.0), ("press_all", "set", 26.5)]),
        ("Start with 62 litres on a one-stop with pressures at 26.5 PSI.", [("fuel_load", "set", 62.0), ("press_all", "set", 26.5)]),
        ("Raise cold pressures 0.5 PSI for 27.0 to 27.5 PSI hot.", [("press_all", "delta", 0.5)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Compound", "Track is dry, rain expected late: slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Line is dry, wets would overheat: slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Track is wet but drying: start on slicks"), ("tyre_compound", "set", "slick")),
        (("Suspension", "Rake", "+1 mm more front grip"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "+1 mm with the front unchanged"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "-1 mm front too pointy"), ("rake_mm", "delta", -1.0)),
        (("Suspension", "Rake", "Lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Front -1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "1 mm lower at the front"), ("rake_mm", "delta", 1.0)),
        (("Tyres", "Cold pressures", "They come up about 4 psi hot: start at 23.0 to 23.5 psi"), ("press_all", "set", 23.2)),
        (("Tyres", "Cold pressures", "Tyres add about 2 psi over a stint, so 25.0 to 25.5 psi"), ("press_all", "set", 25.2)),
        (("Tyres", "Cold pressures", "Lower all four 0.3 psi (target 27.0-27.4 psi hot)"), ("press_all", "delta", -0.3)),
        (("Tyres", "Cold pressures", "Raise all four cold pressures 0.6 PSI"), ("press_all", "delta", 0.6)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for row, want in (
        (("Tyres", "Compound", "Track is dry and no rain forecast: slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "It is dry now after the rain, slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Rain expected, start on wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Rain tyres"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is wet so no slicks"), ("tyre_compound", "set", "wet")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

for line_, want_ in (
        ("Copy. Soften the rear anti-roll bar one click, the rear anti-roll bar is too stiff for these kerbs, and add one click of rear wing.",
         [("arb_rear", "delta", -1), ("rear_wing", "delta", 1)]),
        ("The wing is too low, add two clicks.", [("rear_wing", "delta", 2)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")

# round forty-seven
for line_, want_ in (
        ("TC is too high. Drop it one click.", [("tc", "delta", -1)]),
        ("The rear wing is too low for this track. Add two clicks.", [("rear_wing", "delta", 2)]),
        ("TC is too high, turn it down one click.", [("tc", "delta", -1)]),
        ("TC's too high, lower it one click.", [("tc", "delta", -1)]),
        ("I think the rear wing is too low, add two clicks.", [("rear_wing", "delta", 2)]),
        ("TC is too high for the dry.", []),
        ("TC is too high, add one click of rear wing.", [("rear_wing", "delta", 1)]),
        ("The rear is too loose so soften the rear anti-roll bar one click.", [("arb_rear", "delta", -1)]),
        ("Raise all four by 0.5 PSI.", [("press_all", "delta", 0.5)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Compound", "Track is dry, rain coming: wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is dry, start on inters"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is drying, stay on wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is dry and no rain forecast: mediums"), ("tyre_compound", "set", "medium")),
        (("Tyres", "Compound", "Light rain, slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Raining hard, full wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "It's raining, full wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is wet but drying: stay on wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is dry, wets not needed"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Line is dry, wets would overheat: slicks"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Track is wet, slicks are out: full wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Mediums, softs if it cools"), ("tyre_compound", "set", "medium")),
        (("Tyres", "Compound", "Wets if it rains, otherwise slicks"), ("tyre_compound", "set", "slick")),
        (("Suspension", "Rake", "+1 mm to lower the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Take 1 mm out of the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Front-end grip: +1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Front: needs bite, +1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Front: lower 2 mm"), ("rake_mm", "delta", 2.0)),
        (("Suspension", "Rake", "Front - -1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Tyres", "Pressures", "Raise all four by 0.6 psi"), ("press_all", "delta", 0.6)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

check(item("Tyres", "Compound", "Track is dry but rain is coming: wets ready, start on slicks") == ("tyre_compound", "set", "slick"), "wets ready, start on slicks")

# round forty-eight
for line_, want_ in (
        ("TC is too high and I'd lower it.", [("tc", "delta", -1)]),
        ("The rear wing is too low and needs two more clicks.", [("rear_wing", "delta", 2)]),
        ("TC is too high.", []),
        ("The rears peaked at 28.0 PSI. Drop the rear pressures 0.4 PSI.", [("press_rear", "delta", -0.4)]),
        ("Pressures were 28.1 PSI last stint. Drop them 0.4 PSI.", [("press_all", "delta", -0.4)]),
        ("Set cold pressures to 26.5 PSI.", [("press_all", "set", 26.5)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Suspension", "Rake", "More rake: lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "To cure the understeer, lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Just lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Less rake: raise the front 1 mm"), ("rake_mm", "delta", -1.0)),
        (("Suspension", "Rake", "+1 mm, lower the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "+1 mm to lower the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "1 mm out of the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Take 1 mm from the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "+1 mm"), ("rake_mm", "delta", 1.0)),
        (("Tyres", "Compound", "Dry start, wets later"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Wet start, slicks at the stop"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Light rain, slicks not wets"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Damp track, inters not slicks"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Track is dry, rain coming: wets"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Pressures", "The rears peaked at 28.0 psi, drop the rears 0.4 psi"), ("press_rear", "delta", -0.4)),
        (("Tyres", "Pressures", "26.5 psi"), ("press_all", "set", 26.5)),
        (("Tyres", "Pressures", "Baseline was 27.0 psi, set 26.5 psi"), ("press_all", "set", 26.5)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
check(item("Tyres", "Pressures", "Hots peaked at 28.1 psi")[0] == "custom", "a reading is not a target")

# round forty-nine
for line_, want_ in (
        ("Make sure your cold pressures are at 26.5 PSI.", [("press_all", "set", 26.5)]),
        ("The rear anti-roll bar is too soft and I'd stiffen it two clicks.", [("arb_rear", "delta", 2)]),
        ("The brake ducts are too closed and I'd open them one click.", [("brake_ducts", "delta", 1)]),
        ("The rear anti-roll bar is too stiff so I'd soften it two clicks.", [("arb_rear", "delta", -2)]),
        ("The front is too soft and I'd stiffen the front anti-roll bar one click.", [("arb_front", "delta", 1)]),
        ("TC is too high and I'd lower it.", [("tc", "delta", -1)]),
        ("Start with 62 litres and the brake ducts one click open.", [("fuel_load", "set", 62.0), ("brake_ducts", "delta", 1)]),
        ("Pack 62 litres and TC up one click.", [("fuel_load", "set", 62.0), ("tc", "delta", 1)]),
        ("Pack 62 litres with one more click of rear wing.", [("fuel_load", "set", 62.0), ("rear_wing", "delta", 1)]),
        ("Pack 62 litres and a lap of margin.", [("fuel_load", "set", 62.0)]),
        ("Pit on lap 15 and take 40 litres.", []),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Compound", "Light rain, slicks from the start"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Dry start, wets later"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Cold pressures", "Make sure all four are at 26.5 psi"), ("press_all", "set", 26.5)),
        (("Tyres", "Pressures", "The rears peaked at 28.0 psi, drop the rears 0.4 psi"), ("press_rear", "delta", -0.4)),
        (("Suspension", "Rake", "Lower the front about 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Lower the front, 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "More, lower the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "+1 mm, lower the front"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "More rake: lower the front 1 mm"), ("rake_mm", "delta", 1.0)),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")

# round fifty
for line_, want_ in (
        ("Track temp was up so the rears peaked at 28.6 PSI, drop the rear colds 0.4 PSI.", [("press_rear", "delta", -0.4)]),
        ("Make sure your cold pressures are at 26.5 PSI.", [("press_all", "set", 26.5)]),
        ("The rear anti-roll bar is too soft and I'll stiffen it one click.", [("arb_rear", "delta", 1)]),
        ("The rear anti-roll bar is too stiff so we'll soften it one click.", [("arb_rear", "delta", -1)]),
        ("The brake ducts are too closed and I'm going to open them one click.", [("brake_ducts", "delta", 1)]),
):
    got_ = [r for _st, r in steps_(line_) if r[0] != "custom" and r[2] != 0]
    check(got_ == want_, f"{line_!r} -> {want_} (got {steps_(line_)})")
for row, want in (
        (("Tyres", "Starting pressures", "Until now they were at 27.0 psi, go to 26.5 psi"), ("press_all", "set", 26.5)),
        (("Tyres", "Starting pressures", "Lower them so they are at 26.5 psi"), ("press_all", "set", 26.5)),
        (("Suspension", "Rake", "Lower the front (about 1 mm)"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Lower the front - 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Suspension", "Rake", "Lower the front at least 1 mm"), ("rake_mm", "delta", 1.0)),
        (("Tyres", "Compound", "Rain coming, slicks and wets ready"), ("tyre_compound", "set", "slick")),
        (("Tyres", "Compound", "Heavy rain, wets with slicks ready"), ("tyre_compound", "set", "wet")),
        (("Tyres", "Compound", "Light rain, slicks from the start"), ("tyre_compound", "set", "slick")),
):
    check(item(*row) == want, f"setup item {row} -> {want} (got {item(*row)})")
check(item("Tyres", "Starting pressures", "So they were at 28.3 psi last stint")[0] == "custom", "a past reading after so")

check(item("Tyres", "Starting pressures", "So the rears were at 28.0 psi, drop 0.4 psi") == ("press_rear", "delta", -0.4), "the reading names the end")
check(item("Tyres", "Pressures", "The rears peaked at 28.0 psi, drop all four 0.4 psi") == ("press_all", "delta", -0.4), "all four after a rear reading")

# round fifty-one
for row, want in (
        (("Tyres", "Compound", "Wets with slicks on standby"), "wet"),
        (("Tyres", "Compound", "Start on wets and keep slicks ready"), "wet"),
        (("Tyres", "Compound", "Inters and slicks ready"), "wet"),
        (("Tyres", "Compound", "Replace the wets with slicks"), "slick"),
        (("Tyres", "Compound", "No wets and slicks"), "slick"),
        (("Tyres", "Compound", "Rain coming, slicks and wets ready"), "slick"),
        (("Tyres", "Compound", "Slicks and wets ready"), "slick"),
):
    check(item(*row) == ("tyre_compound", "set", want), f"setup item {row} -> {want} (got {item(*row)})")
for ch in ("Lower the front approx. 1 mm", "Lower the front \u2013 1 mm", "Lower the front of the car 1 mm", "Lower the front approximately 1 mm"):
    check(item("Suspension", "Rake", ch) == ("rake_mm", "delta", 1.0), f"rake {ch!r} (got {item('Suspension', 'Rake', ch)})")
check([r for _st, r in steps_("Start on wets with slicks on standby.") if r[0] != "custom"] == [("tyre_compound", "set", "wet")], "spoken wets with slicks on standby")

# round fifty-two
for ch, want in (
        ("Between inters and slicks: slicks", "slick"),
        ("Toss-up between wets and slicks, take the slicks", "slick"),
        ("The rain stops and slicks are the call", "slick"),
        ("Come off the wets and slicks go on", "slick"),
        ("Still some wet patches and slicks are fine", "slick"),
        ("Wets and slicks both ready, start on slicks", "slick"),
        ("Wets with slicks on standby", "wet"),
        ("Wets and slicks ready", "wet"),
        ("Start on wets and keep slicks ready", "wet"),
        ("Mediums and wets ready", "medium"),
        ("Rain coming, slicks and wets ready", "slick"),
        ("Rain coming, slicks from the start and wets ready", "slick"),
        ("Light rain, slicks from the start", "slick"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

check(item("Tyres", "Compound", "We start on wets and slicks go on at the stop") == ("tyre_compound", "set", "wet"), "slicks go on at the stop")
check(item("Tyres", "Compound", "Come off the wets and slicks go on") == ("tyre_compound", "set", "slick"), "slicks go on")

# round fifty-three
for ch, want in (
        ("Wets from the start with slicks ready", "wet"),
        ("Mediums from the start with wets ready", "medium"),
        ("Wets on the car with slicks ready", "wet"),
        ("Wets with slicks just in case", "wet"),
        ("Mediums with wets in case it rains", "medium"),
        ("Wets and slicks: slicks", "slick"),
        ("Inters and slicks, slicks", "slick"),
        ("Inters or slicks: slicks", "slick"),
        ("Inters or slicks: inters", "wet"),
        ("Wets off, slicks on", "slick"),
        ("Remove the wets, fit slicks", "slick"),
        ("Wets and inters are too slow: slicks", "slick"),
        ("Slicks, wets ready", "slick"),
        ("Wet track, slicks are too slow", "wet"),      # slicks are ruled out on a wet track (was "slick": the first tyre named)
        ("Between inters and slicks: slicks", "slick"),
        ("Slicks from the start", "slick"),
        ("Soft", "slick"),
        ("Hard, the mediums grain", "hard"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round fifty-four
for ch, want in (
        ("Take the mediums, softs won't last", "medium"),
        ("Take the slicks, wets ready", "slick"),
        ("Take the wets, slicks are too risky", "wet"),
        ("Take the wets off, slicks on", "slick"),
        ("Mediums, hards, hards", "medium"),
        ("Slicks, wets, wets", "slick"),
        ("Mediums then softs then softs", "medium"),
        ("Softs, mediums, hards available: mediums", "medium"),
        ("Soft, medium, hard: medium", "medium"),
        ("Inters or slicks: slicks.", "slick"),
        ("Inters or slicks? Slicks", "slick"),
        ("Slicks or wets? Wets", "wet"),
        ("Inters or slicks: slicks, the line is dry", "slick"),
        ("Inters or slicks: definitely slicks", "slick"),
        ("Wets or slicks: slicks from the start", "slick"),
        ("Softs or mediums? Mediums", "medium"),
        ("Wets off the car, slicks on", "slick"),
        ("Wets coming off, slicks on", "slick"),
        ("Slicks off and wets on", "wet"),
        ("Remove the slicks and fit the wets", "wet"),
        ("Remove the mediums and fit softs", "slick"),
        ("Wets off and slicks on", "slick"),
        ("Inters and slicks, slicks", "slick"),
        ("Wets and slicks both ready, start on wets", "wet"),
        ("Wets (heavy rain)", "wet"),
        ("Medium", "medium"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round fifty-five
for ch, want in (
        ("Why softs? Mediums last longer", "medium"),
        ("Softs? Mediums", "medium"),
        ("Wets? Slicks", "slick"),
        ("Inters? Slicks, the line is dry", "slick"),
        ("Stint 1: mediums, stint 2: softs, stint 3: softs", "medium"),
        ("Stint 1: slicks, stint 2: wets, stint 3: wets", "slick"),
        ("Softs won't last, mediums", "medium"),
        ("Softs won't last: mediums", "medium"),
        ("Softs overheat here, mediums", "medium"),
        ("Softs too soft, mediums", "medium"),
        ("Wets will overheat, slicks", "slick"),
        ("Hards won't warm up, mediums", "medium"),
        ("Mediums won't last, hards", "hard"),
        ("Mediums, softs won't last", "medium"),
        ("Inters or slicks: slicks - the line is dry", "slick"),
        ("Inters or slicks: it has to be slicks", "slick"),
        ("Inters or slicks: I'd go slicks", "slick"),
        ("Softs or mediums: mediums then softs", "medium"),
        ("Wets or slicks: slicks first, wets if it rains", "slick"),
        ("Wets off and go to slicks", "slick"),
        ("Take the softs off and go to mediums", "medium"),
        ("Inters or slicks? Slicks", "slick"),
        ("Slicks or wets? Wets", "wet"),
        ("Wet track, slicks are too slow", "wet"),      # slicks are ruled out on a wet track (was "slick": the first tyre named)
        ("Hard, the mediums grain", "hard"),
        ("Light rain, slicks not wets", "slick"),
        ("Take the mediums, softs won't last", "medium"),
        ("Soft, medium, hard: medium", "medium"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round fifty-six
for ch, want in (
        ("Softs or mediums: softs won't last, mediums", "medium"),
        ("Wets or slicks, wets will overheat, slicks", "slick"),
        ("Softs or mediums? Softs won't last, so start on mediums", "medium"),
        ("Inters or slicks? Slicks won't switch on, inters", "wet"),
        ("Softs or mediums? Softs to start, mediums to finish", "slick"),
        ("Softs or mediums? Mediums to start, softs to finish", "medium"),
        ("Softs or mediums? Mediums: softs overheat", "medium"),
        ("Slicks? Yes, the wets would overheat", "slick"),
        ("Softs and mediums: softs last", "medium"),
        ("Softs won't last, medium slick", "medium"),
        ("Wets will overheat, soft slick", "slick"),
        ("Softs won't last, stay on mediums", "medium"),
        ("Softs won't last, mediums are the safer bet", "medium"),
        ("Slicks won't work, full wets", "wet"),
        ("Wets off and then go to slicks", "slick"),
        ("Take off the wets and go to slicks", "slick"),
        ("Softs come off and we go to mediums", "medium"),
        ("Wets off and go back to slicks", "slick"),
        ("Wets? No. Slicks", "slick"),
        ("Slicks? No. Wets", "wet"),
        ("Medium slick: softs won't last 20 laps", "medium"),
        ("Mediums, softs won't last", "medium"),
        ("Wet track, slicks are too slow", "wet"),      # slicks are ruled out on a wet track (was "slick": the first tyre named)
        ("Softs? Mediums", "medium"),
        ("Softs or hards? Hards for the long run", "hard"),
        ("Compound: softs or mediums? Mediums", "medium"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round fifty-seven
for ch, want in (
        ("Softs won't overheat in the cold, mediums are slower", "slick"),
        ("Mediums won't overheat, softs will", "medium"),
        ("Slicks won't be a problem, wets are in the garage", "slick"),
        ("Slicks are not a risk, wets are overkill", "slick"),
        ("Wets won't overheat in this rain, slicks are a gamble", "wet"),
        ("Softs or mediums: mediums last 25 laps", "medium"),
        ("Softs or mediums: mediums last the distance", "medium"),
        ("Softs and mediums: softs last", "medium"),
        ("Softs fall off at lap 12 and we switch to mediums", "slick"),
        ("Wets go off after 5 laps and we switch to slicks", "wet"),
        ("Slicks (medium)", "medium"),
        ("Dry tyres (mediums)", "medium"),
        ("Slicks (hard compound)", "hard"),
        ("Slicks (soft)", "slick"),
        ("Start on wets and fit slicks if it dries", "wet"),
        ("Start on wets and we'll fit slicks at the stop", "wet"),
        ("Start on wets and switch to slicks when it dries", "wet"),
        ("Start on slicks and keep the wets ready", "slick"),
        ("Softs won't last, medium slick", "medium"),
        ("Softs won't last, mediums are the safer bet", "medium"),
        ("Softs won't last, stay on mediums", "medium"),
        ("Slicks won't work, full wets", "wet"),
        ("Softs won't last, mediums", "medium"),
        ("Wets (heavy rain)", "wet"),
        ("Medium slick: softs won't last 20 laps", "medium"),
        ("Take off the wets and go to slicks", "slick"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round fifty-eight
for ch, want in (
        ("Softs won't last, mediums are the safer choice", "medium"),
        ("Softs won't last, mediums are the way to go", "medium"),
        ("Softs won't last, bolt on the mediums", "medium"),
        ("Softs won't last, we'll run mediums", "medium"),
        ("Softs won't make it, mediums needed", "medium"),
        ("Wets will overheat, slicks are the way to go", "slick"),
        ("Slicks won't work in the rain, wets are a must", "wet"),
        ("Mediums won't last 30 laps, hards are the safe choice", "hard"),
        ("Softs won't last much longer than 10 laps, mediums", "medium"),
        ("Softs don't wear well, hards", "hard"),
        ("Softs won't stop overheating, mediums", "medium"),
        ("Wets aren't much good on a drying track, slicks", "slick"),
        ("Slicks are not a risk worth taking, wets", "wet"),
        ("Slicks (medium).", "medium"),
        ("Slicks (medium) for the race", "medium"),
        ("Slicks (medium, softs won't last)", "medium"),
        ("Slicks (hard) - track is 38 C", "hard"),
        ("Slicks (wets ready)", "slick"),
        ("Softs won't overheat in the cold, mediums are slower", "slick"),
        ("Mediums won't overheat, softs will", "medium"),
        ("Slicks won't be a problem, wets are in the garage", "slick"),
        ("Slicks are not a risk, wets are overkill", "slick"),
        ("Wets won't overheat in this rain, slicks are a gamble", "wet"),
        ("Mediums aren't much slower, softs are fragile", "medium"),
        ("Hards won't overheat, mediums might", "hard"),
        ("Slicks won't work, wets are needed", "wet"),
        ("Softs won't last, mediums are slower but safer", "medium"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round fifty-nine
for ch, want in (
        ("Slicks (hard to warm up, take care on lap 1)", "slick"),
        ("Slicks (mediums overheat)", "slick"),
        ("Slicks (medium)", "medium"),
        ("Slicks (medium, softs won't last)", "medium"),
        ("Slicks (hard compound)", "hard"),
        ("Slicks (medium) for the race", "medium"),
        ("Softs won't have a problem, mediums are slower", "slick"),
        ("Softs don't usually blister here, mediums are slower", "slick"),
        ("Slicks won't have a problem, wets are slower", "slick"),
        ("Softs won't last much longer than 10 laps, mediums", "medium"),
        ("Softs won't stop overheating, mediums", "medium"),
        ("Softs won't last, mediums on lap 12", "slick"),
        ("Wets won't last, slicks on lap 6", "wet"),
        ("Softs won't last, mediums will last the stint", "medium"),
        ("Softs won't last, mediums save a stop", "medium"),
        ("Softs won't last, mediums can do the distance", "medium"),
        ("Softs never last here, mediums", "medium"),
        ("Softs are no good after lap 8, mediums", "medium"),
        ("Wets no longer needed, slicks", "slick"),
        ("Slicks are no good in this, wets", "wet"),
        ("Softs won't last, mediums are the safer choice", "medium"),
        ("Softs won't overheat in the cold, mediums are slower", "slick"),
        ("Mediums won't overheat, softs will", "medium"),
        ("Softs don't wear well, hards", "hard"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round sixty
for ch, want in (
        ("Slicks have no grip in this, wets", "wet"),
        ("Slicks are hopeless in this, wets", "wet"),
        ("Softs lose grip after 8 laps, mediums", "medium"),
        ("Wets (slicks have no grip in this)", "wet"),
        ("No grip on slicks, wets", "wet"),
        ("Slicks, no grip issues expected", "slick"),
        ("Softs: no grip problems over 15 laps", "slick"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# round sixty-one
for ch, want in (
        ("Softs have no grip issues, mediums are slower", "slick"),
        ("Softs have no grip problems, hards", "slick"),
        ("Mediums have no grip issues, hards are slower", "medium"),
        ("Softs lose grip slowly here, mediums are slower", "slick"),
        ("Slicks have no grip in this, wets", "wet"),
        ("Hards have no grip, mediums", "medium"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")
for line, want in (
        ("The rears are overheating on traction, so drop rear cold pressures 0.3 PSI.", [("press_rear", "delta", -0.3)]),
        ("You're losing the rear on traction, so lower diff preload one click.", [("diff_preload", "delta", -1)]),
        ("Raise traction control one click.", [("tc", "delta", 1)]),
        ("Lower TC two clicks.", [("tc", "delta", -2)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and r[2] != 0]
    check(got == want, f"spoken {line!r} -> {want} (got {got})")
check(item("Electronics", "Traction control", "+1") == ("tc", "delta", 1), "TC row +1")
check(item("Electronics", "Traction control", "Raise one click for the wet") == ("tc", "delta", 1), "TC row raise")

# round sixty-two
for ch, want in (
        ("Softs have no grip issues but overheat after 8 laps, mediums", "medium"),
        ("Softs have no grip problems but wear too fast, hards", "hard"),
        ("Softs are quick but overheat after 8 laps, mediums", "medium"),
        ("Softs are fast but won't last, mediums", "medium"),
        ("Softs have no grip issues, mediums are slower", "slick"),
        ("Slicks but keep the wets ready", "slick"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")
for line, want in (
        ("Good traction out of the final chicane sets up the pass.", []),
        ("You'll pick up traction as the rears warm up.", []),
        ("Traction drops off after ten laps on the softs.", []),
        ("Expect less traction off line.", []),
        ("Soften the rear anti-roll bar one click, it will give you more traction.", [("arb_rear", "delta", -1)]),
        ("Raise traction control one click.", [("tc", "delta", 1)]),
        ("More traction control.", [("tc", "delta", 1)]),
        ("Turn the traction control up.", [("tc", "delta", 1)]),
        ("A click more TC.", [("tc", "delta", 1)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and r[2] != 0]
    check(got == want, f"spoken {line!r} -> {want} (got {got})")

# round sixty-three
check(item("Other", "Traction", "More") == ("tc", "delta", 1), "Traction | More")
check(item("Aids", "Traction ctrl", "Lower for the dry") == ("tc", "delta", -1), "Traction ctrl | Lower")
check(item("Driver aids", "Traction", "Raise") == ("tc", "delta", 1), "Traction | Raise")

# after 6.32: stop counts in words, strategy rows without a count, run-ups, traction tips
for row, want in (
        (("Strategy", "Plan", "Single stop on lap 18"), ("pit_stops", "set", 1)),
        (("Strategy", "Plan", "Stop once at half distance"), ("pit_stops", "set", 1)),
        (("Strategy", "Plan", "Double stop, laps 12 and 24"), ("pit_stops", "set", 2)),
        (("Strategy", "Plan", "We stop twice"), ("pit_stops", "set", 2)),
        (("Strategy", "Plan", "Non-stop"), ("pit_stops", "set", 0)),
        (("Strategy", "Pit stops", "None"), ("pit_stops", "set", 0)),
        (("Strategy", "Pit stops", "1"), ("pit_stops", "set", 1)),
        (("Strategy", "Plan", "Two-stop, softs then mediums"), ("pit_stops", "set", 2)),
        (("Strategy", "Start", "Clean first lap, no heroics"), ("custom", "set", "Clean first lap, no heroics")),
        (("Strategy", "Target lap time", "1:47.5"), ("custom", "set", "1:47.5")),
        (("Strategy", "Pit window", "Laps 13 to 16"), ("custom", "set", "Laps 13 to 16")),
        (("Fuel", "Starting fuel", "To drop 0.2 a lap, 62 litres"), ("fuel_load", "set", 62.0)),
        (("Fuel", "Use per lap", "2.9 litres"), ("fuel_per_lap", "set", 2.9)),
        (("Aero", "Rear wing", "With the softer rear bar, less"), ("rear_wing", "delta", -1)),
        (("Suspension", "Rake", "With the softer rear bar, less"), ("rake_mm", "delta", -1)),
        (("Differential", "Preload", "With the softer rear bar, lower it a click"), ("diff_preload", "delta", -1)),
        (("From the radio", "", "With the softer rear bar, open the brake ducts 1 click"), ("brake_ducts", "delta", 1)),
        (("Other", "Traction", "More"), ("tc", "delta", 1)),
        (("Other", "Traction", "Lower, the track is dry"), ("tc", "delta", -1)),
        (("Other", "Traction", "Reduce wheelspin by short-shifting"), ("custom", "set", "Reduce wheelspin by short-shifting")),
        (("Other", "Exit traction", "Lower than in practice, expect wheelspin"), ("custom", "set", "Lower than in practice, expect wheelspin")),
):
    check(item(*row) == want, f"row {row} -> {want} (got {item(*row)})")
for line, want in (
        ("Single stop on lap 18.", [("pit_stops", "set", 1)]),
        ("We stop once, on lap 18.", [("pit_stops", "set", 1)]),
        ("Plan for two stops.", [("pit_stops", "set", 2)]),
        ("Load 71 litres and plan one stop around lap 16.", [("pit_stops", "set", 1), ("fuel_load", "set", 71.0)]),
        ("Plan one stop around lap 18 and take 40 litres.", [("pit_stops", "set", 1)]),
        ("Fill to 90 litres, we stop once on lap 22 and take 55 litres.", [("fuel_load", "set", 90.0), ("pit_stops", "set", 1)]),
        ("Pack 69 litres, we stop once at half distance.", [("fuel_load", "set", 69.0), ("pit_stops", "set", 1)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(got == want, f"spoken {line!r} -> {want} (got {got})")
got = [r for _st, r in steps_("Go with 59 litres and no stop.") if r[0] != "custom"]
check(sorted(got) == [("fuel_load", "set", 59.0), ("pit_stops", "set", 0)], f"spoken no stop (got {got})")
# round sixty-four: a tyre row is read by the role of each tyre it names (chosen, ruled out, later / kept ready,
# conditional, an option of a question); the tyre for the start is the first one chosen
for ch, want in (
        # a second tyre that is kept ready or comes later is not the choice
        ("Wets first with slicks ready", "wet"), ("Wets on the grid and slicks ready", "wet"), ("Mediums with rain tyres ready", "medium"),
        ("Softs with hards in reserve", "slick"), ("Inters now and slicks later", "wet"), ("Hards with mediums for the last stint", "hard"),
        ("Wets handy, slicks on", "slick"), ("Slicks in the blankets, wets", "wet"), ("Wets on the trolley, slicks on the car", "slick"),
        ("Mediums now, softs after the pit stop", "medium"), ("Slicks from the start, inters waiting in the pits", "slick"),
        ("Wets until the stop, then slicks", "wet"), ("Qualifying: softs, race: mediums", "medium"),
        # a tyre that is ruled out is not the choice; praise is not a ruling-out
        ("Forget the wets, slicks are fine.", "slick"), ("Wets are overkill, slicks", "slick"), ("Softs are off the table, mediums", "medium"),
        ("Slicks won't work, rain tyres", "wet"), ("Softs: no, mediums", "medium"), ("Slicks? Not yet. Inters", "wet"),
        ("Neither softs nor mediums will last, hards", "hard"), ("Wets or inters will overheat, slicks", "slick"),
        ("Wets and slicks are too risky", "wet"), ("Not wets", "slick"), ("Wet track, slicks are hopeless", "wet"),
        ("Hards are a second a lap slower, mediums", "medium"), ("Slicks are suicide in this, full wets", "wet"),
        ("Never mind the softs, mediums for this one", "medium"), ("No point in wets, it's barely spitting: slicks", "slick"),
        ("Mediums are too good to ignore, softs later", "medium"), ("Softs, they won't overheat today", "slick"),
        ("Softs won't last, pit on lap 10", "slick"), ("Track is dry enough for slicks", "slick"),
        # coming off now, or coming off later
        ("Softs off and on to mediums", "medium"), ("Remove softs, fit mediums", "medium"), ("Wets on and slicks off", "wet"),
        ("Wets off once it dries, slicks on", "wet"), ("Softs come off at lap 12, mediums on", "slick"),
        ("Softs fall off at lap 12 and we switch to mediums", "slick"), ("Change the wets and fit slicks", "slick"),
        # an option list or a question, then the answer
        ("Inters or slicks = slicks", "slick"), ("Slicks or wets (wets)", "wet"), ("Inters or slicks? Slicks are a gamble, inters", "wet"),
        ("Softs or mediums. Softs won't last, mediums", "medium"), ("Softs or mediums: softs for the last stint, mediums first", "medium"),
        ("Wets and slicks ready: slicks", "slick"), ("We have softs and mediums left; mediums for the start", "medium"),
        ("Wet or dry: dry", "slick"), ("Wets? Only if it rains. Slicks", "slick"), ("Do we need inters? No", "slick"),
        ("Is it too wet for slicks? No, slicks", "slick"), ("Why softs? Mediums last longer", "medium"),
        # a stint list or an arrow: the first tyre
        ("Softs -> mediums", "slick"), ("Softs / mediums", "slick"), ("Soft-medium-medium", "slick"), ("Hard -> medium", "hard"),
        ("Softs first and mediums second", "slick"), ("Softs, mediums, softs or mediums", "slick"), ("Stint 1: wets, stint 2: slicks", "wet"),
        # which slick
        ("C3 (medium)", "medium"), ("Dry tyres (hard)", "hard"), ("Prime tyre (medium)", "medium"), ("Slicks (soft)", "slick"),
        # the weather on its own, or a tyre that only comes later, still says which kind starts
        ("Track is damp", "wet"), ("Rain has stopped, track is dry", "slick"), ("Rain due on lap 10, wets from then", "slick"),
        ("Wet start, slicks for the second stint", "wet"), ("Track will dry, slicks at the stop", "wet"),
        # words that only look like a tyre
        ("It's raining hard, so full wets from the start.", "wet"), ("Slicks unless it rains hard", "slick"),
        ("Hard as the medium grains", "hard"), ("Hard-wearing medium", "medium"), ("Slick, it is hard to see rain coming", "slick"),
):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")
for ch in ("It's a 20 lap race with a rolling start.", "Keep it tidy on lap one, the race is long.", "Rain is expected in the last ten minutes.",
           "Target 27.0 to 27.4 PSI hot on slicks with balanced brake ducts.", "No tyre change needed", "Same as last race"):
    check(item("Tyres", "Compound", ch)[0] == "custom", f"compound {ch!r} is a note (got {item('Tyres', 'Compound', ch)})")
check(item("From the radio", "", "Soften the rear anti-roll bar for the wets")[0] != "tyre_compound", "a bar change for the wets is not a tyre choice")
check(item("Tyres", "Tyre management", "Don't push too hard on the out lap")[0] == "custom", "pushing too hard is not the hard tyre")

# after 6.32: a spoken sentence gives one tyre step, read as a whole
for line, want in (
        ("Start on the mediums.", [("tyre_compound", "set", "medium")]),
        ("Hards for the first stint.", [("tyre_compound", "set", "hard")]),
        ("Go with slicks and 55 litres of fuel.", [("tyre_compound", "set", "slick"), ("fuel_load", "set", 55.0)]),
        ("Pack 52 litres and fit slicks.", [("tyre_compound", "set", "slick"), ("fuel_load", "set", 52.0)]),
        ("We'll run wets with pressures up 0.5 PSI.", [("tyre_compound", "set", "wet"), ("press_all", "delta", 0.5)]),
        ("The plan is wets and one stop.", [("tyre_compound", "set", "wet"), ("pit_stops", "set", 1)]),
        ("Start on slicks, with wets ready in the pit lane.", [("tyre_compound", "set", "slick")]),
        ("Wets or slicks? Slicks.", [("tyre_compound", "set", "slick")]),
        ("Inters, not wets.", [("tyre_compound", "set", "wet")]),
        ("It's between inters and slicks, slicks.", [("tyre_compound", "set", "slick")]),
        ("Wets for the start. We box for slicks when it dries.", [("tyre_compound", "set", "wet")]),
        ("Wets for the start, and we box for slicks when the line dries.", [("tyre_compound", "set", "wet")]),
        ("Don't risk slicks, fit the inters.", [("tyre_compound", "set", "wet")]),
        ("Do not fit wets, stay on slicks.", [("tyre_compound", "set", "slick")]),
        ("Bolt on full wet tyres.", [("tyre_compound", "set", "wet")]),
        ("Start on inters.", [("tyre_compound", "set", "wet")]),
        ("For the start, wets.", [("tyre_compound", "set", "wet")]),
        ("Run slicks with the rear wing down one click.", [("tyre_compound", "set", "slick"), ("rear_wing", "delta", -1)]),
        ("Box for slicks.", [("tyre_compound", "set", "slick")]),
        ("Don't fit wets, the track is dry.", [("tyre_compound", "set", "slick")]),
        ("A 60 minute race, start with 90 litres, pit around lap 20 for 35 litres and fresh mediums.", [("fuel_load", "set", 90.0)]),
        ("Pack 55 litres, and target 27.0 to 27.4 PSI hot on slicks with balanced brake ducts.", [("fuel_load", "set", 55.0)]),
        ("The softs are overheating, so drop rear pressures 0.3 PSI.", [("press_rear", "delta", -0.3)]),
        ("Traction drops off after ten laps on the softs.", []),
        ("Raise pressures 0.3 PSI on the wets.", [("press_all", "delta", 0.3)]),
        ("Brake hard into turn one and watch the kerbs.", []),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(got == want, f"spoken {line!r} -> {want} (got {got})")
for ch, want in (("Do not fit wets, stay on slicks", "slick"), ("Do not fit the slicks, wets", "wet"), ("Softs for qualifying, mediums for the race", "medium")):
    check(item("Tyres", "Compound", ch) == ("tyre_compound", "set", want), f"compound {ch!r} -> {want} (got {item('Tyres', 'Compound', ch)})")

# after 6.32, review round: tyres for later / if / as a description, stop counts, fuel and pressure wordings
for line, want in (
        ("Hards for the first stint. We'll stop once, on lap 22, and bolt on softs for the run to the flag. Add 4 litres just in case.",
         [("tyre_compound", "set", "hard"), ("pit_stops", "set", 1), ("fuel_load", "delta", 4.0)]),
        ("When we pit, we'll put you on the hards.", []),
        ("At the stop we go to mediums.", []),
        ("Second stint will be on the soft tyre.", []),
        ("For the final stint we'll fit softs.", []),
        ("If the rain comes we'll put inters on.", []),
        ("The hard tyre has about 30 laps of life in it.", []),
        ("Soft tyres give you about four tenths a lap over the mediums.", []),
        ("The car ahead is on old hards and struggling.", []),
        ("Your mediums will come in after two laps, be patient.", []),
        ("You could start on softs or mediums, your call.", []),
        ("Most of the grid will start on softs. We'll go the other way and start on hards. One stop.", [("tyre_compound", "set", "hard"), ("pit_stops", "set", 1)]),
        ("Your lap times on the hards were consistent. Start on the hards. Add 2 litres of fuel.", [("tyre_compound", "set", "hard"), ("fuel_load", "delta", 2.0)]),
        ("We pit twice.", [("pit_stops", "set", 2)]),
        ("Pit once, around half distance.", [("pit_stops", "set", 1)]),
        ("No stops, we run to the end.", [("pit_stops", "set", 0)]),
        ("We're not stopping today.", [("pit_stops", "set", 0)]),
        ("Don't stop the car on the kerb if you spin.", []),
        ("A two-stop is slower by ten seconds, so one stop it is.", [("pit_stops", "set", 1)]),
        ("Rivals will likely two-stop. We'll stop once and hold track position. Start on hards.", [("pit_stops", "set", 1), ("tyre_compound", "set", "hard")]),
        ("We start on the hard and go to the soft for the final stint.", [("tyre_compound", "set", "hard")]),
        ("Starting tyre: medium.", [("tyre_compound", "set", "medium")]),
        ("We'll run medium then hard.", [("tyre_compound", "set", "medium")]),
        ("Go 5 litres lighter on fuel.", [("fuel_load", "delta", -5.0)]),
        ("Put another 3 litres in.", [("fuel_load", "delta", 3.0)]),
        ("Lower tyre pressures by half a PSI all round.", [("press_all", "delta", -0.5)]),
        ("Bring the fronts down by half a PSI.", [("press_front", "delta", -0.5)]),
        ("Cold pressures should be 24.5 PSI front and 24.0 PSI rear.", [("press_front", "set", 24.5), ("press_rear", "set", 24.0)]),
        ("You'll want a bit more wing for this place. Go up one click on the rear wing. Start on softs.", [("rear_wing", "delta", 1), ("tyre_compound", "set", "slick")]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(got == want, f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch in (("Tyres", "Compound", "Hards for the final stint"), ("Tyres", "Compound", "Second stint on softs"), ("Tyres", "Compound", "Switch to mediums at the stop"),
                   ("Tyres", "Compound", "Soft or medium, driver's choice"), ("Tyres", "Notes", "Softs overheat after 6 laps"), ("Tyres", "Notes", "Hard tyre lasts around 30 laps"),
                   ("Tyres", "Tyre wear", "Mediums wear 3% per lap"), ("Tyres", "Tyre choice", "Most rivals will be on softs"), ("Strategy", "Strategy", "Plan B: two stops if deg is high")):
    check(item(a_, s_, ch)[0] == "custom", f"{a_} | {s_} | {ch!r} is a note (got {item(a_, s_, ch)})")
for s_, ch, want in (("Starting tyre", "Wets", "wet"), ("Tyres", "Start mediums, finish hards", "medium"), ("Tyre strategy", "Soft-Medium-Soft", "slick"),
                     ("Tyre strategy", "Hard first, soft last", "hard"), ("Starting tyre", "Medium", "medium")):
    check(item("Strategy", s_, ch) == ("tyre_compound", "set", want), f"Strategy | {s_} | {ch!r} -> {want} (got {item('Strategy', s_, ch)})")

for line, want in (
        ("Run full wets, the rain is not stopping.", [("tyre_compound", "set", "wet")]),
        ("We don't stop in this 12 lap race, take 38 litres.", [("pit_stops", "set", 0), ("fuel_load", "set", 38.0)]),
        ("Don't stop on the racing line.", []),
        ("Lower the rear wing one click to gain top speed and reduce fuel use by half a litre a lap.", [("rear_wing", "delta", -1)]),
        ("Run 26.8 PSI on the fronts and 26.2 PSI on the rears.", [("press_front", "set", 26.8), ("press_rear", "set", 26.2)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(got == want, f"spoken {line!r} -> {want} (got {got})")

# after 6.32, second review round
for line, want in (
        ("We'll put hards on at the stop.", []),
        ("Mediums to start, 50 litres, one stop. Take 35 litres at the stop and fit the hards.", [("tyre_compound", "set", "medium"), ("fuel_load", "set", 50.0), ("pit_stops", "set", 1)]),
        ("On the hards you should be doing low 44s.", []),
        ("Their wets were five seconds off in practice.", []),
        ("We considered wets but the track is drying fast.", []),
        ("Don't start on the hards, they won't warm up.", []),
        ("Don't stop pushing in the last sector.", []),
        ("One-stop strategy, starting on mediums. Fuel 57 litres. Watch the kerb at turn 4, don't stop the rotation there.",
         [("tyre_compound", "set", "medium"), ("pit_stops", "set", 1), ("fuel_load", "set", 57.0)]),
        ("The cars ahead will probably two-stop.", []),
        ("Car 44 is on a one-stop.", []),
        ("Fuel 63 litres. One stop on lap 22, where we'll add 28 litres.", [("fuel_load", "set", 63.0), ("pit_stops", "set", 1)]),
        ("You'll take on 25 litres when you box.", []),
        ("The second stint needs 30 litres.", []),
        ("We can go 4 kilos lighter today.", [("fuel_load", "delta", -4.0)]),
        ("Knock 2 litres off the fuel.", [("fuel_load", "delta", -2.0)]),
        ("Fuel up by 3 litres.", [("fuel_load", "delta", 3.0)]),
        ("Take an extra 3 litres.", [("fuel_load", "delta", 3.0)]),
        ("Another 4 litres on top.", [("fuel_load", "delta", 4.0)]),
        ("Put in 2 more litres.", [("fuel_load", "delta", 2.0)]),
        ("Sixty-two litres to start.", [("fuel_load", "set", 62.0)]),
        ("Softs, 35 L, no stop.", [("tyre_compound", "set", "slick"), ("fuel_load", "set", 35.0), ("pit_stops", "set", 0)]),
        ("Wets / 70 L / 1 stop.", [("tyre_compound", "set", "wet"), ("fuel_load", "set", 70.0), ("pit_stops", "set", 1)]),
        ("The pressures will come up about 2 psi over the first few laps.", []),
        ("Both fronts down 0.3 psi.", [("press_front", "delta", -0.3)]),
        ("Rear wing up 2.", [("rear_wing", "delta", 2)]),
        ("Less wing, two clicks.", [("rear_wing", "delta", -2)]),
        ("Fronts up 0.3 psi and rears down 0.2.", [("press_front", "delta", 0.3), ("press_rear", "delta", -0.2)]),
        ("Add a click of rear wing and TC up one.", [("rear_wing", "delta", 1), ("tc", "delta", 1)]),
        ("Start tyre is the medium.", [("tyre_compound", "set", "medium")]),
        ("Start on the mediums even though most of the field is on softs.", [("tyre_compound", "set", "medium")]),
        ("Start on the softer tyre.", [("tyre_compound", "set", "slick")]),
        ("Plan is a two-stopper.", [("pit_stops", "set", 2)]),
        ("No need to pit in this one.", [("pit_stops", "set", 0)]),
        ("It's a short race so we're going non-stop on softs.", [("tyre_compound", "set", "slick"), ("pit_stops", "set", 0)]),
        ("Let's fuel for the whole race, 88 litres, and not stop.", [("fuel_load", "set", 88.0), ("pit_stops", "set", 0)]),
        ("Tyres: mediums. Fuel: 60 L. Stops: 1.", [("tyre_compound", "set", "medium"), ("fuel_load", "set", 60.0), ("pit_stops", "set", 1)]),
        ("Minus 0.2 psi on the fronts.", [("press_front", "delta", -0.2)]),
        ("Set brake balance to 54.2%.", [("brake_bias_pct", "set", 54.2)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch in (("Tyres", "Second stint tyre", "Hard"), ("Tyres", "Stint 2 compound", "Medium"), ("Strategy", "Stint 2 tyre", "Hard"), ("Tyres", "Backup", "Wets in the garage if needed"),
                   ("Tyres", "Rivals", "Most starting on softs"), ("Tyres", "Rival tyres", "Softs"), ("Tyres", "Warm-up", "Hards need two laps"), ("Tyres", "Wear", "Softs drop off after 12 laps"),
                   ("Brakes", "Braking", "Brake early into T1 on cold tyres"), ("Brakes", "Braking points", "Brake at the 100 board for T1")):
    check(item(a_, s_, ch)[0] == "custom", f"{a_} | {s_} | {ch!r} is a note (got {item(a_, s_, ch)})")
for ch, want in (("Both fronts: -0.1", ("press_front", "delta", -0.1)), ("Both rears: +0.2", ("press_rear", "delta", 0.2)),
                 ("Both the fronts: -0.1", ("press_front", "delta", -0.1)), ("Both: -0.1", ("press_all", "delta", -0.1))):
    check(item("Tyres", "Starting pressures", ch) == want, f"Starting pressures | {ch} -> {want} (got {item('Tyres', 'Starting pressures', ch)})")
check(item("Aero", "Rear wing", "Down 2") == ("rear_wing", "delta", -2), "Rear wing | Down 2")
check(item("Strategy", "Pit strategy", "Not stopping") == ("pit_stops", "set", 0), "Pit strategy | Not stopping")
check(item("Strategy", "Stint 1", "Softs, 18 laps") == ("tyre_compound", "set", "slick"), "Stint 1 | Softs, 18 laps")
check(item("Fuel", "Fuel load", "Another 2 L") == ("fuel_load", "delta", 2.0), f"Fuel load | Another 2 L (got {item('Fuel', 'Fuel load', 'Another 2 L')})")

for line, want in (
        ("Copy, three clicks more rear wing, TC up two, ABS up one and soften the rear dampers two clicks.",
         [("rear_wing", "delta", 3), ("tc", "delta", 2), ("abs", "delta", 1), ("dampers_rear", "delta", -2)]),
        ("Choose between inters and slicks at the stop, start on slicks.", [("tyre_compound", "set", "slick")]),
        ("Do not pit before lap 12, and add 2 clicks of wing.", [("rear_wing", "delta", 2)]),
        ("On the harder tyre, stiffen the front anti-roll bar one click.", [("arb_front", "delta", 1)]),
        ("With the harder compound, soften the rear anti-roll bar one click.", [("arb_rear", "delta", -1)]),
        ("One stop, lap 14, four new mediums and fuel to the end.", [("pit_stops", "set", 1)]),
        ("Sixty litres at the start and one stop around lap 14.", [("pit_stops", "set", 1), ("fuel_load", "set", 60.0)]),
        ("Take 40 litres at the stop and two clicks of wing.", [("rear_wing", "delta", 2)]),
        ("Sixty litres is too much, pack 55 litres.", [("fuel_load", "set", 55.0)]),
        ("The medium compound wants 27.5 PSI hot, so start around 26.2 PSI cold.", [("press_all", "set", 26.2)]),
        ("62 litres on mediums and 26.5 PSI cold.", [("tyre_compound", "set", "medium"), ("fuel_load", "set", 62.0), ("press_all", "set", 26.5)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
check(item("Tyres", "Starting pressures", "-0.4 psi (hot track, pressures will climb)") == ("press_all", "delta", -0.4), "pressures will climb in a reason")
check(item("Fuel", "Fuel load", "8 litres plus 2 litres margin") == ("fuel_load", "set", 8.0), "8 litres plus 2 litres margin")

# after 6.32, third review round
for line, want in (
        ("A bit more fuel, say 2 litres.", [("fuel_load", "delta", 2.0)]),
        ("Top it up by 3 litres.", [("fuel_load", "delta", 3.0)]),
        ("Slicks to start. Rain may come at 40 minutes, in which case wets. Fuel 67 litres and one stop.",
         [("tyre_compound", "set", "slick"), ("fuel_load", "set", 67.0), ("pit_stops", "set", 1)]),
        ("Rivals are starting with about 70 litres.", []),
        ("The 44 car did a one-stop last year and won.", []),
        ("If there's a safety car we may switch to two stops.", []),
        ("The 7 car is starting on wets, which is a gamble. We stay on slicks.", [("tyre_compound", "set", "slick")]),
        ("Soften the rear ARB by two.", [("arb_rear", "delta", -2)]),
        ("Less preload on the diff, two steps.", [("diff_preload", "delta", -2)]),
        ("Brake ducts up two, brakes ran hot in practice.", [("brake_ducts", "delta", 2)]),
        ("Raise TC by two and ABS by one.", [("tc", "delta", 2), ("abs", "delta", 1)]),
        ("Track is wet so we start on wets.", [("tyre_compound", "set", "wet")]),
        ("Fit the wet weather tyres.", [("tyre_compound", "set", "wet")]),
        ("Tyre choice is the soft.", [("tyre_compound", "set", "slick")]),
        ("Starting compound: hard.", [("tyre_compound", "set", "hard")]),
        ("One mandatory stop, take it as late as you can.", [("pit_stops", "set", 1)]),
        ("Two mandatory pit stops in this one.", [("pit_stops", "set", 2)]),
        ("Strategy is three stops with short fuel each time.", [("pit_stops", "set", 3)]),
        ("We're planning to stop just the once.", [("pit_stops", "set", 1)]),
        ("It's a 45 minute sprint with no pit stop. Slicks. 48 litres.", [("pit_stops", "set", 0), ("tyre_compound", "set", "slick"), ("fuel_load", "set", 48.0)]),
        ("Take five litres out.", [("fuel_load", "delta", -5.0)]),
        ("Add five litres.", [("fuel_load", "delta", 5.0)]),
        ("Ten litres more than quali.", [("fuel_load", "delta", 10.0)]),
        ("Two extra litres for the formation lap.", [("fuel_load", "delta", 2.0)]),
        ("Rear pressures down 0.2.", [("press_rear", "delta", -0.2)]),
        ("Reduce tyre pressures by 0.4.", [("press_all", "delta", -0.4)]),
        ("The fronts are overheating, so lower front pressures 0.3.", [("press_front", "delta", -0.3)]),
        ("Plus 0.3 on the rear axle pressures.", [("press_rear", "delta", 0.3)]),
        ("Take two tenths of a psi out of the fronts.", [("press_front", "delta", -0.2)]),
        ("Go up a psi on all four.", [("press_all", "delta", 1.0)]),
        ("Lower the fronts by 0.3 psi and the rears by 0.1 psi.", [("press_front", "delta", -0.3), ("press_rear", "delta", -0.1)]),
        ("Front bar down one.", [("arb_front", "delta", -1)]),
        ("Rear bar up one click.", [("arb_rear", "delta", 1)]),
        ("Soften the front bar a click.", [("arb_front", "delta", -1)]),
        ("Front bar up two, rear bar down one.", [("arb_front", "delta", 2), ("arb_rear", "delta", -1)]),
        ("Front bump up one click.", [("dampers_front", "delta", 1)]),
        ("Rear rebound down two.", [("dampers_rear", "delta", -2)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch, want in (("Strategy", "Rivals", "Likely two-stopping", ("custom",)), ("Strategy", "Rival strategy", "Two stops expected", ("custom",)),
                         ("Brakes", "Front brake duct", "Open 2", ("brake_ducts", "delta", 2)), ("Strategy", "Tyre plan", "Mediums first stint, hards second", ("tyre_compound", "set", "medium")),
                         ("Tyres", "Pressures", "Drop rears 0.2", ("press_rear", "delta", -0.2)), ("Tyres", "Pressures", "Rears down 0.2", ("press_rear", "delta", -0.2))):
    check(item(a_, s_, ch)[:len(want)] == want, f"{a_} | {s_} | {ch!r} -> {want} (got {item(a_, s_, ch)})")

for line, want in (
        ("They peaked at 28.6 PSI so drop them 0.4 PSI.", [("press_all", "delta", -0.4)]),
        ("Add two laps of fuel, six litres, in case of a safety car.", [("fuel_load", "delta", 6.0)]),
        ("Soften the rear bar one click and increase TC by one.", [("arb_rear", "delta", -1), ("tc", "delta", 1)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
check(item("Suspension", "Anti-roll bars", "1 click softer - rear bar") == ("arb_rear", "delta", -1), "rear bar under an anti-roll bars setting")
check(item("Brakes", "Brake ducts", "Open 2, close 1 if cold") == ("brake_ducts", "delta", 1), "Open 2, close 1 if cold")
check(item("Other", "Notes", "1 pit stop planned") == ("pit_stops", "set", 1), "1 pit stop planned")

# after 6.32, fourth review round
for line, want in (
        ("The Audi ahead is starting on wets, keep an eye on him.", []),
        ("The BMW is likely on a two stop, so he'll be quick early.", []),
        ("The Ferrari team usually does three stops here.", []),
        ("The Mercedes behind you starts on hards and will go long. We are on mediums, stopping once.", [("tyre_compound", "set", "medium"), ("pit_stops", "set", 1)]),
        ("The McLaren will start on wets, we won't; slicks for us.", [("tyre_compound", "set", "slick")]),
        ("Your pace on the mediums in practice was strong.", []),
        ("Your pace on the hards in practice was strong. I'd start on them.", [("tyre_compound", "set", "hard")]),
        ("We have two sets of mediums and one set of hards available.", []),
        ("Later in the race we'll go to the hard compound.", []),
        ("First stop on lap 14, we'll put you on hards then.", []),
        ("Maybe we stop twice, maybe once, we'll decide during the race.", []),
        ("We're 5 litres short of making it without a stop, so one stop it is.", [("pit_stops", "set", 1)]),
        ("The tank holds 120 litres but we only need 64.", [("fuel_load", "set", 64.0)]),
        ("We do a single pit stop at half distance, taking 40 litres.", [("pit_stops", "set", 1)]),
        ("We do a single pit stop at half distance and take 40 litres there.", [("pit_stops", "set", 1)]),
        ("The wet tyre needs about 30 psi to work.", []),
        ("Dampers two softer at both ends for the bumps.", [("dampers_both", "delta", -2)]),
        ("Less preload, minus two.", [("diff_preload", "delta", -2)]),
        ("Both bars one softer for the rain.", [("arb_both", "delta", -1)]),
        ("Soften both bars by two.", [("arb_both", "delta", -2)]),
        ("The plan is to box once, around the 30 minute mark.", [("pit_stops", "set", 1)]),
        ("Rears up three tenths.", [("press_rear", "delta", 0.3)]),
        ("Set the fronts to 27.0 and the rears to 26.5.", [("press_front", "set", 27.0), ("press_rear", "set", 26.5)]),
        ("Stiffen the front dampers a click and the rears two clicks.", [("dampers_front", "delta", 1), ("dampers_rear", "delta", 2)]),
        ("Lower the pressures by 0.4 psi on the front and 0.2 on the rear.", [("press_front", "delta", -0.4), ("press_rear", "delta", -0.2)]),
        ("Front tyres down 0.2 psi, rears down 0.4.", [("press_front", "delta", -0.2), ("press_rear", "delta", -0.4)]),
        ("Minus one on the rear wing and minus one on TC.", [("rear_wing", "delta", -1), ("tc", "delta", -1)]),
        ("Rear wing up one and rake up 1 mm for more rear stability.", [("rear_wing", "delta", 1), ("rake_mm", "delta", 1.0)]),
        ("Soften the car all round: both anti-roll bars down one and dampers down one front and rear.", [("arb_both", "delta", -1), ("dampers_both", "delta", -1)]),
        ("Reduce fuel by 5 litres and pressures by 0.2 psi all round.", [("fuel_load", "delta", -5.0), ("press_all", "delta", -0.2)]),
        ("Close the ducts one click, raise pressures 0.2 on all four.", [("brake_ducts", "delta", -1), ("press_all", "delta", 0.2)]),
        ("Cold pressures 26.5 all round.", [("press_all", "set", 26.5)]),
        ("Target pressures are 27.5 hot, you were at 28.1 so come down 0.6 all round.", [("press_all", "delta", -0.6)]),
        ("Go with 3 more litres than planned.", [("fuel_load", "delta", 3.0)]),
        ("We need 2 litres more.", [("fuel_load", "delta", 2.0)]),
        ("We're going with the medium, starting fuel 61 litres, stopping once on lap 21.", [("tyre_compound", "set", "medium"), ("fuel_load", "set", 61.0), ("pit_stops", "set", 1)]),
        ("Stiffen the bars one click front and rear.", [("arb_both", "delta", 1)]),
        ("One stop around lap 15, take 62 litres.", [("pit_stops", "set", 1), ("fuel_load", "set", 62.0)]),
        ("Pressures up 0.2 and bias forward 0.5.", [("press_all", "delta", 0.2)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch, want in (("Tyres", "Notes", "Mediums grained badly in practice", ("custom",)), ("Tyres", "Notes", "Wets overheated in FP2", ("custom",)),
                         ("Suspension", "Front bar", "Two stiffer", ("arb_front", "delta", 2)), ("Tyres", "LF/RF pressure", "-0.2 psi", ("press_front", "delta", -0.2)),
                         ("Tyres", "Pressure FL/FR", "27.0 psi", ("press_front", "set", 27.0)), ("Tyres", "Pressure", "All 27.0", ("press_all", "set", 27.0)),
                         ("Differential", "Coast", "Tighten 1 click, leave the bars", ("custom",)), ("Strategy", "First stint", "15 laps on softs", ("tyre_compound", "set", "slick")),
                         ("Tyres", "Compound", "Softs won't last, mediums then", ("tyre_compound", "set", "medium"))):
    check(item(a_, s_, ch)[:len(want)] == want, f"{a_} | {s_} | {ch!r} -> {want} (got {item(a_, s_, ch)})")

for line, want in (
        ("Drop the rear pressures 0.2 PSI, they were up 0.4 and the fronts were down 0.1.", [("press_rear", "delta", -0.2)]),
        ("Raise the front pressures 0.2 PSI, hot pressures were 0.3 down and the rears 0.1 up.", [("press_front", "delta", 0.2)]),
        ("Rear pressures down 0.3 PSI and the fronts up 0.2.", [("press_rear", "delta", -0.3), ("press_front", "delta", 0.2)]),
        ("Minus one click on the rear wing and minus 0.5 percent on brake bias.", [("rear_wing", "delta", -1), ("brake_bias_pct", "delta", -0.5)]),
        ("Pit window opens on lap 15 and take 40 litres there.", []),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
got = [r for _st, r in steps_("Set cold pressures to 23.0 to 23.5 PSI, they come up 4 PSI hot.")]
check(("press_all", "set", 23.2) in got, f"a pressure range is its middle (got {got})")

# after 6.32, fifth review round
for line, want in (
        ("Slicks, 59 litres, one stop at lap 14. After the stop you'll have 40 litres to get home.", [("tyre_compound", "set", "slick"), ("fuel_load", "set", 59.0), ("pit_stops", "set", 1)]),
        ("You'll come out of the stop with 45 litres.", []),
        ("The other car started with 60 litres.", []),
        ("Our sister car is running 65 litres.", []),
        ("Last race we ran out with 2 litres to go, so save a little.", []),
        ("The tank is 110 litres on this car.", []),
        ("Use the TC dial during the race as the tyres go off.", []),
        ("Adjust the TC during the race if the rear starts to slide.", []),
        ("You can turn the ABS down later when the track dries.", []),
        ("The tyres will come up about 2 psi over the first three laps.", []),
        ("Wind the TC back two clicks.", [("tc", "delta", -2)]),
        ("Ducts one step smaller.", [("brake_ducts", "delta", -1)]),
        ("Go one smaller on the brake ducts.", [("brake_ducts", "delta", -1)]),
        ("We're not starting on slicks, it's far too wet, wets on.", [("tyre_compound", "set", "wet")]),
        ("More rear wing, plus three clicks.", [("rear_wing", "delta", 3)]),
        ("Less wing, minus two clicks.", [("rear_wing", "delta", -2)]),
        ("We'll run 78 litres and one stop. Tyre is the hard.", [("fuel_load", "set", 78.0), ("pit_stops", "set", 1), ("tyre_compound", "set", "hard")]),
        ("Tyre is the medium.", [("tyre_compound", "set", "medium")]),
        ("Our tyre is the wet.", [("tyre_compound", "set", "wet")]),
        ("Compound is the hard today.", [("tyre_compound", "set", "hard")]),
        ("I'd go medium for the first stint.", [("tyre_compound", "set", "medium")]),
        ("I'd take the hard for the start.", [("tyre_compound", "set", "hard")]),
        ("Let's start on the softer option, the medium.", [("tyre_compound", "set", "medium")]),
        ("Let's go with the harder option, the hard, for the start.", [("tyre_compound", "set", "hard")]),
        ("Add one click of wing and one click of TC.", [("rear_wing", "delta", 1), ("tc", "delta", 1)]),
        ("Take a click of wing off and a click of TC off.", [("rear_wing", "delta", -1), ("tc", "delta", -1)]),
        ("Put another click of wing on it.", [("rear_wing", "delta", 1)]),
        ("Give me another click of rear wing.", [("rear_wing", "delta", 1)]),
        ("Front anti roll bar one stiffer.", [("arb_front", "delta", 1)]),
        ("Rear anti roll bar one softer.", [("arb_rear", "delta", -1)]),
        ("Anti roll bar front up one click.", [("arb_front", "delta", 1)]),
        ("We need an extra 6 litres for the formation lap.", [("fuel_load", "delta", 6.0)]),
        ("We want an extra 3 litres as a safety margin.", [("fuel_load", "delta", 3.0)]),
        ("We run it non stop.", [("pit_stops", "set", 0)]),
        ("Knock the ABS back one.", [("abs", "delta", -1)]),
        ("Raise TC one click if it rains.", [("tc", "delta", 1)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch in (("Fuel", "Tank capacity", "120 L"), ("Fuel", "Tank size", "110 litres"), ("Fuel", "Fuel shortfall", "4 L short at current pace"), ("Fuel", "Fuel deficit", "3 L"),
                   ("Fuel", "Stint 2 fuel", "42 L"), ("Fuel", "Race fuel total", "130 L (60 start + 70 at stop)")):
    check(item(a_, s_, ch)[0] == "custom", f"{a_} | {s_} | {ch!r} is not the start load (got {item(a_, s_, ch)})")
check(item("Electronics", "TC", "Dial TC back in by 1") == ("tc", "delta", 1), "Dial TC back in by 1 adds TC")

for line, want in (
        ("Run 3 litres less than last time.", [("fuel_load", "delta", -3.0)]),
        ("TC is still too high. Drop it another click.", [("tc", "delta", -1)]),
        ("The brake ducts are too closed and need opening another click.", [("brake_ducts", "delta", 1)]),
        ("Wind the traction control back one click.", [("tc", "delta", -1)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
check(item("Fuel", "Fuel tank", "62 litres") == ("fuel_load", "set", 62.0), "Fuel tank | 62 litres is the load")
check(item("Fuel", "Tank", "Add 5 litres") == ("fuel_load", "delta", 5.0), "Tank | Add 5 litres")
check(item("Fuel", "Second stint", "45 litres")[0] == "custom", "fuel for the second stint is not the start load")

check(item("From the radio", "", "You're using 2.9 litres a lap") == ("fuel_per_lap", "set", 2.9), "spoken fuel use per lap")

# after 6.32, sixth review round
for line, want in (
        ("We're on inters for the start. Expect to switch to slicks around lap eight. One stop planned.", [("tyre_compound", "set", "wet"), ("pit_stops", "set", 1)]),
        ("Start on slicks. Rain is due around half distance, so be ready for wets. Two stops.", [("tyre_compound", "set", "slick"), ("pit_stops", "set", 2)]),
        ("Starting tyre is the medium. Hards are for the final stint. One stop only.", [("tyre_compound", "set", "medium"), ("pit_stops", "set", 1)]),
        ("Be ready for wets.", []),
        ("Fuel capacity on this car is 104 litres.", []),
        ("The Audi can only carry 95 litres.", []),
        ("Hards for the start, 72 litres, one stop on lap 25. At the stop we go to mediums and add 35 litres. Rears down 0.4 psi.",
         [("tyre_compound", "set", "hard"), ("fuel_load", "set", 72.0), ("pit_stops", "set", 1), ("press_rear", "delta", -0.4)]),
        ("Put the fuel up 3 litres.", [("fuel_load", "delta", 3.0)]),
        ("Bump the fuel up 3 litres.", [("fuel_load", "delta", 3.0)]),
        ("Give me a click more rear wing and one less on the TC.", [("rear_wing", "delta", 1), ("tc", "delta", -1)]),
        ("Lose one click of rear wing.", [("rear_wing", "delta", -1)]),
        ("Lose a click of rear wing.", [("rear_wing", "delta", -1)]),
        ("Rears were at 28 hot last run, too high. Drop them 0.5 psi. Fronts are fine.", [("press_rear", "delta", -0.5)]),
        ("Diff preload down one and TC down one.", [("diff_preload", "delta", -1), ("tc", "delta", -1)]),
        ("Wing up one and TC down one.", [("rear_wing", "delta", 1), ("tc", "delta", -1)]),
        ("Go up 0.2 psi on the fronts and down 0.2 on the rears.", [("press_front", "delta", 0.2), ("press_rear", "delta", -0.2)]),
        ("Stick 5 more litres in and pop the fronts up 0.2 psi, mate.", [("fuel_load", "delta", 5.0), ("press_front", "delta", 0.2)]),
        ("Start with 75 L on board.", [("fuel_load", "set", 75.0)]),
        ("75 L in the car.", [("fuel_load", "set", 75.0)]),
        ("We'll add 2 litres. Front bar up one.", [("fuel_load", "delta", 2.0), ("arb_front", "delta", 1)]),
        ("Fuel load is 60 litres. Actually add 3 more for the extra formation lap.", [("fuel_load", "set", 60.0), ("fuel_load", "delta", 3.0)]),
        ("Tank holds 115 litres but we'll start with 88.", [("fuel_load", "set", 88.0)]),
        ("Leaders are starting on softs. We're taking the medium. It'll come to us in the second half.", [("tyre_compound", "set", "medium")]),
        ("You'll be coming in twice.", [("pit_stops", "set", 2)]),
        ("Two-stopper, softs, softs, mediums.", [("pit_stops", "set", 2), ("tyre_compound", "set", "slick")]),
        ("Wet weather rubber on all four corners for the start.", [("tyre_compound", "set", "wet")]),
        ("Take a psi out of the rears.", [("press_rear", "delta", -1.0)]),
        ("Close the ducts one step, lose a click of wing, and add 3 litres.", [("brake_ducts", "delta", -1), ("rear_wing", "delta", -1), ("fuel_load", "delta", 3.0)]),
        ("Switch to wets, it's raining.", [("tyre_compound", "set", "wet")]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch, want in (("Aero", "Rear wing", "Increase 3", ("rear_wing", "delta", 3)), ("Suspension", "Front anti-roll bar", "Soften 2", ("arb_front", "delta", -2)),
                         ("Suspension", "Rear ARB", "Stiffen 3", ("arb_rear", "delta", 3)), ("Brakes", "Brake bias", "Increase 1", ("brake_bias_pct", "delta", 1.0)),
                         ("Tyres", "Allocation", "3 sets of mediums available", ("custom",)), ("Tyres", "Sets available", "2 new hards, 1 used medium", ("custom",))):
    check(item(a_, s_, ch)[:len(want)] == want, f"{a_} | {s_} | {ch!r} -> {want} (got {item(a_, s_, ch)})")

# after 6.32, seventh review round
for line, want in (
        ("Lower the ABS one. Lower the rear wing one. And go 2 litres lighter.", [("abs", "delta", -1), ("rear_wing", "delta", -1), ("fuel_load", "delta", -2.0)]),
        ("And add 2 litres.", [("fuel_load", "delta", 2.0)]),
        ("The Lambo next to you is light on fuel, maybe 40 litres. We've got 65 in. Don't race him early.", [("fuel_load", "set", 65.0)]),
        ("Two stops, 88 litres to start, hards first. We'll go to mediums in the middle stint.", [("pit_stops", "set", 2), ("fuel_load", "set", 88.0), ("tyre_compound", "set", "hard")]),
        ("Fuel to 59 litres, please. One stop. During the stop we change to hards.", [("fuel_load", "set", 59.0), ("pit_stops", "set", 1)]),
        ("Don't worry about the wets, we stay on slicks.", [("tyre_compound", "set", "slick")]),
        ("Traction control was cutting too much on exit yesterday.", []),
        ("If the rears start to go, come up a click on TC during the stint.", []),
        ("If it gets slippery later, go up one on the ABS.", []),
        ("During the race, come down a click on TC as the fuel burns off.", []),
        ("Rears are overheating, bleed 0.3 psi out of them.", [("press_rear", "delta", -0.3)]),
        ("Fronts are cold, add 0.4 psi to them.", [("press_front", "delta", 0.4)]),
        ("In the wet you'll want more TC. Add two clicks. Start on wets.", [("tc", "delta", 2), ("tyre_compound", "set", "wet")]),
        ("I want you on full wets when the lights go out.", [("tyre_compound", "set", "wet")]),
        ("After reviewing telemetry, I suggest lowering front tyre pressures by 0.3 psi.", [("press_front", "delta", -0.3)]),
        ("I suggest raising the front pressures by 0.3 psi.", [("press_front", "delta", 0.3)]),
        ("Rear pressures minus 0.2.", [("press_rear", "delta", -0.2)]),
        ("Take all four tyres down 0.2.", [("press_all", "delta", -0.2)]),
        ("Drop the rears 0.3.", [("press_rear", "delta", -0.3)]),
        ("Top up with an extra 2 litres.", [("fuel_load", "delta", 2.0)]),
        ("Soften the roll bars one step each end.", [("arb_both", "delta", -1)]),
        ("Box on lap 22 for fuel and tyres, that's our only stop.", [("pit_stops", "set", 1)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch, want in (("Tyre pressures", "Fronts", "Lower by 0.4", ("press_front", "delta", -0.4)), ("Tyre pressures", "Rears", "Raise by 0.2", ("press_rear", "delta", 0.2)),
                         ("Tyre strategy", "Start", "Mediums", ("tyre_compound", "set", "medium")), ("Tyre strategy", "Opening stint", "Hards", ("tyre_compound", "set", "hard"))):
    check(item(a_, s_, ch)[:len(want)] == want, f"{a_} | {s_} | {ch!r} -> {want} (got {item(a_, s_, ch)})")

for line, want in (
        ("Plus two clicks on the rear wing and plus one on traction control for the rain.", [("rear_wing", "delta", 2), ("tc", "delta", 1)]),
        ("Soften the front roll bar two clicks and the rear one click.", [("arb_front", "delta", -2), ("arb_rear", "delta", -1)]),
        ("There's too little rear wing. Add two clicks.", [("rear_wing", "delta", 2)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")

# after 6.32, eighth review round
for line, want in (
        ("Let's whip two litres out of it, we're overfuelled.", [("fuel_load", "delta", -2.0)]),
        ("Run it three litres lighter, you've been finishing with too much.", [("fuel_load", "delta", -3.0)]),
        ("Lose two litres of fuel, we're over.", [("fuel_load", "delta", -2.0)]),
        ("Three stops is the plan, each one fuel and tyres.", [("pit_stops", "set", 3)]),
        ("Car 22 is fuelled for a long first stint, about 90 litres.", []),
        ("We'll short-fill at the last stop, about 25 litres.", []),
        ("At the splash we'll throw in ten litres.", []),
        ("We'll start on the medium tyre with 66 litres of fuel. The plan is one stop around lap 19, where we'll fit hards.",
         [("tyre_compound", "set", "medium"), ("fuel_load", "set", 66.0), ("pit_stops", "set", 1)]),
        ("Driver change at the second stop, and we'll take new mediums then.", []),
        ("Should it start spitting, stay out, we're not putting wets on for a shower.", []),
        ("If the track's still wet at the start we'll go inters, otherwise slicks.", []),
        ("Your out-lap on cold slicks will be tricky.", []),
        ("The team next door gambled on slicks.", []),
        ("The wet tyre works best at 29 psi.", []),
        ("Your competitors ahead are expected to make two stops, whereas we will make one.", []),
        ("The boys in the sister car are doing three stops, we're not.", []),
        ("A one stop is possible but risky; we're committing to two stops.", [("pit_stops", "set", 2)]),
        ("Wind the bias forward a percent, you were locking rears.", [("brake_bias_pct", "delta", 1.0)]),
        ("Stick a bit more wing on it, say two clicks.", [("rear_wing", "delta", 2)]),
        ("More wing, plus three clicks, it's going to be wet.", [("rear_wing", "delta", 3)]),
        ("You can turn the TC down on the dash once the tyres are worn.", []),
        ("Bias forward half a percent and one more click of ABS.", [("brake_bias_pct", "delta", 0.5), ("abs", "delta", 1)]),
        ("Go up one click on the front bar and down one on the rear bar.", [("arb_front", "delta", 1), ("arb_rear", "delta", -1)]),
        ("Front bar up one and rear bar down one.", [("arb_front", "delta", 1), ("arb_rear", "delta", -1)]),
        ("Bung another five litres in for the safety car laps.", [("fuel_load", "delta", 5.0)]),
        ("We're adding four litres for the extra formation lap.", [("fuel_load", "delta", 4.0)]),
        ("The tank is 110 litres but we only need 70 litres for this one.", [("fuel_load", "set", 70.0)]),
        ("We're planning five stops over the six hours.", [("pit_stops", "set", 5)]),
        ("They're all pitting twice, we're pitting once.", [("pit_stops", "set", 1)]),
        ("Stop count is one.", [("pit_stops", "set", 1)]),
        ("It's a twenty minute sprint so no pit stop, just put 25 litres in and go.", [("pit_stops", "set", 0), ("fuel_load", "set", 25.0)]),
        ("Because the track temperature is high, I would suggest the hard compound for the first stint to limit degradation.", [("tyre_compound", "set", "hard")]),
        ("We start on the wet and go to the slick when a dry line appears.", [("tyre_compound", "set", "wet")]),
        ("Pop an extra half a psi in the rears.", [("press_rear", "delta", 0.5)]),
        ("Let a bit of air out of the fronts, 0.2 psi should do it.", [("press_front", "delta", -0.2)]),
        ("Stiffen up the rear sway bar one click.", [("arb_rear", "delta", 1)]),
        ("Drop the tire pressures a half pound all around.", [("press_all", "delta", -0.5)]),
        ("Knock a pound out of the rears.", [("press_rear", "delta", -1.0)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch in (("Notes", "Fuel", "Leader's car carries 70 L"), ("Tyres", "Notes", "Softs degrade after 12 laps"), ("Tyres", "Compound", "Switch to slicks when a dry line appears"),
                   ("Electronics", "TC", "Adjust on dash as tyres wear"), ("Suspension", "Ride height", "Kerbs are harsh, avoid T5 sausage")):
    check(item(a_, s_, ch)[0] == "custom", f"{a_} | {s_} | {ch!r} is a note (got {item(a_, s_, ch)})")

# after 6.32: levels for TC / ABS / wing, rows that ask for two things, a plan corrected as it is said
for line, want in (
        ("Set TC to 4.", [("tc", "set", 4)]),
        ("TC to 4 and ABS to 3.", [("tc", "set", 4), ("abs", "set", 3)]),
        ("Put the ABS on 3.", [("abs", "set", 3)]),
        ("Traction control to level 2.", [("tc", "set", 2)]),
        ("TC and ABS both to 3.", [("tc_abs", "set", 3)]),
        ("Run TC 4 and ABS 3 for the opening laps.", [("tc", "set", 4), ("abs", "set", 3)]),
        ("TC at 6 is too high, lower it one click.", [("tc", "delta", -1)]),
        ("Lower the rear wing one.", [("rear_wing", "delta", -1)]),
        ("Rear wing up one click and TC down to 3.", [("rear_wing", "delta", 1), ("tc", "set", 3)]),
        ("TC up to 6.", [("tc", "set", 6)]),
        ("Rear wing to 7.", [("rear_wing", "set", 7)]),
        ("Take the wing to 5.", [("rear_wing", "set", 5)]),
        ("TC up two.", [("tc", "delta", 2)]),
        ("Raise TC by 2.", [("tc", "delta", 2)]),
        ("Wing up 2 clicks.", [("rear_wing", "delta", 2)]),
        ("More wing.", [("rear_wing", "delta", 1)]),
        ("Leave the wing where it is.", []),
        ("TC is cutting in at turn 4.", []),
        ("We planned two stops but I've changed my mind, we're doing one.", [("pit_stops", "set", 1)]),
        ("Two stops. Actually, make it one.", [("pit_stops", "set", 1)]),
        ("Fuel to 60 litres, no, make that 65.", [("fuel_load", "set", 65.0)]),
        ("Two clicks of wing. Actually, make that three.", [("rear_wing", "delta", 3)]),
        ("We were going to do one stop but I've changed my mind, we're going non-stop.", [("pit_stops", "set", 0)]),
        ("Drop the fronts 0.3 psi, sorry, make that 0.2.", [("press_front", "delta", -0.2)]),
        ("One stop, I've changed my mind, two.", [("pit_stops", "set", 2)]),
        ("Actually, add two litres.", [("fuel_load", "delta", 2.0)]),
):
    got = [r for _st, r in steps_(line) if r[0] != "custom" and not (r[2] == 0 and r[0] != "pit_stops")]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"spoken {line!r} -> {want} (got {got})")
for a_, s_, ch, want in (
        ("Tyres", "Pressures", "Fronts +0.3 psi, rears -0.2 psi", [("press_front", "delta", 0.3), ("press_rear", "delta", -0.2)]),
        ("Tyres", "Pressures", "Front 26.8 psi / Rear 26.2 psi", [("press_front", "set", 26.8), ("press_rear", "set", 26.2)]),
        ("Strategy", "Plan", "1-stop, Medium to Hard", [("pit_stops", "set", 1), ("tyre_compound", "set", "medium")]),
        ("Strategy", "Stint plan", "Medium 20 laps, Hard 25 laps", [("tyre_compound", "set", "medium")]),
        ("Strategy", "Race plan", "Non-stop on hards", [("pit_stops", "set", 0), ("tyre_compound", "set", "hard")]),
        ("Strategy", "Plan", "One stop, 62 litres, start on mediums", [("pit_stops", "set", 1), ("tyre_compound", "set", "medium"), ("fuel_load", "set", 62.0)]),
        ("Suspension", "Anti-roll bars", "Front +1, rear -1", [("arb_front", "delta", 1), ("arb_rear", "delta", -1)]),
        ("Electronics", "TC / ABS", "TC 4, ABS 3", [("tc", "set", 4), ("abs", "set", 3)]),
        ("Electronics", "Aids", "TC +1 and ABS -1", [("tc", "delta", 1), ("abs", "delta", -1)]),
        ("Electronics", "TC", "+1, ABS unchanged", [("tc", "delta", 1)]),
        ("Electronics", "TC", "4", [("tc", "set", 4)]),
        ("Electronics", "ABS", "Set to 3", [("abs", "set", 3)]),
        ("Electronics", "TC", "Raise to 5", [("tc", "set", 5)]),
        ("Electronics", "TC", "+1", [("tc", "delta", 1)]),
        ("Aero", "Rear wing", "6", [("rear_wing", "set", 6)]),
        ("Aero", "Rear wing", "Set to 7", [("rear_wing", "set", 7)]),
        ("Aero", "Rear wing", "+2", [("rear_wing", "delta", 2)]),
        ("Aero", "Rear wing", "No change", [("rear_wing", "delta", 0)]),
        ("Electronics", "TC", "Set TC to 5 to reduce wheelspin", [("tc", "set", 5)]),
        ("Electronics", "TC", "Raise to level 5", [("tc", "set", 5)]),
        ("Fuel", "Start fuel", "62 L, add 2 if wet", [("fuel_load", "set", 62.0)]),
        ("Strategy", "Plan", "2-stop, tyres and fuel on laps 14 and 28", [("pit_stops", "set", 2)]),
        ("Strategy", "Plan", "1-stop, about 95 litres for the race", [("pit_stops", "set", 1)]),
        ("Aero", "Rear wing", "+1 click to balance the softer front bar", [("rear_wing", "delta", 1)]),
        ("Electronics", "TC", "+1 click now the wing is lower", [("tc", "delta", 1)]),
        ("Brakes", "Brake bias", "+1.0 % to get more traction", [("brake_bias_pct", "delta", 1.0)]),
        ("Differential", "Preload", "-1 click, we are on a 1-stop", [("diff_preload", "delta", -1)]),
        ("Electronics", "TC", "Current - 1", [("tc", "delta", -1)]),
        ("Aero", "Rear wing", "Current + 2", [("rear_wing", "delta", 2)]),
        ("Electronics", "ABS", "Baseline minus 1", [("abs", "delta", -1)]),
        ("Tyres", "Pressures", "Current - 0.3 psi", [("press_all", "delta", -0.3)]),
        ("Brakes", "Bias", "+0.5% and ducts open one", [("brake_bias_pct", "delta", 0.5), ("brake_ducts", "delta", 1)]),
        ("Aero", "Rear wing", "+1 click, then soften the rear bar one click", [("rear_wing", "delta", 1), ("arb_rear", "delta", -1)]),
        ("Aero", "Rear wing", "+1 click and TC up one", [("rear_wing", "delta", 1), ("tc", "delta", 1)]),
        ("Aero", "Rear wing", "+2, bias 1% forward", [("rear_wing", "delta", 2), ("brake_bias_pct", "delta", 1.0)]),
        ("Aero", "Rear wing", "+1 click, then soften rear ARB if needed", [("rear_wing", "delta", 1)]),
        ("Aero", "Rear wing", "+1 click instead of softening the rear ARB", [("rear_wing", "delta", 1)]),
        ("Aero", "Rear wing", "+1 click, 2 steps of TC already added", [("rear_wing", "delta", 1)]),
        ("Brakes", "Brake bias", "Hold the bias where it is and raise ABS one click", [("abs", "delta", 1)]),
        ("Tyres", "Compound", "Medium, 1-stop race", [("tyre_compound", "set", "medium"), ("pit_stops", "set", 1)]),
        ("Aero", "Rear wing", "+1 click, helps the rear tyres", [("rear_wing", "delta", 1)]),
):
    got = [(r["key"], r["op"], r["val"]) for r in sc.SetupApplier.parse_items(a_, s_, ch)]
    check(sorted(map(str, got)) == sorted(map(str, want)), f"row {a_} | {s_} | {ch!r} -> {want} (got {got})")
A_ = sc.SetupApplier
check(A_.live_commands({"key": "tc", "op": "set", "val": 4}) == [(15, 2, 4.0)], "TC level goes to the car as a set")
check(A_.live_commands({"key": "tc_abs", "op": "set", "val": 3}) == [(15, 2, 3.0), (16, 2, 3.0)], "TC and ABS levels both set")
check(A_.live_commands({"key": "rear_wing", "op": "set", "val": 6}) == [(7, 2, 6.0)], "wing position goes to the car as a set")
check(A_.live_commands({"key": "tc", "op": "delta", "val": 1}) == [(15, 0, 1)], "TC clicks still go as clicks")
check(A_._row_commands({"items": [("Tyres", "Pressures", "Fronts +0.3 psi, rears -0.2 psi")]}, 0) == [(2, 1, 0.3), (3, 1, 0.3), (4, 1, -0.2), (5, 1, -0.2)], "both halves of a row reach the car")
st_ = {"tc": 3, "abs": 3, "rear_wing": 6}
A_._apply_act(st_, {"key": "tc", "op": "set", "val": 5}); A_._apply_act(st_, {"key": "rear_wing", "op": "set", "val": 2}); A_._apply_act(st_, {"key": "abs", "op": "delta", "val": -1})
check(st_ == {"tc": 5, "abs": 2, "rear_wing": 2}, f"levels set, clicks added (got {st_})")

r_ = sc.SetupApplier.parse_item("Electronics", "Traction control", "1 to cut wheelspin off the hairpin")
check(r_["key"] == "custom" and "Unclear" in r_["badge"], f"a number that could be a level or clicks says so (got {r_})")
check(sc.SetupApplier.parse_item("Aero", "Rear wing", "3")["badge"] == "Wing set to 3 ✓" and sc.SetupApplier.parse_item("Aero", "Rear wing", "+3")["badge"] == "Wing +3 ✓",
      "the badge tells a level from clicks")

# a bare number under a wing / TC heading: a level by default, clicks if the driver says so
sh_ = {"items": [("Aero", "Rear wing", "3"), ("Electronics", "TC", "2 for the wet"), ("Electronics", "ABS", "Set to 3"), ("Aero", "Rear wing", "+2"),
                 ("Electronics", "TC", "4 (was 6)"), ("Aero", "Rear wing", "12")], "applied": {0, 1}}
check(A_.row_readings(sh_, 0) == ("wing position 3", "+3 clicks") and A_.row_readings(sh_, 1) == ("level 2", "+2 clicks"), f"a bare number has two readings (got {A_.row_readings(sh_, 0)}, {A_.row_readings(sh_, 1)})")
check(all(A_.row_readings(sh_, i) is None for i in (2, 3, 4, 5)), "\"Set to 3\", \"+2\", \"4 (was 6)\" and a big number have one reading")
st_, bd_ = A_.compute_state(sh_)
check(st_["rear_wing"] == 3 and st_["tc"] == 2 and bd_[0] == "Wing set to 3 ✓", f"read as levels by default (got {st_['rear_wing']}, {st_['tc']}, {bd_[0]})")
check(A_._row_commands(sh_, 0) == [(7, 2, 3.0)], "the level goes to the car as a set")
check(not A_.set_reading(sh_, 0, True) and not sh_.get("as_clicks"), "an applied row keeps its reading until it's unticked")
sh_["applied"] = set()
check(A_.set_reading(sh_, 0, True) and A_.set_reading(sh_, 1, True) and not A_.set_reading(sh_, 2, True), "the driver can switch a bare number to clicks, and nothing else")
sh_["applied"] = {0, 1}
st_, bd_ = A_.compute_state(sh_)
base_ = A_.BASELINE
check(st_["rear_wing"] == base_["rear_wing"] + 3 and st_["tc"] == base_["tc"] + 2 and bd_[0] == "Wing +3 ✓", f"switched: three clicks more (got {st_['rear_wing']}, {st_['tc']}, {bd_[0]})")
check(A_._row_commands(sh_, 0) == [(7, 0, 3)] and A_._row_commands(sh_, 1) == [(15, 0, 2)], "switched: clicks go to the car")
check(A_.row_readings(sh_, 0) == ("+3 clicks", "wing position 3"), "the row says which reading it has")
sh_["applied"] = set()
check(A_.set_reading(sh_, 0, False) and A_._row_commands(sh_, 0) == [(7, 2, 3.0)], "and it switches back")

# --- the greeting after a session whose only lap wasn't clean (6.37) ----------------------------------------
from _common import headless_coach  # noqa: E402
_c, v_, c_ = headless_coach(sc)
heard = []
v_.say = lambda text, *a, **k: heard.append(str(text))
key_ = ("ACC", "Spa", "Audi R8")
n_ = 200
c_.key, c_.ref, c_.best_time, c_.ref_source, c_.ref_provisional = key_, {
    "speed": [150.0] * n_, "thr": [1.0] * n_, "brk": [0.0] * n_, "steer": [0.0] * n_, "t": [i * 0.7 for i in range(n_)]}, 140.0, "own", True
c_.corners = [(20, 40, 30)]
c_.load = lambda: True
c_.reset_session = lambda: None
c_.key = None
try:
    c_.update(sc.Frame("ACC", "Spa", "Audi R8", 0, 0.01, 50.0, 0.2, 0.0, 0.0, 2, 4000.0, 1.0, 0.0, False, False, track_len=7000.0), 1000.0)
except TypeError as e:
    heard.append(f"crashed: {e}")
check(any("no clean lap here yet, so I'm working from your 2 20.0" in h for h in heard), f"no clean lap yet: a proper greeting ({heard})")

done()
