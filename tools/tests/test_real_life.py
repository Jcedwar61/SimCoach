"""Real-life laps (references/real/): the files, what the coach says about them, and what it must never claim."""
import http.server
import json
import os
import shutil
import tempfile
import threading

from _common import check, done, headless_coach, load

sc = load()
here = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(here, "..", "..")
REAL = os.path.join(REPO, "references", "real")
sc.TRACK_DIR = os.path.join(REPO, "references", "tracks")
sc.starter_tracks_changed()
sc.REAL_DIR = tempfile.mkdtemp(prefix="simcoach-test-real-")
Commander = next(x for x in vars(sc).values() if isinstance(x, type) and "_real_cmd" in vars(x))


def on(game, track, car, length, ref=None, source="own"):
    _cfg, voice, coach = headless_coach(sc)
    voice.log = lambda m: None
    coach.key, coach.track_len = (game, track, car), length
    if ref:
        coach._install_ref(ref, False, source)
    cmd = Commander.__new__(Commander)
    cmd.coach, cmd.cfg, cmd.voice = coach, coach.cfg, voice
    return coach, cmd._real_cmd


# nothing downloaded yet
coach, ask = on("ACC", "Spa", "Porsche 911 GT3 R (992)", 7004)
check("needs the internet once" in ask("what's the real life lap time here"), "no files yet: says how they arrive")
check(coach.real.facts() is None and coach.real.html() == "" and coach.real.steady() == "", "and nothing anywhere else")

# download
root = tempfile.mkdtemp()
shutil.copytree(REAL, os.path.join(root, "real"))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=root, **k)

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}/"
check(sc.sync_library_real(base=base) is True and sorted(os.listdir(sc.REAL_DIR)) == sorted(sc.REAL_FILES), "all the files downloaded")
check(sc.sync_library_real(base=base) is False, "unchanged: nothing to do")
with open(os.path.join(root, "real", "f1.json"), "w") as fh:
    json.dump({"source": "x", "laps": {"Spa": {"driver": "X"}}, "poles": {}}, fh)
logs = []
check(sc.sync_library_real(base=base, log=logs.append) is False and logs and sc.real_laps()["f1.json"]["laps"], "a broken file is refused, the good one kept")
os.remove(os.path.join(root, "real", "races.json"))
check(sc.sync_library_real(base=base, log=logs.append) is False and sc.real_laps()["races.json"]["laps"], "a missing file is no problem")
srv.shutdown()

# the published files
races, f1, ped = (json.load(open(os.path.join(REAL, n), encoding="utf-8")) for n in sc.REAL_FILES)
check(sc.real_problem("races.json", races) is None and sc.real_problem("f1.json", f1) is None, "the library's files are valid")
known = set(sc.starter_tracks()) | set(sc.benchmarks()["tracks"])
check(set(races["laps"]) | set(f1["poles"]) | set(f1["laps"]) <= known, "every circuit is one SimCoach knows")
check("CC BY-NC-SA" in f1["license"] and "openf1.org" in f1["source"], "the Formula 1 file carries its licence and source")
check(all(o["race"][1] == "race" for t in races["laps"].values() for o in t.values() if "race" in o), "race laps are from races")
check(all(o["race"][0] >= o["best"][0] for t in races["laps"].values() for o in t.values() if "race" in o), "and never beat the best lap")

# same class: compared, with the driver, car and date
coach, ask = on("ACC", "Spa", "Porsche 911 GT3 R (992)", 7004)
r = races["laps"]["Spa"]["gt3"]["best"]
said = ask("what's the real life lap time here")
check(said.startswith("In real life, the quickest GT3 lap I know of here is " + sc.fmt_time(r[0])) and r[2] in said and r[3] in said, said)
check("Your best" not in said, "no lap of theirs yet: no comparison")
coach.history.append({"time": r[0] * 1.02, "corners": {}, "pit": False, "invalid": False})
check("2.0 percent slower" in ask("how fast are the pros here") and "guide" in ask("how fast are the pros here"), "their best against it, as a guide")
check("0.5 percent over a stint" in ask("how consistent are real drivers"), "how steady real professionals are")

# a library lap is never called theirs
ref = sc.starter_reference("Spa", "gt3")
coach, ask = on("ACC", "Spa", "Porsche 911 GT3 R (992)", 7004, ref, "library")
check("Your best" not in ask("real life lap time"), "a library lap isn't the driver's best")
check("The reference lap's slowest" in ask("how does a real driver take turn 1"), "and its corner speed isn't called theirs")

# another class: named for what it is, never compared
coach, ask = on("iRacing", "Lime Rock Park", "Mazda MX-5 Cup", 2400)
coach.history.append({"time": 60.0, "corners": {}, "pit": False, "invalid": False})
said = ask("what's the real life record here")
check("don't have a real-life lap for your car's class" in said and "GT3" in said and "Your best" not in said, said)
check(sc.real_class("AC", "ks_mystery_car") is None, "a car with no class in its name isn't taken for a GT3")
check([sc.real_class("iRacing", c) for c in ("Porsche 963 GTP", "Dallara P217 LMP2", "Ligier JS P320")] == ["hyper", "lmp2", "lmp3"],
      "prototypes told apart")

