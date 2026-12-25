"""Found by the second review of the whole app: race questions with no instant answer, orders understood the wrong way
round, amounts read from the reason in a setup row, and AI text that can't be spoken."""
import json
import os
import tempfile
import types

from _common import check, done, headless_coach, load

sc = load()
F = lambda **k: sc.Frame(**{**dict(game="LMU", track="Spa", car="Ferrari 296 GT3", laps_done=4, pct=0.4, speed=180.0, throttle=1.0, brake=0.0,
                                  steer=0.0, gear=4, rpm=7000.0, cur_time=50.0, last_time=139.0, in_pit=False, off_track=False, fuel=40.0,
                                  track_len=7004.0, session="race", position=5, cars=20, fuel_cap=110.0), **k})


def talk(f=None, hist=(), best=None, **cfg):
    conf = sc.load_config()
    conf.update(driver_name="Jo", shared_refs=False, crew_chatter="off", openai_api_key="", **cfg)
    conf, voice, c = headless_coach(sc, conf)
    conv = sc.Conversation(conf, c, voice, sc.NullOverlay())
    if f is not None:
        c.update(f, 1000.0)
        c.last_frame = f
    c.history = [{"time": t, "corners": {}, "fuel": 3.0} for t in hist]
    if best:
        c.own_best = lambda: best
    return conv, c, conf


# --- 1. race questions are answered from the sim, without an AI key -------------------------------------------------
conv, c, conf = talk(F(race_laps=12, gap_ahead=1.5, gap_behind=2.2, rain=0.0, rain_in_10=0.0, rain_in_30=0.6, penalty_s=5, track_limits=2))
for q, words in (("what position am i in", ("P5 of 20", "1.5 seconds")), ("where am i", ("P5",)), ("what's my position", ("P5",)),
                 ("how many laps left", ("8 laps to go",)), ("how many laps to go", ("8 laps",)), ("is it going to rain", ("dry now", "within half an hour")),
                 ("will it rain", ("within half an hour",)), ("do i have a penalty", ("5 seconds", "2 track limits")), ("any penalties", ("5 seconds",))):
    a = conv.local(q) or ""
    check(all(w in a for w in words), f"{q!r}: {a!r}")
check("last lap" in (talk(F(race_laps=12, laps_done=11))[0].local("how many laps left") or ""), "on the last lap, that's what it says")
a = talk(F(session="practice", time_left=1500.0))[0].local("how much time is left") or ""
check("25 minutes" in a, f"time left in practice: {a!r}")
conv0 = talk(F(position=0, cars=0, rain=None))[0]
check("isn't giving" in conv0.local("what position am i in") and "doesn't give me the weather" in conv0.local("is it going to rain")
      and "doesn't tell me" in conv0.local("do i have a penalty"), "a sim that doesn't say: so SimCoach doesn't guess")
for q in ("how do i avoid a penalty", "should i worry about rain", "what tyres for the rain", "how many laps left on these tyres"):
    a = conv.local(q)
    check(a is None or not any(w in a for w in ("P5", "5 seconds of", "to go, counting")), f"{q!r} isn't one of those: {a!r}")
s = c.summary()
check(s["session"] == "race" and s["position"] == 5 and s["cars"] == 20 and s["race_laps"] == 12 and s["laps_to_go"] == 7.6
      and s["time_penalty_s"] == 5 and s["track_limits_warnings"] == 2 and s["rain_in_30_min"] == 0.6, "the AI is told the same facts")
json.dumps(s)
check("session" not in talk()[1].summary(), "...and nothing is made up before the first frame")

# --- 2. whose lap, and which one --------------------------------------------------------------------------------------
conv, c, conf = talk(F(race_laps=12), hist=(141.0, 139.5, 140.2), best=139.5)
check("2 21.0" in conv.local("what was my first lap time"), "my first lap time")
check("2 19.5" in conv.local("what was my lap time two laps ago"), "two laps ago")
check("that far back" in conv.local("what was my lap time nine laps ago"), "nine laps ago: there isn't one")
for q in ("what was the leader's last lap", "who has the best lap", "what was his last lap time"):
    a = conv.local(q) or ""
    check("2 20.2" not in a and "2 19.5" not in a, f"{q!r} isn't answered with my own lap: {a!r}")
