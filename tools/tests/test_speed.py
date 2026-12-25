"""The faster ways of doing things give the same answers as the plain ones, and stay right when files change."""
import json
import os
import struct
import sys
import tempfile
import threading
import time
import base64
import zlib

from _common import check, done, load

sc = load()
np = sc._np

# all tracks at once: the same lap times as one simulated lap at a time
data, names, _only = sc._starter_load()
some = list(names)[::7]
shapes = [sc._starter_shape(data[t]) for t in some]
worst = 0.0
for cls in ("gt3", "f1", "proto", "road"):
    car = sc._starter_car(cls)
    plain = [sc.starter_reference(t, cls)["best_time"] for t in some]
    worst = max([worst] + [abs(a - b) for a, b in zip(sc._lap_times(shapes, car), plain)])
check(worst < 0.0011, f"starter table: lap times for many tracks at once match single laps ({worst:.5f} s)")
sc._np = None
one = sc._lap_times(shapes[:2], sc._starter_car("gt3"))
sc._np = np
check(max(abs(a - b) for a, b in zip(one, sc._lap_times(shapes[:2], sc._starter_car("gt3")))) < 1e-9, "...and without numpy")
check(sc._lap_times([], sc._starter_car("gt3")) == [], "no tracks, no lap times")

# the library sync swaps the tables while the coaching thread reads them
stop, errs = threading.Event(), []


def swap():
    while not stop.is_set():
        sc.starter_tracks_changed()
        sc.benchmarks_changed()
        sc.real_laps_changed()


def use():
    try:
        while not stop.is_set():
            sc.starter_track("ACC", "Spa", 7004.0)
            sc.benchmark_lap("ACC", "x", "gt3", "Spa")
            assert sc.starter_tracks() is not None and "races.json" in sc.real_laps()
    except Exception as e:
        errs.append(repr(e))


every = sys.getswitchinterval()
sys.setswitchinterval(1e-5)
ts = [threading.Thread(target=f, daemon=True) for f in (swap, use, use)]
for t in ts:
    t.start()
time.sleep(2.0)
stop.set()
for t in ts:
    t.join(20)
sys.setswitchinterval(every)
check(not errs, f"tables swapped while they are read: never missing ({errs[:1]})")

# facts about a file are remembered until it changes
d = tempfile.mkdtemp(prefix="simcoach-test-facts-")
p, seen = os.path.join(d, "a.json"), []


def read(path):
    seen.append(1)
    try:
        return open(path, encoding="utf-8").read()
    except OSError:
        return None


check(sc.file_fact(p, read) is None and sc.file_fact(p, read) is None and len(seen) == 2, "a missing file is looked for each time")
open(p, "w", encoding="utf-8").write("one")
check([sc.file_fact(p, read) for _ in range(3)] == ["one"] * 3 and len(seen) == 3, "an unchanged file is read once")
open(p, "w", encoding="utf-8").write("three")
check(sc.file_fact(p, read) == "three", "a changed file is read again")
os.remove(p)
check(sc.file_fact(p, read) is None, "a deleted file is noticed")

# the best laps folder: kept in step without reading unchanged laps again, whatever happens to either file
refs, best = tempfile.mkdtemp(prefix="simcoach-test-r-"), tempfile.mkdtemp(prefix="simcoach-test-b-")
r = sc.starter_reference(some[0])
lap = {"key": ["ACC", "spa", "car"], "ref": r["ref"], "best_time": r["best_time"], "corners": [list(c) for c in r["corners"]],
       "best_corner": {str(k): v for k, v in r["best_corner"].items()}, "saved": "2026-12-01 10:00", "source": "own"}
name = sc.library_file_name(lap["key"])
src, dest = os.path.join(refs, name), os.path.join(best, name)


def write(**over):
    with open(src, "w", encoding="utf-8") as fh:
        json.dump(dict(lap, **over), fh)


write()
check(sc.save_best_laps(refs, best) == [name] and sc.save_best_laps(refs, best) == [], "a best lap is saved once")
real, loads = sc.shareable_lap, []
sc.shareable_lap = lambda q: loads.append(q) or real(q)
sc.save_best_laps(refs, best)
sc.shareable_lap = real
check(not loads, "an unchanged lap isn't read again")
os.remove(dest)
check(sc.save_best_laps(refs, best) == [name], "a best lap deleted from the folder comes back")
open(dest, "w").write("{}")
check(sc.save_best_laps(refs, best) == [name], "...and a damaged one is put right")
write(best_time=lap["best_time"] - 1.25)
check(sc.save_best_laps(refs, best) == [name] and json.load(open(dest))["best_time"] == lap["best_time"] - 1.25, "a faster lap replaces it")
write(best_time=lap["best_time"] - 1.25, source="library")
check(sc.save_best_laps(refs, best) == [] and not sc.file_fact(src, sc._is_shareable), "a library lap in its place isn't shared")


# theme pictures: the same with and without numpy, and smooth at the corners
def pixels(b64):
    raw, i, z, w = base64.b64decode(b64), 8, b"", 0
    while i < len(raw):
        n, tag = struct.unpack(">I", raw[i:i + 4])[0], raw[i + 4:i + 8]
        if tag == b"IHDR":
            w = struct.unpack(">I", raw[i + 8:i + 12])[0]
        elif tag == b"IDAT":
            z += raw[i + 8:i + 8 + n]
        i += 12 + n
    rows = zlib.decompress(z)
    return [rows[k + 1:k + 1 + 4 * w] for k in range(0, len(rows), 1 + 4 * w)]


kinds = {"button": dict(fill="#4a8cff"), "field": dict(fill="#1a212b", border="#2f3946", under="#11161d"),
         "tick": dict(fill="#4a8cff", mark=[(4.6, 9.3), (7.7, 12.3), (13.4, 6.2)], mark_col="#ffffff", mark_w=2.0, rect=(0, 0, 18, 18),
                      under="#11161d"),
         "dot": dict(fill="#4a8cff", mark=("dot", 3.5), mark_col="#ffffff", rect=(0, 0, 18, 18)),
         "chevron": dict(mark=[(7.0, 7.0), (11.0, 11.0), (15.0, 7.0)], mark_col="#8a95a5"), "tab": dict(fill="#0a0d12", bar=("#4a8cff", 2))}
for kind, kw in kinds.items():
    a = pixels(sc._ui_shape(20, 20, 7, **kw))
    sc._np = None
    b = pixels(sc._ui_shape(20, 20, 7, **kw))
    sc._np = np
    off = max(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q))
    check(len(a) == 20 and off <= 1, f"{kind}: the same picture with and without numpy (off by {off})")
    if kind == "button":
        edge = {row[4 * x + 3] for row in a for x in range(20)}
        check(0 in edge and 255 in edge and len(edge) > 4, "a button without a border has smooth corners")
done()
