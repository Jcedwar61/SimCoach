"""Runs the real SimCoach window against a simulated drive, in real time, and keeps what is needed to cut a video:
  screen.mkv   the screen, lossless (overlays on their see-through colour, or the app window)
  log.json     the drive tick by tick, every line and tone the crew put on air with its time, and what was clicked
  audio/       the speech itself
Needs a display: record.py starts its own Xvfb. python record.py OUTDIR overlay|app"""
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "tests")]
CACHE = os.environ.get("MEDIA_CACHE") or os.path.join(tempfile.gettempdir(), "simcoach-media")
VOICES = json.loads(os.environ.get("MEDIA_VOICES") or '{"voice": "kokoro:bm_george", "engineer_voice": "kokoro:bm_lewis", '
                    '"strategist_voice": "kokoro:am_michael", "spotter_voice": "kokoro:bm_daniel"}')
DRIVER = os.environ.get("MEDIA_DRIVER") or "kokoro:am_puck"
SIZE = (1920, 1080)


def display(dpi):
    n = 90 + os.getpid() % 400
    p = subprocess.Popen(["Xvfb", f":{n}", "-screen", "0", f"{SIZE[0]}x{SIZE[1]}x24", "-dpi", str(dpi)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.environ["DISPLAY"] = f":{n}"
    for _ in range(100):
        if os.path.exists(f"/tmp/.X11-unix/X{n}"):
            return p
        time.sleep(0.05)
    raise SystemExit("Xvfb didn't start")


def speech_store(sc):
    """Speech is made once and kept, so a line starts as promptly as it does on a PC that isn't also recording."""
    keep, real = os.path.join(CACHE, "speech"), sc.Voice._synth
    os.makedirs(keep, exist_ok=True)

    def synth(self, text, vname=None):
        k = os.path.join(keep, hashlib.sha1(self._key(text, vname).encode()).hexdigest())
        for ext in (".wav", ".mp3"):
            if os.path.exists(k + ext):
                return k + ext
        path = real(self, text, vname)
        if path and os.path.exists(path):
            shutil.copy(path, k + os.path.splitext(path)[1] + ".part")
            os.replace(k + os.path.splitext(path)[1] + ".part", k + os.path.splitext(path)[1])
        return path
    sc.Voice._synth = synth


class Take:
    """The app, the drive and the log of one recording."""

    def __init__(self, out, mode, reader, asks=(), cfg=(), store=None):
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        os.environ["SDL_NO_SIGNAL_HANDLERS"] = "1"           # or a stray take can't be stopped
        from _common import load
        self.out, self.mode = out, mode
        shutil.rmtree(out, True)
        os.makedirs(os.path.join(out, "audio"))
        self.xvfb = display(96 if mode == "overlay" else 132)
        sc = self.sc = load()
        k = os.path.join(sc.APP_DIR, "kokoro")
        os.makedirs(k)
        for f in ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin"):
            if os.path.exists(os.path.join(CACHE, f)):
                os.symlink(os.path.join(CACHE, f), os.path.join(k, f))
        from drive import Track
        import story
        speech_store(sc)
        self.track = Track(CACHE)
        sc.REF_DIR, sc.BEST_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        story.seed(sc, self.track, sc.REF_DIR)
        sc.SetupSheetWindow.WIDTH = 760                      # as if dragged wider: the text is recorded larger than usual
        sc.list_library = lambda *a, **k: []
        sc.App._update_tick = sc.App._library_tick = lambda self: None
        c = self.cfg = sc.load_config()
        c.update(VOICES, driver_name="Sam", name_asked=True, auto_start=False, shared_refs=False, overlay_locked=True,
                 overlay_size="large", radar_size="large", tyres_size="large", overlay_pos=[36, 32], radar_pos=[60, 716],
                 tyres_pos=[1600, 790], simple_view=True, second_screen=False, simhub_link=False, csp_weather_app=False)
        c.update(dict(cfg))
        self.ticks, self.said, self.marks, self.asks = [], [], [], dict(asks)
        self.reader = reader(sc, self.track, log=self.ticks)
        sc.available_readers = lambda *a, **k: [self.reader]
        self.app = sc.App(c, voice_on=True, mic_on=False)
        self._tap()

    def _tap(self):
        """Note what the crew's one audio output plays and when."""
        import pygame
        v, music, said, out = self.app.voice, None, self.said, self.out
        end = time.time() + 20
        while not v._mixer and time.time() < end:
            time.sleep(0.05)
        music = pygame.mixer.music
        load, play, stop = music.load, music.play, music.stop

        def load_(p):
            self._path = p
            return load(p)

        def play_():
            name = os.path.basename(self._path)
            shutil.copy(self._path, os.path.join(out, "audio", name))
            it = v._item
            said.append({"t": time.monotonic(), "file": name, "text": it[0] if it else "", "voice": it[3] if it else None})
            return play()

        def stop_():
            if said and "end" not in said[-1]:
                said[-1]["end"] = time.monotonic()
            return stop()
        music.load, music.play, music.stop = load_, play_, stop_
        tone = v.tone

        def tone_(freq, ms):
            said.append({"t": time.monotonic(), "tone": freq, "ms": ms})
            return tone(freq, ms)
        v.tone = tone_

    def ask(self, text):
        """The driver holds the talk button, says it, lets go; the app answers."""
        v = self.app.voice
        path = v._synth(text[0].upper() + text[1:] + "?", DRIVER)
        import soundfile
        d = soundfile.info(path).duration
        shutil.copy(path, os.path.join(self.out, "audio", os.path.basename(path)))

        def work():
            v.hold.set()
            self.said.append({"t": time.monotonic() + 0.25, "file": os.path.basename(path), "text": text, "voice": "driver"})
            time.sleep(d + 0.45)
            v.hold.clear()
            time.sleep(0.35)
            self.app.conv.handle(text)
        threading.Thread(target=work, daemon=True).start()

    def stamp(self):
        """The drive's tick number as a row of dots in the corner, so every recorded frame says which moment it shows."""
        tk = self.app.tk
        w = tk.Toplevel(self.app.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.geometry(f"96x4+0+{SIZE[1] - 4}")
        im = tk.PhotoImage(master=self.app.root, width=96, height=4)
        tk.Label(w, image=im, bd=0, highlightthickness=0).pack()

        def tick():
            n = len(self.ticks)
            im.put("{" + " ".join(" ".join(["#ffffff" if n >> b & 1 else "#000000"] * 4) for b in range(24)) + "}", to=(0, 0, 96, 4))
            w.lift()
            self.app.root.after(12, tick)
        tick()

    def stop(self):
        self.over = time.monotonic()

    def run(self, until, script=()):
        """Record until the drive reaches `until` metres (or the script ends it). script: [(metres or -seconds, function)]."""
        app, sc, root = self.app, self.sc, self.app.root
        subprocess.run(["xsetroot", "-solid", sc.App.OV_KEY], check=False)
        self.stamp()
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "x11grab", "-draw_mouse", "0", "-framerate", "30", "-video_size",
                               "%dx%d" % SIZE, "-i", os.environ["DISPLAY"], "-c:v", "libx264rgb", "-qp", "0", "-preset", "ultrafast",
                               os.path.join(self.out, "screen.mkv")], stdin=subprocess.PIPE)
        self.t0, self.over = time.monotonic(), None
        todo = list(script)

        def tick():
            D = self.reader.D if self.ticks else 0
            if self.mode == "overlay" and app.sheet_win is not None and app.sheet_win.alive():
                app.sheet_win.close()                        # it has a video of its own
            for d in [d for d in self.asks if D > d]:
                self.ask(self.asks.pop(d))
            for it in list(todo):
                if (D > it[0]) if it[0] >= 0 else (time.monotonic() - self.t0 > -it[0]):
                    todo.remove(it)
                    try:
                        it[1](self)
                    except Exception as e:
                        print("script:", type(e).__name__, e, flush=True)
            if self.over is None and D > until:
                self.over = time.monotonic()
            if self.over and time.monotonic() - self.over > 0.3 and not todo:
                return root.quit()
            root.after(15, tick)
        if self.mode == "overlay":
            root.withdraw()
            root.after(50, app.toggle_overlays)
            root.after(300, app.start_coach)
        else:
            root.geometry("%dx%d+0+0" % SIZE)
        root.after(400, tick)
        root.mainloop()
        self.report = app.coach.end_session()
        ff.communicate(b"q")
        for f in (self.report,):
            if f and os.path.exists(f):
                shutil.copy(f, os.path.join(self.out, "report.html"))
        json.dump({"t0": self.t0, "ticks": self.ticks, "said": self.said, "marks": self.marks}, open(os.path.join(self.out, "log.json"), "w"))
        self.xvfb.terminate()
        os._exit(0)


if __name__ == "__main__":
    import story
    import tabs
    out, mode = sys.argv[1:3]
    end = float(sys.argv[3]) if len(sys.argv) > 3 else 4 * story.L + 900
    random.seed(5)
    if mode == "app":
        Take(out, mode, story.race_reader).run(9e9, tabs.TOUR)
    Take(out, mode, story.race_reader, story.ASKS, cfg={"strategist_on": False}).run(end)