check(conv.local("what's my best time in turn 3") is None, "a corner's best isn't the lap's")
check("2 20.2" in conv.local("last lap time") and "2 19.5" in conv.local("best lap") and "2 20.2" in conv.local("what was my last lap"), "my own laps still are")
a = conv.local("how far off my best am i") or ""
check("off your best" in a, f"how far off my best: {a!r}")

# --- 3. before the first frame ------------------------------------------------------------------------------------------
conv, c, conf = talk()
for q in ("suggest a setup", "show the setup sheet", "apply the setup"):
    check((conv.local(q) or "").startswith("Get in the car first"), f"{q!r} with no car yet")
check(c.past_sessions() == [], "no car: no earlier sessions, and no crash")

# --- 4. on and off --------------------------------------------------------------------------------------------------------
conv, c, conf = talk(F())
for q, was, now in (("i don't want braking tones", "all", "off"), ("i don't need the braking tones", "all", "off"), ("mute the braking tones", "all", "off"),
                    ("disable braking tones", "all", "off"), ("don't turn off the braking tones", "all", "all"), ("the braking tones are too loud", "all", "all"),
                    ("braking tones on", "off", "focus"), ("turn the braking tones back on", "off", "focus"), ("braking tones off", "all", "off")):
    conf["brake_callouts"] = was
    conv.local(q)
    check(conf["brake_callouts"] == now, f"{q!r}: {was} -> {conf['brake_callouts']}")
for q, was, now in (("disable split deltas", True, False), ("mute the split deltas", True, False), ("don't turn off the split deltas", True, True),
                    ("the split deltas are too loud", False, False), ("split deltas on", False, True), ("split deltas", False, True), ("no split deltas", True, False)):
    conf["split_callouts"] = was
    conv.local(q)
    check(conf["split_callouts"] == now, f"{q!r}: {was} -> {conf['split_callouts']}")


# --- 5 and 6. flags and rain ------------------------------------------------------------------------------------------------
def crew_said(frames):
    conf = sc.load_config()
    conf.update(driver_name="Jo", crew_chatter="off")
    conf, voice, c = headless_coach(sc, conf)
    said, t = [], 1000.0
    c.crew.say = lambda role, text, *a, **k: said.append(text) or True
    for f, call in frames:
        t += 1.0
        call(c.crew, f, t)
    return said


fl = lambda *flags: crew_said([(F(flag=x), lambda cr, f, t: cr.flags(f, t)) for x in flags for _ in (0, 1)])
check(not any("Green" in s for s in fl("fcy", "yellow")), "a full course yellow that becomes a local yellow isn't green")
check(any("Green" in s for s in fl("fcy", "yellow", None)), "...it's green once the yellow goes")
check(any("Green" in s for s in fl("sc", None)) and any("Green" in s for s in fl("sc", "blue")), "a safety car that ends is")


def rain(*levels):
    conf = sc.load_config()
    conf.update(driver_name="Jo", crew_chatter="off")
    conf, voice, c = headless_coach(sc, conf)
    said = []
    c.crew.say = lambda role, text, *a, **k: said.append(text) or True
    for i, r in enumerate(levels):
        c.crew.strategist(F(rain=r, laps_done=2, pct=0.3 + i * 0.01, race_laps=20, cur_time=30.0 + i), 1000.0 + i, True)
    return " | ".join(said)


a = rain(0.0, 0.3, 0.3, 0.0)
check("Good time to pit for slicks" not in a and "If you're on wets" in a, f"never told to fit wets, so not told to take them off: {a!r}")
a = rain(0.0, 0.5, 0.5, 0.0)
check("for wets" in a and "Good time to pit for slicks" in a, "told to fit wets: told when to go back")

# --- 7. pit questions, fuel for a number of laps, the car ahead ---------------------------------------------------------
conv, c, conf = talk(F(race_laps=12, gap_ahead=1.5, car_ahead={"name": "Max", "position": 4}))
c.crew.fuel_laps = [3.0, 3.0]
for q in ("how was my pit stop", "my pit stop was slow", "is the car ahead pitting", "what tyres is the car ahead on", "how do i pass the car in front"):
    a = conv.local(q)
    check(a is None, f"{q!r} is for the engineer: {a!r}")
