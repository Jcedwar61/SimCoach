"""Build the library's real-life laps: what real racing drivers have done on the real circuits.

    python tools/references/make_real_laps.py <download folder>

Writes three files that the app downloads with its library check:

references/real/races.json   the quickest dry lap, and the quickest race lap, per circuit and class in the World Endurance
                             Championship, IMSA, the European Le Mans Series and the Asian Le Mans Series, 2021 to 2026, with
                             the driver, car and date, and how steady those drivers are over a stint. From the official
                             timing sheets, as collected in huggingface.co/datasets/tobil/imsa (MIT).
references/real/f1.json      Formula 1 pole laps by circuit since 1994 (jolpi.ca, the Ergast successor), and the speed and
                             braking of a quickest qualifying lap per circuit since 2023, from the
                             quickest year whose telemetry has no big holes (openf1.org). Both sources are
                             CC BY-NC-SA 4.0, and so is this file.
references/real/pedals.json  how two expert drivers work the pedals of a real 1963 Corvette Grand Sport at Laguna Seca, and
                             one of their laps. From the Revs Vehicle Dynamics Database,
                             Stanford Digital Repository, Open Data Commons Attribution 1.0. The drivers are only numbered
                             there, its terms forbid identifying them, and SimCoach doesn't.

Everything here is a time, a speed or a name read from those sources. The
only figures worked out here are the consistency ones, with the formula the app uses for its own drivers."""
import collections
import csv
import json
import math
import os
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools", "tests"))
from _common import load  # noqa: E402

CSV_URL = "https://huggingface.co/datasets/tobil/imsa/resolve/main/laps.csv"
JOLPICA = "https://api.jolpi.ca/ergast/f1/"
OPENF1 = "https://api.openf1.org/v1/"
BINS = 500                                       # points per lap in the F1 speed traces
GAP = 0.7                                        # s without a telemetry sample: that stretch is left out

# the timing sheets' circuit names -> SimCoach's track ids. Circuits it has no track for (Detroit, Belle Isle) are left out.
EVENTS = {
    "Aragon": "Aragon", "Bahrain": "Sakhir", "Bahrain 6 Hours": "Sakhir", "Bahrain 8 Hours": "Sakhir", "Barcelona": "CatalunyaF1",
    "COTA": "Austin", "Canadian Tire Motorsport Park": "Mosport", "Mosport": "Mosport", "Daytona": "DaytonaRoad", "Dubai": "Dubai",
    "Fuji": "Fuji", "Imola": "Imola", "Indianapolis": "IndianapolisRoad", "Interlagos": "SaoPaulo", "Laguna Seca": "LagunaSeca",
    "Le Mans": "LeMans", "Lime Rock": "LimeRock", "Long Beach": "LongBeach", "Losail": "Lusail", "Mid-Ohio": "MidOhio",
    "Monza": "Monza", "Mugello": "Mugello", "Paul Ricard": "PaulRicard", "Portimao": "Portimao", "Road America": "RoadAmerica",
    "Road Atlanta": "RoadAtlanta", "Sebring": "Sebring", "Sepang": "Sepang", "Silverstone": "Silverstone", "Spa": "Spa",
    "Spielberg": "Spielberg", "VIR": "VIR", "Watkins Glen": "WatkinsGlen", "Watkins Glen 240": "WatkinsGlen",
    "Watkins Glen 6 Hours": "WatkinsGlen", "Yas Marina": "YasMarina2021"}
CLASSES = {"GT3": "gt3", "GTE": "gte", "LMH": "hyper", "LMDh": "hyper", "DPi": "hyper", "LMP2": "lmp2", "LMP3": "lmp3"}
RACED_AS = {"gt3": ("GT", "LMGT"), "gte": ("GT",), "hyper": ("GTP", "HYPERCAR", "DPI"), "lmp2": ("LMP2",), "lmp3": ("LMP3",)}
SERIES = {"wec": "World Endurance Championship", "imsa": "IMSA", "elms": "European Le Mans Series", "alms": "Asian Le Mans Series"}

