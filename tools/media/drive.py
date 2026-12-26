"""A simulated driver for the videos: laps of Spa on the real circuit's centreline, with mistakes put in on purpose
at chosen corners so the coach has something true to say, and rivals to race. It feeds SimCoach frames like a sim does
and keeps a log of where everything was, which render.js draws afterwards: picture and coaching match exactly."""
import json
import math
import os
import time
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TUM = "https://raw.githubusercontent.com/TUMFTM/racetrack-database/master/"     # LGPL-3.0, see THIRD_PARTY_NOTICES.md
# Height above the start line (metres) by distance round the lap: Spa's shape by eye, not surveyed.
HILLS = [(0, 0), (280, 3), (700, -14), (900, -23), (985, -25), (1060, -19), (1180, -1), (1300, 8), (1500, 14), (2200, 40),
         (2450, 44), (2900, 29), (3300, 17), (3900, -5), (4400, -20), (4900, -36), (5300, -40), (5900, -27), (6300, -14),
         (6750, -3)]
GEARS = (108, 146, 184, 220, 252, 290)       # km/h at the red line
RED = 9000.0


def _csv(name, cache):
    p = os.path.join(cache, name.replace("/", "_"))
    if not os.path.exists(p):
        with urllib.request.urlopen(TUM + name) as r, open(p, "wb") as f:
            f.write(r.read())
    return np.loadtxt(p, delimiter=",", comments="#")


