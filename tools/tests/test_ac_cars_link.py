"""Assetto Corsa spotter and gaps without CrewChiefEx: SimCoach's own helper shares every car's position.
Runs the helper's actual Lua code (lupa) against a stand-in for Custom Shaders Patch with a small field of cars,
packs what it shares exactly as the shared memory lays it out, and reads it back with the AC reader."""
import struct
import sys

from _common import check, done, load

sc = load()
try:
    try:
        import lupa.luajit21 as lupa
    except ImportError:
        import lupa
except ImportError:
    print("SKIP: lupa (pip install lupa) is needed to run the helper's Lua code")
    sys.exit(0)

L = lupa.LuaRuntime(unpack_returned_tuples=True)
G = L.globals()
L.execute(r"""
cars = {}
sim = { rainIntensity = 0, rainWetness = 0, rainWater = 0, ambientTemperature = 22, roadTemperature = 30, roadGrip = 1,
        timeMultiplier = 1, isWeatherFXActive = false, timeTotalSeconds = 0, isOnlineRace = false,
        carsCount = 0, focusedCar = 0 }
function addCar(name, model, x, z, place, laps, spline, pit, connected)
  cars[#cars + 1] = { position = { x = x, y = 1.5, z = z }, racePosition = place, lapCount = laps,
                      splinePosition = spline, isInPit = pit, isConnected = connected, name = name, model = model,
                      brakeBias = 0.6 }
  sim.carsCount = #cars
end
ac = {}
function ac.getPatchVersionCode() return 3000 end
function ac.getSim() return sim end
function ac.getCar(i) return cars[i + 1] end
function ac.getDriverName(i) return cars[i + 1].name end
function ac.getCarID(i) return cars[i + 1].model end
function ac.getSetupSpinners() return {} end
mmf = {}
local zero = { __index = function() return 0 end }
local function mk()
  local t = {}
  for _, f in ipairs({'state', 'place', 'laps', 'spline', 'x', 'y', 'z', 'names', 'cars', 'kind', 'op', 'val',
                      'status', 'before', 'after'}) do t[f] = setmetatable({}, zero) end
  return setmetatable(t, zero)
end
function ac.writeMemoryMappedFile(name, layout) mmf[name] = mmf[name] or mk() return mmf[name] end
function ac.readMemoryMappedFile(name, layout) mmf[name] = mmf[name] or mk() return mmf[name] end
script = {}
ui = setmetatable({}, { __index = function() return function() end end })
""")
L.execute(sc.CSP_WEATHER_LUA)
add = G.addCar
#    driver                       car folder                 x      z   place laps spline pit   connected
add("Me",                         "ks_porsche_911_gt3_r_2016", 0.0,  0.0, 3, 4, 0.500, False, True)
add("Alongside Annie",            "ks_audi_r8_lms_2016",       2.2,  1.0, 4, 4, 0.499, False, True)
add("Ahead Arno",                 "ks_mercedes_amg_gt3",       0.0, 60.0, 2, 4, 0.520, False, True)
add("Leader Léa With A Very Long Name That Is Cut Off Somewhere", "bmw_z4_gt3", 400.0, 900.0, 1, 4, 0.700, False, True)
add("Parked Pat",                 "ks_nissan_gtr_gt3",         3.0,  2.0, 5, 3, 0.498, True, True)
add("Gone Gus",                   "ks_lamborghini_huracan_gt3", 1.0, 1.0, 6, 2, 0.400, False, False)
G.script.update(0.016)
G.script.update(0.016)


def block():
    """The Lua table as the bytes of Local\\SimCoach.CSPCars.v1 (the layout string in the helper)."""
    m = G.mmf["SimCoach.CSPCars.v1"]
    ints = lambda t: struct.pack("<64i", *[int(t[i]) for i in range(64)])           # noqa: E731
    floats = lambda t: struct.pack("<64f", *[float(t[i]) for i in range(64)])       # noqa: E731
    text = lambda t: bytes(int(t[i]) for i in range(3072))                          # noqa: E731
    return (struct.pack("<4i", int(m.version), int(m.seq), int(m.count), int(m.focus)) + ints(m.state) + ints(m.place)
            + ints(m.laps) + floats(m.spline) + floats(m.x) + floats(m.y) + floats(m.z) + text(m.names) + text(m.cars)
            + struct.pack("<i", int(m.aids)))


class Mem:
    def __init__(self, data):
        self.data = data

    def __getitem__(self, key):                          # like SharedMem: past the end reads as zeros
        got = self.data[key]
        return got + bytes(key.stop - key.start - len(got)) if isinstance(key, slice) and key.stop else got

    def close(self):
        pass


data = block()
check(len(data) == 7956 and struct.unpack_from("<4i", data, 0)[0] == 1 and struct.unpack_from("<4i", data, 0)[1] % 2 == 0,
      "the helper shares a complete block: 7956 bytes, version 1, an even sequence number")

rd = sc.ACReader.__new__(sc.ACReader)
rd.ccx, rd._ccx_retry = None, 1e18                       # no CrewChiefEx
rd.cspc, rd._cspc_retry, rd._cspc_seq, rd._cspc_seen, rd._cspc_ok = Mem(data), 0.0, None, 0.0, False


def frame():
    f = sc.Frame("AC", "spa", "ks_porsche_911_gt3_r_2016", 4, 0.5, 150.0, 1, 0, 0, 4, 7000, 40.0, 0.0, False, False)
    f.track_len = 7000.0
    return f


