"""ElevenLabs voice: voice-id parsing, the request it sends, MP3 output, and the failures that must fall back quietly.
Runs against a local stand-in for the ElevenLabs text-to-speech endpoint (no real key or network)."""
import json
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

from _common import check, done, load

sc = load()
LOG = []
FAKE_MP3 = b"ID3" + b"\x00" * 400          # long enough to count as audio
MODE = {"status": 200}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        LOG.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        if MODE["status"] != 200:
            self.send_response(MODE["status"])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(FAKE_MP3)))
        self.end_headers()
        self.wfile.write(FAKE_MP3)


srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
sc._ELEVENLABS_TTS_URL = BASE + "/v1/text-to-speech/{vid}?output_format=mp3_44100_128"

VID = "21m00Tcm4TlvDq8ikWAM"

# 1. Voice-id parsing
eng, vid, label = sc.Voice._resolve_voice(f"elevenlabs:{VID}")
check(eng == "elevenlabs" and vid == VID and label == "ElevenLabs voice", "elevenlabs:<id> resolves to the ElevenLabs engine")
check(sc.Voice._resolve_voice("elevenlabs:")[0] == "edge", "an empty ElevenLabs id falls back to a Microsoft voice")
check(sc.Voice._resolve_voice("elevenlabs:not valid!")[0] == "edge", "a malformed ElevenLabs id falls back to a Microsoft voice")
check(sc.Voice._resolve_voice("en-GB-RyanNeural")[0] == "edge", "Microsoft voices are unchanged")

# 2. Settings: key is a secret, default empty, and read from the environment when unset
check("elevenlabs_api_key" in sc.SECRET_KEYS, "the ElevenLabs key is stored sealed like the other keys")
check(sc.DEFAULT_CONFIG.get("elevenlabs_api_key") == "", "ElevenLabs key defaults to empty")

tmp = os.path.join(sc.APP_DIR, "el_test")
os.makedirs(tmp, exist_ok=True)


def synth(cfg_key, rate=8, part_name="a.part"):
    cfg = {"voice": f"elevenlabs:{VID}", "speech_rate": rate, "elevenlabs_api_key": cfg_key}
    v = sc.Voice(cfg, enabled=False, log=lambda m: None)
    part = os.path.join(tmp, part_name)
    if os.path.exists(part):
        os.remove(part)
    v._synth_elevenlabs("Box this lap.", VID, rate, part)
    return v, part


# 3. No key: raises before any request
n0 = len(LOG)
try:
    synth("")
    check(False, "no key raises")
except RuntimeError as e:
    check("no ElevenLabs API key" in str(e) and len(LOG) == n0, "no key raises locally, without a request")

# 4. With a key: one request with the key, model and speed; MP3 written
v, part = synth("test-key-123", rate=8)
path, headers, body = LOG[-1]
check(path == f"/v1/text-to-speech/{VID}?output_format=mp3_44100_128", "request goes to the voice's text-to-speech endpoint")
check(headers.get("xi-api-key") == "test-key-123", "key sent in the xi-api-key header")
check(body.get("text") == "Box this lap." and body.get("model_id") == sc._ELEVENLABS_MODEL, "text and model sent")
check(body.get("voice_settings", {}).get("speed") == 1.08, "speaking speed slider maps to ElevenLabs speed (8 -> 1.08)")
check(os.path.exists(part) and open(part, "rb").read() == FAKE_MP3, "audio written to the MP3 file")

# 5. Speed is clamped to ElevenLabs' range
synth("test-key-123", rate=40, part_name="b.part")
check(LOG[-1][2]["voice_settings"]["speed"] == 1.2, "fast setting clamps to 1.2")
synth("test-key-123", rate=-20, part_name="c.part")
check(LOG[-1][2]["voice_settings"]["speed"] == 0.8, "slow setting maps to 0.8")

# 6. Refused request raises with the status code (so _speak falls back to the Microsoft voice)
MODE["status"] = 401
try:
    synth("bad-key", part_name="d.part")
    check(False, "401 raises")
except RuntimeError as e:
    check(str(e) == "ElevenLabs answered 401", "a refused key raises with the status code")
MODE["status"] = 200

# 7. No network: raises, then pauses further attempts instead of retrying every line
v, _ = synth("test-key-123", part_name="e.part")          # warm-up, a good request
v2 = sc.Voice({"voice": f"elevenlabs:{VID}", "speech_rate": 8, "elevenlabs_api_key": "k"}, enabled=False,
              log=lambda m: None)
sc._ELEVENLABS_TTS_URL = "http://127.0.0.1:9/v1/text-to-speech/{vid}"     # nothing listens on port 9
try:
    v2._synth_elevenlabs("Hello.", VID, 8, os.path.join(tmp, "f.part"))
    check(False, "no connection raises")
except RuntimeError as e:
    check("no connection to ElevenLabs" in str(e), "no connection raises a readable error")
check(v2._el_retry > time.monotonic(), "a network failure pauses ElevenLabs for a while")
try:
    v2._synth_elevenlabs("Hello.", VID, 8, os.path.join(tmp, "g.part"))
    check(False, "paused engine raises")
except RuntimeError as e:
    check("paused" in str(e), "while paused, ElevenLabs is not contacted again")
sc._ELEVENLABS_TTS_URL = BASE + "/v1/text-to-speech/{vid}?output_format=mp3_44100_128"

# 8. Dispatch: _synth routes an elevenlabs voice to the ElevenLabs engine
cfg = {"voice": f"elevenlabs:{VID}", "speech_rate": 8, "elevenlabs_api_key": "test-key-123"}
vd = sc.Voice(cfg, enabled=True, log=lambda m: None)
path = vd._synth("Dispatch check, please.", f"elevenlabs:{VID}")
check(path.endswith(".mp3") and os.path.exists(path), "_synth routes elevenlabs voices to ElevenLabs and caches MP3")
check(LOG[-1][1].get("xi-api-key") == "test-key-123", "the routed request carries the configured key")

# 9. Settings: the picker shows ElevenLabs voices, and saves only a valid voice ID
check(sc.voice_label_for(f"elevenlabs:{VID}") == sc._ELEVEN_LABEL, "an ElevenLabs voice shows as the ElevenLabs choice")
check(sc.voice_label_for("en-GB-RyanNeural") == sc._LABEL_BY_VOICE["en-GB-RyanNeural"],
      "Microsoft voices still show their label")
check(sc.voice_value_for(sc._ELEVEN_LABEL, f" {VID} ", "en-GB-RyanNeural") == f"elevenlabs:{VID}",
      "ElevenLabs choice + ID saves elevenlabs:<id>, trimmed")
check(sc.voice_value_for(sc._ELEVEN_LABEL, "", f"elevenlabs:{VID}") == f"elevenlabs:{VID}",
      "ElevenLabs choice with no ID keeps the current voice")
check(sc.voice_value_for(sc._ELEVEN_LABEL, "bad id!", "en-GB-RyanNeural") == "en-GB-RyanNeural",
      "ElevenLabs choice with a malformed ID keeps the current voice")
check(sc.voice_value_for("Ryan (British)", "", "x") == sc._VOICE_BY_LABEL.get("Ryan (British)", "x"),
      "other choices save their voice as before")

srv.shutdown()
done()
