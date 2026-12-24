"""Compare with a named driver: keeping a driver's lap under their name, listing and choosing it (settings, voice,
tolerant name matching), and the Coach Report's "You vs <name>" section on laps where the answer is known."""
import json
import os
import re
import tempfile

from _common import check, done, headless_coach, load

sc = load()
BINS = sc.BINS
LENGTH = 4000.0                     # 2 m a bin
KEY = ("AC", "test_ring", "test_gt3")
CORNERS = [(340, 400, 480), (940, 1000, 1080), (1540, 1600, 1680)]


def lap(key=KEY, early=(0, 0, 0), slower=(0, 0, 0), late=(0, 0, 0), scale=1.0):
    """A lap of three identical corners: brake from 200 km/h 60 bins before the apex down to 100, full throttle
    10 bins after it. Per corner: brake `early` bins sooner, `slower` km/h less at the apex, throttle `late` bins later."""
    spd, thr, brk = [200.0] * BINS, [1.0] * BINS, [0.0] * BINS
    for i, (s, apex, ex) in enumerate(CORNERS):
        b0, vmin, tp = s - early[i], 100.0 - slower[i], apex + 10 + late[i]
        for k in range(b0, apex + 1):
            spd[k] = 200.0 - (200.0 - vmin) * (k - b0) / (apex - b0)
        for k in range(apex, ex + 1):
            spd[k] = vmin + (200.0 - vmin) * (k - apex) / (ex - apex)
        for k in range(b0, tp):
            thr[k] = 0.0
        for k in range(b0, apex - 5):
            brk[k] = 0.8
    spd = [v * scale for v in spd]
    t, now = [], 0.0
    for v in spd:
        t.append(round(now, 4))
        now += (LENGTH / BINS) / (v / 3.6)
    ref = {"speed": spd, "thr": thr, "brk": brk, "t": t}
    return {"key": list(key), "ref": ref, "best_time": round(now, 3), "corners": [list(c) for c in CORNERS],
            "best_corner": {str(ci): sc.corner_metrics(ref, c) for ci, c in enumerate(CORNERS)},
            "saved": "2026-12-01 10:00", "provisional": False, "source": "own"}


def coach_on(mine, source="own"):
    cfg = sc.load_config()
    cfg.update(shared_refs=False)
    cfg, voice, coach = headless_coach(sc, cfg)
    coach.compare_dir = tempfile.mkdtemp(prefix="simcoach-test-compare-")
    coach.key, coach.track_len = tuple(mine["key"]), LENGTH
    coach.ref, coach.best_time, coach.ref_source = mine["ref"], mine["best_time"], source
    coach.corners = [tuple(c) for c in mine["corners"]]
    coach.best_corner = {int(k): v for k, v in mine["best_corner"].items()}
    coach._ref_changed()
    return cfg, voice, coach


# ---- keeping and listing drivers' laps ----
store = tempfile.mkdtemp(prefix="simcoach-test-compare-")
refs = tempfile.mkdtemp(prefix="simcoach-test-refs-")
fast = lap()
check(sc.compare_laps(KEY, store, refs) == [] and sc.compare_names(store) == [sc.LIBRARY_COMPARE_NAME],
      "nothing added: no laps to compare with, only the library's name to choose")
p1 = sc.add_compare_lap(fast, "  Alex   Kowalski ", store)
p2 = sc.add_compare_lap(lap(scale=0.98), "Jo Smith", store)
sc.add_compare_lap(lap(key=("AC", "other_track", "test_gt3")), "Jo Smith", store)
rows = sc.compare_laps(KEY, store, refs)
check([r["name"] for r in rows] == ["Alex Kowalski", "Jo Smith"], f"this combination's laps, quickest first ({[r['name'] for r in rows]})")
check(abs(rows[0]["time"] - fast["best_time"]) < 1e-6 and rows[0]["saved"] == "2026-12-01 10:00"
      and rows[0]["source"] == "added by you" and rows[0]["path"] == p1, "a row has the name, lap time, date and source")
