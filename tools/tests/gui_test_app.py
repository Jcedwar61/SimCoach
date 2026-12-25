"""The real app window (needs a display; on Linux run under xvfb-run): Settings and AI provider switching,
the welcome box, old personalities, the setup sheet's confirm/cancel, the overlay's SETUP button and menu,
the phone page (loopback only), the update banner (faked release, no network) and the Best laps tab."""
import json
import os
import sys
import threading
import time
import types
import urllib.request

from _common import check, done, load

sc = load()
saved = {}
sc.save_config = lambda c: saved.update(json.loads(json.dumps({k: v for k, v in c.items() if k != "buttons"})))
cfg = sc.load_config()
cfg.update(auto_start=False, gemini_api_key="gk", ai_provider="gemini", coach_personality="perel",
           second_screen=True, second_screen_port=8799)
orig_start = sc.SecondScreen.start
sc.SecondScreen.start = lambda self, port, host="0.0.0.0": orig_start(self, port, "127.0.0.1")   # tests: loopback only
FAKE = {"tag": "v99.0", "version": "99.0", "url": "https://example.invalid/release", "notes": "",
        "installer_url": "https://example.invalid/SimCoach-Setup.exe", "installer_sha256": "0" * 64}
sc.check_latest_release = lambda timeout=8.0: FAKE
import tempfile                                                         # noqa: E402
sc.REF_DIR, sc.BEST_DIR = tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), "Best laps")
_r = sc.starter_reference("Spa", "gt3")
LAP = {"key": ["ACC", "spa", "porsche_992_gt3_r"], "ref": _r["ref"], "best_time": 138.2,
       "corners": [list(c) for c in _r["corners"]], "best_corner": {str(k): v for k, v in _r["best_corner"].items()},
       "saved": "2026-11-12 10:00", "provisional": False, "source": "own"}
LAPNAME = sc.library_file_name(LAP["key"])
json.dump(LAP, open(os.path.join(sc.REF_DIR, LAPNAME), "w"))
sc.list_library = lambda *a, **k: []
app = sc.App(cfg, voice_on=False, mic_on=False)
check(not app.starter_tv.get_children() and not app.ref_tv.get_children() and not app.rep_tv.get_children(),
      "lists on tabs that haven't been opened aren't filled yet (a quicker start)")
root = app.root
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def pump(secs=0.3):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        app._pump_once()          # errors surface here (the scheduled _pump only logs them)
        root.update()
        time.sleep(0.02)


def wait_for(cond, secs=15):
    end = time.time() + secs
    while time.time() < end and not cond():
        pump(0.1)
    return cond()