# Jolpica circuit -> (track id, first season on that layout, last season on it)
POLES = (
    ("albert_park", "Melbourne", 1996, 2020), ("albert_park", "MelbourneF1", 2022, 9999), ("americas", "Austin", 0, 9999),
    ("bahrain", "Sakhir", 0, 9999), ("baku", "Baku", 0, 9999), ("buddh", "Buddh", 0, 9999), ("catalunya", "Catalunya", 2007, 2022),
    ("catalunya", "CatalunyaF1", 2023, 9999), ("estoril", "Estoril", 0, 9999), ("fuji", "Fuji", 0, 9999),
    ("galvez", "BuenosAires", 0, 9999), ("hockenheimring", "Hockenheim", 2002, 9999), ("hungaroring", "Budapest", 2003, 9999),
    ("imola", "Imola", 2020, 9999), ("indianapolis", "IndianapolisGP", 0, 9999), ("interlagos", "SaoPaulo", 0, 9999),
    ("istanbul", "Istanbul", 0, 9999), ("jeddah", "Jeddah", 0, 9999), ("jerez", "Jerez", 0, 9999), ("losail", "Lusail", 0, 9999),
    ("madring", "Madrid", 0, 9999), ("magny_cours", "MagnyCours", 2003, 9999), ("marina_bay", "Singapore", 2023, 9999),
    ("miami", "Miami", 0, 9999), ("monaco", "Monaco", 2003, 9999), ("monza", "Monza", 2000, 9999), ("mugello", "Mugello", 0, 9999),
    ("nurburgring", "Nuerburgring", 2002, 9999), ("okayama", "Okayama", 0, 9999), ("portimao", "Portimao", 0, 9999),
    ("red_bull_ring", "Spielberg", 1997, 9999), ("ricard", "PaulRicardGP", 0, 9999), ("rodriguez", "MexicoCity", 2015, 9999),
    ("sepang", "Sepang", 0, 9999), ("shanghai", "Shanghai", 0, 9999), ("silverstone", "Silverstone", 2010, 9999),
    ("sochi", "Sochi", 0, 9999), ("spa", "Spa", 2007, 9999), ("suzuka", "Suzuka", 2003, 9999), ("vegas", "LasVegas", 0, 9999),
    ("villeneuve", "Montreal", 2002, 9999), ("yas_marina", "YasMarina", 2009, 2020), ("yas_marina", "YasMarina2021", 2021, 9999),
    ("yeongam", "Yeongam", 0, 9999), ("zandvoort", "Zandvoort", 0, 9999))
# OpenF1 circuit -> (Jolpica circuit, track id)
TRACES = {
    "Austin": ("americas", "Austin"), "Baku": ("baku", "Baku"), "Catalunya": ("catalunya", "CatalunyaF1"),
    "Hungaroring": ("hungaroring", "Budapest"), "Imola": ("imola", "Imola"), "Interlagos": ("interlagos", "SaoPaulo"),
    "Jeddah": ("jeddah", "Jeddah"), "Kuala Lumpur": ("sepang", "Sepang"), "Las Vegas": ("vegas", "LasVegas"),
    "Lusail": ("losail", "Lusail"), "Madring": ("madring", "Madrid"), "Melbourne": ("albert_park", "MelbourneF1"),
    "Mexico City": ("rodriguez", "MexicoCity"), "Miami": ("miami", "Miami"), "Monte Carlo": ("monaco", "Monaco"),
    "Montreal": ("villeneuve", "Montreal"), "Monza": ("monza", "Monza"), "Sakhir": ("bahrain", "Sakhir"),
    "Shanghai": ("shanghai", "Shanghai"), "Silverstone": ("silverstone", "Silverstone"), "Singapore": ("marina_bay", "Singapore"),
    "Spa-Francorchamps": ("spa", "Spa"), "Spielberg": ("red_bull_ring", "Spielberg"), "Suzuka": ("suzuka", "Suzuka"),
    "Yas Marina Circuit": ("yas_marina", "YasMarina2021"), "Zandvoort": ("zandvoort", "Zandvoort")}

