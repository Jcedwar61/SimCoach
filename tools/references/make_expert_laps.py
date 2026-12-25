"""Build the library's reference laps from the Assetto Corsa Gym dataset: expert laps, and driven laps in the MX-5.

    python tools/references/make_expert_laps.py <download folder>

The dataset (huggingface.co/datasets/dasgringuen/assettoCorsaGym, CC BY 4.0) holds 50 Hz recordings of 15 people driving
Assetto Corsa: a professional esports driver, four experts who race online, casual drivers and beginners. It doesn't
say which recording is whose, so the laps are credited to the dataset and never to a person or as "the professional's".
For the GT3 and the F3 car only the quickest drivers' recordings are used. None of them drove the Mazda MX-5, so its laps
are from other people in the dataset and are credited as driven laps, not expert ones. Each recording is replayed through SimCoach's own Coach, as if it were being
driven, and the quickest clean lap (never more than two wheels off, SimCoach's own rule for Assetto Corsa) is written
to references/. Only the MoTeC files are read; the dataset's pickles are never opened."""
import json
import os
import struct
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools", "tests"))
from _common import headless_coach, load  # noqa: E402

BASE = "https://huggingface.co/datasets/dasgringuen/assettoCorsaGym/resolve/main/data_sets/"
TREE = "https://huggingface.co/api/datasets/dasgringuen/assettoCorsaGym/tree/main/data_sets/"
CREDIT = "Expert lap: Assetto Corsa Gym dataset (Remonda et al., 2024), CC BY 4.0"
DRIVEN = "Driven lap: Assetto Corsa Gym dataset (Remonda et al., 2024), CC BY 4.0"     # by a person, not one of the quickest
# recording, the track as Assetto Corsa names it (with its layout), the car's steering lock each way (degrees)
STINTS = (
    ("ks_barcelona-layout_gp/bmw_z4_gt3/20240325_WL/laps/ks_barcelona_&_bmw_z4_gt3_&_WL_&_stint_2.ld", "ks_barcelona (layout_gp)", 320.0),
    ("ks_barcelona-layout_gp/bmw_z4_gt3/20240411_A_12_312/laps/ks_barcelona_&_bmw_z4_gt3_&_KC Sim Racer_&_stint_6.ld",
     "ks_barcelona (layout_gp)", 320.0),
    ("ks_barcelona-layout_gp/dallara_f317/20240410_A_21_231/laps/ks_barcelona_&_dallara_f317_&_KC Sim Racer_&_stint_5.ld",
     "ks_barcelona (layout_gp)", 240.0),
    ("ks_red_bull_ring-layout_gp/bmw_z4_gt3/20240411_A_12_312/laps/ks_red_bull_ring_&_bmw_z4_gt3_&_KC Sim Racer_&_stint_8.ld",
     "ks_red_bull_ring (layout_gp)", 320.0),
    ("ks_red_bull_ring-layout_gp/dallara_f317/20240410_A_12_123/laps/ks_red_bull_ring_&_dallara_f317_&_KC Sim Racer_&_stint_3.ld",
     "ks_red_bull_ring (layout_gp)", 240.0),
    ("monza/bmw_z4_gt3/20240325_WL/laps/monza_&_bmw_z4_gt3_&_WL_&_stint_1.ld", "monza", 320.0),
    ("monza/bmw_z4_gt3/20240410_A_21_231/laps/monza_&_bmw_z4_gt3_&_KC Sim Racer_&_stint_3.ld", "monza", 320.0),
    ("monza/dallara_f317/20240410_A_21_231/laps/monza_&_dallara_f317_&_KC Sim Racer_&_stint_5.ld", "monza", 240.0),
    # "*": the file name holds the name of the account it was recorded with, so it's looked up instead of written here
    ("ks_barcelona-layout_gp/ks_mazda_miata/20240329_HC/laps/*_stint_3.ld", "ks_barcelona (layout_gp)", 504.0),
    ("ks_barcelona-layout_gp/ks_mazda_miata/20240229_HC/laps/*_stint_1.ld", "ks_barcelona (layout_gp)", 504.0),
    ("ks_red_bull_ring-layout_gp/ks_mazda_miata/20240313_OP/laps/*_stint_1.ld", "ks_red_bull_ring (layout_gp)", 504.0),
    ("ks_red_bull_ring-layout_gp/ks_mazda_miata/20240229_HC/laps/*_stint_1.ld", "ks_red_bull_ring (layout_gp)", 504.0),
    ("monza/ks_mazda_miata/20240229_HC/laps/*_stint_1.ld", "monza", 504.0),
    ("monza/ks_mazda_miata/20240313_OP/laps/*_stint_1.ld", "monza", 504.0),
)


class Ld:
    """The channels of a MoTeC .ld log. The names in its header are never read."""
    FMT = {(7, 2): "e", (7, 4): "f", (0, 2): "h", (0, 4): "i", (3, 2): "h", (3, 4): "i", (5, 2): "h", (5, 4): "i"}

    def __init__(self, path):
        with open(path, "rb") as fh:
            self.b = fh.read()
        self.ch, p = {}, struct.unpack_from("<I", self.b, 8)[0]
        while p and len(self.ch) < 1000:
            _prev, nxt, data, n, _c, kind, size, freq, shift, mul, scale, dec = struct.unpack_from("<IIIIHHHHhhhh", self.b, p)
            name = self.b[p + 32:p + 64].split(b"\0")[0].decode("latin1")
            self.ch[name] = (data, n, freq, self.FMT[(kind, size)], shift, mul, scale, dec)
            p = nxt

    def __getitem__(self, name):
        data, n, _freq, fmt, shift, mul, scale, dec = self.ch[name]
        return [(x / scale * 10.0 ** -dec + shift) * mul for x in struct.unpack_from(f"<{n}{fmt}", self.b, data)]

    def rate(self, name):
        return self.ch[name][2]


