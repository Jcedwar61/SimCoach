"""Cuts a video from takes (record.py): draws the drive (render.js), lays the recorded overlays, captions and the crew's
own audio over it, and encodes. python cut.py FILM OUT.mp4 [--draft]   (the films themselves are in films.py)"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import record                                                                # noqa: E402

CACHE, FPS, W, H, SR = record.CACHE, 30, 1920, 1080, 48000
KEY, MB = (1, 2, 3), 9.3
CREW = {"driver": ("YOU", "#a78bfa"), "narrator": ("", "#eef3f7"), "coach": ("COACH", "#ffd54f"), "engineer": ("ENGINEER", "#60a5fa"),
        "strategist": ("STRATEGIST", "#34d399"), "spotter": ("SPOTTER", "#f87171")}


def font(size, weight="SemiBold"):
    p = f"/usr/share/fonts/opentype/inter/Inter-{weight}.otf"
    return ImageFont.truetype(p, size) if os.path.exists(p) else ImageFont.truetype("DejaVuSans-Bold.ttf", size)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def pretty(t):
    t = re.sub(r"\b(\d) (\d\d\.\d)\b", r"\1:\2", t)
    return t.replace("k p h", "km/h").replace(":00.", ":00.")


class Take:
    def __init__(self, name):
        self.dir = os.path.join(CACHE, "takes", name)
        d = json.load(open(os.path.join(self.dir, "log.json")))
        self.t0, self.said, self.marks = d["t0"], d["said"], d["marks"]
        k = d["ticks"]
        self.a = {n: np.array([x[i] for x in k], float) for i, n in enumerate(("t", "lap", "D", "lat", "kmh", "thr", "brk", "steer", "gear", "rpm"))}
        self.riv = np.array([[[g, np.nan if q is None else q] for g, q in x[10]] for x in k], float)
        self.video = os.path.join(self.dir, "screen.mkv")
        self._shown = None

    def when(self, D):
        return float(np.interp(D, self.a["D"], self.a["t"]))

    def at(self, name, t):
        return np.interp(t, self.a["t"], self.a[name])

    def shown(self):
        """The time of the drive each recorded frame shows, from the dots in its corner."""
        if self._shown is None:
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", self.video, "-vf", f"crop=96:4:0:{H - 4},format=gray", "-f", "rawvideo", "-"],
                                 stdout=subprocess.PIPE).stdout
            b = np.frombuffer(raw, np.uint8).reshape(-1, 4, 96)[:, 1, 2::4] > 127
            n = (b * (1 << np.arange(24))).sum(1)
            self._shown = self.a["t"][np.clip(n - 1, 0, len(self.a["t"]) - 1)]
            k = int(np.argmax(n == n[-1]))                          # once coaching stops, the dots stand still
            self._shown = np.r_[self._shown[:k], self._shown[k] + np.arange(len(n) - k) / 30]
        return self._shown


class Frames:
    """Frames of a recording in order, by the moment they show."""

    def __init__(self, take, t):
        self.s = take.shown()
        self.n = max(0, int(np.searchsorted(self.s, t)) - 2)
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(0, self.n - 0.4) / 30:.4f}", "-i", take.video, "-f", "rawvideo", "-pix_fmt",
                                   "rgb24", "-"], stdout=subprocess.PIPE, bufsize=W * H * 3)
        self.cur = self._next()

    def _next(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            return None
        f = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
        f[H - 4:, :100] = f[H - 5:H - 4, :100]                         # without the dots that keep the time
        return f

    def at(self, t):
        while self.n + 1 < len(self.s) and self.s[self.n + 1] <= t:
            f = self._next()
            if f is None:
                break
            self.cur, self.n = f, self.n + 1
        return self.cur

    def close(self):
        self.p.kill()


# ---- the drawn drive
def states(take, seg):
    out, n = [], int(round((seg["t1"] - seg["t0"]) * FPS))
    T, rng = json.load(open(os.path.join(CACHE, "track.json"))), np.random.default_rng(1)
    lat, N, k = np.array(T["lat"]), T["n"], np.array(T["k"])
    jig = np.convolve(rng.normal(0, 1, n + 8), [0.2, 0.3, 0.3, 0.2], "same")
    line = lambda D: float(np.interp(D % N, np.arange(N), lat))
    dt = 1 / FPS
    for i in range(n):
        t = seg["t0"] + i * dt
        g = lambda name, u=t: float(take.at(name, u))
        D, v = g("D"), g("kmh") / 3.6
        curve = float(np.interp(D % N, np.arange(N), k))
        r = []
        for q in range(take.riv.shape[1]):
            off = float(np.interp(t, take.a["t"], take.riv[:, q, 0]))
            side = take.riv[min(len(take.a["t"]) - 1, int(np.searchsorted(take.a["t"], t))), q, 1]
            free = np.isnan(side)
            la = line(D + off) if free else float(np.interp(t, take.a["t"], np.nan_to_num(take.riv[:, q, 1])))
            la2 = line(D + off + 3) if free else float(np.interp(t + 3 / max(v, 5), take.a["t"], np.nan_to_num(take.riv[:, q, 1])))
            r.append([round(off, 3), round(la, 3), round(la2, 3)])
        a = (g("kmh", t + 0.12) - g("kmh", t - 0.12)) / 3.6 / 0.24 / 9.81
        cam = next(c for d, c in reversed(seg["cams"]) if i * dt >= d)
        out.append(dict(cam=cam, D=round(D, 3), lat=round(g("lat"), 3), lat2=round(g("lat", t + 3 / max(v, 5)), 3), kmh=round(g("kmh"), 1), rpm=round(g("rpm")),
                        gear=int(take.a["gear"][min(len(take.a["t"]) - 1, int(np.searchsorted(take.a["t"], t)))]), lap=max(1, int(D // N)), steer=round(g("steer"), 2), brk=round(g("brk"), 3),
                        g=round(v * v * curve / 9.81, 3), long=round(a, 3), bump=round(float(jig[i]) * 0.0012 * min(1, v / 60), 5), rivals=r))
    return out


def plates(jobs, workers=3):
    """Draw every segment that isn't drawn yet. jobs: [(frames, path)]"""
    todo = []
    for fr, path in jobs:
        for c in range(0, len(fr), 90):
            p = f"{path}.{c // 90:03d}.mp4"
            if not os.path.exists(p):
                todo.append((fr[c:c + 90], p))
    base = dict(modules=os.path.join(CACHE, "node_modules"), data=CACHE, width=W, fps=FPS)
    lanes = [todo[i::workers] for i in range(workers)]
    run = []
    for i, lane in enumerate(lanes):
        if lane:
            j = os.path.join(CACHE, f"job{os.getpid()}_{i}.json")
            json.dump(dict(base, parts=[{"frames": f, "out": p} for f, p in lane]), open(j, "w"))
            run.append(subprocess.Popen(["node", os.path.join(HERE, "render.js"), j]))
    if any(p.wait() for p in run):
        raise SystemExit("render failed")