# Stanford's recordings of the 2013 Monterey Motorsports Reunion at Laguna Seca; the driver's number ends the name. Its Palm
# Beach recordings (2013 and 2014) are left out: those laps are a gentle club run, with long coasting, not a driver at work.
REVS_DRUID, REVS_CAR = "tt103jr6546", "1963 Corvette Grand Sport"
REVS = [f"{x}_grandsport.csv" for x in (
    "20130810_01_01_01", "20130810_02_01_01", "20130811_01_01_01", "20130811_02_01_01", "20130815_01_01_02", "20130816_01_01_02",
    "20130817_01_01_02", "20130817_02_01_02")]
REVS_COLS = "time,handwheelAngle,throttle,brake,latitude,longitude,horizontalSpeed"
REVS_AWK = ("BEGIN{OFS=\",\"} /^time,/{for(i=1;i<=NF;i++)c[$i]=i; n=split(\"" + REVS_COLS + "\",w,\",\"); h=NR} "
            "h&&(NR==h||(NR>h+1&&(NR-h)%20==0)){s=$(c[w[1]]);for(k=2;k<=n;k++)s=s OFS $(c[w[k]]);print s}")


def get(url, path, wait):
    """A JSON answer, kept in the download folder so it is asked for once. Slow on purpose: both APIs limit callers."""
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        for k in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "reference-builder/1.0"}), timeout=60) as r:
                    raw = r.read()
                json.loads(raw)
                break
            except Exception as e:
                if getattr(e, "code", 0) == 404:                  # OpenF1's answer when it has nothing for a session
                    raw = b"[]"
                    break
                print(f"  {url[:90]}: {e}")
                time.sleep(6 * (k + 1))
        else:
            raise SystemExit(f"gave up on {url}")
        with open(path, "wb") as fh:
            fh.write(raw)
        time.sleep(wait)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def name(x):
    """The timing sheets and OpenF1 write some surnames in capitals."""
    return " ".join(w.capitalize() if w.isupper() and len(w) > 2 else w for w in x.split())


def seconds(x):
    if not x:
        return None
    m, s = x.split(":") if ":" in x else (0, x)
    return round(int(m) * 60 + float(s), 3)


def races(sc, folder):
    path = os.path.join(folder, "imsa", "laps.csv")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(CSV_URL, path)
    laps, stints = collections.defaultdict(list), collections.defaultdict(list)
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            cls, tid = CLASSES.get(r["homologation"]), EVENTS.get(r["event"])
            if cls and not r["class"].upper().startswith(RACED_AS[cls]):
                cls = None                       # the class and the kind of car contradict each other, so one of them is wrong
            if not cls or r["raining"] == "true" or r["session"] not in ("race", "qualifying", "practice", "warmup"):
                continue
            try:
                t = float(r["lap_time"])
                whole = abs(sum(float(r[f"lap_time_s{i}"]) for i in (1, 2, 3)) - t) < 0.01
                lap = int(r["lap"])
            except ValueError:
                continue
            if tid and whole and t > 40:         # the three sectors make up the lap: not a timing slip
                laps[(tid, cls)].append((t, r["session"], name(r["driver_name"]), " ".join(r["chassis"].split()),
                                         r["start_date"][:10], SERIES[r["series_code"]]))
            if r["session"] == "race":
                stints[(cls, r["license"], r["session_id"], r["car"], r["stint_number"], r["driver_name"])].append(
                    (lap, t, r["flags"], r["pit_time"]))
    out = {}
    for (tid, cls), rows in sorted(laps.items()):
        rows.sort()
        while len(rows) > 20 and rows[0][0] < 0.98 * rows[4][0]:
            print(f"  dropped {tid} {cls} {rows[0]}: more than 2 % quicker than the next laps")
            rows.pop(0)
        if len(rows) < 100:
            continue
        o = out.setdefault(tid, {}).setdefault(cls, {})
        for kind, ok in (("best", rows), ("race", [r for r in rows if r[1] == "race"])):
            if ok:
                o[kind] = list(ok[0])
    for tid, o in out.items():                   # a car listed in the wrong class shows as a class that's far too quick
        for slow, quick in (("lmp3", "lmp2"), ("gte", "lmp3"), ("gt3", "lmp3")):
            if slow in o and quick in o:
                a, b = o[slow]["best"][0], o[quick]["best"][0]
                assert a > b * (1.04 if slow == "lmp3" else 0.99), (tid, slow, a, quick, b)
    steady = {}
    groups = collections.defaultdict(list)
    drivers = collections.defaultdict(set)
    for (cls, lic, *_ids, who), rows in stints.items():
        rows.sort()                              # without the lap out of the pits, pit laps and laps under a flag
        c = sc.consistency_of([t for _n, t, flag, pit in rows[1:] if flag in ("GF", "") and not pit and t > 40])
        if c and c["laps"] >= 8 and lic in ("Platinum", "Bronze"):
            groups[(cls, lic)].append(c["pct"])
            drivers[(cls, lic)].add(who)
    for (cls, lic), v in sorted(groups.items()):
        if len(v) >= 200:
            steady.setdefault(cls, {})[lic.lower()] = {"pct": round(statistics.median(v), 2), "stints": len(v),
                                                       "drivers": len(drivers[(cls, lic)])}
    return {"source": "Official WEC, IMSA, ELMS and Asian Le Mans timing sheets, 2021-2026, collected in "
                      "huggingface.co/datasets/tobil/imsa (MIT)",
            "laps": out, "steady": steady}


