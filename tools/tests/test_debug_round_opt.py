"""Bugs found while the whole app was gone through after the speed work."""
import builtins
import json
import os
import sys
import tempfile
import threading
import time
import types

from _common import check, done, load

sc = load()

r = sc.starter_reference("Spa")
LAP = {"key": ["ACC", "spa", "car"], "ref": r["ref"], "best_time": r["best_time"], "corners": [list(c) for c in r["corners"]],
       "best_corner": {str(k): v for k, v in r["best_corner"].items()}, "saved": "2026-12-01 10:00", "source": "own"}
NAME = sc.library_file_name(LAP["key"])


def lap_dir(**over):
    d = tempfile.mkdtemp(prefix="simcoach-test-r-")
    with open(os.path.join(d, NAME), "w", encoding="utf-8") as fh:
        json.dump(dict(LAP, **over), fh)
    return d


class Locked:
    """Every open of a path with `part` in it fails while this is on (a virus scanner has the file)."""

    def __init__(self, part, writing=False):
        self.part, self.writing = part, writing

    def __enter__(self):
        self.real = builtins.open

        def op(p, mode="r", *a, **k):
            if self.part in str(p) and ("w" in mode) == self.writing:
                raise PermissionError(13, "in use", str(p))
            return self.real(p, mode, *a, **k)
        builtins.open = op

    def __exit__(self, *_a):
        builtins.open = self.real


# a lap file that something else has open for a moment is looked at again, not written off
refs, best = lap_dir(), tempfile.mkdtemp(prefix="simcoach-test-b-")
with Locked(NAME):
    check(sc.save_best_laps(refs, best) == [], "a locked lap file: nothing saved yet")
check(sc.save_best_laps(refs, best) == [NAME], "...and it's saved as soon as it can be read")
with Locked(NAME):
    check(sc.laps_to_auto_share(best, refs, {}) == [], "locked again: not shared yet")
check(sc.laps_to_auto_share(best, refs, {}) == [NAME], "...then it is")

# a lap whose file name was taken by another combination can't go into the library: it isn't sent over and over
odd = NAME[:-5] + "-12345678.json"
for d in (refs, best):
    os.rename(os.path.join(d, NAME), os.path.join(d, odd))
check(sc.laps_to_auto_share(best, refs, {}) == [], "a lap saved under a fallback name isn't sent (the library would refuse it)")

# the library sync: a file that can't be read or written this time is tried again next time
data = json.dumps(dict(LAP, source="library", best_time=LAP["best_time"] - 1.0)).encode()
sc.list_library = lambda *a, **k: [{"name": NAME, "sha": sc.git_blob_sha(data), "url": "u", "size": len(data)}]
sc._library_get = lambda *a, **k: data
store, seen = lap_dir(source="library"), {NAME: "old"}
quiet = dict(log=lambda m: None)
with Locked(NAME):
    sc.sync_library(None, seen, store, **quiet)
check(seen == {NAME: "old"}, "a library lap whose copy here is locked isn't ticked off")
check(sc.sync_library(None, seen, store, **quiet)[1] == [tuple(LAP["key"])] and seen == {NAME: sc.git_blob_sha(data)}, "...and is updated at the next check")
track = {"id": "TestRing", "spoken": "Test Ring", "phrases": ["test ring"], "length": 4000.0, "steps": [0] * sc.BINS}
body = json.dumps(track).encode()
sc.list_library = lambda *a, **k: [{"name": "TestRing.json", "sha": sc.git_blob_sha(body), "url": "u", "size": len(body)}]
sc._library_get = lambda *a, **k: body
tdir, tseen = tempfile.mkdtemp(prefix="simcoach-test-t-"), {}
with Locked("TestRing", writing=True):
    sc.sync_library_tracks(tseen, tdir, **quiet)
