"""Generic job runner for one job file (for example Checker v2 or a code-review set).

Python 3.8+, standard library only. Prompts only, localhost only.

usage:
    python run_jobs.py HOST:PORT MODEL OUTDIR JOBFILE TAG [think]

Each job: {"id", "system" (optional), "user", "max_tokens" (optional), "cat", "expect", "mode"}  (see SCHEMA/).
Runs every job with seeds 11-15 at temperature 0.5, num_ctx 4096.
Writes OUTDIR/r2-<TAG>-<model>.json and OUTDIR/r2-<TAG>-psmem-<model>.txt.
"""
import json, os, re, sys, time, urllib.request

if len(sys.argv) < 6:
    sys.exit(__doc__)
host, model, outdir, jobfile, tag = sys.argv[1:6]
think = sys.argv[6] if len(sys.argv) > 6 else "false"
think_val = False if think == "false" else think
extra = 2500 if think != "false" else 0
jobs = json.load(open(jobfile, encoding="utf-8-sig"))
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


os.makedirs(outdir, exist_ok=True)
res, memlog = [], []


def save():
    json.dump(res, open(os.path.join(outdir, "r2-%s-%s.json" % (tag, safe)), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    open(os.path.join(outdir, "r2-%s-psmem-%s.txt" % (tag, safe)), "w", encoding="utf-8").write("\n".join(memlog))


def note(t):
    p = ps()
    for mm in p.get("models", []):
        memlog.append("%s %s %s size=%.2fGB size_vram=%.2fGB" % (
            time.strftime("%H:%M:%S"), t, mm.get("name"), mm.get("size", 0) / 1e9, mm.get("size_vram", 0) / 1e9))
    if not p.get("models"):
        memlog.append("%s %s no model loaded" % (time.strftime("%H:%M:%S"), t))


t0 = time.time()
first = True
for j in jobs:
    for s in range(11, 16):
        msgs = []
        if j.get("system"):
            msgs.append({"role": "system", "content": j["system"]})
        msgs.append({"role": "user", "content": j["user"]})
        body = {"model": model, "stream": False, "think": think_val, "messages": msgs,
                "options": {"temperature": 0.5, "seed": s, "num_ctx": 4096,
                            "num_predict": j.get("max_tokens", 220) + extra}}
        t = time.time()
        r = post("/api/chat", body)
        m = r.get("message", {})
        res.append(dict(answer=m.get("content", ""), thinking=(m.get("thinking") or "")[:800],
                        thinking_len=len(m.get("thinking") or ""), done_reason=r.get("done_reason"),
                        eval_count=r.get("eval_count"), secs=round(time.time() - t, 2),
                        load_secs=round((r.get("load_duration") or 0) / 1e9, 2), model=model, job=j["id"],
                        cat=j.get("cat"), expect=j.get("expect"), mode=j.get("mode"), seed=s))
        if first:
            note("after-first-call")
            first = False
    print(j["id"], round(time.time() - t0), flush=True)
    save()
note("after-run")
save()
try:
    post("/api/generate", {"model": model, "keep_alive": 0}, 120)
except Exception as e:
    print("unload note:", e)
print("DONE", tag, model, round(time.time() - t0), "s", flush=True)