f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is not None and len(f.others) == 1 and abs(f.others[0][0] - 2.2) < 1e-4,
      f"the spotter gets the car alongside, not the parked or disconnected ones ({f.others})")
check([m["name"] for m in f.others_meta] == ["Alongside Annie"] and f.others_meta[0]["position"] == 4
      and f.others_meta[0]["car"] == sc.nice_name("ks_audi_r8_lms_2016"), "with its driver, place and car")
check(f.car_ahead and f.car_ahead["name"] == "Ahead Arno" and f.car_ahead["position"] == 2
      and abs(f.gap_ahead - 0.02 * 140.0) < 0.01 and f.car_ahead["distance_m"] == 140,
      f"gap to the car ahead: {f.gap_ahead and round(f.gap_ahead, 2)} s, {f.car_ahead and f.car_ahead['distance_m']} m")
check(f.car_behind and f.car_behind["name"] == "Alongside Annie" and abs(f.gap_behind - 0.001 * 140.0) < 0.01,
      f"gap to the car behind: {f.gap_behind and round(f.gap_behind, 2)} s")
check(f.pos is not None and f.pos[0] == 0.0, "the driver's own position comes from the helper too")

check(f.abs_on is None and f.tc_on is None, "a car that doesn't say whether ABS or TC cut in: unknown")
check(f.around is not None and len(f.around) == 1, "the radar gets the car alongside")
for ab, tc in ((True, False), (False, True), (False, False)):
    G.cars[1].absInAction, G.cars[1].tractionControlInAction = ab, tc
    G.script.update(0.016)
    rd.cspc = Mem(block())
    f = frame()
    rd._crewchief(f, 140_000, 141_000)
    check((f.abs_on, f.tc_on) == (ab, tc), f"Custom Shaders Patch says ABS {ab}, TC {tc}")
G.cars[1].absInAction, G.cars[1].tractionControlInAction = None, None
G.script.update(0.016)
rd.cspc = Mem(block()[:7952])                            # the block of a helper from before 1.4
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is not None and f.abs_on is None and f.tc_on is None, "an older helper's shorter block still gives the cars")
rd.cspc = Mem(data)

# a long name is cut at 47 bytes without spilling into the next driver's
rd2 = rd._csp_cars()
check(rd2[2](3)[0].startswith("Leader L") and len(rd2[2](3)[0].encode("utf-8")) <= 47 and rd2[2](4)[0] == "Parked Pat",
      "a long driver name is cut off cleanly")

# the cars move: the next frame's block follows
G.cars[2].position.x, G.cars[2].position.z = 9.0, 30.0
G.script.update(0.016)
rd.cspc = Mem(block())
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others == [], "the car that pulled away is no longer alongside")

# a half-written block (odd sequence number) is ignored, as is one that has stopped changing for 3 s
odd = bytearray(block())
struct.pack_into("<i", odd, 4, struct.unpack_from("<i", odd, 4)[0] + 1)
rd.cspc = Mem(bytes(odd))
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is not None, "a read that lands mid-write keeps the cars from a moment ago (no spotter reset)")
rd._cspc_good = (rd._cspc_good[0] - 1.0, rd._cspc_good[1])
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is None, "a block that stays half-written isn't used")
rd.cspc = Mem(block())
rd._cspc_seen = sc.time.monotonic() - 10.0
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is None, "a block that stopped updating (game closed) isn't used")

# no helper: the CrewChiefEx block still works as before
rd.cspc, rd._cspc_retry = None, 1e18
ccx = bytearray(520 + 2 * 228)
struct.pack_into("<2i", ccx, 0, 2, 0)
for k, (name, x, z, place) in enumerate([("Me", 0.0, 0.0, 1), ("Other", 2.0, 1.0, 0)]):
    o = 520 + k * 228
    ccx[o + 4:o + 4 + len(name)] = name.encode()
    struct.pack_into("<i", ccx, o + 140, 4)
    struct.pack_into("<3f", ccx, o + 156, x, 1.5, z)
    struct.pack_into("<i", ccx, o + 180, place)
    struct.pack_into("<f", ccx, o + 184, 0.5)
    struct.pack_into("<i", ccx, o + 188, 1)
rd.ccx = Mem(bytes(ccx))
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is not None and len(f.others) == 1 and f.others_meta[0]["name"] == "Other",
      "without the helper, CrewChiefEx is still used when it's running")

# the helper is there but unusable: CrewChiefEx takes over rather than the spotter going quiet
bad = bytearray(block())
struct.pack_into("<64i", bad, 16, *([0] * 64))             # every car reads as not connected
rd.cspc, rd._cspc_retry, rd._cspc_seq = Mem(bytes(bad)), 0.0, None
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is not None and f.others_meta[0]["name"] == "Other", "a helper block without the driver's car falls back to CrewChiefEx")


class Broken:
    def __getitem__(self, key):
        raise OSError("gone")

    def close(self):
        pass


rd.cspc, rd._cspc_seq = Broken(), None
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is not None and f.others_meta[0]["name"] == "Other", "a helper block that can't be read falls back too")
rd.ccx = Broken()
f = frame()
rd._crewchief(f, 140_000, 141_000)
check(f.others is None, "with neither source usable there's no error, just no spotter data")

done()