check(not tseen, "a track that couldn't be saved isn't ticked off")
check(sc.sync_library_tracks(tseen, tdir, **quiet) == ["Test Ring"] and tseen == {"TestRing.json": sc.git_blob_sha(body)}, "...and is saved at the next check")
# a download that didn't arrive whole (cut off, or a hotel's login page) isn't ticked off
for bad in (body[:len(body) // 2], b"<html>Please log in</html>"):
    tdir, tseen = tempfile.mkdtemp(prefix="simcoach-test-t-"), {}
    sc._library_get = lambda *a, **k: bad
    sc.sync_library_tracks(tseen, tdir, **quiet)
    sc.list_library = lambda *a, **k: [{"name": NAME, "sha": sc.git_blob_sha(data), "url": "u", "size": len(data)}]
    store, seen = tempfile.mkdtemp(prefix="simcoach-test-l-"), {}
    sc.sync_library(None, seen, store, **quiet)
    check(not tseen and not seen and not os.listdir(store), "a damaged download is fetched again next time")
    sc.list_library = lambda *a, **k: [{"name": "TestRing.json", "sha": sc.git_blob_sha(body), "url": "u", "size": len(body)}]
    sc._library_get = lambda *a, **k: body
    check(sc.sync_library_tracks(tseen, tdir, **quiet) == ["Test Ring"], "...and then used")

# signing in to GitHub: a server error while the driver types the code isn't the end of it
answers = [sc.GitHubError("GitHub said: Bad Gateway (502)", 502), {"error": "authorization_pending"}, {"access_token": "tok"}]


def call(*a, **k):
    x = answers.pop(0)
    if isinstance(x, Exception):
        raise x
    return x


sc._gh_call = call
start = {"device_code": "d", "interval": 1, "expires_in": 60}
check(sc.github_device_poll("id", start, sleep=lambda s: None) == "tok", "a GitHub hiccup during sign-in: it keeps waiting")
answers[:] = [sc.GitHubError("GitHub said: no (403)", 403)]
try:
    sc.github_device_poll("id", start, sleep=lambda s: None)
    check(False, "a refusal ends the sign-in")
except sc.GitHubError:
    check(True, "a refusal ends the sign-in")

# rows with an old and a new value, and absolute numbers of clicks: the new value or the right number of steps
A = sc.SetupApplier


def read(area, setting, change):
    acts = A.parse_items(area, setting, change) if setting else [A.parse_item(area, setting, change)]
    return [(a["key"], None if a["key"] == "custom" else a["op"], None if a["key"] == "custom" else a["val"]) for a in acts]


NOTE = [("custom", None, None)]
for area, setting, change, want in (
        ("Brakes", "Brake bias", "56.0% \u2192 55.5%", [("brake_bias_pct", "set", 55.5)]),
        ("Brakes", "Brake bias", "Reduce from 56 to 55.5", [("brake_bias_pct", "set", 55.5)]),
        ("Brakes", "Brake bias", "-1%", [("brake_bias_pct", "delta", -1.0)]),
        ("Brakes", "Max brake force", "95%", NOTE),
        ("Brakes", "Brake ducts", "-1 front, +1 rear", NOTE),
        ("Tyres", "Compound", "Slicks \u2192 wets", NOTE),
        ("Tyres", "Compound", "Softs -> mediums", [("tyre_compound", "set", "slick")]),
        ("Suspension", "Front ARB", "3 \u2192 5", [("arb_front", "delta", 2)]),
        ("Suspension", "Front ARB", "10 to 8 clicks", [("arb_front", "delta", -2)]),
        ("Suspension", "Front ARB", "2 to 3 clicks softer", [("arb_front", "delta", -2)]),
        ("Suspension", "Front ARB", "Soften from 5 to 3", [("arb_front", "delta", -2)]),
        ("Suspension", "Front ARB", "Stiffen from 5 to 3", NOTE),
        ("Suspension", "Front ARB", "Set to 4 clicks", NOTE),
        ("Suspension", "ARBs (F/R)", "Front 3 \u2192 5, rear 4 \u2192 3", [("arb_front", "delta", 2), ("arb_rear", "delta", -1)]),
        ("Dampers", "Rear rebound", "from 8 to 6 clicks", [("dampers_rear", "delta", -2)]),
        ("Dampers", "Rear rebound", "Set to 8 clicks", NOTE),
        ("Aero", "Rear wing", "5 \u2192 7 clicks", [("rear_wing", "set", 7)]),
        ("Aero", "Rear wing", "6 \u2192 5", [("rear_wing", "set", 5)]),
        ("Aero", "Rear wing", "Reduce to 5", [("rear_wing", "set", 5)]),
        ("Aero", "Rear wing", "Set to 4 clicks", [("rear_wing", "set", 4)]),
        ("Aero", "Rear wing", "+2 clicks", [("rear_wing", "delta", 2)]),
        ("Electronics", "TC", "5 \u2192 3 clicks", [("tc", "set", 3)]),
        ("Electronics", "ABS", "Off", [("abs", "set", 0)]),
        ("Differential", "Preload", "5 \u2192 3 clicks", [("diff_preload", "delta", -2)]),
        ("Fuel", "Starting fuel", "62,5 litres", [("fuel_load", "set", 62.5)]),
        ("Fuel", "Starting fuel", "1,5 litres extra", [("fuel_load", "delta", 1.5)]),
        ("Fuel", "Starting fuel", "20 laps x 2.9 L = 58 L + 4 L margin = 62 L", [("fuel_load", "set", 62.0)]),
        ("From the radio", "", "Drop the brake bias from 56.5 percent to 55.5 percent.", [("brake_bias_pct", "set", 55.5)]),
        ("From the radio", "", "Drop the rear wing from 7 to 5.", [("rear_wing", "set", 5)]),
        ("From the radio", "", "Soften the front bar from 5 to 3", [("arb_front", "delta", -2)])):
    got = read(area, setting, change)
    check(got == want, f"{setting or 'radio'}: {change!r}" + ("" if got == want else f" (got {got})"))

# Assetto Corsa: a row unticked while the game's helper doesn't answer stays ticked, since the car still has it
car, alive = {7: 3.0}, [True]


def send(cmds, timeout=1.5):
    if not alive[0]:
        return None
    out = []
    for k, op, v in cmds:
        b = car[k]
        car[k] = v if op == 2 else b + v
        out.append((k, 3 if car[k] == b else 1, b, car[k]))
    return {"flags": 2, "results": out}


sc.CSPSetupLink.send = staticmethod(send)
sheet = {"items": [("Aero", "Rear wing", "+2 clicks")], "applied": set(), "sim": "AC"}
A.toggle_item(sheet, 0, True, log=None)
alive[0] = False
res = A.toggle_item(sheet, 0, False, log=None)
check(car[7] == 5.0 and 0 in res["applied"] and "Not applied" in res["status"], "helper gone: the row stays ticked and says why")
alive[0], car[7] = True, 3.0            # the game was started again with the car's own setup
A.toggle_item(sheet, 0, False, log=None)
res = A.toggle_item(sheet, 0, True, log=None)
check(car[7] == 5.0 and 0 in res["applied"], "...and ticking it again really changes the car")


# an on/off switch on the wheel that was left on isn't a press: not at the start, nor when a gamepad wakes up
class Stick:
    def __init__(self, i):
        self.i = ids[i]

    def init(self): pass
    def get_instance_id(self): return self.i
    def get_name(self): return "Wheel" if self.i == 1 else "Gamepad"
    def get_guid(self): return f"g{self.i}"
    def get_numbuttons(self): return 8
    def get_numaxes(self): return 0
    def get_button(self, k): return int(self.i == 1 and k == 3 and switch[0])


ids, switch, presses = [1], [1], []
pg = types.ModuleType("pygame")
pg.init, pg.get_init = lambda: None, lambda: True
pg.joystick = types.SimpleNamespace(init=lambda: None, quit=lambda: None, get_count=lambda: len(ids), Joystick=Stick)
pg.event = types.SimpleNamespace(pump=lambda: None)
real_pg = sys.modules.get("pygame")
sys.modules["pygame"] = pg
ctl = sc.Controls.__new__(sc.Controls)
ctl.cfg, ctl.log = {"buttons": {"mute": {"device": "Wheel", "guid": "g1", "index": 0, "button": 3}}}, lambda m: None
ctl.handlers, ctl.held, ctl.devices, ctl.ok, ctl._capture = {"mute": lambda: presses.append(1)}, set(), [], False, None
ctl._watch_axes, ctl._axes, ctl._lock = False, {}, threading.Lock()
threading.Thread(target=ctl._run, daemon=True).start()
time.sleep(0.4)
ids.append(2)
time.sleep(3.6)
check(not presses, "a switch left on doesn't press its button by itself")
switch[0] = 0
time.sleep(0.2)
switch[0] = 1
time.sleep(0.2)
check(presses == [1], "...and switching it off and on does")
ctl._exiting.set()
sys.modules.pop("pygame")
if real_pg is not None:
    sys.modules["pygame"] = real_pg

# config.json that can be read but not written is no reason not to start
opened = []


class FakeApp:
    def __init__(self, *a, **k):
        opened.append(1)

    def run(self):
        pass


def refuse(cfg):
    raise PermissionError(13, "in use")


os.makedirs(sc.APP_DIR, exist_ok=True)
with open(sc.CONFIG_PATH, "w", encoding="utf-8") as fh:
    json.dump({"driver_name": "Jo", "simple_view": False}, fh)
sc.save_config, sc.App, sys.argv = refuse, FakeApp, ["sim_coach.py"]
try:
    sc.main()
except SystemExit:
    pass
except OSError as e:
    print(e)
check(opened == [1], "settings that can't be saved: SimCoach still opens")
done()