check(conv.local("don't pit now") == "Copy, staying out.", "don't pit now")
a = conv.local("how much fuel do i need for 10 laps") or ""
check("30" in a, f"fuel for ten laps: {a!r}")
check("Max" in conv.local("who is ahead"), "who is ahead still names them")

# --- 8. the built-in briefing says nothing it can't know ---------------------------------------------------------------
c = talk(F(session="race", race_laps=12))[1]
line = " ".join(c.collaborate_race_setup(c.last_frame, 1000.0, speak=False, use_openai=False))
check("temperatures look right" not in line, "no tyre temperatures: no word on them")
rally = sorted(sc.RALLY_GAMES)[0]
c = talk(F(game=rally, track="Stage 1", session=None, position=0, cars=0, laps_done=0))[1]
line = " ".join(c.collaborate_race_setup(c.last_frame, 1000.0, speak=False, use_openai=False))
check("laps of reserve" not in line and "stage" in line.lower(), f"a rally stage has no laps of fuel: {line!r}")

# --- 9. no GT3 time for a car that isn't one ----------------------------------------------------------------------------------
target = lambda car, game="iRacing": talk(F(game=game, track="Spa", car=car))[1].target()
check(target("Ferrari 296 GT3"), "a GT3 car has a target at Spa")
for car in ("Ray FF1600", "Skip Barber RT2000"):
    check(not target(car), f"{car}: no made-up target")

# --- 10. one session, one row -----------------------------------------------------------------------------------------------------
conv, c, conf = talk(F())
c.store_dir = tempfile.mkdtemp()
c.history = [{"time": 140.0, "corners": {}, "fuel": 3.0}]
c.end_session()
c.history = c.history + [{"time": 139.0, "corners": {}, "fuel": 3.0}]
rows = []
keep, sc.write_report = sc.write_report, lambda coach, sess, **k: rows.append(len(sess)) or keep(coach, sess, **k)
c.snapshot_report()
sc.write_report = keep
check(rows == [1], f"asked for a report after the session was saved: it's in the table once {rows}")

# --- 11 and 12. a badly pasted key, and AI text as it's spoken ----------------------------------------------------------------
try:
    "sk-\u201cabc".encode("ascii")
except UnicodeEncodeError as e:
    check("key has a character" in sc.openai_problem(e), "a curly quote in the key: the key is named, not the connection")
sp = sc.spoken_text
check(sp("<think>hm</think>**Brake** later \U0001F3CE\uFE0F at [turn 1](https://x.y/z)") == "Brake later at turn 1", "markdown, links, emoji and thinking are not spoken")
check(sp("- One\n- Two 1:42.315") == "One Two 1 42.315" and sp("Set 3.5 kg, -1 click") == "Set 3.5 kg, -1 click", "...lists and lap times, and amounts stay as they are")
s_, c_ = sc.parse_setup_dialogue('{"strategist": "**Fuel** 60", "coach": "Go \U0001F600"}', "a", "b")
check((s_, c_) == ("Fuel 60", "Go"), "the setup talk too")
c = talk(F())[1]
heard = []
c.say = lambda text, *a, **k: heard.append(text)
c._say_analysis({"headline": "**Quick**: 1:42.315", "plan": ["Turn 3 \U0001F600"]})
check(heard == ["Coach's verdict: Quick: 1 42.315 Turn 3"], f"the verdict read out after a race: {heard}")

# "Not now" while an update downloads, then "Install" after all
app = types.SimpleNamespace(update_info={"tag": "v9"}, _updating=True, _update_cancel=True, update_btn=types.SimpleNamespace(configure=lambda **k: None))
sc.App._install_update(app)
check(app._update_cancel is False, "the download already running goes on to install")
conv, c, conf = talk(F())
got = []
c.start_drill = lambda ci, n: got.append((ci, n)) or "Drill on."
for r in ("CMD: work on turn 3", "CMD: work on turn 3 for 4 laps", "<think>x</think>CMD: work on turn 3\nGood luck!"):
    check((conv.ai_command(r) or ("",))[0] == "Drill on.", f"{r!r} is understood")
check(got == [(2, 5), (2, 4), (2, 5)], "...with five laps when none are given")