def plate_path(fr):
    src = "".join(open(os.path.join(HERE, f)).read() for f in ("scene.js", "film.js"))
    return os.path.join(CACHE, "plates", hashlib.sha1((json.dumps(fr) + src).encode()).hexdigest()[:16])


def read_plate(path, n):
    for c in range(0, n, 90):
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", f"{path}.{c // 90:03d}.mp4", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, bufsize=W * H * 3)
        while True:
            b = p.stdout.read(W * H * 3)
            if len(b) < W * H * 3:
                break
            yield np.frombuffer(b, np.uint8).reshape(H, W, 3)


# ---- drawing on top
def blend(img, pic, x, y, a=1.0):
    """pic (RGBA array) onto img at x, y."""
    h, w = pic.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or a <= 0:
        return
    p = pic[y0 - y:y1 - y, x0 - x:x1 - x]
    m = p[..., 3:].astype(np.float32) * (a / 255)
    r = img[y0:y1, x0:x1]
    r[:] = (r * (1 - m) + p[..., :3] * m + 0.5).astype(np.uint8)


def overlay_on(img, scr):
    """The app's own overlays: their see-through colour is left out, the rest lies on the race like on a PC."""
    solid = (scr[..., 0] != KEY[0]) | (scr[..., 1] != KEY[1]) | (scr[..., 2] != KEY[2])
    solid[H - 4:] = False
    for x0, x1, y0, y1, a in ((0, 900, 0, 520, 0.93), (0, 480, 690, H - 4, 0.92), (1500, W, 700, H - 4, 0.92)):
        m = (solid[y0:y1, x0:x1, None] * np.float32(a))
        r = img[y0:y1, x0:x1]
        r[:] = (r * (1 - m) + scr[y0:y1, x0:x1] * m + 0.5).astype(np.uint8)


def wrap(d, text, f, most):
    lines, cur = [], ""
    for w in text.split():
        if cur and d.textlength(cur + " " + w, font=f) > most:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    if len(lines) == 2:                                      # two even lines read better than a long one and a stub
        words = text.split()
        k = min(range(1, len(words)), key=lambda k: max(d.textlength(" ".join(words[:k]), font=f), d.textlength(" ".join(words[k:]), font=f)))
        lines = [" ".join(words[:k]), " ".join(words[k:])]
    return lines


def caption(who, text, most=1060):
    tag, col = CREW[who]
    f, ft = font(40), font(22, "Bold")
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    lines = wrap(d, text, f, most)
    tw = max(d.textlength(x, font=f) for x in lines)
    head = 34 if tag else 0
    w, h = int(tw) + 76, 30 + head + 50 * len(lines) + 10
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 36, fill=(8, 12, 16, 222))
    ImageDraw.Draw(im).rounded_rectangle((0, 36, 11, h * 2 - 37), 5, fill=col)
    im = im.resize((w, h), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    if tag:
        d.text((38, 18), tag, font=ft, fill=col)
    for i, x in enumerate(lines):
        d.text((38, 14 + head + 50 * i), x, font=f, fill="#ffffff" if who != "narrator" else "#eef3f7")
    return np.array(im)


def label(kicker, title):
    f, fk = font(44, "Bold"), font(24, "SemiBold")
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    w = int(max(d.textlength(title, font=f), d.textlength(kicker, font=fk))) + 64
    im = Image.new("RGBA", (w, 118), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 117), 16, fill=(8, 12, 16, 214))
    d.text((32, 18), kicker, font=fk, fill="#60a5fa")
    d.text((32, 48), title, font=f, fill="#ffffff")
    return np.array(im)


