# Loopback-only OpenRouter forwarding proxy with a persistent cost ledger (Windows side, stdlib only).
# The key is loaded into memory from the OPENROUTER_API_KEY environment variable and is never printed or written.
import json, os, re, sys, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RUN = sys.argv[1]
PORTS = [int(p) for p in sys.argv[2].split(",")]
HARD_CAP = 13.0
# Conservative reservation prices (USD per token), well above current list prices, so in-flight reservations over-cover.
ALLOWED = {"deepseek/deepseek-v4.1-flash-1214": (0.5e-6, 2.0e-6), "deepseek/deepseek-v4-pro": (3.0e-6, 6.0e-6)}
LEDGER = os.path.join(RUN, "ledger.json"); LOG = os.path.join(RUN, "ledger.jsonl")
CAPF = os.path.join(RUN, "cap.json"); CFG = os.path.join(RUN, "current_config.txt"); EVENTS = os.path.join(RUN, "proxy-events.jsonl")

def load_key():
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not k:
        raise SystemExit("Set the OPENROUTER_API_KEY environment variable")
    return k
KEY = load_key()

lock = threading.Lock()
reserved = [0.0]
if os.path.exists(LEDGER):
    state = json.load(open(LEDGER, encoding="utf-8"))
else:
    state = {"spent_usd": 0.0, "calls": 0, "failed": 0, "refused_for_cap": 0, "cap_reached": False,
             "by_config": {}, "by_model": {}, "coding_help_usd": 0.0}

def now(): return time.strftime("%Y-%m-%dT%H:%M:%S%z")
def event(kind, msg):
    with open(EVENTS, "a", encoding="utf-8") as f: f.write(json.dumps({"time": now(), "event": kind, "message": msg}) + "\n")
def cap():
    try: c = float(json.load(open(CAPF, encoding="utf-8"))["cap"])
    except Exception: c = 7.0
    return min(c, HARD_CAP)
def config():
    try: return open(CFG, encoding="utf-8").read().strip()[:60] or "unknown"
    except Exception: return "unknown"
def persist():
    state["reserved_usd"] = round(reserved[0], 6); state["cap_usd"] = cap(); state["updated"] = now()
    tmp = LEDGER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(state, f, indent=1)
    os.replace(tmp, LEDGER)
def reserve(est):
    with lock:
        if state["spent_usd"] + reserved[0] + est > cap():
            state["refused_for_cap"] += 1
            if state["spent_usd"] + est > cap() or reserved[0] == 0: state["cap_reached"] = True
            persist(); return False
        reserved[0] += est; return True
def settle(est, rec):
    with lock:
        reserved[0] = max(0.0, reserved[0] - est)
        cost = float(rec.get("cost_usd") or 0.0)
        state["spent_usd"] += cost
        ok = rec.get("ok", False)
        state["calls" if ok else "failed"] += 1
        for key, bucket in ((rec["config"], state["by_config"]), (rec["model"], state["by_model"])):
            b = bucket.setdefault(key, {"cost_usd": 0.0, "calls": 0, "failed": 0, "prompt_tokens": 0, "completion_tokens": 0, "repaired": 0})
            b["cost_usd"] += cost; b["calls" if ok else "failed"] += 1
            b["prompt_tokens"] += rec.get("prompt_tokens", 0) or 0; b["completion_tokens"] += rec.get("completion_tokens", 0) or 0
            b["repaired"] += 1 if rec.get("repaired") else 0
        if state["spent_usd"] >= cap(): state["cap_reached"] = True
        persist()
        with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps(rec) + "\n")

def repair(content):
    try:
        row = json.loads(content)
        if isinstance(row, dict) and set(row) == {"work", "answer"} and all(isinstance(row[k], str) and row[k].strip() for k in row):
            return content, False
    except Exception: row = None
    m = re.search(r"\{.*\}", content or "", re.S)
    if m:
        try: row = json.loads(m.group(0))
        except Exception: row = None
    if isinstance(row, dict) and str(row.get("answer", "")).strip():
        work = str(row.get("work") or row.get("brief_work") or "-").strip() or "-"
        return json.dumps({"work": work[:180], "answer": str(row["answer"]).strip()[:32]}, ensure_ascii=False), True
    return content, False