def poles(folder):
    out = {}
    for circuit, tid, first, last in POLES:
        d = get(f"{JOLPICA}circuits/{circuit}/qualifying/1.json?limit=100", os.path.join(folder, "f1", "jol", f"{circuit}.json"), 0.6)
        rows = []
        for r in d["MRData"]["RaceTable"]["Races"]:
            year, q = int(r["season"]), r["QualifyingResults"][0]
            t = [x for x in (seconds(q.get(k)) for k in ("Q1", "Q2", "Q3")) if x]
            if year == 2005 and len(t) > 1:      # the grid came from two laps added together: no single pole lap
                continue
            if t:                                # the session that decided it, even when an earlier one was quicker (2006-2009:
                # Q3 on race fuel). A fourth value marks another layout (Sakhir: 2010's longer one, and 2020's outer loop).
                other = not first <= year <= last or r["raceName"] == "Sakhir Grand Prix" or (tid == "Sakhir" and year == 2010)
                rows.append([year, f"{q['Driver']['givenName']} {q['Driver']['familyName']}", t[-1]] + [1] * other)
        if rows:
            out[tid] = sorted(rows)
    return out


def traces(folder, pole):
    base = os.path.join(folder, "f1", "of1")
    by = {}
    for y in (2023, 2024, 2025, 2026):
        for s in get(f"{OPENF1}sessions?year={y}&session_name=Qualifying", os.path.join(base, f"s{y}.json"), 2.2):
            by.setdefault(s["circuit_short_name"], []).append(s)
    out = {}
    for circuit, sessions in sorted(by.items()):
        tid = TRACES[circuit][1]
        quick = {x[0]: x[2] for x in pole[tid] if len(x) == 3}
        for s in sorted(sessions, key=lambda s: quick.get(s["year"], 999.0))[:3]:      # the quickest year with telemetry
            key = s["session_key"]
            laps = [x for x in get(f"{OPENF1}laps?session_key={key}", os.path.join(base, f"l{key}.json"), 2.2)
                    if x.get("lap_duration") and x.get("date_start")]
            if not laps:
                continue
            b = min(laps, key=lambda x: x["lap_duration"])
            t0 = datetime.fromisoformat(b["date_start"])
            a, z = ((t0 + timedelta(seconds=d)).strftime("%Y-%m-%dT%H:%M:%S") for d in (-3, b["lap_duration"] + 4))
            who = f"session_key={key}&driver_number={b['driver_number']}"
            car = get(f"{OPENF1}car_data?{who}&date>={a}&date<={z}", os.path.join(base, f"c{key}.json"), 2.2)
            driver = get(f"{OPENF1}drivers?{who}", os.path.join(base, f"d{key}.json"), 2.2)
            got = trace(car, t0, b["lap_duration"]) if driver else None
            if got:
                out[tid] = {"driver": name(driver[0]["full_name"]), "year": s["year"], "time": b["lap_duration"], **got}
                print(f"  {tid:14s} {out[tid]['driver']} {s['year']} {b['lap_duration']:.3f}  {got['length']} m, "
                      f"{got['speed'].count(None)} of {BINS} points missing")
                break
        else:
            print(f"  {tid}: no telemetry")
    return out


