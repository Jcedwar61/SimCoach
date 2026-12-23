"""One-click SimHub install: the plugin and dashboard land in SimHub's folder, edited dashboards are backed up, and
Windows permission is only asked for when the copy needs it. A throwaway folder stands in for SimHub."""
import os
import shutil
import tempfile

from _common import check, done, load

sc = load()
SRC = os.path.join(os.path.dirname(os.path.abspath(sc.__file__)), "simhub")
if not os.path.isdir(SRC):
    SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "simhub")
sc.SCRIPT_DIR = os.path.dirname(os.path.abspath(SRC))


def read(*p):
    with open(os.path.join(*p), "rb") as fh:
        return fh.read()


def write(data, *p):
    with open(os.path.join(*p), "wb") as fh:
        fh.write(data)


hub = tempfile.mkdtemp()
try:
    sc.copy_simhub_files(hub)
    check(False, "a folder without SimHub is refused")
except FileNotFoundError:
    check(not os.listdir(hub), "a folder without SimHub is refused and left alone")

write(b"exe", hub, sc.SIMHUB_EXE)
check(sc.simhub_dash_state(hub) is None, "not installed yet")
sc.simhub_running = lambda: False
asked = []
msg = sc.install_simhub_dash(hub, as_admin=lambda d, c: asked.append((d, c)) or True)
dash = os.path.join(hub, "DashTemplates", "SimCoach")
check(read(hub, sc.SIMHUB_DLL) == read(SRC, sc.SIMHUB_DLL)
      and all(read(dash, f) == read(SRC, "dashboard", "SimCoach", f) for f in os.listdir(os.path.join(SRC, "dashboard", "SimCoach"))),
      "plugin and dashboard copied into SimHub")
check(sc.simhub_dash_state(hub) == "current" and not asked and "Dash Studio" in msg, "no permission asked when not needed")

write(b"older", hub, sc.SIMHUB_DLL)
write(b"my edit", dash, "SimCoach.djson")
check(sc.simhub_dash_state(hub) == "old", "an older plugin is noticed")
sc.install_simhub_dash(hub)
check(sc.simhub_dash_state(hub) == "current" and read(dash, "SimCoach.djson.bak") == b"my edit",
      "an update keeps a backup of an edited dashboard")

src = os.path.join(tempfile.mkdtemp(), "simhub")
shutil.copytree(SRC, src)
write(b"release 2", src, "dashboard", "SimCoach", "SimCoach.djson")
check(sc.simhub_dash_state(hub, src) == "old", "a new dashboard with the same plugin is noticed too")
sc.copy_simhub_files(hub, src)
check(read(dash, "SimCoach.djson.bak") == b"my edit" and not os.path.exists(os.path.join(dash, "SimCoach.djson.bak2")),
      "the next update doesn't overwrite that backup, or back up SimCoach's own file")
write(b"second edit", dash, "SimCoach.djson")
check(sc.simhub_dash_state(hub, src) == "current", "an edited dashboard isn't called out of date")
sc.copy_simhub_files(hub, src)
check(read(dash, "SimCoach.djson.bak2") == b"second edit", "a second edit gets its own backup")
sc.copy_simhub_files(hub)

real = sc.copy_simhub_files


def denied(*_a):
    raise PermissionError("Program Files")


sc.copy_simhub_files = denied
sc.install_simhub_dash(hub, as_admin=lambda d, c: asked.append((d, c)) or True)
check(asked == [(hub, False)], "a protected folder asks Windows for permission")


def said_no(*_a):
    e = OSError("cancelled")
    e.winerror = 1223
    raise e


for admin, words in ((said_no, "permission wasn't given"), (lambda *_a: False, "Couldn't copy")):
    try:
        sc.install_simhub_dash(hub, as_admin=admin)
        check(False, words)
    except RuntimeError as e:
        check(words in str(e), f"says so: {e}")
sc.copy_simhub_files = real

# SimHub open: restart closes it, copies, starts it again; one we can't close goes through the permission prompt
sc.simhub_running, started = (lambda: True), []
sc.os.startfile = lambda p, **_k: started.append(p)
sc.close_simhub = lambda: True
sc.install_simhub_dash(hub, restart=True)
check(started == [os.path.join(hub, sc.SIMHUB_EXE)], "SimHub is started again")
sc.close_simhub = lambda: False
asked.clear()
sc.install_simhub_dash(hub, restart=True, as_admin=lambda d, c: asked.append((d, c)) or True)
check(asked == [(hub, True)] and len(started) == 1,
      "SimHub running as administrator: the permitted copy closes and restarts it, not this one")
sc.close_simhub, sc.copy_simhub_files = (lambda: True), denied
try:
    sc.install_simhub_dash(hub, restart=True, as_admin=said_no)
except RuntimeError:
    pass
check(len(started) == 2, "a failed install still starts SimHub again")
sc.close_simhub, sc.copy_simhub_files = (lambda: False), real
check("Restart SimHub" in sc.install_simhub_dash(hub, restart=False), "left open: says it needs a restart")
done()