def _loop(p, step):
    """A closed line, evenly spaced."""
    p = np.vstack([p, p[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    n = int(round(s[-1] / step))
    q = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(q, s, p[:, k]) for k in range(p.shape[1])], 1), s[-1]


def _smooth(a, n):
    k = np.hanning(n + 2)[1:-1]
    k /= k.sum()
    pad = np.r_[a[-n:], a, a[:n]]
    return np.convolve(pad, k, "same")[n:-n]


class Track:
    """Everything by whole metres round the racing line."""

    def __init__(self, cache):
        os.makedirs(cache, exist_ok=True)
        c, _ = _loop(_csv("tracks/Spa.csv", cache), 1.0)
        for k in (0, 1):
            c[:, k] = _smooth(c[:, k], 15)
        r, self.L = _loop(_csv("racelines/Spa.csv", cache), 1.0)
        for k in (0, 1):
            r[:, k] = _smooth(r[:, k], 21)
        n = self.n = len(r)
        t = np.roll(c[:, :2], -1, 0) - np.roll(c[:, :2], 1, 0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        nrm = np.stack([t[:, 1], -t[:, 0]], 1)                       # to the right of the driving direction
        near, j = np.empty(n, int), 0
        for i in range(n):                                           # the centreline point beside each racing-line point
            w = (np.arange(j - 40, j + 41)) % len(c)
            j = near[i] = w[np.argmin(((c[w, :2] - r[i, :2]) ** 2).sum(1))]
        self.c, self.nrm = c[near, :2], nrm[near]
        for k in (0, 1):
            self.c[:, k], self.nrm[:, k] = _smooth(self.c[:, k], 9), _smooth(self.nrm[:, k], 9)
        self.wr, self.wl = c[near, 2], c[near, 3]
        self.lat = _smooth(((r[:, :2] - self.c) * self.nrm).sum(1), 9)
        d = np.roll(r[:, :2], -1, 0) - r[:, :2]
        head = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        self.k = _smooth(-np.diff(np.r_[head, head[0] + round((head[-1] - head[0]) / math.tau) * math.tau]), 21)   # + right
        x, z = zip(*(HILLS + [(self.L, 0)]))
        xs = np.r_[np.array(x[-4:-1]) - self.L, x, np.array(x[1:4]) + self.L]
        zs = np.r_[z[-4:-1], z, z[1:4]]
        self.h = _smooth(np.interp(np.arange(n), xs, zs), 161)
        self.line = _loop(_csv("tracks/Spa.csv", cache), 2.0)[0]

    def at(self, a, s):
        return np.interp(s % self.n, np.arange(self.n + 1), np.r_[a, a[:1]])

    def place(self, s, lat):
        """World position (x, height, y) at s metres round, lat metres right of the centreline."""
        i = s % self.n
        return (self.at(self.c[:, 0], i) + self.at(self.nrm[:, 0], i) * lat, self.at(self.h, i),
                self.at(self.c[:, 1], i) + self.at(self.nrm[:, 1], i) * lat)


class Driver:
    M, P, MU, MUB, CDA, CLA = 1300.0, 385e3, 1.52, 1.62, 1.12, 3.0

    def __init__(self, track, pace=1.0):
        self.t, self.pace = track, pace

    def lap(self, faults=(), grip=1.0):
        """Speed (m/s), throttle, brake, for each metre. A fault: {"at": apex metres, "early": metres braked too early,
        "slow": km/h down at the apex, "late": metres late on the throttle}."""
        g, n, k = 9.81, self.t.n, np.abs(self.t.k) + 1e-9
        kd, kr = 0.6 * self.CLA / self.M, 0.6 * self.CDA / self.M
        mu, mub = self.MU * self.pace * grip, self.MUB * self.pace * grip
        a = np.maximum(k - mu * kd, 1e-6)
        lim = np.minimum(np.sqrt(mu * g / a), 82.0)
        for f in faults:
            lo, hi = int(f["at"]) - 45, int(f["at"]) + 45
            w = np.arange(lo, hi) % n
            j = lo + int(np.argmin(lim[w]))
            v = lim[j % n] - f.get("slow", 0) / 3.6
            for q in range(-25 - int(f.get("early", 0)), int(f.get("late", 0)) + 25):
                lim[(j + q) % n] = min(lim[(j + q) % n], v * (1 + max(0, abs(q) - 25 if q > 0 else 0) * 0.002))
        v = lim.copy()

        def room(x, i, m):
            top = mu * (g + kd * x * x)
            return m * (g + kd * x * x) * math.sqrt(max(0.0, 1 - min(1.0, x * x * k[i] / top) ** 2))
        s0 = int(np.argmin(lim))
        for q in range(1, 2 * n):
            i, p = (s0 + q) % n, (s0 + q - 1) % n
            x = v[p]
            acc = min(room(x, p, mu * 0.8), self.P / (self.M * max(x, 8))) - kr * x * x
            v[i] = min(v[i], math.sqrt(max(x * x + 2 * acc, 9)))
        for q in range(2 * n, 0, -1):
            i, p = (s0 + q) % n, (s0 + q - 1) % n
            v[p] = min(v[p], math.sqrt(v[i] ** 2 + 2 * (room(v[i], i, mub) * 0.93 + kr * v[i] ** 2)))
        acc = _smooth(v * (np.roll(v, -1) - np.roll(v, 1)) / 2, 9)
        push = (acc + kr * v * v) / (self.P / (self.M * np.maximum(v, 8)))
        thr = np.clip(np.where(push > 0.80, 1.0, push / 0.85), 0, 1)
        brk = np.clip((-acc - kr * v * v - 0.6) / (mub * (g + kd * v * v)) * 1.12, 0, 1)
        thr = np.maximum(thr, np.minimum(0.16, k * 25))              # it takes some throttle just to hold speed in a corner
        thr[brk > 0.04] = 0
        return v, _smooth(thr, 11), _smooth(brk, 9)


class SpaReader:
    """The reader SimCoach is given. `plan[lap]` lists that lap's faults; `rivals` are functions of the player's total
    distance giving (metres ahead, metres right of the centreline); `me` moves the player's own line the same way."""
    name = "ACC"

    def __init__(self, sc, track, plan, laps=12, start=0.0, rivals=(), me=None, session="race", clock=None, seed=3,
                 pace=1.0, position=6, cars=24, fuel=None, last=0.0, log=None):
        self.sc, self.t, self.plan, self.laps, self.rivals, self.me = sc, track, plan, laps, rivals, me
        self.session, self.clock, self.position, self.cars = session, clock or time.monotonic, position, cars
        self.D, self.cur, self.last, self.lapn, self.then = start * track.n, 0.0, last, 0, None
        self.fuel = fuel if fuel is not None else 51.0
        self.drv, self.rng, self.log, self.end, self.gone = Driver(track, pace), np.random.default_rng(seed), log, False, False
        self.names = ["Marta Lindqvist", "Tom Achterberg", "Ruben Salas", "Ines Moreau"]
        self.made = {}
        self.temp = np.array([82.0, 84.0, 80.0, 82.5])
        v0 = self.lap_data(0)[0]
        self.cur = float((1 / v0[:int(self.D)]).sum())         # joining part way round, the sim's lap clock is already running

    def raw_blocks(self):
        return {}

    def close(self):
        pass

    def connected(self):
        return not self.gone

    def lap_data(self, n):
        if n not in self.made:
            self.made[n] = self.drv.lap(self.plan.get(n, ()), grip=1.0 + self.rng.normal(0, 0.0008))
        return self.made[n]

    def read(self):
        now = self.clock()
        dt = 0.0 if self.then is None else min(0.1, now - self.then)
        self.then = now
        T, s = self.t, self.D % self.t.n
        v, thr, brk = (float(T.at(a, s)) for a in self.lap_data(self.lapn))
        self.D += v * dt
        self.cur += dt
        self.fuel = max(1.0, self.fuel - v * dt / T.n * 3.4)
        if self.D // T.n > self.lapn:
            over = (self.D % T.n) / v
            self.lapn += 1
            self.last, self.cur = self.cur - over, over
        s = self.D % T.n
        k = float(T.at(T.k, s))
        lat = float(T.at(T.lat, s))
        if self.me:
            lat = self.me(self.D, lat)
        x, h, y = (float(q) for q in T.place(s, lat))
        kmh = v * 3.6
        gear = next((i for i, top in enumerate(GEARS) if kmh < top * 0.985), 5)
        rpm = max(4200.0, RED * kmh / GEARS[gear])
        load = v * v * k / 9.81                                     # g, right-hand corner positive
        goal = np.array([84 + 5 * max(0, load) + 9 * brk, 86 + 5 * max(0, -load) + 9 * brk, 82 + 5 * max(0, load) + 5 * thr,
                         84 + 5 * max(0, -load) + 5 * thr])
        self.temp += (goal - self.temp) * min(1, dt / 14)
        temps = [float(q) for q in self.temp]
        lean = 4.0 * max(-1.5, min(1.5, load))
        zones = [(q - lean + 1.5, q, q + lean + 1.0) for q in temps]
        steer = math.degrees(math.atan(2.5 * k) * 13.5) + math.degrees(k * v * v * 0.012)
        cars, meta = [], []
        for name, f in zip(self.names, self.rivals):
            ahead, off = f(self.D)
            p = [float(q) for q in T.place(self.D + ahead, off if off is not None else float(T.at(T.lat, self.D + ahead)))]
            cars.append(tuple(p))
            meta.append({"name": name, "pos": tuple(p), "ahead": ahead})
        ahead = min((m for m in meta if m["ahead"] > 0), key=lambda m: m["ahead"], default=None)
        behind = max((m for m in meta if m["ahead"] <= 0), key=lambda m: m["ahead"], default=None)
        f = self.sc.Frame("ACC", "Spa", "Porsche 992 GT3 R", self.lapn, s / T.n, kmh, thr, brk, max(-1, min(1, steer / 270)),
                          gear + 1, rpm, self.cur, self.last, False, False, self.fuel, float(T.L), temps, RED,
                          [kmh] * 4, [26.4 + (q - 82) * 0.05 for q in temps], session=self.session, fuel_cap=120.0)
        pos = self.position - sum(1 for m in meta if m["ahead"] <= 0) + len([1 for r in self.rivals if r(0)[0] <= 0])
        if self.session == "race":
            f.position, f.cars, f.race_laps = pos, self.cars, self.laps
            f.gap_ahead = ahead["ahead"] / max(v, 15) if ahead else 2.4
            f.gap_behind = -behind["ahead"] / max(v, 15) if behind else 3.1
        f.tyre_zones, f.steer_deg, f.abs_on, f.tc_on = zones, steer, brk > 0.88, False
        f.pos = (x, h, y)
        f.others = [c for c in cars if abs(c[0] - x) < 25 and abs(c[2] - y) < 25]        # like the real readers: only cars close by
        f.around = [c for c in cars if abs(c[0] - x) < 24 and abs(c[2] - y) < 24]
        if self.log is not None:
            self.log.append((round(now, 4), self.lapn, round(self.D, 3), round(lat, 3), round(kmh, 2), round(thr, 3),
                             round(brk, 3), round(steer, 2), gear + 1, round(rpm), [(round(r(self.D)[0], 3), r(self.D)[1]) for r in self.rivals]))
        return f


def ramp(points):
    """A smooth curve through (distance, value) points."""
    xs, ys = np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)

    def f(d):
        i = int(np.clip(np.searchsorted(xs, d) - 1, 0, len(xs) - 2))
        q = float(np.clip((d - xs[i]) / (xs[i + 1] - xs[i]), 0, 1))
        return float(ys[i] + (ys[i + 1] - ys[i]) * q * q * (3 - 2 * q))
    return f


def export_track(T, path):
    json.dump({"n": T.n, "c": np.round(T.c, 3).tolist(), "nrm": np.round(T.nrm, 5).tolist(), "lat": np.round(T.lat, 3).tolist(),
               "wr": np.round(T.wr, 2).tolist(), "wl": np.round(T.wl, 2).tolist(), "h": np.round(T.h, 3).tolist(),
               "k": np.round(T.k, 6).tolist()}, open(path, "w"))
