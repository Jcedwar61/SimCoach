"""AI providers: routing, fallback to other keys, dropping an unsupported option, errors naming the right provider.
Runs against a local stand-in for the OpenAI-style and Anthropic Messages APIs (no real keys or network)."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from _common import check, done, load

sc = load()
LOG = []


def claude_msg(content, stop="end_turn"):
    return {"id": "msg_x", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": content,
            "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        LOG.append((self.path, body))

        def send(code, obj):
            d = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(d)))
            self.end_headers()
            self.wfile.write(d)
        if self.path.startswith("/anth"):                     # Anthropic Messages API stand-in
            if "/anthdown" in self.path:
                return send(503, {"type": "error", "error": {"type": "api_error", "message": "overloaded"}})
            if "/anthbad" in self.path:
                return send(401, {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}})
            if "/anthcut" in self.path and body.get("max_tokens", 0) < 1024:
                return send(200, claude_msg([], "max_tokens"))      # thinking used the whole budget
            return send(200, claude_msg([{"type": "text", "text": f"OK from {self.path}"}]))
        if self.path.startswith("/down"):
            return send(503, {"error": {"message": "overloaded"}})
        if self.path.startswith("/badkey"):
            return send(401, {"error": {"message": "bad key"}})
        if "reasoning_effort" in body and self.path.startswith("/noeffort"):
            return send(400, {"error": {"message": 'Unknown name "reasoning_effort": Cannot find field.'}})
        if "thinking" in body and self.path.startswith("/nothink"):
            return send(400, {"error": {"message": "Unknown parameter: thinking"}})
        send(200, {"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                   "choices": [{"index": 0, "finish_reason": "stop",
                                "message": {"role": "assistant", "content": f"OK from {self.path}"}}]})


srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
P = sc.AI_PROVIDERS


def ask(*a, **k):
    sc._AI_REST.clear()             # each check starts with nobody resting after a failure
    return sc.ai_chat_ex(*a, **k)


msgs = [{"role": "user", "content": "hi"}]
# "Use free AI first" off: the main provider, then the others (test_free_ai covers it switched on)
cfg = dict(sc.DEFAULT_CONFIG, ai_provider="openai", ai_free_first=False, openai_api_key="k1", gemini_api_key="k2", deepseek_api_key="")

P["openai"]["base_url"], P["gemini"]["base_url"], P["deepseek"]["base_url"] = base + "/down/v1", base + "/noeffort/v1", base + "/ok/v1"
r, who = ask(cfg, msgs)
gem = [b for p, b in LOG if p.startswith("/noeffort")]
check(who.startswith("Gemini") and "noeffort" in r, "OpenAI down -> falls back to Gemini")
check(len(gem) == 2 and "reasoning_effort" in gem[0] and "reasoning_effort" not in gem[1], "unsupported option dropped and retried")

try:
    ask(dict(cfg, ai_fallback=False), msgs)
    check(False, "fallback off -> error")
except Exception as e:
    check("OpenAI" in sc.openai_problem(e, "openai"), "fallback off -> spoken error names OpenAI")

P["openai"]["base_url"] = base + "/badkey/v1"
try:
    ask(cfg, msgs)
    check(False, "bad key -> error")
except Exception as e:
    check("API key" in sc.openai_problem(e, "openai"), "bad key -> no fallback, says check the key")

r, who = ask(dict(cfg, ai_provider="deepseek", deepseek_api_key="k3"), msgs)
check(who == "DeepSeek deepseek-flash" and "max_tokens" in LOG[-1][1], "DeepSeek selected, uses max_tokens")
check(LOG[-1][1].get("thinking") == {"type": "disabled"}, "DeepSeek answers straight away, without its thinking mode")
P["deepseek"]["base_url"] = base + "/nothink/v1"
r, who = ask(dict(cfg, ai_provider="deepseek", deepseek_api_key="k3"), msgs)
check("nothink" in r and "thinking" not in LOG[-1][1], "a DeepSeek model that doesn't take the thinking switch is asked again without it")
P["deepseek"]["base_url"] = base + "/ok/v1"
P["openai"]["base_url"] = base + "/ok/v1"
ask(cfg, msgs)
check("max_completion_tokens" in LOG[-1][1], "OpenAI uses max_completion_tokens")

P["openai"]["base_url"], P["gemini"]["base_url"] = base + "/down/v1", base + "/badkey/v1"
try:
    ask(cfg, msgs)
    check(False, "fallback with a bad key -> error")
except Exception as e:
    check(sc.openai_problem(e, "openai").startswith("Gemini"), "error names the provider that failed last (Gemini)")
check(sc.ai_key(dict(sc.DEFAULT_CONFIG, ai_provider="gemini")) == "", "no Gemini key by default")

# settings saved with a model name DeepSeek has switched off move to the current one; a working choice stays
os.makedirs(os.path.dirname(sc.CONFIG_PATH), exist_ok=True)
for old, want in (("deepseek-chat", "deepseek-flash"), ("deepseek-reasoner", "deepseek-flash"), ("deepseek-v4-pro", "deepseek-v4-pro")):
    with open(sc.CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump({"ai_provider": "deepseek", "deepseek_model": old}, fh)
    got = sc.load_config()["deepseek_model"]
    check(got == want, f"saved DeepSeek model {old} -> {got}")

# --- Anthropic (Claude) through its own SDK --------------------------------------------------------------------
P["anthropic"]["base_url"] = base + "/anth"
acfg = dict(sc.DEFAULT_CONFIG, ai_provider="anthropic", ai_free_first=False, anthropic_api_key="ak", openai_api_key="",
            gemini_api_key="", deepseek_api_key="")
turns = [{"role": "system", "content": "SYS"}, {"role": "assistant", "content": "earlier"},
         {"role": "user", "content": "hi"}, {"role": "user", "content": "again"}]
r, who = ask(acfg, turns)
body = LOG[-1][1]
check(who.startswith("Claude claude-opus-5-5") and r.startswith("OK from /anth"), "Anthropic selected and answers")
check(body.get("system") == "SYS" and len(body["messages"]) == 1 and body["messages"][0]["role"] == "user"
      and "hi" in body["messages"][0]["content"] and "again" in body["messages"][0]["content"],
      "system prompt moved out, turns merged, leading assistant turn dropped")
check(body.get("output_config") == {"effort": "low"} and "thinking" not in body, "light thinking effort, no thinking override")

P["anthropic"]["base_url"], P["openai"]["base_url"] = base + "/anthdown", base + "/ok/v1"
r, who = ask(dict(acfg, openai_api_key="k1"), msgs)
check(who.startswith("OpenAI"), "Anthropic overloaded -> falls back to OpenAI")

P["anthropic"]["base_url"] = base + "/anthbad"
try:
    ask(dict(acfg, openai_api_key="k1"), msgs)
    check(False, "Anthropic bad key -> error")
except Exception as e:
    check(sc.openai_problem(e, "anthropic").startswith("Claude didn't accept the API key"),
          "Anthropic bad key -> no fallback, names Claude and the key")

P["anthropic"]["base_url"] = base + "/anthcut"
n0 = len(LOG)
r, who = ask(acfg, msgs, max_tokens=50)
check(r.startswith("OK from") and [b["max_tokens"] for _, b in LOG[n0:]] == [50, 1024],
      "reply cut off by thinking -> retried with a bigger budget")
done()