def fetch(folder, rel):
    if "*" in rel:
        d, end = rel.split("/*")
        here = os.path.join(folder, *d.split("/"))
        names = os.listdir(here) if os.path.isdir(here) else []
        if not any(n.endswith(end) for n in names):
            with urllib.request.urlopen(TREE + urllib.parse.quote(d), timeout=120) as r:
                names = [x["path"].rsplit("/", 1)[1] for x in json.load(r)]
        rel = d + "/" + next(n for n in names if n.endswith(end))
    path = os.path.join(folder, *rel.split("/"))
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with urllib.request.urlopen(BASE + urllib.parse.quote(rel), timeout=120) as r:
            raw = r.read()
        with open(path, "wb") as fh:
            fh.write(raw)
    return path


def frames(sc, ld, track, car, lock):
    """The recording as the Frames SimCoach would have read from the game."""
    c = {k: ld[v] for k, v in (
        ("lap", "Session Lap Count"), ("pct", "Car Pos Norm"), ("v", "Ground Speed"), ("thr", "Throttle Pos"), ("brk", "Brake Pos"),
        ("st", "Steering Angle"), ("gear", "Gear"), ("rpm", "Engine RPM"), ("maxrpm", "Max RPM"), ("cur", "Lap Time"),
        ("last", "Last Lap Time"), ("pit", "In Pit"), ("out", "Num Tires Off Track"), ("bad", "Lap Invalidated"), ("fuel", "Fuel Level"))}
    w = [ld[f"Wheel Angular Speed {x}"] for x in ("FL", "FR", "RL", "RR")]
    rad = [ld[f"Tire Radius {x}"] for x in ("FL", "FR", "RL", "RR")]
    dt = 1.0 / ld.rate("Ground Speed")
    length, done = 0.0, [i for i in range(1, len(c["lap"])) if round(c["lap"][i]) != round(c["lap"][i - 1])]
    if len(done) >= 2:                           # one whole lap, from its speed
        length = sum(c["v"][i] / 3.6 * dt for i in range(done[0], done[1]))
    for i in range(len(c["v"])):
        yield i * dt, sc.Frame(
            "AC", track, car, max(0, round(c["lap"][i])), min(0.99999, max(0.0, c["pct"][i])), c["v"][i],
            min(1.0, max(0.0, c["thr"][i] / 100)), min(1.0, max(0.0, c["brk"][i] / 100)), c["st"][i] / lock, round(c["gear"][i]),
            c["rpm"][i], c["cur"][i], c["last"][i], c["pit"][i] > 0.5, c["out"][i] > 2.5, max_rpm=c["maxrpm"][i], fuel=c["fuel"][i],
            lap_invalid=c["bad"][i] > 0.5, wheel_kmh=[abs(w[k][i]) * rad[k][i] / 1000 * 3.6 for k in range(4)],
            track_len=length or None, session="practice")


def main():
    folder = sys.argv[1]
    sc = load()
    best = {}
    for rel, track, lock in STINTS:
        car = rel.split("/")[1]
        ld = Ld(fetch(folder, rel))
        cfg = sc.load_config()
        cfg.update(starter_laps=False, shared_refs=False)
        _cfg, voice, coach = headless_coach(sc, cfg)
        voice.log = lambda m: None
        for t, f in frames(sc, ld, track, car, lock):
            coach.update(f, 1000.0 + t)
        if coach.ref is None or coach.ref_provisional:
            print(f"no clean lap in {rel}")
            continue
        print(f"{track:32s} {car:14s} {coach.best_time:8.3f}  {len(coach.corners)} corners")
        if (track, car) not in best or coach.best_time < best[(track, car)][0]:
            best[(track, car)] = (coach.best_time, coach, rel.split("/")[2][:8])
    for (track, car), (secs, coach, day) in sorted(best.items()):
        r = lambda x: round(x, 4) if isinstance(x, float) else x        # noqa: E731
        d = {"key": ["AC", track, car], "ref": {k: [r(x) for x in v] for k, v in coach.ref.items()}, "best_time": round(secs, 3),
             "corners": [list(c) for c in coach.corners],
             "best_corner": {str(k): {a: r(b) for a, b in v.items()} for k, v in coach.best_corner.items()},
             "saved": f"{day[:4]}-{day[4:6]}-{day[6:]} 12:00", "provisional": False, "source": "library",
             "credit": DRIVEN if car == "ks_mazda_miata" else CREDIT}
        prob = sc.ref_problem(d)
        assert prob is None, prob
        out = os.path.join(REPO, "references", sc.library_file_name(d["key"]))
        if os.path.exists(out):                  # never over a quicker shared lap; the same lap keeps its corner numbers
            with open(out, encoding="utf-8") as fh:
                if json.load(fh)["best_time"] <= d["best_time"]:
                    print("kept ", os.path.basename(out))
                    continue
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(d, fh, separators=(",", ":"))
        print("wrote", os.path.basename(out), os.path.getsize(out))


if __name__ == "__main__":
    main()