check(len(sc.compare_laps(None, store)) == 3 and sc.compare_names(store) == ["Alex Kowalski", "Jo Smith", sc.LIBRARY_COMPARE_NAME],
      "every driver added is listed once by name")
sc.add_compare_lap(lap(scale=1.01), "alex kowalski", store)
rows = sc.compare_laps(KEY, store, refs)
check(len(rows) == 2 and rows[0]["time"] < fast["best_time"], "a driver's new lap for the same combination replaces the old one")
with open(p2, encoding="utf-8") as fh:
    kept = json.load(fh)
check(kept["driver"] == "Jo Smith" and b"Jo Smith" not in sc.share_payload(kept) and b"driver" not in sc.share_payload(kept),
      "the name is kept with the lap here, and never goes into a shared lap")
for bad, why in ((dict(fast, ref={"speed": [1.0]}), "a broken lap"), (dict(fast, source="starter"), "a starter lap")):
    try:
        sc.add_compare_lap(bad, "Sam", store)
        check(False, f"{why} is refused")
    except ValueError:
        check(True, f"{why} is refused")
for bad in ("", "   ", sc.LIBRARY_COMPARE_NAME.lower()):
    try:
        sc.add_compare_lap(fast, bad, store)
        check(False, f"name {bad!r} is refused")
    except ValueError:
        check(True, f"name {bad!r} is refused")
libfile = sc.ref_file_path(refs, KEY)
with open(libfile, "w", encoding="utf-8") as fh:
    json.dump(dict(lap(scale=1.03), source="library"), fh)
rows = sc.compare_laps(KEY, store, refs)
check(rows[0]["name"] == sc.LIBRARY_COMPARE_NAME and rows[0]["source"] == "library" and len(rows) == 3,
      "the library's lap for the combination is offered too, under the library's name")
with open(libfile, "w", encoding="utf-8") as fh:
    json.dump(lap(scale=1.03), fh)
check(len(sc.compare_laps(KEY, store, refs)) == 2, "the driver's own reference isn't offered as someone to compare with")
check(sc.remove_compare_driver("JO SMITH", store) == 2 and sc.compare_names(store) == ["alex kowalski", sc.LIBRARY_COMPARE_NAME],
      "removing a driver deletes their laps")

# ---- choosing: the setting, and names matched tolerantly ----
names = ["Alex Kowalski", "Jo Smith", "José Álvarez", "Max Power", "Maxine Stone", sc.LIBRARY_COMPARE_NAME]
for said, want in (("alex kowalski", "Alex Kowalski"), ("Alex", "Alex Kowalski"), ("kowalski", "Alex Kowalski"),
                   ("alex kowalsky", "Alex Kowalski"), ("joe smith", "Jo Smith"), ("jose alvarez", "José Álvarez"),
                   ("josé", "José Álvarez"), ("max", "Max Power"), ("maxine", "Maxine Stone"), ("jo-smith", "Jo Smith"),
                   ("alvares", "José Álvarez"), ("bob", None), ("", None), ("stone power", None)):
    got = sc.match_driver_name(said, names)
    check(got == want, f"'{said}' means {want} (got {got})")
check(sc.match_driver_name("sam", ["Sam Lee", "Sam Jones"]) is None, "a name that fits two drivers picks neither")

cfg, voice, coach = coach_on(lap())
check(sc.compare_lap_for(cfg, KEY, coach.compare_dir, coach.store_dir) is None and sc.driver_compare(coach) is None,
      "nobody chosen: nothing to compare")
sc.add_compare_lap(fast, "Alex Kowalski", coach.compare_dir)
sc.add_compare_lap(lap(key=("AC", "other_track", "test_gt3")), "Jo Smith", coach.compare_dir)
ref_before = (coach.ref, coach.best_time, coach.ref_source, list(coach.corners))
name, reply = sc.choose_compare(cfg, coach, "alex", coach.compare_dir)
check(name == "Alex Kowalski" and cfg["compare_with"] == "Alex Kowalski" and "Alex Kowalski" in reply
      and sc.fmt_time(fast["best_time"]) in reply, f"chosen by first name: {reply}")