def trace(car, t0, secs):
    """Speed and braking by distance round the lap, from samples about every 0.27 s."""
    p = sorted(((datetime.fromisoformat(x["date"]) - t0).total_seconds(), x["speed"], x["brake"] > 0) for x in car)
    pts, dist = [], 0.0
    for (ta, va, ba), (tb, vb, _bb) in zip(p, p[1:]):
        lo, hi = max(ta, 0.0), min(tb, secs)
        if hi <= lo:
            continue
        at = lambda t: va + (vb - va) * (t - ta) / (tb - ta)      # noqa: E731
        d = (at(lo) + at(hi)) / 7.2 * (hi - lo)
        pts.append((dist, dist + d, at(lo), at(hi), ba, tb - ta > GAP))
        dist += d
    if len(pts) < 150 or pts[-1][5] or pts[0][5]:
        return None
    speed, brake, k = [], [], 0
    for i in range(BINS):
        x = dist * i / BINS
        while pts[k][1] < x and k < len(pts) - 1:
            k += 1
        a, b, va, vb, brk, hole = pts[k]
        speed.append(None if hole else round(va + (vb - va) * (x - a) / max(b - a, 1e-6)))
        brake.append(1 if brk and not hole else 0)
    return {"length": round(dist), "speed": speed, "brake": brake} if speed.count(None) <= 0.12 * BINS else None


def revs_laps(path):
    """The whole laps in a Stanford recording: [(seconds, metres, samples)], from one pass of its quickest point to the next."""
    rows = []
    with open(path, encoding="latin1") as fh:
        for r in csv.DictReader(fh):
            v = [float(r[k]) for k in REVS_COLS.split(",")]
            if all(x == x for x in v):
                rows.append(v)
    if not rows:
        return []
    _t, _h, _th, _b, la, lo, _v = max(rows, key=lambda r: r[6])
    kx, passes, near = 111320.0 * math.cos(math.radians(la)), [], None
    for i, r in enumerate(rows):
        d = math.hypot((r[4] - la) * 110940.0, (r[5] - lo) * kx)
        if d < 25.0:
            near = min(near or (d, i), (d, i))
        elif near:
            passes.append(near[1])
            near = None
    out = []
    for i, j in zip(passes, passes[1:]):
        seg = rows[i:j + 1]
        out.append((seg[-1][0] - seg[0][0], sum((a[6] + b[6]) / 2 * (b[0] - a[0]) for a, b in zip(seg, seg[1:])), seg))
    return out


def by_distance(seg, bins):
    """A lap's samples at equal steps of distance: {"speed", "thr", "brk", "t"}."""
    d, acc = [0.0], 0.0
    for a, b in zip(seg, seg[1:]):
        acc += (a[6] + b[6]) / 2 * (b[0] - a[0])
        d.append(acc)
    out, k = {"speed": [], "thr": [], "brk": [], "t": []}, 0
    for i in range(bins):
        x = acc * i / bins
        while k < len(d) - 2 and d[k + 1] < x:
            k += 1
        f = (x - d[k]) / max(d[k + 1] - d[k], 1e-9)
        for key, col, scale in (("speed", 6, 3.6), ("thr", 2, 0.01), ("brk", 3, 0.01), ("t", 0, 1.0)):
            v = seg[k][col] + f * (seg[k + 1][col] - seg[k][col])
            out[key].append(v * scale - (seg[0][0] if key == "t" else 0.0))
    return out