def run():
    try:
        # welcome box (new user, no name)
        tops = [w for w in root.winfo_children() if w.winfo_class() == "Toplevel" and w.title() == "Welcome to SimCoach"]
        check(bool(tops), "welcome box on first launch")
        if tops:
            def walk(w):
                for c in w.winfo_children():
                    yield c
                    yield from walk(c)
            ent = [c for c in walk(tops[0]) if c.winfo_class() == "TEntry"][0]
            ent.insert(0, "Sam")
            ent.focus_force()            # no window manager under xvfb: give the box the keyboard as a click would
            pump()
            ent.event_generate("<Return>")
            pump()
            check(cfg["driver_name"] == "Sam" and app.vars["driver_name"].get() == "Sam" and saved.get("name_asked"),
                  "welcome box saves the name")
            def look():
                """(all the label text, {button text: button}) in the box."""
                return (" | ".join(str(c.cget("text")) for c in walk(tops[0]) if c.winfo_class() == "TLabel"),
                        {c.cget("text"): c for c in walk(tops[0]) if c.winfo_class() in ("TButton", "TRadiobutton")})
            # step 2: new to this, or not
            labels, btns = look()
            check("Step 2 of 5" in labels and "I'm new to this" in btns and "Easy places" not in labels, "step 2: how much they've driven")
            btns["I'm new to this"].invoke()
            pump(0.1)
            check("Magione" in look()[0], "easy places to start for a new driver")
            btns["Next"].invoke()
            pump(0.2)
            check(cfg["new_driver"] and app.vars["new_driver"].get() and saved.get("new_driver"), "new-driver mode saved")
            # step 3: where the voice plays, with a test call
            said_test = []
            real_say = app.voice.say
            app.voice.say = lambda text, *a, **k: said_test.append(text)
            kinds = [c.winfo_class() for c in walk(tops[0])]
            labels = " | ".join(str(c.cget("text")) for c in walk(tops[0]) if c.winfo_class() == "TLabel")
            check("Step 3 of 5" in labels and "TCombobox" in kinds, "step 3: pick where the coach is heard")
            btns = {c.cget("text"): c for c in walk(tops[0]) if c.winfo_class() == "TButton"}
            btns["Play test call"].invoke()
            pump(0.2)
            check(any("Radio check, Sam" in t for t in said_test), "the test call plays")
            app.voice.say = real_say
            btns["Next"].invoke()
            pump(0.2)
            # step 4: the wheel and pedal check, on a pretend wheel with a brake that only reaches 80 %
            labels, btns = look()
            check("Step 4 of 5" in labels and "Start the check" in btns, "step 4: the wheel and pedal check")
            pedal = {"on": False}

            def axes():
                chk = getattr(sc.PedalCheckRun._NOW, "check", None)
                st = chk.step if chk is not None else "rest"
                return {("W#0", 0): -0.25 if st == "left" else 0.0, ("W#0", 1): 1.0 if st == "throttle" else -1.0,
                        ("W#0", 2): 0.6 if st == "brake" else -1.0}
            app.controls.axes, real_axes = axes, app.controls.axes
            app.controls.watch_axes = lambda on: pedal.update(on=on)
            real_idle, app.voice.idle = app.voice.idle, lambda now: True
            btns["Start the check"].invoke()
            pump(0.5)
            check("Take your feet off" in look()[0] and pedal["on"], "it says what to do")
            check(wait_for(lambda: "Run it again" in look()[1], 45), "the check ends")
            labels = look()[0]
            check("1 thing to fix" in labels and "only reached 80 percent" in labels and "turns the right way" in labels, f"what it found: {labels[-300:]}")
            app.voice.idle, app.controls.axes = real_idle, real_axes
            btns["Next"].invoke()
            pump(0.2)
            labels = " | ".join(str(c.cget("text")) for c in walk(tops[0]) if c.winfo_class() == "TLabel")
            btns = {c.cget("text"): c for c in walk(tops[0]) if c.winfo_class() == "TButton"}
            check("Step 5 of 5" in labels and "Set wheel button" in btns and "F8" in labels, "step 5: push-to-talk, with the no-wheel fallback")
            btns["Set wheel button"].invoke()
            pump(0.5)
            labels = " | ".join(str(c.cget("text")) for c in walk(tops[0]) if c.winfo_class() == "TLabel")
            check("No wheel found" in labels or "Press the wheel button" in labels, "the wheel button status shows in the box")
            btns["Finish"].invoke()
            pump(0.2)
            check(app._setup_win is None and not [w for w in root.winfo_children() if w.winfo_class() == "Toplevel"
                                                  and w.title() == "Welcome to SimCoach"], "Finish closes it")
            # Settings: the check on its own, closed half way through
            app._ask_name(only=3)
            pump(0.3)
            w2 = app._setup_win
            check(w2.title() == "Wheel and pedal check", "the check opens on its own from Settings")
            app.controls.axes = axes
            {c.cget("text"): c for c in walk(w2) if c.winfo_class() == "TButton"}["Start the check"].invoke()
            pump(0.4)
            run_ = sc.PedalCheckRun._NOW
            {c.cget("text"): c for c in walk(w2) if c.winfo_class() == "TButton"}["Close"].invoke()
            check(app._setup_win is None and wait_for(lambda: run_.finished, 3), "closing it stops the check")
            app.controls.axes = real_axes
            # the mode can be switched off by voice and on in Settings
            app.conv.local("turn off new driver mode")
            pump(0.2)
            check(not cfg["new_driver"] and not app.vars["new_driver"].get(), "switched off by voice, Settings follows")
            app.vars["new_driver"].set(True)
            app.save_settings(quiet=True)
            check(cfg["new_driver"], "switched on in Settings")
            app.vars["new_driver"].set(False)
            app.save_settings(quiet=True)
        # redraw speed: the themed images must not make the window slow (6.19 took seconds per tab switch)
        start = time.perf_counter()
        for _ in range(2):
            for tab in app.nb.tabs():
                app.nb.select(tab)
                root.update()
        per_tab = (time.perf_counter() - start) / (2 * len(app.nb.tabs()))
        check(per_tab < 0.25, f"tabs switch quickly ({per_tab * 1000:.0f} ms each)")
        app.nb.select(app.tab_live)
        root.update()
        # settings: provider switching and saving
        check(app.vars["ai_provider"].get() == "Google Gemini" and app.model_combo.get() == "gemini-3.5-flash", "Gemini shown")
        check(app.vars["coach_personality"].get().startswith("Exit"), "old personality key shows its new name")
        app.vars["ai_provider"].set("DeepSeek")
        for w in app.model_combo.master.winfo_children():
            if "textvariable" in w.keys() and str(w.cget("textvariable")) == str(app.vars["ai_provider"]):
                w.event_generate("<<ComboboxSelected>>")
        pump()
        check(app.model_combo.get() == "deepseek-flash", "switching provider swaps the model list")
        app.vars["deepseek_api_key"].set("dk")
        # key test: a model that's gone is swapped, and an older test that answers late doesn't overwrite a newer one
        real_ask, hold = sc.openai_chat, threading.Event()

        def fake_ask(key, model, messages, max_tokens=300, timeout=20.0, provider="openai"):
            if key == "slow":
                hold.wait(5)
                raise ValueError("no API key")
            return "OK"
        sc.openai_chat = fake_ask
        app.vars["gemini_api_key"].set("slow")
        app.test_key()
        pump(0.3)
        app.vars["gemini_api_key"].set("gk")
        app.test_key()
        wait_for(lambda: "testing" not in app.key_lbl.cget("text").lower(), 5)
        good = app.key_lbl.cget("text")
        hold.set()
        pump(0.6)
        check("Gemini: works" in good and "DeepSeek: works" in good and app.key_lbl.cget("text") == good, f"each key tested, a late old answer ignored: {good!r}")
        sc.openai_chat = real_ask
        app.save_settings(quiet=True)
        check(saved.get("ai_provider") == "deepseek" and saved.get("deepseek_api_key") == "dk", "settings saved")
        check(app.vars["ai_task_banter"].get() == "Automatic" and app.vars["ai_reports"].get()
              and app.vars["ai_commands"].get(), "AI job settings shown with their defaults")
        check(app.vars["ai_free_first"].get() and {"groq", "openrouter", "gemini"} <= set(app.key_entries), "free AI first, with a box for each free key")
        app.vars["groq_api_key"].set(" gq ")
        app.vars["ai_free_first"].set(False)
        app.vars["ai_task_banter"].set("DeepSeek")
        app.vars["ai_reports"].set(False)
        app.save_settings(quiet=True)
        check(saved.get("groq_api_key") == "gq" and saved.get("ai_free_first") is False, "free key and the free-first switch saved")
        check(saved.get("ai_tasks") == {"banter": "deepseek"} and saved.get("ai_reports") is False,
              "a provider per job and the report analysis switch are saved")
        check(app.vars["briefing_mode"].get() == "Full once a day, then short" and app.vars["sheet_autopop"].get(),
              "briefing settings shown with their defaults")
        app.vars["briefing_mode"].set("Full every session")
        app.vars["sheet_autopop"].set(False)
        app.save_settings(quiet=True)
        check(saved.get("briefing_mode") == "always" and saved.get("sheet_autopop") is False, "briefing settings saved")
        # update banner (faked release)
        check(wait_for(lambda: getattr(app, "update_bar", None) is not None), "update banner appears")
        app._skip_update()
        check(getattr(app, "update_bar", None) is None and saved.get("update_skip") == "v99.0", "Not now hides and remembers")
        # setup sheet confirm / cancel
        items = [("Aero", "Rear wing", "-1 click"), ("Brakes", "Brake bias", "55.2 %")]
        sheet = {"items": items, "applied": [], "title": "Test Ring · Test Car", "sim": "TEST", "strategist": "x",
                 "coach": "y", "source": "Built-in advisor", "made": "now"}
        app.coach.last_setup_sheet = sheet
        w = sc.SetupSheetWindow(app.root, sheet, font=app._font)
        w._confirm = lambda text: False
        w.apply_all()
        check(not sheet.get("applied"), "Apply all cancelled -> nothing applied")
        w._confirm = lambda text: True
        w.apply_all()
        check(sorted(sheet.get("applied") or []) == [0, 1], "Apply all confirmed -> all applied")
        w.close()
        # overlay SETUP button + menu
        app.toggle_overlay()
        pump()
        ov, cv = app.overlay_win, app.ov_cv
        bx, by = [int(v) for v in cv.coords(cv.find_withtag("setup_btn")[-1])]

        def tap(x, y, dx=0):
            cv.event_generate("<Motion>", x=x, y=y, warp=True)
            pump(0.1)
            cv.event_generate("<ButtonPress-1>", x=x, y=y, rootx=ov.winfo_rootx() + x, rooty=ov.winfo_rooty() + y)
            cv.event_generate("<ButtonRelease-1>", x=x + dx, y=y, rootx=ov.winfo_rootx() + x + dx, rooty=ov.winfo_rooty() + y)
            pump()
        tap(bx, by)
        check(app._sheet_open(), "overlay SETUP opens the sheet")
        tap(bx, by)
        check(not app._sheet_open(), "tapping again closes it")
        tap(bx, by, dx=40)
        check(not app._sheet_open(), "a drag from SETUP doesn't open it")
        labels = []

        class FakeMenu:
            def __init__(self, *a, **k):
                pass

            def add_command(self, label, command):
                labels.append(label)

            def add_separator(self):
                pass

            def tk_popup(self, *a):
                pass
        real, app.tk.Menu = app.tk.Menu, FakeMenu
        app._ov_menu(types.SimpleNamespace(x_root=0, y_root=0))
        app.tk.Menu = real
        check("Show / hide setup sheet" in labels, "overlay menu has the setup sheet item")
        check({"Hide steering trace", "Hide pedals & telemetry", "Show radar", "Show tyres"} <= set(labels), "and one for each new part")
        # overlay: steering, radar, tyre grid, ABS / TC marks, and switching each part
        check(app.ov_steer and app.ov_g and app.radar.win is None and app.tyres.win is None,
              "the main overlay opens with its parts; radar and tyres are separate")
        app.toggle_overlays()
        check(not any(app._ov_is_open(k) for k in ("main", "radar", "tyres")), "the Overlay button takes everything off")
        app.toggle_overlays()
        check(all(app._ov_is_open(k) for k in ("main", "radar", "tyres")), "and puts all three on")
        rad, ty = app.radar, app.tyres
        check(all(o.cv.cget("bg") == app.OV_KEY and not any(o.cv.type(i) == "rectangle" and "handle" not in o.cv.gettags(i)
                                                                       for i in o.cv.find_all()) for o in (rad, ty))
              and next(p for k, p in rad.pics.items() if k[0] == "rings").transparency_get(20, 40), "radar and tyres are see-through: no panel behind them")
        co = app.coach

        def show(n, game="ACC", **k):
            for i in range(n):
                f = sc.Frame(game, "t", "c", 0, 0.5, 100.0, 0.5, 0.8, -0.3, 3, 5000.0, 10.0, 0.0, False, False)
                for name, v in k.items():
                    setattr(f, name, v)
                f.pos = (0.0, 0.0, 2.0 * i)
                if f.around is not None:
                    f.around = [(x, 0.0, z + 2.0 * i) for x, z in f.around]
                co.last_frame, co.frame_mono = f, time.monotonic()
                pump(0.05)

        def shown(item, on=None):
            return (on or cv).itemcget(item, "state") != "hidden"
        errs = []
        real_log, app.log = app.log, lambda m: (errs.append(m) if "overlay error" in str(m).lower() else None, real_log(m))
        show(12, around=[(3.0, 0.0), (0.0, 12.0)], abs_on=True, tc_on=False, steer_deg=-81.0,
             tyre_temps=[90, 80, 40, 120], tyre_press=[27.0, 27.1, 26.0, 28.0])
        cv = app.ov_cv
        check(shown(rad.glow["right"], rad.cv) and not shown(rad.glow["left"], rad.cv)
              and sum(shown(i, rad.cv) for i in rad.cars) == 2, "radar: two cars, one on the right")
        amber = sum(app.ov_trace.img.get(x, y) == (251, 191, 36) for x in range(app.ov_trace.w) for y in range(app.ov_trace.h))
        check(app.ov_trace.drawn.get("abs", 0) > 10 and amber > 20 and "tc" not in app.ov_trace.drawn
              and app.ov_aid["abs"]["state"] == "on" and app.ov_aid["tc"]["state"] == "off", "ABS drawn on the brake line, TC off")
        check(cv.itemcget(app.ov_steer["val"], "text") == "81°  L" and app.ov_steer["pic"].drawn["steer"] > 20, "steering trace with degrees")
        T = [(ty.cv.itemcget(q["temp"], "text"), ty.cv.itemcget(q["psi"], "text")) for q in ty.cells]
        check(T == [("90°", "27.0"), ("80°", "27.1"), ("40°", "26.0"), ("120°", "28.0")], f"tyre grid ({T})")
        time.sleep(0.3)
        show(8, "EA WRC")
        check(app.ov_aid["abs"]["state"] == "none", "ABS unknown for this sim")
        check("EA WRC doesn't share" in ty.cv.itemcget("msg", "text") and not shown(ty.cells[0]["tile"], ty.cv)
              and "rally" in rad.cv.itemcget("msg", "text").lower(), "says what this sim doesn't share")
        for o in (rad, ty):
            o.said = (o.said[0], time.monotonic() - 11)
        show(8, "EA WRC")
        check(not ty.cv.itemcget("msg", "text") and not rad.cv.itemcget("msg", "text"), "...for ten seconds, then the screen is clear")
        for key in ("overlay_steer", "overlay_pedals"):
            app._ov_toggle_part(key)
            show(3)
        check(not (app.ov_steer or app.ov_g) and app.overlay_win.winfo_width() == 380,
              f"every part can be hidden: back to the small delta box ({app.overlay_win.winfo_width()})")
        for key in ("overlay_pedals", "overlay_steer"):
            app._ov_toggle_part(key)
            show(3, around=[], tyre_temps=[90, 80, 40, 120])
        app.cfg["overlay_pos"] = [1150, 700]
        app._ov_place()
        pump(0.2)
        o_ = app.overlay_win
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        check(o_.winfo_x() + o_.winfo_width() <= sw and o_.winfo_y() + o_.winfo_height() <= sh
              and app.cfg["overlay_pos"] == [1150, 700], "parked by the screen's edge, all of it still shows")
        check(sc.App._ov_fit(-500, 900, 776, 326, (-1920, 0, 0, 1080)) == (-776, 754)
              and sc.App._ov_fit(100, 50, 776, 326, (0, 0, 1920, 1080)) == (100, 50), "on its own monitor; untouched when it fits")
        cv = app.ov_cv
        ex, ey = o_.winfo_rootx() + 100, o_.winfo_rooty() + 120
        cv.event_generate("<ButtonPress-1>", x=100, y=120, rootx=ex, rooty=ey)
        cv.event_generate("<ButtonRelease-1>", x=100, y=120, rootx=ex, rooty=ey)
        pump(0.1)
        check(app.cfg["overlay_pos"] == [1150, 700], "a plain click doesn't change the saved spot")
        app.cfg["overlay_pos"] = [40, 40]
        app._ov_place()
        show(3, abs_on=True, steer_deg=90.0)
        check(app.ov_aid["abs"]["state"] == "on" and app.ov_cv.itemcget(app.ov_steer["val"], "text") == "90°  R", "ABS and steering live")
        # the main overlay in every size: nothing sticks out, and no picture is missing
        for size, wide in (("small", 515), ("large", 818), ("medium", 606)):
            app._ov_resize(size)
            show(3, abs_on=True, steer_deg=90.0)
            box = app.ov_cv.bbox("all")
            check(app.overlay_win.winfo_width() == wide == app.ov_size[0] and box[0] >= -1 and box[1] >= -1 and box[2] <= wide + 1
                  and box[3] <= app.ov_size[1] + 1, f"pedals & telemetry, {size} ({box}, {app.ov_size})")
        app._ov_set_text(delta="-0.50")
        gain = app.ov_cv.coords(app.ov_bar["item"])
        app._ov_set_text(delta="+3.00")
        lose = app.ov_cv.coords(app.ov_bar["item"])
        app._ov_set_text(delta="--.--")
        check(gain[0] == lose[2] == 190 and gain[2] == 276 and lose[0] == 18 and not shown(app.ov_bar["item"], app.ov_cv)
              and app.ov_cv.itemcget(app.ov_delta, "text") == "—", f"the delta bar: right when gaining, left when losing, never past its end ({gain}, {lose})")
        # the radar window: placed, sized and closed on its own
        ov_at = (o_.winfo_x(), o_.winfo_y())
        check(rad.win.winfo_width() == rad.size[0] and app.cfg.get("radar_pos") is None, "the radar opens in its own window")
        rx, ry = rad.win.winfo_rootx() + 50, rad.win.winfo_rooty() + 50

        def mouse(kind, x, y):
            rad.cv.event_generate(kind, x=50, y=50, rootx=x, rooty=y, **({"state": 0x100} if "Motion" in kind else {}))
            root.update()
        mouse("<ButtonPress-1>", rx, ry), mouse("<ButtonRelease-1>", rx, ry)
        check(app.cfg.get("radar_pos") is None, "a click doesn't move it")
        was = (rad.win.winfo_x(), rad.win.winfo_y())
        mouse("<ButtonPress-1>", rx, ry), mouse("<B1-Motion>", rx - 120, ry - 90), pump(0.1), mouse("<ButtonRelease-1>", rx - 120, ry - 90)
        check(app.cfg.get("radar_pos") == [was[0] - 120, was[1] - 90] and (o_.winfo_x(), o_.winfo_y()) == ov_at,
              f"dragging moves the radar alone and saves its place ({was} -> {app.cfg.get('radar_pos')})")
        small = rad.size
        rad.resize("large")
        show(3, around=[(3.0, 0.0)])
        check(rad.size[0] > small[0] and shown(rad.glow["right"], rad.cv) and rad.win.winfo_width() == rad.size[0], "a bigger radar still works")
        rad.resize("medium")
        app.toggle_overlay()
        show(4, around=[(-3.0, 0.0)])
        check(app.overlay_win is None and shown(rad.glow["left"], rad.cv), "the radar keeps going with the main overlay closed")
        app.toggle_overlay()
        show(3, abs_on=True, steer_deg=90.0)
        app.post(ov_cmd="radar")
        pump(0.2)
        check(rad.win is None and app.overlay_win is not None and ty.win is not None and app.cfg["overlay_radar"] is False,
              "a wheel button closes the radar, not the others")
        app.toggle_overlays()
        app.toggle_overlays()
        check(rad.win is None and app.overlay_win is not None and ty.win is not None, "a hidden radar stays hidden")
        o_ = app.overlay_win
        for which in ("main", "tyres"):
            app.overlay_switch(which)
        app.toggle_overlays()
        check(all(app._ov_is_open(k) for k in ("main", "radar", "tyres")), "with all three hidden, the button brings them all back")
        show(3, abs_on=True, steer_deg=90.0)
        app.post(ov_cmd="radar")
        pump(0.2)
        app.toggle_overlay_lock()
        styles = {}

        class User32:                       # just enough of Windows to see which windows get the click-through style
            def __init__(self):
                self.GetAncestor = lambda h, _w: h
                self.GetWindowLongPtrW = lambda h, _i: styles.get(h, 0)
                self.SetWindowLongPtrW = lambda h, _i, v: styles.__setitem__(h, v)
                self.SetWindowPos = lambda *a: 1
        ids = {w.winfo_id() for w in (app.overlay_win, app.radar.win, ty.win) if w is not None}
        app.radar.win is None and (app.radar.toggle(), ids.add(app.radar.win.winfo_id()))
        check(app._ov_apply_lock(User32()) and {h for h, v in styles.items() if v & 0x20} == ids and len(ids) == 3,
              "locking makes all three overlays click-through")
        app.radar.close()
        check(all(o.cv.itemcget("handle", "state") == "hidden" for o in (ty,)), "locked: no handle on the race screen")
        app.toggle_overlay_lock()
        app._ov_apply_lock(User32())
        check(not any(v & 0x20 for h, v in styles.items() if h in (app.overlay_win.winfo_id(), ty.win.winfo_id())),
              "and unlocking gives the mouse back")
        check(ty.cv.itemcget("handle", "state") == "normal", "unlocked: the handle is back")
        ty.resize("large")
        show(8, tyre_temps=[90, 80, 40, 120])
        check(ty.win.winfo_width() == ty.size[0] and ty.cv.itemcget(ty.cells[0]["temp"], "text") == "90°", "big tyres")
        show(4, tyre_temps=[108] * 4, tyre_marks=[(60.0, 110.0)] * 4)
        was = ty.cells[0]["sig"]
        show(4, tyre_temps=[108] * 4, tyre_marks=[(80.0, 130.0)] * 4)
        check(ty.cells[0]["sig"] != was, "another compound's own hot and cold marks: the tyres change colour at once")
        app.post(ov_cmd="radar")
        pump(0.2)
        check(rad.win is not None and [rad.win.winfo_x(), rad.win.winfo_y()] == app.cfg["radar_pos"], "and it comes back where it was")
        app.cfg["radar_pos"] = [-70, 391]                    # pushed against an edge: moved in, not off to a corner
        rad.place()
        pump(0.1)
        check((rad.win.winfo_x(), rad.win.winfo_y()) == (0, 391), f"an overlay over the left edge is moved in ({rad.win.geometry()})")
        app.cfg["tyres_pos"] = [200, -20]
        ty.place()
        pump(0.1)
        check((ty.win.winfo_x(), ty.win.winfo_y()) == (200, -20), f"the tyres can sit flush with the top ({ty.win.geometry()})")
        app.cfg["tyres_pos"] = [-900, -900]
        ty.place()
        pump(0.1)
        check(ty.win.winfo_x() == 40, "off every screen: back to the main one")
        app.post(tip="Brake a little earlier for turn three and let the car settle before you turn in. " * 6)
        pump(0.2)
        box = app.ov_cv.bbox(app.ov_tip)
        check(box[3] <= 150 and app.ov_cv.itemcget(app.ov_tip, "text").endswith("…"), f"a long tip ends above the pedals ({box})")
        rad.reset_pos()
        ty.reset_pos()
        for what, want in (("mute", {"talk_level": 0}), ("tones", {"brake_callouts": "off"})):     # wheel buttons: kept after a restart
            saved.clear()
            app.controls.handlers[what]()
            pump(0.3)
            check(all(saved.get(k) == v for k, v in want.items()), f"wheel button {what!r}: the setting is saved ({ {k: saved.get(k) for k in want} })")
            app.controls.handlers[what]()
            pump(0.2)
        co.frame_mono = -1e9
        pump(0.4)
        check(rad.idle and not any(shown(i, rad.cv) for i in rad.cars), "no sim: the radar is empty")
        check(app.ov_aid["abs"]["state"] == "none" and app.ov_cv.itemcget(app.ov_steer["val"], "text") == "",
              "telemetry stopped: the ABS lamp goes out and the steering reading clears")
        check(app._ov_idle and not errs, f"no sim: idle, and no overlay errors ({errs[:2]})")
        app.log = real_log
        # phone page
        url = "http://127.0.0.1:8799/" + app.screen.url().split(":8799/", 1)[1]
        check(b"<title>SimCoach live</title>" in opener.open(url, timeout=5).read(), "phone page served at the secret address")
        d = json.loads(opener.open(url + "data.json", timeout=5).read())
        check(d.get("version") == sc.APP_VERSION, "phone page data")
        check(b"<title>SimCoach live</title>" in opener.open(url.rstrip("/"), timeout=5).read(), "the address typed without its last slash works too")
        co, was = app.coach, {k: getattr(app.coach, k) for k in ("best_time", "ref_source", "last_frame", "frame_mono")}
        st = sc.starter_reference("Spa")
        co.best_time, co.ref_source, co.last_frame, co.frame_mono = st["best_time"], "starter", sc.SimReader(laps=1).read(), time.monotonic()
        check(app._screen_data()["best"] is None, "a calculated starter lap isn't shown as your best on the phone")
        for k, v in was.items():
            setattr(co, k, v)
        try:
            opener.open("http://127.0.0.1:8799/data.json", timeout=3)
            check(False, "plain address refused")
        except Exception as e:
            check(getattr(e, "code", None) == 404, "plain address refused")
        # References tab: the Starter laps table
        app.nb.select(app.tab_ref)
        wait_for(lambda: len(app.starter_tv.get_children()) > 30, 10)
        rows = {app.starter_tv.set(i, "track"): app.starter_tv.item(i, "values") for i in app.starter_tv.get_children()}
        spa = rows.get("Spa")
        check(spa and spa[2] == "Built in" and spa[3].startswith("2:1") and "ACC GT3 2:16.4" in spa[7],
              f"starter laps table: Spa with its calculated time and real targets ({spa})")
        ls = rows.get("Laguna Seca")
        check(ls and ls[2] == "Target times only" and ls[3] == "—" and "ACC GT3 1:21.3" in ls[7], "tracks with target times only are listed too")
        check("circuits where coaching starts on lap one" in app.starter_lbl.cget("text"), "with an explanation above it")
        # a report or lap written meanwhile: the list on screen gets it, and what was selected stays selected
        r0 = sc.starter_reference("Spa")
        lap0 = {"ref": r0["ref"], "best_time": r0["best_time"], "corners": [list(c) for c in r0["corners"]], "source": "own",
                "best_corner": {str(k): v for k, v in r0["best_corner"].items()}, "saved": "2026-12-01 10:00"}
        made = []
        for car in ("one", "two", "three"):
            made.append(sc.library_file_name(["ACC", "listtest", car]))
            with open(os.path.join(sc.REF_DIR, made[-1]), "w", encoding="utf-8") as fh:
                json.dump(dict(lap0, key=["ACC", "listtest", car]), fh)
            if car == "one":
                app.load_refs()
                app.ref_tv.selection_set(made[0])
        app.post(library_sync="Library: 2 new laps")
        wait_for(lambda: app.ref_tv.exists(made[2]), 5)
        check(app.ref_tv.exists(made[1]) and app.ref_tv.exists(made[2]) and app.ref_tv.selection() == (made[0],),
              "new laps show in the References list and your selection stays")
        for n in made:
            os.remove(os.path.join(sc.REF_DIR, n))
        app.nb.select(app.tab_rep)
        pump(0.2)
        reps = ["2026-11-01_1000_Spa_Car.html", "2026-11-02_1000_Spa_Car.html", "2026-11-03_1000_Spa_Car.html"]
        for n in reps[:2]:
            open(os.path.join(sc.REPORT_DIR, n), "w").close()
        app.load_reports(select=reps[0])
        open(os.path.join(sc.REPORT_DIR, reps[2]), "w").close()
        app.post(report_ready=True)
        wait_for(lambda: app.rep_tv.exists(reps[2]), 5)
        check(app.rep_tv.exists(reps[2]) and app.rep_tv.selection() == (reps[0],), "a new report shows in the Reports list; the one you picked stays picked")
        import tkinter.messagebox as mbr
        said, mbr.askyesno = [], lambda title, text, **k: (said.append(text), True)[1]
        app.rep_tv.selection_set(reps)
        app.delete_report()
        check(said == ["Delete 3 reports?"] and not any(os.path.exists(os.path.join(sc.REPORT_DIR, n)) for n in reps),
              "several reports selected: all of them are deleted")
        # Quiet in Settings and the Quiet mode box say the same
        lvl = app.vars["talk_level"].get()
        app.vars["talk_level"].set(0)
        app.save_settings(quiet=True)
        quiet = app.mute_var.get()
        app.vars["talk_level"].set(lvl)
        app.save_settings(quiet=True)
        check(quiet and not app.mute_var.get() and cfg["talk_level"] == lvl, "Quiet chosen in Settings ticks Quiet mode; choosing another level unticks it")
        app.nb.select(app.tab_ref)
        pump(0.2)
        # Live tab: pace against the target and consistency
        check("pace" in app.kpi and "cons" in app.kpi and app.kpi["pace"].cget("text") == "—", "Live tab has pace and consistency rows")
        # automatic sharing: off by default, asks once, needs no account
        import tkinter.messagebox as mb0
        asked = []
        mb0.askyesno = lambda *a, **k: (asked.append(a), True)[1]
        check(not cfg.get("auto_share") and not app.auto_share_var.get(), "automatic sharing is off by default")
        signins = []
        app.github_sign_in = lambda then=None: signins.append(then)
        app.auto_share_var.set(True)
        real_auto, begun = app.auto_share_best, []
        app.auto_share_best = lambda **k: begun.append(1)
        app.toggle_auto_share()
        app.auto_share_best = real_auto
        check(asked and cfg["auto_share"] is True and saved.get("auto_share") is True and begun and not signins,
              "switching it on asks first, saves, and starts without asking for a sign-in")
        check("No account needed" in asked[-1][1] and "ntfy.sh" in asked[-1][1], "and says how the laps travel")
        app.auto_share_var.set(False)
        app.toggle_auto_share()
        check(cfg["auto_share"] is False, "and it switches off again")
        # Best laps tab: saved ready to share, sharing without an account, then signed in to GitHub
        app.nb.select(app.tab_best)
        pump(0.5)
        check(app.best_tv.exists(LAPNAME) and app.best_tv.set(LAPNAME, "status") == "Not shared",
              "best lap listed, not shared yet")
        check(os.path.exists(os.path.join(sc.BEST_DIR, LAPNAME)), "and saved in the Best laps folder")
        opened = []
        app._open = lambda t: opened.append(t)
        dropped = []
        sc.drop_off_lap = lambda name, data, **k: (dropped.append(name), ("proposed", ""))[1]
        app.share_best([LAPNAME])
        wait_for(lambda: app.best_tv.exists(LAPNAME) and app.best_tv.set(LAPNAME, "status").startswith("Sent"), 5)
        check(dropped == [LAPNAME] and not signins and not opened and app.best_tv.set(LAPNAME, "status") == "Sent · being checked",
              "shared without an account: no sign-in, no web page")
        rec = cfg["shared_laps"][LAPNAME]
        rec["sent"] -= 14 * 3600
        app.auto_share_best()
        wait_for(lambda: (cfg["shared_laps"][LAPNAME].get("tries") or 1) == 2, 5)
        check(dropped == [LAPNAME] * 2 and cfg["shared_laps"][LAPNAME]["tries"] == 2, "never arrived: sent once more by itself")
        app.auto_share_best()
        pump(0.5)
        check(len(dropped) == 2, "and not over and over")
        import tkinter.messagebox as mb
        mb.askyesno = lambda *a, **k: True
        cfg["shared_laps"] = {}
        app.load_best()
        cfg["github_client_id"], cfg["github_token"], cfg["github_login"] = "cid", "tok", "Sam"
        sc.upload_library_lap = lambda token, name, data, title, **k: ("proposed", "https://example.invalid/pull/1")
        app.share_best([LAPNAME])
        wait_for(lambda: app.best_tv.exists(LAPNAME) and app.best_tv.set(LAPNAME, "status").startswith("Sent"), 5)
        check(app.best_tv.set(LAPNAME, "status") == "Sent · being checked", "shared from the app: being checked")
        check(saved.get("shared_laps", {}).get(LAPNAME, {}).get("url") == "https://example.invalid/pull/1",
              "remembered with its link")
        app._lib_index = {LAPNAME: sc.git_blob_sha(open(os.path.join(sc.BEST_DIR, LAPNAME), "rb").read())}
        app.load_best()
        check(app.best_tv.set(LAPNAME, "status") == "In the library ✓", "added: in the library")
        app.post(lib_index=(dict(app._lib_index), {}))
        pump(0.3)
        check(cfg["shared_laps"][LAPNAME]["status"] == "added", "...and remembered as added")
        app.post(lib_index=({LAPNAME: "someone else's"}, {}))
        pump(0.3)
        check(app.best_tv.set(LAPNAME, "status") == "Library has a different lap", "someone beat it: no longer shown as in the library")
        app.post(lib_index=({}, {}))
        pump(0.3)
        check(app.best_tv.set(LAPNAME, "status").startswith("Added, but not"), "taken out of the library: said as it is")
        cfg["auto_share"], cfg["shared_laps"] = True, {}
        sent = []
        sc.upload_library_lap = lambda token, name, data, title, **k: (sent.append(name), ("added", "https://example.invalid/blob"))[1]
        app.auto_share_best()
        wait_for(lambda: LAPNAME in (cfg.get("shared_laps") or {}), 5)
        check(sent == [LAPNAME] and cfg["shared_laps"][LAPNAME]["status"] == "added", "automatic sharing sends the new best lap")
        app.auto_share_best()
        pump(0.5)
        check(sent == [LAPNAME], "and doesn't send the same lap twice")
        cfg["github_token"] = cfg["github_login"] = ""
        dropped.clear()
        cfg["shared_laps"] = {}
        app._gh_label()
        app.auto_share_best()
        pump(0.5)
        check(not cfg["auto_share"] and not app.auto_share_var.get() and not dropped,
              "signed out: automatic sharing stops instead of going on another way")
        app._sharing = True
        app.share_best([LAPNAME])
        check("Still sending" in app.best_lbl.cget("text"), "a share while another is running says so")
        app._sharing = False
        tried = []

        def full(name, data, **k):
            tried.append(name)
            raise sc.GitHubError("too many laps sent for now: try again later", 429)
        real_drop, sc.drop_off_lap = sc.drop_off_lap, full
        cfg["auto_share"] = cfg["auto_share_open"] = True
        app.auto_share_best()
        wait_for(lambda: tried and not app._sharing, 5)
        app.auto_share_best()
        pump(0.5)
        check(tried == [LAPNAME] and not app._sharing, "the drop-off is full for today: not tried again every ten minutes")
        app._share_wait, sc.drop_off_lap = 0.0, real_drop
        cfg["auto_share"] = False
        # Phone screen button: the dialog shows the address and a QR code, and can switch it off and on
        app.phone_screen_dialog()
        pump(0.3)
        dlg = app._phone_dlg

        def kids(w):
            for c in w.winfo_children():
                yield c
                yield from kids(c)
        entries = [c for c in kids(dlg) if c.winfo_class() == "Entry" and c.winfo_manager()]
        check(entries and entries[0].get() == app.screen.url() and app.screen.token in entries[0].get(),
              "phone screen dialog shows the address")
        qrs = [c for c in kids(dlg) if c.winfo_class() == "Canvas" and c.winfo_manager()]
        check(qrs and len(qrs[0].find_all()) > 100, "with a QR code to scan")
        btn = {c.cget("text"): c for c in kids(dlg) if c.winfo_class() == "TButton"}
        btn["Turn off"].invoke()
        pump(0.3)
        check(not app.screen.running() and not cfg["second_screen"] and not app.vars["second_screen"].get(),
              "Turn off stops it and unticks the setting")
        btn = {c.cget("text"): c for c in kids(dlg) if c.winfo_class() == "TButton"}
        btn["Turn on"].invoke()
        pump(0.3)
        check(app.screen.running() and saved.get("second_screen") is True, "Turn on starts it and saves the setting")
        btn = {c.cget("text"): c for c in kids(dlg) if c.winfo_class() == "TButton"}
        btn["Close"].invoke()
        real_ip, sc.lan_ip = sc.lan_ip, lambda: "127.0.0.1"
        app.phone_screen_dialog()
        pump(0.3)
        labels = " | ".join(str(c.cget("text")) for c in kids(app._phone_dlg) if c.winfo_class() == "TLabel")
        shown = [c for c in kids(app._phone_dlg) if c.winfo_class() in ("Entry", "Canvas") and c.winfo_manager()]
        check("isn't connected to a network" in labels and not shown, "PC not on a network: says so instead of a useless code")
        {c.cget("text"): c for c in kids(app._phone_dlg) if c.winfo_class() == "TButton"}["Close"].invoke()
        sc.lan_ip = real_ip
        app.vars["second_screen"].set(False)
        app.save_settings(quiet=True)
        pump()
        try:
            opener.open(url, timeout=3)
            check(False, "switching the phone screen off stops it")
        except Exception:
            check(True, "switching the phone screen off stops it")

        # Simple view: new installs see the coaching essentials; "Show everything" brings the rest back
        check(sc.DEFAULT_CONFIG["simple_view"] is True, "new installs start in Simple view")
        cfg["simple_view"] = True
        app.nb.select(app.tab_live)
        app._apply_view()
        pump()
        hidden = [a for a in app.ADVANCED_TABS if app.nb.tab(getattr(app, a), "state") == "hidden"]
        check(len(hidden) == len(app.ADVANCED_TABS), f"Simple view hides the advanced tabs ({hidden})")
        visible = [app.nb.tab(t, "text") for t in app.nb.tabs() if app.nb.tab(t, "state") != "hidden"]
        check(visible == ["Live", "Laps & corners", "Settings", "Reports"], f"and keeps the essentials ({visible})")
        adv = getattr(app, "_adv_widgets", [])
        check(adv and all(not w.winfo_manager() for _, w, _, _ in adv), f"and the advanced settings ({len(adv)} widgets)")
        check(app.view_btn.cget("text") == "Show everything", "the top button offers Show everything")
        app.view_btn.invoke()
        pump()
        check(cfg["simple_view"] is False and saved.get("simple_view") is False, "Show everything is saved")
        check(all(app.nb.tab(getattr(app, a), "state") != "hidden" for a in app.ADVANCED_TABS), "every tab is back")
        check(all(w.winfo_manager() for _, w, _, _ in adv), "every setting is back")
        order = [app.nb.tab(t, "text") for t in app.nb.tabs()]
        check(order[:4] == ["Live", "Radio check", "Laps & corners", "Settings"], f"tabs keep their order ({order})")
        app.view_btn.invoke()
        pump()
        check(cfg["simple_view"] is True and app.nb.tab(app.tab_log, "state") == "hidden", "and Simple view again")
        app.nb.select(app.tab_ref)
        pump()
        check(app.nb.select() == str(app.tab_ref), "a hidden tab can still be opened from code (Share to library)")
        app._apply_view()

        # the goal carried over from the last session shows on the Live tab
        app.post(goal="Today's goal  ·  Turn 5: 0.12s a lap quicker so far")
        pump()
        check("Turn 5" in app.goal_lbl.cget("text"), "the session goal shows on the Live tab")

        # SimHub dashboards: the feed carries the live coaching state, and dashboard buttons reach the app
        check(app.simhub is not None, "the SimHub link is on by default")
        app.post(delta="-0.42", delta_color="#66bb6a", tip="Turn 3, brake 10 metres later.", heard="You: what's my goal")
        pump()
        sd = app._simhub_data()
        check(sd["delta_s"] == -0.42 and sd["delta_text"] == "-0.42", f"delta as a number and as text ({sd.get('delta_s')})")
        check(sd["coach"] == "Turn 3, brake 10 metres later." and sd["coach_age"] is not None and sd["coach_age"] < 5,
              "the coach's last line and how fresh it is")
        check("Turn 5" in (sd["goal"] or "") and sd["heard"] == "You: what's my goal", "goal and what the coach heard")
        check(sd["muted"] is False and sd["tones"] == cfg.get("brake_callouts", "focus") and sd["talking"] is False,
              "mute, braking tones and talking state")
        for k in ("corners", "laps", "goals", "worst", "focus_turns", "best", "target", "pace_pct", "cons_label"):
            check(k in sd, f"lap data key {k}")
        json.dumps(sd)
        raw = app.simhub.packet()
        check(len(raw) <= sc.SimHubLink.MAX_BYTES and json.loads(raw)["magic"] == "SIMCOACH-SIMHUB",
              "the whole snapshot fits one datagram")
        before = cfg.get("talk_level", 1)
        app._simhub_cmd("mute")
        pump()
        check((cfg.get("talk_level", 1) == 0) != (before == 0), "a dashboard Mute button mutes the coach")
        app._simhub_cmd("mute")
        pump()
        check((cfg.get("talk_level", 1) == 0) == (before == 0), "and a second press unmutes")
        app.vars["simhub_link"].set(False)
        app.cfg["simhub_link"] = False
        app._apply_simhub_link()
        check(app.simhub is None, "switching it off in Settings stops the link")

        # every dropdown shows its longest option in full, long headset names included, and sits inside the window
        long_name = "Headphones (3- HP Reverb Virtual Reality Headset G2 Audio)"
        app.nb.select(app.tab_set)
        app.post(devices=([long_name], [long_name]))
        wait_for(lambda: long_name in app.mic_combo.cget("values"), 5)

        def combos(w):
            for c in w.winfo_children():
                if c.winfo_class() == "TCombobox":
                    yield c
                yield from combos(c)
        for size in ("1340x900", "1080x820"):
            root.geometry(size)
            pump(0.6)
            boxes = [c for c in combos(app.tab_set) if c.winfo_ismapped()]
            right = root.winfo_rootx() + root.winfo_width()
            cut = [c.get() for c in boxes if app._combo_need(c)[0] + 30 > c.winfo_width()
                   or c.winfo_rootx() + c.winfo_width() > right
                   or c.winfo_x() + c.winfo_width() > c.master.winfo_width()]
            check(boxes and not cut, f"no Settings dropdown is cut off at {size} {cut}")

            def texts(w):
                for c in w.winfo_children():
                    if c.winfo_class() in ("TLabel", "TButton", "TCheckbutton", "TRadiobutton") and c.winfo_ismapped():
                        yield c
                    yield from texts(c)
            cut = set()
            for tab in app.nb.tabs():
                if app.nb.tab(tab, "state") != "hidden":
                    app.nb.select(tab)
                    pump(0.3)
                    cut |= {str(c.cget("text"))[:40] for c in texts(root) if c.cget("text") and (
                        c.winfo_reqwidth() > c.winfo_width() + 1 or c.winfo_reqheight() > c.winfo_height() + 1)}
            check(not cut, f"no button or text is cut off on any tab at {size} {sorted(cut)}")
            app.nb.select(app.tab_set)
            pump(0.2)
        box = boxes[0]
        before = box.get()
        box.event_generate("<MouseWheel>", delta=-120)
        box.event_generate("<Button-5>")
        pump(0.1)
        check(box.get() == before, "scrolling over a dropdown doesn't change it")
    except Exception:
        import traceback
        traceback.print_exc()
        check(False, "no errors")
    finally:
        try:
            done()
        except SystemExit as e:
            os._exit(e.code)


root.after(1500, run)
app.run()