got = sc.compare_lap_for(cfg, KEY, coach.compare_dir, coach.store_dir)
check(got is not None and got["driver"] == "Alex Kowalski", "the chosen driver's lap for this combination is found")
name, reply = sc.choose_compare(cfg, coach, "jo smith", coach.compare_dir)
check(name == "Jo Smith" and "no lap of theirs" in reply and sc.driver_compare(coach) is None,
      f"a driver with no lap for this combination: chosen, said so, nothing compared ({reply})")
name, reply = sc.choose_compare(cfg, coach, "bob", coach.compare_dir)
check(name is None and cfg["compare_with"] == "Jo Smith" and "don't have a lap from bob" in reply,
      f"an unknown name changes nothing: {reply}")
name, reply = sc.choose_compare(cfg, coach, "", coach.compare_dir)
check(name is None and cfg["compare_with"] == "" and "no longer comparing" in reply, f"cleared: {reply}")
name, reply = sc.choose_compare(cfg, coach, "the library", coach.compare_dir)
check(name == sc.LIBRARY_COMPARE_NAME and cfg["compare_with"] == sc.LIBRARY_COMPARE_NAME, "the library's lap can be chosen by voice")
check((coach.ref, coach.best_time, coach.ref_source, list(coach.corners)) == ref_before and not os.listdir(coach.store_dir),
      "choosing someone to compare with leaves the coaching reference alone")

# ---- spoken commands ----
sc.COMPARE_DIR = coach.compare_dir
cfg["compare_with"] = ""
conv = sc.Conversation(cfg, coach, voice, sc.NullOverlay(), log=lambda *_a: None)
r = conv.local("compare me with alex kowalsky")
check(r and "Alex Kowalski" in r and cfg["compare_with"] == "Alex Kowalski", f"'compare me with alex kowalsky': {r}")
cfg["compare_with"] = ""
for said in ("Compare me to Alex.", "coach, compare me against alex please", "compare my lap with alex's lap",
             "can you compare me with driver alex"):
    cfg["compare_with"] = ""
    conv.local(said)
    check(cfg["compare_with"] == "Alex Kowalski", f"'{said}' chooses Alex Kowalski")
for said in ("stop comparing", "compare me with nobody", "stop comparing me with alex", "cancel the comparison"):
    cfg["compare_with"] = "Alex Kowalski"
    r = conv.local(said)
    check(cfg["compare_with"] == "" and r, f"'{said}' clears the choice")
for said in ("compare my last lap to my best", "how do i compare with the leader", "compare me with the last lap"):
    cfg["compare_with"] = ""
    check(conv._compare_cmd(said) is None and cfg["compare_with"] == "", f"'{said}' is not a compare command")

# ---- the numbers: a lap that differs in a known way in turn 2 only ----
them = lap()
mine = lap(early=(0, 6, 0), slower=(0, 6, 0), late=(0, 5, 0))       # 12 m earlier, 6 km/h less, throttle 10 m later
cfg, voice, coach = coach_on(mine)
sc.add_compare_lap(them, "Alex Kowalski", coach.compare_dir)
cfg["compare_with"] = "alex kowalski"
cmp = sc.driver_compare(coach)
check(cmp is not None and cmp["name"] == "Alex Kowalski", "the comparison uses the name as it was added")
gap = mine["best_time"] - them["best_time"]
check(abs(cmp["you_time"] - mine["best_time"]) < 1e-6 and abs(cmp["them_time"] - them["best_time"]) < 1e-6
      and abs(cmp["gap"] - gap) < 1e-6 and gap > 0.1, f"both lap times and the gap ({cmp['gap']:+.3f}s)")
r1, r2, r3 = cmp["rows"]
check(abs(r2["bp"] + 12.0) < 1e-6 and abs(r2["vmin"] + 6.0) < 1e-6 and abs(r2["tp"] - 10.0) < 1e-6,
      f"turn 2: braking 12 m earlier, 6 km/h less, throttle 10 m later ({r2['bp']}, {r2['vmin']}, {r2['tp']})")


