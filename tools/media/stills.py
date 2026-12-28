"""Takes the README's pictures of the app window: the real app, coaching a simulated race at Spa at many times real speed.
Linux: xvfb-run -a -s "-screen 0 1920x1200x24 -dpi 144" python3 tools/media/stills.py OUT [beginner]"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "tests")]
from _common import load                                                 # noqa: E402

OUT, NEW = os.path.abspath(sys.argv[1]), sys.argv[2:] == ["beginner"]
W, H = 1920, 1200
sc = load()
os.makedirs(OUT, exist_ok=True)
home = tempfile.mkdtemp()
DOCS = os.environ.get("STILLS_DOCS") or home             # the folder Best laps shows, e.g. /home/sam/Documents
sc.REF_DIR, sc.BEST_DIR, sc.REPORT_DIR = (
    os.path.join(home, "references"), os.path.join(DOCS, "SimCoach Best Laps"), os.path.join(home, "reports"))
for d_ in (sc.REF_DIR, sc.BEST_DIR, sc.REPORT_DIR):
    os.makedirs(d_, exist_ok=True)
sc.list_library = lambda *a, **k: []
sc.App._update_tick = sc.App._library_tick = lambda self: None
REF = sc.starter_reference("Spa", "gt3")["ref"]
N, LEN = len(REF["t"]), 7004
SLOW = [{4: 30, 11: 22}, {4: 20, 7: 12}, {11: 18, 2: 15}, {4: 34, 7: 14}, {4: 14, 11: 12}, {}, {}]      # a tenth of the way round: % slower


class Demo(sc.Reader):
    """A quick lap of Spa with time lost in a few places, as many times real speed as `rate`."""
    name = "ACC"

    def __init__(self):
        self.rate, self.lap, self.t, self.last, self.then, self.i, self.fuel, self.p = 1.0, 0, 0.0, 0.0, None, 0, 51.0, 0.0
        self.build()

    def build(self):
        slow, t, self.T, self.V = SLOW[min(self.lap, len(SLOW) - 1)], 0.0, [], []
        for i in range(N):
            k = 1.0135 + slow.get(int(i / N * 14), 0) / 1000
            t += ((REF["t"][i] - REF["t"][i - 1]) if i else 0.0) * k
            self.T.append(t)
            self.V.append(REF["speed"][i] / k)

    def connected(self):
        return True

    def close(self):
        pass

    def read(self):
        now = time.monotonic()
        dt = 0.0 if self.then is None else min(0.1, now - self.then) * self.rate
        self.then, self.t = now, self.t + dt
        self.fuel -= 3.4 * dt / 138
        if self.t >= self.T[-1]:
            self.last, self.t, self.lap, self.i = self.T[-1], self.t - self.T[-1], self.lap + 1, 0
            self.build()
        while self.i < N - 2 and self.T[self.i + 1] <= self.t:
            self.i += 1
        i = self.i
        self.p = min(0.9999, (i + (self.t - self.T[i]) / max(1e-6, self.T[i + 1] - self.T[i])) / N)
        v = self.V[i]
        f = sc.Frame("ACC", "Spa", "Porsche 992 GT3 R", self.lap, self.p, v, REF["thr"][i], REF["brk"][i], (REF.get("steer") or [0.0] * N)[i],
                     max(1, min(6, int(v / 45) + 1)), 7600.0, self.t, self.last, False, False, self.fuel, float(LEN), [84.0, 86.0, 82.0, 84.0], 9000.0,
                     tyre_press=[27.1, 27.2, 27.0, 27.1], session="practice" if NEW else "race", fuel_cap=120.0)
        if not NEW:
            f.position, f.cars, f.race_laps, f.gap_ahead, f.gap_behind = 6, 24, 12, 2.4, 3.1
        return f


rd = Demo()
sc.available_readers = lambda *a, **k: [rd]
cfg = sc.load_config()
cfg.update(driver_name="Sam", name_asked=True, auto_start=False, shared_refs=False, second_screen=False, simhub_link=False,
           csp_weather_app=False, simple_view=True, new_driver=NEW, overlay=False, ai_provider="gemini", crew_chatter="off")
app = sc.App(cfg, voice_on=False, mic_on=False)
root, c = app.root, app.coach
sc.SetupSheetWindow.WIDTH = 900


def pump(secs):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def until(cond, secs):
    end = time.time() + secs
    while not cond():
        if time.time() > end:
            raise SystemExit("this took too long: lap %d at %.2f" % (rd.lap, rd.p))
        pump(0.05)


def shot(name, h=H, lift=True):
    if lift:
        root.geometry(f"{W}x{h}+0+0")
        root.lift()
    pump(0.6)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "x11grab", "-draw_mouse", "0", "-video_size", f"{W}x{h}", "-i", os.environ["DISPLAY"],
                    "-frames:v", "1", os.path.join(OUT, name + ".png")], check=True)
    print("shot", name, flush=True)


def hide_overlays():
    for w in (getattr(app, "overlay_win", None), getattr(app.radar, "win", None), getattr(app.tyres, "win", None)):
        try:
            w.withdraw()
        except Exception:
            pass


root.geometry(f"{W}x{H}+0+0")
app.start_coach()
app.cfg["spin_explainer"] = False              # at many times real speed, hard braking looks like a crash
hide_overlays()
if NEW:
    rd.rate = 2.5                                   # any quicker and braking counts as a crash
    until(lambda: rd.lap >= 1 and rd.p > 0.03, 120)
    rd.rate = 1
    pump(1)
    shot("beginner-live", 1050)
    os._exit(0)
until(lambda: c.last_setup_sheet, 30)
pump(1)
if app.sheet_win is None:
    app.show_setup_sheet()
pump(0.5)
root.geometry(f"{W}x1000+0+0")
app.sheet_win.win.geometry("900x960+1000+20")
app.sheet_win.win.lift()
names = [str(i[1]) for i in c.last_setup_sheet["items"]]
for want in ("Fuel load", "Hot pressures", "Brake bias", "Rear wing"):
    if want in names:
        app.sheet_win.toggle_item(names.index(want))
        pump(1)
shot("setup-sheet", 1000, lift=False)
app._close_sheet()
rd.rate = 9
until(lambda: rd.lap >= 2 and rd.p > 0.3, 90)
rd.rate = 1
app.nb.select(app.tab_live)
pump(1)
shot("preview-live", 970)
rd.rate = 9
until(lambda: rd.lap >= 5 and rd.p > 0.02, 120)
rd.rate = 1
pump(1)
app.nb.select(app.tab_laps)
shot("laps")
app.nb.select(app.tab_set)
pump(1)
w = app.key_entries["gemini"]
cv = w
while cv.winfo_class() != "Canvas":
    cv = cv.master
cv.yview_moveto(max(0, (w.winfo_rooty() - cv.winfo_rooty() + cv.canvasy(0) - 230) / cv.bbox("all")[3]))
shot("settings")
app.toggle_view()
app.nb.select(app.tab_radio)
for q in ("what's my last lap", "how consistent am i", "what does trail braking mean", "what's the target time"):
    app.rc_entry.insert("end", q)
    app._rc_send()
    pump(2)
for tab, name in ((app.tab_radio, "radio-check"), (app.tab_ref, "references"), (app.tab_best, "best-laps"), (app.tab_log, "log")):
    app.nb.select(tab)
    shot(name)
os._exit(0)
