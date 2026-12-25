"""Shared helpers: load sim_coach.py in a throwaway settings folder and count failures. Used by the tests and by the
library's own tools (tools/references), which need the internet: only the tests are kept off it."""
import importlib.util
import os
import socket
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))


_real_lookup = socket.getaddrinfo


def _local_only(host, *a, **k):
    """The tests are offline: a real address isn't looked up, so no result depends on a website or its limits."""
    name = host.decode() if isinstance(host, bytes) else host
    if name in (None, "", "localhost", "0.0.0.0", "::", "::1") or str(name).startswith("127."):
        return _real_lookup(host, *a, **k)
    raise socket.gaierror(socket.EAI_NONAME, f"the tests are offline ({name})")


if os.path.basename(sys.argv[0]).startswith(("test_", "gui_test_")):       # not the library check, which GitHub runs for real
    socket.getaddrinfo = _local_only
    for _v in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(_v, None)


def load(path=None):
    """Import sim_coach.py as module `sc`. APPDATA points at a temporary folder first, so a test never touches
    the real %APPDATA%\\SimCoach (settings, references) or Documents\\SimCoach Reports."""
    os.environ["APPDATA"] = tempfile.mkdtemp(prefix="simcoach-test-appdata-")
    path = path or os.environ.get("SIMCOACH_PY") or os.path.join(REPO, "sim_coach.py")
    spec = importlib.util.spec_from_file_location("sc", path)
    sc = importlib.util.module_from_spec(spec)
    sys.modules["sc"] = sc
    spec.loader.exec_module(sc)
    sc.REPORT_DIR = tempfile.mkdtemp(prefix="simcoach-test-reports-")
    sc.real_save_config, sc.save_config = sc.save_config, (lambda cfg: None)
    return sc


_failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        _failures.append(what)
    return ok


def done():
    """Exit 0 when every check passed, 1 otherwise."""
    print(f"{'PASSED' if not _failures else f'FAILED ({len(_failures)})'}", flush=True)
    sys.exit(1 if _failures else 0)


def headless_coach(sc, cfg=None, overlay=None):
    """A Coach + Crew with a silent voice whose 'idle' follows the queued speech length."""
    cfg = cfg or sc.load_config()
    voice = sc.Voice(cfg, enabled=False)
    voice.idle = lambda now, v=voice: now >= v.busy_until
    ov = overlay or sc.NullOverlay()
    coach = sc.Coach(cfg, voice, ov, tempfile.mkdtemp(prefix="simcoach-test-refs-"))
    coach.crew = sc.Crew(cfg, voice, ov, coach=coach)
    return cfg, voice, coach