def seg(d, c):
    t = d["ref"]["t"]
    return t[min(BINS - 1, c[2] + sc._W1_PAD)] - t[max(0, c[0] - sc._W0_PAD)]


want = seg(mine, CORNERS[1]) - seg(them, CORNERS[1])
check(abs(r2["dt"] - want) < 1e-6 and want > 0.1, f"turn 2: time lost is the difference in time through it ({r2['dt']:+.3f}s)")
check(all(abs(r[k]) < 1e-3 for r in (r1, r3) for k in ("dt", "bp", "vmin", "tp")), "turns 1 and 3 are identical: no difference")
check(abs(cmp["rest"] - (gap - want)) < 1e-3 and abs(cmp["rest"]) < 0.05, f"corners plus the rest add up to the gap (rest {cmp['rest']:+.3f}s)")
s = cmp["summary"]
check("is in turn 2" in s and "Alex Kowalski" in s and "brake 12 m earlier" in s and "carry 6 km/h less at the apex" in s
      and "full throttle 10 m later" in s and s.startswith("Most of the"), f"summary: {s}")
check(1 <= len(re.findall(r"\.(?: |$)", s)) <= 3, "the summary is one to three sentences")
html = sc.driver_compare_html(cmp)
check("<h2>You vs Alex Kowalski</h2>" in html and "+0." in html and html.count("<path") == 2
      and 'class="b"' in html and 'class="l"' in html, "section: heading, gap, both speed traces on one chart")
check("12 m earlier" in html and "-6 km/h" in html and "10 m later" in html and "Rest of the lap" in html
      and html.count("<tr>") == 5, "section: the corner-by-corner table")

# two corners, and a corner where you gain
cfg2, _v, coach2 = coach_on(lap(early=(5, 0, 5), slower=(6, 0, 6)))
s = sc.driver_compare(coach2, dict(them, driver="Jo"))["summary"]
check("is in turns 1 and 3: you brake 10 m earlier and carry 6 km/h less at the apex." in s and "throttle" not in s,
      f"two losing corners: {s}")
s = sc.driver_compare(coach_on(lap(slower=(8, -5, 0)))[2], dict(them, driver="Jo"))["summary"]
check("is in turn 1:" in s and "You gain" in s and "on Jo in turn 2." in s and "brake" not in s, f"one loss and one gain: {s}")
# quicker than them
cmp = sc.driver_compare(coach_on(them)[2], dict(lap(slower=(0, 8, 0)), driver="Jo"))
check(cmp["gap"] < 0 and "quicker than Jo" in cmp["summary"] and "turn 2" in cmp["summary"]
      and "more at the apex" in cmp["summary"], f"quicker than them: {cmp['summary']}")
cmp = sc.driver_compare(coach_on(them)[2], dict(them, driver="Jo"))
check(abs(cmp["gap"]) < 1e-9 and "level" in cmp["summary"], f"the same lap: {cmp['summary']}")
check('<h2>You vs A &lt;b&gt; &amp; Co</h2>' in sc.driver_compare_html(sc.driver_compare(coach2, dict(them, driver="A <b> & Co"))),
      "a name is written into the report as text, not as HTML")

# ---- graceful: a lap with channels missing shows what it can ----
part = json.loads(json.dumps(dict(them, driver="Jo")))
del part["ref"]["brk"], part["ref"]["thr"]
cmp = sc.driver_compare(coach, part)
r2 = cmp["rows"][1]
check(r2["bp"] is None and r2["tp"] is None and abs(r2["vmin"] + 6.0) < 1e-6 and r2["dt"] > 0.1,
      "no pedal traces: time and minimum speed still compared, braking and throttle left blank")
html = sc.driver_compare_html(cmp)
check("—" in html and html.count("<path") == 2 and "brake" not in cmp["summary"], "…and the section says so with a dash")
part = json.loads(json.dumps(dict(them, driver="Jo")))
part["ref"] = {"t": part["ref"]["t"], "speed": part["ref"]["speed"][:10]}
cmp = sc.driver_compare(coach, part)
html = sc.driver_compare_html(cmp)
check(cmp["rows"][1]["dt"] > 0.1 and cmp["rows"][1]["vmin"] is None and html.count("<path") == 1 and ">Jo</span>" not in html.split("<svg")[0].split("legend")[-1],
      "no usable speed trace: corner times and your own trace only")