def title_art(big, small):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = np.zeros((H, W, 4), np.uint8)
    g[..., 3] = (np.clip((np.arange(H) - 480) / 460, 0, 1) ** 1.2 * 225)[:, None]
    im = Image.fromarray(g)
    d = ImageDraw.Draw(im)
    f = font(92, "ExtraBold")
    lines = big.split("\n")
    y = 930 - 104 * len(lines)
    for x in lines:
        d.text((90, y), x, font=f, fill="#ffffff")
        y += 104
    d.text((94, y + 16), small, font=font(38, "Medium"), fill="#cfd8e1")
    return np.array(im)


def end_art():
    im = Image.new("RGBA", (W, H), "#0a0f13")
    d = ImageDraw.Draw(im)
    ic = Image.open(os.path.join(HERE, "..", "..", "installer-source", "art", "icon-512.png")).convert("RGBA").resize((220, 220), Image.LANCZOS)
    im.alpha_composite(ic, ((W - 220) // 2, 200))
    for y, t, f, c in ((450, "SimCoach", font(110, "ExtraBold"), "#ffffff"), (592, "A voice coach and race crew for your sim. Free for Windows.", font(44, "Medium"), "#cfd8e1"),
                       (716, "github.com/Jcedwar61/SimCoach", font(48, "Bold"), "#60a5fa"),
                       (952, "Recorded from SimCoach coaching a simulated drive. The track is drawn from the same drive; it isn't a game.", font(26, "Medium"), "#7f8c99"),
                       (990, 'Car model: "Car Concept" by Eric Chadwick, DGG, CC BY 4.0', font(22, "Medium"), "#5d6975")):
        d.text(((W - d.textlength(t, font=f)) / 2, y), t, font=f, fill=c)
    return np.array(im)[..., :3]


def cursor_art():
    s = 4
    im = Image.new("RGBA", (40 * s, 56 * s), (0, 0, 0, 0))
    p = [(4, 3), (4, 41), (13, 33), (19, 47), (26, 44), (20, 30), (32, 30)]
    ImageDraw.Draw(im).polygon([(x * s, y * s) for x, y in p], fill="#ffffff", outline="#0a0f13", width=3 * s)
    return np.array(im.resize((40, 56), Image.LANCZOS))


# ---- sound
def engine(take, t0, t1):
    """A flat-six from the drive's own revs and throttle, with road and wind noise."""
    n = int((t1 - t0) * SR)
    t = t0 + np.arange(n) / SR
    pick = lambda k: np.interp(t, take.a["t"], take.a[k])
    rpm, thr, v = pick("rpm"), pick("thr"), pick("kmh") / 300
    w = int(0.045 * SR)
    box = lambda x: np.convolve(np.pad(x, w // 2, "edge"), np.ones(w) / w, "valid")[:n]
    rpm, thr = box(rpm), box(thr)
    ph = 2 * np.pi * np.cumsum(rpm / 60) / SR
    rng, out = np.random.default_rng(2), np.zeros(n)
    wob = 1 + 0.05 * np.interp(np.arange(n), np.arange(0, n + 600, 600), rng.normal(0, 1, n // 600 + 2))[:n]
    for h, a, b in ((0.5, .10, .05), (1.5, .32, .24), (3, 1.0, .62), (4.5, .42, .18), (6, .55, .20), (7.5, .20, .05), (9, .34, .08), (12, .20, .03), (15, .10, .01), (18, .06, 0)):
        out += (b + (a - b) * thr) * np.sin(h * ph + h * 1.3) / (1 + (h * rpm / 60 / 1500) ** 2)
    out = np.tanh(out * wob * 1.15) * (0.50 + 0.5 * thr)
    noise = rng.normal(0, 1, n)
    sp = np.fft.rfft(noise)
    fr = np.fft.rfftfreq(n, 1 / SR)
    low = np.fft.irfft(sp * (1 / (1 + (fr / 420) ** 2)) * (fr > 40), n)
    hiss = np.fft.irfft(sp * np.exp(-((fr - 1700) / 1300) ** 2), n)
    x = 0.34 * out + 1.1 * low * v ** 1.6 + 0.5 * hiss * v ** 2.2 * 0.35
    y = np.stack([x, np.roll(x, 230)], 1) * 0.5 + np.stack([x, x], 1) * 0.5
    return y / (np.abs(y).max() + 1e-9) * 0.5


def clip(path):
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a.mean(1)
    if sr != SR:
        m = int(len(a) * SR / sr)
        a = np.interp(np.arange(m) * sr / SR, np.arange(len(a)), a)
    r = np.sqrt((a[np.abs(a) > 0.02] ** 2).mean()) if (np.abs(a) > 0.02).any() else 1
    return a * (0.13 / r)


def narrator_line(text):
    import record as R
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tests"))
    p = os.path.join(CACHE, "speech", "n_" + hashlib.sha1((NARR + text).encode()).hexdigest() + ".wav")
    if not os.path.exists(p):
        from kokoro_onnx import Kokoro
        global _K
        _K = globals().get("_K") or Kokoro(os.path.join(CACHE, "kokoro-v1.0.int8.onnx"), os.path.join(CACHE, "voices-v1.0.bin"))
        a, sr = _K.create(text.replace("SimCoach", "Sim Coach"), voice=NARR, speed=1.03, lang="en-us")
        sf.write(p, a, sr)
    return p


NARR = "af_heart"


def shrink(big, out, secs, drive):
    """Small enough for GitHub to play in the browser: about 9.5 MB at most."""
    rate = min(1500, int(MB * 8000 / secs) - 100)
    size = "hqdn3d=2:2:3:3,scale=1280:-2:flags=lanczos" if drive else "null"
    base = ["ffmpeg", "-v", "error", "-y", "-i", big, "-vf", size, "-c:v", "libx264", "-preset", "slow", "-b:v", f"{rate}k", "-pix_fmt", "yuv420p", "-passlogfile", out]
    subprocess.run(base + ["-pass", "1", "-an", "-f", "null", "-"], check=True)
    subprocess.run(base + ["-pass", "2", "-c:a", "aac", "-b:a", "96k", "-ac", "2", "-movflags", "+faststart", out], check=True)
    for x in ("-0.log", "-0.log.mbtree"):
        os.remove(out + x)


# ---- the cut
def build(film, out, draft=False):
    takes, jobs = {}, []
    for s in film:
        if s.get("take"):
            tk = takes[s["take"]] = takes.get(s["take"]) or Take(s["take"])
            if "from" in s:
                s["t0"], s["t1"] = tk.when(s["from"]) + s.get("lead", 0), tk.when(s["to"]) + s.get("tail", 0)
            elif s["kind"] == "app":
                s["t0"], s["t1"] = tk.t0 + s["at"][0], tk.t0 + s["at"][1]
            s["n"] = int(round((s["t1"] - s["t0"]) * FPS))
        else:
            s["n"] = int(round(s["secs"] * FPS))
        if s["kind"] == "drive":
            s["cams"] = s.get("cams") or [(0, "cockpit")]
            fr = states(tk, s)
            s["plate"] = plate_path(fr)
            jobs.append((fr, s["plate"]))
    os.makedirs(os.path.join(CACHE, "plates"), exist_ok=True)
    print("seconds:", [round(s["n"] / FPS, 1) for s in film], "total", round(sum(s["n"] for s in film) / FPS, 1), flush=True)
    if not draft:
        plates(jobs)
    total = sum(s["n"] for s in film)
    bed, voice = np.zeros((int(total / FPS * SR) + SR, 2)), np.zeros(int(total / FPS * SR) + SR)
    caps, at = [], 0
    for s in film:
        a0, k = int(at / FPS * SR), int(s["n"] / FPS * SR)
        s["start"] = at
        tk = takes.get(s.get("take"))
        fade = np.minimum(1, np.minimum(np.arange(k), np.arange(k)[::-1]) / (0.12 * SR))[:, None]
        if s["kind"] == "drive":
            bed[a0:a0 + k] += engine(tk, s["t0"], s["t0"] + k / SR + 0.01)[:k] * fade * s.get("engine", 1.0)
        if tk and s.get("sound", True):
            for e in tk.said:
                o = e["t"] - s["t0"]
                if not -0.02 <= o < s["n"] / FPS - 0.2:
                    continue
                i = a0 + int(o * SR)
                if "tone" in e:
                    m = int(e["ms"] / 1000 * SR)
                    q = np.arange(m) / SR
                    voice[i:i + m] += 0.17 * np.sin(2 * np.pi * e["tone"] * q) * np.minimum(1, np.minimum(q, q[::-1]) / 0.006)
                    continue
                c = clip(os.path.join(tk.dir, "audio", e["file"]))
                if "end" in e:
                    c = c[:int((e["end"] - e["t"]) * SR)]
                room = a0 + k - i
                if len(c) > room:
                    c = c[:room] * np.minimum(1, np.arange(room)[::-1] / (0.15 * SR))
                voice[i:i + len(c)] += c
                who = next((w for w in ("engineer", "strategist", "spotter") if e["voice"] == record.VOICES[w + "_voice"]), "driver" if e["voice"] == "driver" else "coach")
                text = pretty(e["text"])
                caps.append((at / FPS + o, at / FPS + o + len(c) / SR + 0.35, who, text + ("?" if who == "driver" else ""), s.get("capw", 1060)))
        for o, text in s.get("say", ()):
            c = clip(narrator_line(text))
            i = a0 + int(o * SR)
            voice[i:i + len(c)] += c[:len(voice) - i]
            caps.append((at / FPS + o, at / FPS + o + len(c) / SR + 0.3, "narrator", text, s.get("capw", 1060)))
        at += s["n"]
    env = np.convolve(np.abs(voice), np.ones(2400) / 2400, "same")
    duck = 1 - 0.62 * np.clip(np.convolve(env > 0.004, np.hanning(9600) / np.hanning(9600).sum(), "same"), 0, 1)
    mix = bed * 0.42 * duck[:, None] + voice[:, None]
    mix = np.tanh(mix * 1.15) * 0.92
    wav = out + ".wav"
    sf.write(wav, mix[:int(total / FPS * SR)], SR)
    # long lines are shown a sentence or two at a time, in step with the speech
    shown = []
    for a, b, who, text, most in caps:
        parts, cur = [], ""
        for q in re.split(r"(?<=[.!?]) ", text):
            if cur and len(cur) + len(q) > 92:
                parts.append(cur)
                cur = q
            else:
                cur = (cur + " " + q).strip()
        parts.append(cur)
        tot, t = sum(len(p) + 6 for p in parts), a
        for p in parts:
            e = t + (b - a) * (len(p) + 6) / tot
            shown.append((t, e, caption(who, p, most)))
            t = e
    big = out + ".big.mkv"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "flac", "-shortest", big], stdin=subprocess.PIPE)
    arrow, last, hold = cursor_art(), None, None
    f = font(22, "Medium")
    im = Image.new("RGBA", (400, 34), (0, 0, 0, 0))
    ImageDraw.Draw(im).text(((400 - ImageDraw.Draw(im).textlength("SimCoach on a simulated drive", font=f)) / 2, 4), "SimCoach on a simulated drive", font=f, fill=(255, 255, 255, 150))
    note = np.array(im)
    for s in film:
        n, tk = s["n"], takes.get(s.get("take"))
        src = Frames(tk, s["t0"]) if tk and (s["kind"] == "app" or s.get("overlays", True)) else None
        plate = read_plate(s["plate"], n) if s["kind"] == "drive" and not draft else None
        labs = [(a, b, label(k, x)) for a, b, k, x in s.get("labels", ())]
        art = title_art(*s["title"]) if s.get("title") else None
        page = np.array(Image.open(s["page"]).convert("RGB")) if s["kind"] == "page" else None
        card = end_art() if s["kind"] == "end" else None
        for i in range(n):
            t = i / FPS
            if s["kind"] == "drive":
                img = (next(plate, None) if plate else np.full((H, W, 3), 60, np.uint8))
                img = np.array(img if img is not None else last)
                if src is not None:
                    overlay_on(img, src.at(s["t0"] + t))
            elif s["kind"] == "app":
                img = zoom(src.at(s["t0"] + t), s.get("zoom", [(0, W / 2, H / 2, 1)]), t)
                img = pointer(img, arrow, tk, s, t)
            elif s["kind"] == "page":
                y = path(s["scroll"], t)
                q = page[int(y):int(y) + H]
                img = np.full((H, W, 3), page[0, 0], np.uint8)
                x = (W - q.shape[1]) // 2
                img[:q.shape[0], x:x + q.shape[1]] = q
            else:
                img = card.copy()
            if art is not None:
                blend(img, art, 0, 0, min(ease(t / 0.4), ease((n / FPS - t) / 0.4)))
            for a0, a1, lab in labs:
                a = min(ease((t - a0) / 0.35), ease((min(a1, n / FPS) - t) / 0.3))
                blend(img, lab, W - lab.shape[1] - 40, 40 + int(14 * (1 - a)), a)
            g = (s["start"] + i) / FPS
            for a0, a1, pic in shown:
                if a0 <= g < a1:
                    a = min(ease((g - a0) / 0.12), ease((a1 - g) / 0.12))
                    blend(img, pic, (W - pic.shape[1]) // 2 + s.get("capx", 0), H - 54 - pic.shape[0] - s.get("capy", 0), a)
            if s["kind"] in ("drive",):
                blend(img, note, (W - note.shape[1]) // 2, H - 42)
            if hold is not None and i < s.get("mix", 6):             # a short dissolve between scenes
                m = (i + 1) / (s.get("mix", 6) + 1)
                img = cv2.addWeighted(img, m, hold, 1 - m, 0)
            enc.stdin.write(img.tobytes())
            last = img
        hold = last
        if src is not None:
            src.close()
    enc.stdin.close()
    enc.wait()
    os.remove(wav)
    shrink(big, out, total / FPS, any(s["kind"] == "drive" for s in film))
    os.remove(big)
    print(out, round(os.path.getsize(out) / 1e6, 1), "MB", flush=True)


def path(keys, t):
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if t < b:
            return x + (y - x) * ease((t - a) / (b - a)) if t > a else x
    return keys[-1][1]


def zoom(img, keys, t):
    cx, cy, z = (path([(k[0], k[j]) for k in keys], t) for j in (1, 2, 3))
    if z == 1:
        return np.array(img)
    w, h = W / z, H / z
    x, y = min(max(cx - w / 2, 0), W - w), min(max(cy - h / 2, 0), H - h)
    zoom.view = (x, y, z)
    M = np.float32([[z, 0, -x * z], [0, z, -y * z]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC)


def pointer(img, arrow, tk, s, t):
    """The mouse, moving between the places that were clicked."""
    now = s["t0"] + t
    pts = [(m["t"], m["x"], m["y"], m.get("click")) for m in tk.marks]
    if not pts or now < pts[0][0] - 1.2 or now > pts[-1][0] + 2.5:
        return img
    xy = pts[0][1:3]
    for a, b in zip([(pts[0][0] - 1.2, pts[0][1] + 260, pts[0][2] + 200)] + pts, pts):
        if now >= b[0]:
            xy = b[1:3]
        elif now >= a[0]:
            q = ease(1 - (b[0] - 0.08 - now) / min(0.75, max(0.1, b[0] - a[0] - 0.08)))
            xy = (a[1] + (b[1] - a[1]) * q, a[2] + (b[2] - a[2]) * q)
            break
    vx, vy, z = getattr(zoom, "view", (0, 0, 1)) if s.get("zoom") else (0, 0, 1)
    px, py = (xy[0] - vx) * z, (xy[1] - vy) * z
    for m in pts:
        if m[3] and 0 <= now - m[0] < 0.4:
            q = (now - m[0]) / 0.4
            ring = img.copy()
            cv2.circle(ring, (int(px), int(py)), int(14 + 34 * q), (96, 165, 250), 5, cv2.LINE_AA)
            img = cv2.addWeighted(ring, 1 - q, img, q, 0)
    blend(img, arrow, int(px) - 4, int(py) - 3)
    return img


if __name__ == "__main__":
    import films
    build(films.FILMS[sys.argv[1]](), sys.argv[2], "--draft" in sys.argv)