# another layout of the circuit: said so, and no percentage
coach, ask = on("ACC", "Barcelona", "Porsche 911 GT3 R (992)", 4655)
coach.history.append({"time": 104.0, "corners": {}, "pit": False, "invalid": False})
said = ask("real life lap time")
check("different layout" in said and "percent" not in said, said)

# past drivers by name
ref = sc.starter_reference("Monza", "f1")
coach, ask = on("F1 25", "Monza", "McLaren", 5793, ref)
check("Michael Schumacher's best pole lap here was 1 21.0, in 2003" in ask("how fast was michael schumacher here"), "a past driver's pole lap")
check("Ralf" not in ask("how fast was michael schumacher here"), "the right Schumacher")
check("I don't have a pole lap by Ayrton Senna" in ask("how fast was senna here"), "none here: says so, and where the list starts")
for q in ("how fast was my last lap here", "how do pros trail brake", "how do real drivers save fuel", "what is my best lap",
          "how was the start", "compare me with dave", "is this real", "turn 3", "how fast was dave here"):
    check(ask(q) is None, f"not a question about real laps: {q}")

# corners from real Formula 1 telemetry
fit = coach.real.f1_trace()
check(fit is not None and abs(fit[1]) <= 10, "the real lap lines up with the reference lap")
g = coach.real.f1_corner(0)
check(g["how"] == "slowing" and 60 <= g["min"] <= 95 and 90 <= g["brake_m"] <= 220, f"Monza's first chicane: {g}")
said = ask("what does a real driver do in turn 1")
check("Max Verstappen's Formula 1 car" in said and "more grip" not in said, said)
check("9 corners" in ask("real life turn 40"), "a corner that isn't there")
coach, ask = on("ACC", "monza", "Porsche 911 GT3 R (992)", 5793, sc.starter_reference("Monza", "gt3"))
check("don't copy the speed" in ask("how does a real driver take turn 1"), "a GT3 driver is told not to copy a Formula 1 car")
square = dict(ref, ref=dict(ref["ref"], speed=[250.0 if (i // 90) % 2 else 80.0 for i in range(sc.BINS)]))
coach, ask = on("F1 25", "Monza", "McLaren", 5793, square)
check(coach.real.f1_trace() is None and "don't have real-life corner speeds" in ask("real life turn 1"), "a lap of another shape: no corner claims")

# the AI, the report and the starter table
coach, ask = on("F1 25", "Monza", "McLaren", 5793, ref)
coach.history.append({"time": 81.0, "corners": dict(coach.best_corner), "pit": False, "invalid": False, "fuel": 1.0})
facts = coach.summary()["real_life_here"]
check(facts["laps"][0]["driver"] and "don't add to them" in facts["note"], "the AI gets the facts, marked as real life")
page = coach.real.html()
check("Real life at this track" in page and "CC BY-NC-SA 4.0" in page and "Corner speeds" in page and "Schumacher" in page, "in the Coach Report, credited")
row = next(x for x in sc.starter_table() if x[0] == "Spa")
check("Real GT3" in row[4] and "Real F1 pole" in row[4], "in the Starter laps table")
coach, ask = on("AC", "some_track", "x", 3000)
check("don't have a real-life lap for this track" in ask("real life lap time") and coach.real.html() == "", "an unknown track")
# pedal work: the same measure for real drivers and the driver of the sim
def pedal_lap(swap, build, wait, zones=5):
    """A lap at a steady 50 m/s with `zones` braking zones, each with the given pauses (seconds)."""
    n, T = sc.BINS, 100.0
    t = [T * i / n for i in range(n)]
    thr, brk = [1.0] * n, [0.0] * n
    for z in range(zones):
        lift = 10.0 + z * 18.0
        on, off = lift + swap, lift + swap + 3.0
        for i, x in enumerate(t):
            if lift <= x < off + wait:
                thr[i] = 0.0
            if on <= x < off:
                brk[i] = min(1.0, 0.11 + 0.8 * (x - on) / build)
    return {"thr": thr, "brk": brk, "t": t}


m = sc.pedal_moves(pedal_lap(0.4, 0.5, 0.8))
check(m["zones"] == 5 and abs(m["swap"] - 0.4) < 0.08 and abs(m["build"] - 0.5) < 0.08 and abs(m["wait"] - 0.8) < 0.08, f"pedal times measured right ({m})")
check(sc.pedal_moves(pedal_lap(0.4, 0.5, 0.8, zones=2)) is None, "too few braking zones: no figure")
check(sc.pedal_moves({"thr": [1.0] * sc.BINS, "brk": [0.0] * sc.BINS, "t": [i / 20 for i in range(sc.BINS)]}) is None, "nor for a flat-out lap")
check(sc.real_problem("pedals.json", ped) is None and "Attribution" in ped["license"] and "Stanford" in ped["source"], "the pedal file is valid and credited")
check("expert" in ped["laps"]["LagunaSeca"]["driver"], "and names no driver")
lib = os.path.join(sc.REAL_DIR, "pedals.json")
shutil.copy(os.path.join(REAL, "pedals.json"), lib)
sc.real_laps_changed()
coach, ask = on("ACC", "Laguna_Seca", "Porsche 911 GT3 R (992)", 3602)
check("Drive a clean lap" in ask("how fast do real drivers get on the brakes"), "no laps of your own yet: only the real figures")
coach.pedal_laps = [sc.pedal_moves(pedal_lap(0.9, 0.2, 0.3))] * 3
said = ask("compare my pedals with a real driver")
check("throttle to brake: you take 0.9" in said and "coast before braking" in said, said)
coach.pedal_laps = [dict(swap=0.1, build=0.1, wait=0.1, zones=5)]
check("as quick as" in ask("how is my pedal work compared to the pros"), "nothing slower than theirs: says so")
check(ask("check my pedals") is None and ask("how fast should i brake") is None, "the pedal check and driving questions are left alone")
check("pedal work against real drivers" in coach.real.pedals_html() and "pedal_work_s" in coach.real.facts(), "in the report and for the AI engineer")
coach, ask = on("ACC", "Laguna_Seca", "Porsche 911 GT3 R (992)", 3602, sc.starter_reference("LagunaSeca", "gt3"), "starter")
said = ask("how does a real driver take turn 1")
check("Corvette Grand Sport" in said and "Formula 1" not in said and "don't copy" in said, said)

# what the review before 6.36 found
poles = {t: {r[0]: r[2] for r in rows} for t, rows in f1["poles"].items()}
check((poles["Monza"][2009], poles["Silverstone"][2009], poles["Sakhir"][2009]) == (84.066, 79.509, 93.431), "a pole is the deciding session's lap, not a quicker Q2 lap")
check(all(2005 not in poles[t] for t in ("Melbourne", "Monaco", "Imola")), "2005's two added laps aren't given as one")
check(all(o["lmp3"]["best"][0] > 1.04 * o["lmp2"]["best"][0] for o in races["laps"].values() if "lmp3" in o and "lmp2" in o), "no LMP2 lap listed as LMP3")
coach, ask = on("F1 25", "Spa-Francorchamps", "McLaren", 7004)
for q in ("what are the pros and cons of softs here", "pros and cons of pitting this lap", "what tyre pressures do real drivers run here",
          "how much fuel do real cars use per lap", "are these real drivers or ai here", "what line do the pros take here",
          "how does real life weather affect my lap", "what gear do the pros use in turn 5", "what was the gap to verstappen here",
          "what was norris's last lap here", "what was hamilton's tyre here", "what did russell pit for here", "what did hamilton do here"):
    check(ask(q) is None, f"left for the other commands: {q}")
for q in ("what's the real life lap time here", "how fast are the pros here", "what's the real record here", "how fast was max verstappen here",
          "what was hamilton's pole here", "how does a real driver take turn 1", "how consistent are real drivers"):
    check(ask(q), f"answered: {q}")
class F2:
    f2 = True
coach.last_frame = F2()
check(coach.real.cls() is None and not any(r["same"] for r in coach.real.rows()), "an F2 car isn't compared with Formula 1")
coach, ask = on("iRacing", "Indianapolis Motor Speedway", "Porsche 911 GT3 R (992)", 4023)
check(coach.real.tid() is None, "the Indianapolis oval isn't its road course")
coach, ask = on("LMU", "Le Mans No Chicanes", "Ferrari 499P", 13560)
check(coach.real.tid() is None, "nor Le Mans without chicanes the usual one")
coach.key = None
check("Get on track" in ask("how fast was michael schumacher here"), "nothing loaded: says so")
two = pedal_lap(0.3, 0.3, 0.7)
t = two["t"]
for i, x in enumerate(t):                        # a second braking after each one, without touching the throttle between them
    for z in range(5):
        if 14.3 + 18 * z <= x < 16.3 + 18 * z:
            two["thr"][i], two["brk"][i] = 0.0, 0.9
        elif 13 + 18 * z <= x < 17 + 18 * z:
            two["thr"][i] = 0.0
m = sc.pedal_moves(two)
check(m["swap"] < 0.45 and m["wait"] < 1.0, f"braking twice in a row isn't taken for coasting ({m})")
sc.REAL_DIR = tempfile.mkdtemp(prefix="simcoach-test-real2-")
sc.real_laps_changed()
real_get = sc._library_get


def flaky(url, *a, **k):
    if url.endswith("f1.json"):
        raise OSError("503")
    with open(os.path.join(REAL, url.rsplit("/", 1)[1]), "rb") as fh:
        return fh.read()


sc._library_get = flaky
check(sc.sync_library_real(log=logs.append) is True and sc.real_laps()["races.json"]["laps"] and sc.real_laps()["pedals.json"]["moves"],
      "one failed download: the others are there and used at once")
sc._library_get = real_get

done()