part["ref"] = {}
cmp = sc.driver_compare(coach, part)
html = sc.driver_compare_html(cmp)
check(cmp is not None and all(r["dt"] is None for r in cmp["rows"]) and cmp["rest"] is None and "Gap" in html,
      "no traces at all: the two lap times and the gap")
with open(os.path.join(coach.compare_dir, "AC__test_ring__test_gt3__vs__broken.json"), "w") as fh:
    fh.write("{not json")
check(len(sc.compare_laps(KEY, coach.compare_dir, coach.store_dir)) == 1, "an unreadable file in the folder is skipped")
check(sc.driver_compare_html(None) == "", "nothing to compare: no section")

# coached against someone else's lap (library): 'you' is this session's best clean lap
cfg3, _v, coach3 = coach_on(them, source="library")
check(sc.driver_compare(coach3, dict(them, driver="Jo")) is None, "no lap of your own yet: no comparison")
mine = lap(early=(0, 6, 0), slower=(0, 6, 0), late=(0, 5, 0))
per = {ci: sc.corner_metrics(mine["ref"], c) for ci, c in enumerate(CORNERS)}
coach3.history = [{"time": mine["best_time"] + 3, "corners": {}, "invalid": False, "pit": False},
                  {"time": mine["best_time"] - 5, "corners": {}, "invalid": True, "pit": False},
                  {"time": mine["best_time"], "corners": per, "invalid": False, "pit": False}]
coach3.last_filled = mine["ref"]
cmp = sc.driver_compare(coach3, dict(them, driver="Jo"))
check(cmp["you_label"] == "Your best lap this session" and abs(cmp["you_time"] - mine["best_time"]) < 1e-6
      and abs(cmp["rows"][1]["bp"] + 12.0) < 1e-6 and cmp["you_trace"] is not None,
      "on a library reference, your best clean lap this session is compared")
coach3.history.append({"time": mine["best_time"] + 1, "corners": per, "invalid": False, "pit": False})
cmp = sc.driver_compare(coach3, dict(them, driver="Jo"))
check(cmp["you_trace"] is None and cmp["them_trace"] is not None and sc.driver_compare_html(cmp).count("<path") == 1,
      "…and when its trace is gone, the table and their trace are still shown")

# ---- in the Coach Report ----
coach.history = [{"time": coach.best_time, "corners": dict(coach.best_corner), "invalid": False, "pit": False, "fuel": 2.0}]
cfg["compare_with"] = ""
doc = open(sc.write_report(coach, []), encoding="utf-8").read()
check("You vs" not in doc and "Alex Kowalski" not in doc and "<h2>Laps</h2>" in doc, "report with nobody chosen: no section, no name")
cfg["compare_with"] = "Alex Kowalski"
doc = open(sc.write_report(coach, []), encoding="utf-8").read()
i, j, k = doc.find("<h2>Turn by turn</h2>"), doc.find("<h2>You vs Alex Kowalski</h2>"), doc.find("<h2>Laps</h2>")
check(0 < i < j < k and "12 m earlier" in doc and doc.count("<svg") == 2, "report with a driver chosen: the section sits before the laps")
cfg["compare_with"] = "Jo Smith"
doc = open(sc.write_report(coach, []), encoding="utf-8").read()
check("You vs" not in doc and "Jo Smith" not in doc, "report when the chosen driver has no lap here: no section, no error")
cfg["compare_with"] = "Alex Kowalski"
real, sc.driver_compare = sc.driver_compare, lambda *_a, **_k: 1 / 0
doc = open(sc.write_report(coach, []), encoding="utf-8").read()
sc.driver_compare = real
check("You vs" not in doc and "<h2>Laps</h2>" in doc, "a fault in the comparison never costs the report")
analysis = json.dumps(coach.analysis_data([]))
check("Alex" not in analysis, "the name isn't sent anywhere with the AI analysis data")

done()
