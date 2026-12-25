"""Free AI first: services with a free plan are asked before a paid key, busy ones are left alone for a while, a model the
provider no longer has is replaced, and banter doesn't use up a small daily allowance. Local stand-in server, no real keys."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from _common import check, done, load

sc = load()
LOG, MODE = [], {}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        who = self.path.split("/")[1]
        LOG.append((who, body["model"]))
        mode = MODE.get(who, "ok")
        if callable(mode):
            mode = mode(body)
        code, obj, head = 200, None, {}
        if mode == "day":
            code, obj = 429, {"error": {"message": "Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000"}}
        elif mode == "minute":
            code, obj, head = 429, {"error": {"message": "Rate limit reached, please try again in 7s"}}, {"Retry-After": "7"}
        elif mode == "badkey":
            code, obj = 401, {"error": {"message": "invalid key"}}
        elif mode == "down":
            code, obj = 503, {"error": {"message": "overloaded"}}
        elif mode == "gone":
            code, obj = 404, {"error": {"message": f"The model `{body['model']}` does not exist", "code": "model_not_found"}}
        elif mode == "gone400":
            code, obj = 400, {"error": {"message": "Model Not Exist"}}
        elif mode == "policy":
            code, obj = 404, {"error": {"message": "No endpoints found matching your data policy (Free model publication)"}}
        elif mode == "hang":
            time.sleep(3)
        if obj is None:
            obj = {"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                   "choices": [{"index": 0, "finish_reason": "stop",
                                "message": {"role": "assistant", "content": "" if mode == "empty" else f"OK from {who}"}}]}
        d = json.dumps(obj).encode()
        try:
            self.send_response(code)
            for k, v in head.items():
                self.send_header(k, v)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(d)))
            self.end_headers()
            self.wfile.write(d)
        except OSError:
            pass


class Srv(HTTPServer):
    daemon_threads = True

    def process_request(self, request, addr):
        threading.Thread(target=self.process_request_thread, args=(request, addr), daemon=True).start()

    def process_request_thread(self, request, addr):
        try:
            self.finish_request(request, addr)
        except Exception:
            pass
        self.shutdown_request(request)


srv = Srv(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
for v in ("OPENAI", "GEMINI", "GROQ", "OPENROUTER", "DEEPSEEK", "ANTHROPIC"):
    os.environ.pop(v + "_API_KEY", None)
for pid, spec in sc.AI_PROVIDERS.items():
    if spec.get("sdk") != "anthropic":
        spec["base_url"] = f"http://127.0.0.1:{srv.server_port}/{pid}/v1"
msgs = [{"role": "user", "content": "hi"}]


def fresh(**mode):
    LOG.clear()
    MODE.clear()
    MODE.update(mode)
    sc._AI_REST.clear()
    sc._AI_SWAP.clear()


def asked():
    return [w for w, _m in LOG]


def ask(cfg, task="chat"):
    return sc.ai_chat_ex(cfg, msgs, task=task)


base = dict(sc.DEFAULT_CONFIG)
paid = dict(base, openai_api_key="p")
both = dict(paid, gemini_api_key="g", groq_api_key="q", openrouter_api_key="o")

# --- who is asked --------------------------------------------------------------------------------------------------
check(sc.ai_order(both)[:4] == ["gemini", "groq", "openrouter", "openai"], "free services first, then the paid key")
check(sc.ai_order(paid) == ["openai"] and sc.ai_any_key(paid), "only a paid key: nothing changes")
check(not sc.ai_any_key(base) and sc.ai_order(base) == ["openai"], "no keys: no AI")
check(sc.ai_order(dict(base, groq_api_key="q")) == ["groq"], "one free key is enough")
check(sc.ai_order(dict(both, ai_provider="groq"))[0] == "groq", "a free service chosen as the main one leads")
check(sc.ai_order(dict(both, ai_free_first=False))[0] == "openai", "free AI first switched off: the paid main one leads")
check(sc.ai_order(dict(both, ai_free_first=False, ai_fallback=False)) == ["openai"], "...and with fallback off it's the only one")
check(sc.ai_order(dict(both, ai_fallback=False)) == ["gemini", "groq", "openrouter", "openai"], "fallback off still allows free first, then main")
check(sc.ai_order(dict(both, ai_tasks={"report": "openai"}), "report")[0] == "openai", "a provider picked for a job is asked first for it")
check(sc.ai_order(both, "banter")[0] == "groq", "banter goes to the free service with room for it")

fresh()
r, who = ask(both)
check(r == "OK from gemini" and asked() == ["gemini"], f"free one answers, the paid one isn't asked: {asked()}")

# --- free ones that can't answer ----------------------------------------------------------------------------------
fresh(gemini="day")
t0 = time.monotonic()
r, who = ask(both)
check(r == "OK from groq" and asked() == ["gemini", "groq"] and time.monotonic() - t0 < 2, "out of free requests: straight on to the next")
LOG.clear()
ask(both)
check(asked() == ["groq"], "the one that ran out for the day isn't asked again straight away")
left = sc._AI_REST[("gemini", "g")] - time.monotonic()
check(3000 < left <= 3600, "it's left alone for an hour")
fresh(gemini="minute")
ask(both)
left = sc._AI_REST[("gemini", "g")] - time.monotonic()
check(asked() == ["gemini", "groq"] and 50 < left <= 60, "busy this minute: asked again after a minute")
fresh(gemini="day", groq="down", openrouter="badkey")
check(ask(both)[0] == "OK from openai", "every free one fails: the paid key answers")
fresh(gemini="badkey")
check(ask(both)[0] == "OK from groq", "an old free key that no longer works doesn't stop the answer")
fresh(gemini="empty")
check(ask(both)[0] == "OK from groq", "an empty answer from a free one: the next is asked")
fresh(gemini="day")
g = dict(base, gemini_api_key="g")
for _ in range(2):
    try:
        ask(g)
        check(False, "only a used-up free key -> error")
    except Exception as e:
        check(sc.openai_problem(e, "openai") == "Today's free Gemini requests are used up. They come back tomorrow.", "says the day's free requests are gone")
fresh(openrouter="policy")
try:
    ask(dict(base, openrouter_api_key="o"))
    check(False, "privacy settings -> error")
except Exception as e:
    check("privacy settings" in sc.openai_problem(e, "openrouter") and not sc._AI_SWAP, "OpenRouter privacy settings explained")
fresh(openai="badkey", gemini="down")
try:
    ask(dict(paid, gemini_api_key="g"))
    check(False, "bad paid key -> error")
except Exception as e:
    check("OpenAI didn't accept the API key" in sc.openai_problem(e, "gemini"), "a bad paid key is still named")

# --- a model that's gone ------------------------------------------------------------------------------------------
fresh(groq=lambda b: "gone" if b["model"] == "openai/gpt-oss-120b" else "ok")
q = dict(base, groq_api_key="q")
r, who = ask(q)
check(who == "Groq openai/gpt-oss-20b" and r == "OK from groq", f"model gone: another of theirs answers ({who})")
LOG.clear()
ask(q)
check(LOG == [("groq", "openai/gpt-oss-20b")], "and it's used from then on")
fresh(deepseek=lambda b: "gone400" if b["model"] == "deepseek-old" else "ok")
r, who = ask(dict(base, ai_provider="deepseek", deepseek_api_key="d", deepseek_model="deepseek-old"))
check(who == "DeepSeek deepseek-flash", "the same when they say so with a 400")
fresh(openai="gone")
check(ask(dict(paid, deepseek_api_key="d"))[1].startswith("DeepSeek"), "no model of theirs left: the next provider")

# --- one that hangs -----------------------------------------------------------------------------------------------
fresh(gemini="hang")
t0 = time.monotonic()
r = sc.ai_chat_ex(both, msgs, timeout=1.0, task="chat")[0]
check(r == "OK from groq" and time.monotonic() - t0 < 2.5, "a free service that hangs is asked once, then passed over")

# --- banter -------------------------------------------------------------------------------------------------------
fresh()
check(sc.ai_spare_banter(g) and not sc.ai_spare_banter(both) and not sc.ai_spare_banter(paid), "small allowance: banter holds back")
check(not sc.ai_spare_banter(dict(g, ai_tasks={"banter": "gemini"})) and not sc.ai_spare_banter(dict(g, ai_provider="gemini", ai_free_first=False)),
      "not when the driver picked it for banter, or free first is off")


def banter(cfg, n):
    voice = type("V", (), {"on_straight": threading.Event(), "say": lambda *a, **k: None, "busy": lambda s: False})()
    said = []
    crew = sc.Crew.__new__(sc.Crew)
    crew.cfg, crew.coach, crew.voice, crew.last_chat, crew._last_ai_chat = cfg, None, voice, -999.0, -999.0
    crew.on, crew.salty, crew.log = (lambda role: True), (lambda: False), (lambda m: None)
    crew._canned = lambda *a: "canned"
    crew.say = lambda role, text, now, **k: said.append(text)
    LOG.clear()
    ev = next(iter(sc.CHATTER_EVENTS))
    for i in range(n):
        crew.chatter("engineer", ev, {}, 1000.0 + 60 * i, force=True)
    end = time.monotonic() + 10
    while len(said) < n and time.monotonic() < end:
        time.sleep(0.05)
    return len(LOG), said.count("canned")


ai, canned = banter(dict(g, crew_chatter="lots"), 10)
check(ai == 2 and canned == 8, f"ten lines in ten minutes: {ai} from the free AI, {canned} built in")
ai, canned = banter(dict(paid, crew_chatter="lots"), 10)
check(ai == 10 and canned == 0, f"with only a paid key banter is as before ({ai}, {canned})")

# --- settings -----------------------------------------------------------------------------------------------------
os.makedirs(os.path.dirname(sc.CONFIG_PATH), exist_ok=True)
for saved, want in (({"ai_provider": "openai"}, True), ({"ai_fallback": False}, False), ({"ai_fallback": False, "ai_free_first": True}, True)):
    with open(sc.CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump(saved, fh)
    check(sc.load_config()["ai_free_first"] is want, f"settings {saved} -> free first {want}")
check({f"{p}_api_key" for p in sc.AI_PROVIDERS} <= set(sc.SECRET_KEYS), "every provider's key is stored encrypted")
check(all(f"{p}_model" in sc.DEFAULT_CONFIG and sc.DEFAULT_CONFIG[f"{p}_model"] == s["models"][0] for p, s in sc.AI_PROVIDERS.items()), "every default model is one on offer")
done()