# --- setup rows: the change, not the reason for it ----------------------------------------------------------------------------------
NOTE = [("custom", None)]
rd = lambda a, s_, ch: [(x["key"], None if x["key"] == "custom" else (x["op"], x["val"])) for x in sc.SetupApplier.parse_items(a, s_, ch)]
for a, s_, ch, want in (
        ("Fuel", "Fuel load", "62 L (20 laps x 2.9 L = 58 L plus reserve)", [("fuel_load", ("set", 62.0))]),
        ("Fuel", "Fuel load", "+4 L (20 x 0.2 L = 4 L)", [("fuel_load", ("delta", 4.0))]),
        ("Fuel", "Fuel load", "20 laps x 2.9 L = 58 L + 4 L margin = 62 L", [("fuel_load", ("set", 62.0))]),
        ("Fuel", "Fuel per lap", "2.9 L (20 x 2.9 = 58 L)", [("fuel_per_lap", ("set", 2.9))]),
        ("Strategy", "Pit stops", "1 stop, fuel 20 x 2.9 L = 58 L", [("pit_stops", ("set", 1)), ("fuel_load", ("set", 58.0))]),
        ("Differential", "Preload", "100 -> 80", NOTE), ("Differential", "Preload", "5 -> 3 clicks", [("diff_preload", ("delta", -2))]),
        ("Brakes", "Brake bias", "Rearward a touch, front locks from 100 to 80 km/h", [("brake_bias_pct", ("delta", -0.5))]),
        ("Brakes", "Brake bias", "Back 0.5, front discs 650 -> 600", [("brake_bias_pct", ("delta", -0.5))]),
        ("Brakes", "Brake bias", "56 % -> 55 %", [("brake_bias_pct", ("set", 55.0))]),
        ("Brakes", "Brake force distribution", "55 %", [("brake_bias_pct", ("set", 55.0))]),
        ("Brakes", "Brake ducts", "Open one, front temps from 650 to 600", [("brake_ducts", ("delta", 1))]),
        ("Brakes", "Brake ducts", "Open 1 click: front temps -40, rear -20 degrees", [("brake_ducts", ("delta", 1))]),
        ("Suspension", "Rear ARB", "Soften a click, tyre temps 95 -> 90", [("arb_rear", ("delta", -1))]),
        ("Suspension", "Rear ARB", "Soften 2 clicks (down to 3 clicks)", [("arb_rear", ("delta", -2))]),
        ("Suspension", "Front ARB", "Stiffen one click, understeer from 8 to 5", [("arb_front", ("delta", 1))]),
        ("Dampers", "Front dampers", "Slow bump 4000 -> 3500", NOTE), ("Dampers", "Rear rebound", "8 -> 8", NOTE),
        ("Aero", "Rear wing", "Up to 2 clicks", NOTE), ("Electronics", "TC", "Up to 2 clicks", NOTE)):
    check(rd(a, s_, ch) == want, f"{s_} | {ch!r}: {rd(a, s_, ch)}")

# --- fuel that only just reaches the flag, a stop at the end of lap one, a guess for other cars ---------------------------
c = talk(F(race_laps=14, laps_done=12, pct=0.0, fuel=6.0))[1]
plan, words = c.crew._fuel_verdict(c.last_frame, 2.0, 3.0)
check(plan[0] == "save" and "short" not in words and "just reaches" in words, f"enough, with nothing spare: {words!r}")
c = talk(F(race_laps=10, laps_done=0, pct=0.3, speed=180.0))[1]
c.crew._at(F(laps_done=0, pct=0.3))
check(c.crew._at(F(laps_done=0, pct=0.97, speed=0.0, in_pit=True)) == 0.97, "in the box at the end of lap one isn't the grid")
c = talk(F(race_laps=10, laps_done=0, pct=0.97, speed=0.0))[1]
check(c.crew._at(F(laps_done=0, pct=0.97, speed=0.0)) == 0.0, "...the grid still is")
line = " ".join(talk(F(game="F1 25", car="Ferrari", race_laps=44, laps_done=0, fuel=105.0, fuel_cap=110.0))[1].collaborate_race_setup(
    None, 1000.0, speak=False, use_openai=False))
check("lift and coast" not in line.lower(), "an F1 car's first fuel guess isn't a GT3's")
done()