def upstream(body):
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json", "X-Title": "spool-b60-followup"})
    try:
        with urllib.request.urlopen(req, timeout=150) as r: return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try: j = json.loads(e.read().decode("utf-8"))
        except Exception: j = {}
        return e.code, j

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def reply(self, code, obj):
        b = json.dumps(obj).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"): return self.reply(200, {"object": "list", "data": [{"id": m, "object": "model"} for m in ALLOWED]})
        if self.path.rstrip("/").endswith("/health"): return self.reply(200, {"status": "ok"})
        return self.reply(404, {"error": {"message": "not found"}})
    def do_POST(self):
        if not self.path.rstrip("/").endswith("/chat/completions"): return self.reply(404, {"error": {"message": "not found"}})
        try: body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8"))
        except Exception: return self.reply(400, {"error": {"message": "bad json"}})
        model = body.get("model")
        if model not in ALLOWED: return self.reply(400, {"error": {"message": "model not allowed by follow-up proxy"}})
        for k in ("chat_template_kwargs", "stream", "stream_options"): body.pop(k, None)
        body["usage"] = {"include": True}; body["reasoning"] = {"enabled": False}
        body["max_tokens"] = min(int(body.get("max_tokens") or 160), 400)
        pin, pout = ALLOWED[model]
        est = (len(json.dumps(body.get("messages", []))) / 2.5 * pin + body["max_tokens"] * pout) * 1.5 + 0.00002
        cfg = config(); fallback = False
        for attempt in range(4):
            if not reserve(est):
                return self.reply(402, {"error": {"message": "inference refused: budget cap reached", "type": "budget"}})
            rec = {"time": now(), "config": cfg, "model": model, "attempt": attempt + 1, "ok": False, "cost_usd": 0.0}
            t0 = time.time()
            try: status, j = upstream(body)
            except Exception as e:
                rec["error"] = type(e).__name__; settle(est, rec); time.sleep(2 * (attempt + 1)); continue
            rec["status"] = status; rec["latency_s"] = round(time.time() - t0, 2)
            if status == 200 and j.get("choices"):
                u = j.get("usage") or {}
                c = u.get("cost")
                rec.update(ok=True, prompt_tokens=u.get("prompt_tokens"), completion_tokens=u.get("completion_tokens"),
                           provider=j.get("provider"), json_object_fallback=fallback)
                if isinstance(c, (int, float)): rec["cost_usd"] = float(c); rec["cost_source"] = "openrouter_usage"
                else: rec["cost_usd"] = est; rec["cost_source"] = "reservation_estimate"
                msg = j["choices"][0].get("message") or {}
                content, fixed = repair(msg.get("content") or "")
                msg["content"] = content; msg.pop("reasoning", None); msg.pop("reasoning_details", None)
                j["choices"][0]["message"] = msg; rec["repaired"] = fixed
                settle(est, rec)
                return self.reply(200, j)
            err = str((j.get("error") or {}).get("message", ""))[:200]
            rec["error"] = err; settle(est, rec)
            if status == 400 and not fallback and "response_format" in body:
                body["response_format"] = {"type": "json_object"}; fallback = True
                event("json_object_fallback", f"{model}: {err}"); continue
            if status in (408, 429, 500, 502, 503, 504):
                time.sleep(2 * (attempt + 1)); continue
            return self.reply(502, {"error": {"message": f"inference upstream status {status}: {err}"}})
        return self.reply(502, {"error": {"message": "inference upstream failed after retries"}})

class S(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

if __name__ == "__main__":
    persist()
    servers = [S(("127.0.0.1", p), H) for p in PORTS]
    for s in servers[1:]: threading.Thread(target=s.serve_forever, daemon=True).start()
    event("started", f"proxy listening on 127.0.0.1 ports {PORTS}; cap {cap()} (hard {HARD_CAP})")
    servers[0].serve_forever()