def pedals(sc, folder):
    base, moves, best = os.path.join(folder, "revs"), collections.defaultdict(list), None
    for fn in REVS:
        path = os.path.join(base, fn)
        if not os.path.exists(path):             # 1000 rows a second, up to 900 MB: one row in 20 is kept as it arrives
            os.makedirs(base, exist_ok=True)
            with open(path + ".part", "wb") as fh:
                web = subprocess.Popen(["curl", "-sfL", "--retry", "3", f"https://stacks.stanford.edu/file/druid:{REVS_DRUID}/{fn}"],
                                       stdout=subprocess.PIPE)
                subprocess.run(["awk", "-F,", REVS_AWK], stdin=web.stdout, stdout=fh, check=True)
                assert web.wait() == 0, fn
            os.replace(path + ".part", path)
        laps = [x for x in revs_laps(path) if 1000.0 < x[1] < 4000.0]
        if not laps:
            continue
        mid = statistics.median(x[1] for x in laps)
        laps = [x for x in laps if abs(x[1] - mid) < 0.02 * mid]
        quick = min(x[0] for x in laps)
        driver, used = fn.split("_")[3], 0
        for secs, dist, seg in laps:
            if secs > 1.04 * quick:              # in, out, traffic and cool-down laps say nothing about technique
                continue
            m = sc.pedal_moves(by_distance(seg, sc.BINS))
            if m:
                moves[driver].append(m)
                used += 1
            if best is None or secs < best[0]:
                best = (secs, dist, seg, fn[:4])
        print(f"  {fn}: {len(laps)} laps of {mid:.0f} m, best {quick:.1f} s, {used} used")
    groups = [{"car": REVS_CAR, "laps": len(v), **{k: round(statistics.median(m[k] for m in v), 2) for k in ("swap", "build", "wait")}}
              for _driver, v in sorted(moves.items())]
    secs, dist, seg, year = best
    lap = by_distance(seg, sc.BINS)              # it starts where the car was quickest: turn it to the starter lap's start line
    st = sc.starter_reference("LagunaSeca", "gt3")["ref"]["speed"]

    def fit(sh):
        xy = [(st[i], lap["speed"][(i + sh) % sc.BINS]) for i in range(0, sc.BINS, 5)]
        return statistics.correlation([x for x, _ in xy], [y for _, y in xy])
    sh = max(range(0, sc.BINS, 2), key=fit)
    print(f"  Laguna Seca lap {secs:.2f} s, lined up with the starter lap at {sh / sc.BINS:.3f}, fit {fit(sh):.2f}")
    top = max(lap["brk"])
    at = [(round(i * sc.BINS / BINS) + sh) % sc.BINS for i in range(BINS)]
    return {"source": "Kegelman, Harbott and Gerdes, Revs Vehicle Dynamics Database, Stanford Digital Repository "
                      f"(purl.stanford.edu/{REVS_DRUID})",
            "license": "Open Data Commons Attribution License 1.0",
            "laps": {"LagunaSeca": {"driver": "an expert racing driver", "car": REVS_CAR, "year": int(year), "time": round(secs, 2),
                                    "length": round(dist), "speed": [round(lap["speed"][i]) for i in at],
                                    "brake": [1 if lap["brk"][i] > 0.1 * top else 0 for i in at]}},
            "moves": groups}


def main():
    folder = sys.argv[1]
    sc = load()
    out = os.path.join(REPO, "references", "real")
    os.makedirs(out, exist_ok=True)
    r = races(sc, folder)
    pole = poles(folder)
    f = {"source": "Pole laps: jolpi.ca (Ergast). Speed and braking: openf1.org", "license": "CC BY-NC-SA 4.0",
         "poles": pole, "laps": traces(folder, pole)}
    known = set(sc.STARTER_TRACKS) | {x[:-5] for x in os.listdir(os.path.join(REPO, "references", "tracks"))}
    for d in (r["laps"], f["poles"], f["laps"]):
        assert set(d) <= known, set(d) - known
    sc.TRACK_DIR = os.path.join(REPO, "references", "tracks")
    sc.starter_tracks_changed()
    p = pedals(sc, folder)
    print(json.dumps(p["moves"]))
    for fn, d in (("races.json", r), ("f1.json", f), ("pedals.json", p)):
        with open(os.path.join(out, fn), "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, separators=(",", ":"))
        print("wrote", fn, os.path.getsize(os.path.join(out, fn)))
    print(json.dumps(r["steady"]))


if __name__ == "__main__":
    main()
