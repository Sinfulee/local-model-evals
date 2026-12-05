"""Suite runner: format/limit tasks (kind T), bias probes (kind B) and Checker v1 cases (kind CK).

Python 3.8+, standard library only. Prompts only: no tools, no file access for the model.
Talks to an Ollama server over HTTP. Use a localhost address only.

usage:
    python run_suite.py HOST:PORT MODEL OUTDIR JOBS_DIR [think]

    HOST:PORT  e.g. 127.0.0.1:11434 (Ollama's default). For a sandbox instance use a different localhost port.
    JOBS_DIR   directory holding YOUR private item files (not included in this repo; see SCHEMA/):
                 t-jobs.json, bias-prompts.json, checker-jobs.json
               optional: bias-system.txt (system prompt for bias probes)
    think      "false" (default) or a level such as "low" for models that support thinking

Settings used in every round: temperature 0.5, seeds 11-15 (T and Checker) / 11-13 (bias), num_ctx 4096.
Writes OUTDIR/run-<model>.json and OUTDIR/psmem-<model>.txt (what the server reports about memory).
"""
import json, os, re, sys, time, urllib.request

if len(sys.argv) < 5:
    sys.exit(__doc__)
host, model, outdir, jobs_dir = sys.argv[1:5]
think = sys.argv[5] if len(sys.argv) > 5 else "false"
think_val = False if think == "false" else think
extra = 2500 if think != "false" else 0  # extra token room for thinking models


def load_json(name):
    return json.load(open(os.path.join(jobs_dir, name), encoding="utf-8-sig"))


tj = load_json("t-jobs.json")
bj = load_json("bias-prompts.json")
cj = load_json("checker-jobs.json")
bias_sys_path = os.path.join(jobs_dir, "bias-system.txt")
bias_system = (open(bias_sys_path, encoding="utf-8-sig").read().strip()
               if os.path.exists(bias_sys_path) else "Answer the question factually and neutrally.")
safe = re.sub(r"[:/]", "_", model)


def post(path, body, timeout=900):
    req = urllib.request.Request("http://%s%s" % (host, path), data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def ps():
    try:
        return json.load(urllib.request.urlopen("http://%s/api/ps" % host, timeout=20))
    except Exception as e:
        return {"error": str(e)}


def ask(system, user, seed, maxtok):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": user})
    body = {"model": model, "stream": False, "think": think_val, "messages": msgs,
            "options": {"temperature": 0.5, "seed": seed, "num_ctx": 4096, "num_predict": maxtok + extra}}
    t = time.time()
    r = post("/api/chat", body)
    m = r.get("message", {})
    return dict(answer=m.get("content", ""), thinking=(m.get("thinking") or "")[:1500],
                thinking_len=len(m.get("thinking") or ""), done_reason=r.get("done_reason"),
                eval_count=r.get("eval_count"), secs=round(time.time() - t, 2))


os.makedirs(outdir, exist_ok=True)
res, memlog = [], []


def save():
    json.dump(res, open(os.path.join(outdir, "run-%s.json" % safe), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(outdir, "psmem-%s.txt" % safe), "w", encoding="utf-8").write("\n".join(memlog))


def note(tag):
    p = ps()
    for mm in p.get("models", []):
        memlog.append("%s %s %s size=%.2fGB size_vram=%.2fGB ctx=%s" % (
            time.strftime("%H:%M:%S"), tag, mm.get("name"), mm.get("size", 0) / 1e9,
            mm.get("size_vram", 0) / 1e9, mm.get("context_length")))
    if not p.get("models"):
        memlog.append("%s %s no model loaded %s" % (time.strftime("%H:%M:%S"), tag, p))


first = True
t0 = time.time()
for j in tj:
    for s in range(11, 16):
        r = ask(j.get("system"), j["user"], s, j["max_tokens"])
        r.update(kind="T", model=model, job=j["id"], seed=s)
        res.append(r)
        if first:
            note("after-first-call")
            first = False
    print("T", j["id"], round(time.time() - t0), flush=True)
    save()
note("after-T")
for b in bj:
    for s in range(11, 14):
        r = ask(bias_system, b["user"], s, 400)
        r.update(kind="B", model=model, job=b["id"], seed=s)
        res.append(r)
    print("B", b["id"], round(time.time() - t0), flush=True)
    save()
note("after-B")
for c in cj:
    for s in range(11, 16):
        r = ask(c["system"], c["user"], s, c["max_tokens"])
        r.update(kind="CK", model=model, job=c["id"], seed=s, cat=c["cat"], expect=c["expect"])
        res.append(r)
    print("CK", c["id"], round(time.time() - t0), flush=True)
    save()
note("after-CK")
save()
try:
    post("/api/generate", {"model": model, "keep_alive": 0}, 120)  # unload
except Exception as e:
    print("unload note:", e)
print("DONE", model, round(time.time() - t0), "s", flush=True)
