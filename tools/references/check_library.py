"""Check every lap in references/ the way SimCoach checks a download: a complete reference for the sim / track / car
in its file name, a clean (not provisional) lap, under 3 MB.     python tools/references/check_library.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools", "tests"))
from _common import load  # noqa: E402

sc = load()
folder = os.path.join(REPO, "references")
bad = n = 0
for f in sorted(os.listdir(folder)):
    if not f.endswith(".json"):
        continue
    n += 1
    path = os.path.join(folder, f)
    try:
        if os.path.getsize(path) > 3_000_000:
            raise ValueError("over 3 MB")
        d = json.load(open(path, encoding="utf-8"))
        prob = sc.ref_problem(d)
        if prob:
            raise ValueError(prob)
        if sc.library_file_name(d["key"]) != f:
            raise ValueError(f"file name should be {sc.library_file_name(d['key'])}")
        if d.get("provisional"):
            raise ValueError("provisional lap (had an off-track moment)")
        print(f"ok   {f}  ({sc.fmt_time(d['best_time']).replace(' ', ':')})")
    except Exception as e:
        bad += 1
        print(f"FAIL {f}: {e}")
tfolder = os.path.join(folder, "tracks")
nt = 0
shapes = []
for f in sorted(os.listdir(tfolder)) if os.path.isdir(tfolder) else []:
    if not f.endswith(".json"):
        continue
    nt += 1
    try:
        d = json.load(open(os.path.join(tfolder, f), encoding="utf-8"))
        prob = sc.track_file_problem(d)
        if prob or d["id"] + ".json" != f:
            raise ValueError(prob or "id doesn't match the file name")
        sc._STARTER_DATA, sc._STARTER_NAMES = {d["id"]: [float(d["length"]), d["steps"]]}, {}
        st = sc.starter_reference(d["id"], "gt3")
        if not st or len(st["corners"]) < 3:
            raise ValueError("no usable starter lap")
        shapes.append((d["id"], d["phrases"], float(d["length"]), d.get("games")))
        print(f"ok   tracks/{f}  ({d['length']:.0f} m, GT3 {sc.fmt_time(st['best_time']).replace(' ', ':')}, "
              f"{len(st['corners'])} corners)")
    except Exception as e:
        bad += 1
        print(f"FAIL tracks/{f}: {e}")
for i, (a, pa, la, ga) in enumerate(shapes):     # a sim's track name and length must lead to one file only
    for b, pb, lb, gb in shapes[i + 1:]:
        if ga == gb and abs(la - lb) / max(la, lb) <= 0.01 and any(f" {x} " in f" {y} " or f" {y} " in f" {x} " for x in pa for y in pb):
            bad += 1
            print(f"FAIL tracks: {a} and {b} have the same name and nearly the same length")
bpath = os.path.join(folder, "benchmarks", "laps.json")
if os.path.exists(bpath):
    bd = json.load(open(bpath, encoding="utf-8"))
    prob = sc.bench_problem(bd)
    if not prob:
        sc._STARTER_DATA = sc._STARTER_NAMES = None
        sc.TRACK_DIR = tfolder
        known = set(sc.starter_tracks()) | set(bd["tracks"])
        unknown = sorted({row[2] for row in bd["laps"]} - known)
        prob = f"laps for unknown tracks: {', '.join(unknown)}" if unknown else None
    print(f"FAIL benchmarks/laps.json: {prob}" if prob else f"ok   benchmarks/laps.json  ({len(bd['laps'])} lap times)")
    bad += 1 if prob else 0
for name in sc.REAL_FILES:                       # real-life laps: usable, and only for circuits SimCoach knows
    rpath = os.path.join(folder, "real", name)
    if not os.path.exists(rpath):
        continue
    rd = json.load(open(rpath, encoding="utf-8"))
    prob = sc.real_problem(name, rd)
    if not prob:
        sc._STARTER_DATA = sc._STARTER_NAMES = None
        sc.TRACK_DIR = tfolder
        unknown = sorted((set(rd["laps"]) | set(rd.get("poles", {}))) - set(sc.starter_tracks()) - set(sc.benchmarks()["tracks"]))
        prob = f"laps for unknown tracks: {', '.join(unknown)}" if unknown else None
    print(f"FAIL real/{name}: {prob}" if prob else f"ok   real/{name}  ({len(rd['laps'])} circuits)")
    bad += 1 if prob else 0
print(f"{n} laps and {nt} starter-lap tracks in the library, {bad} with problems")
sys.exit(1 if bad else 0)
