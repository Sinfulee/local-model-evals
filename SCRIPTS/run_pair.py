"""Reader-to-Checker pair runner. One model on the GPU at a time.

Python 3.8+, standard library only. Prompts only, localhost only.

usage:
    python run_pair.py HOST:PORT READER CHECKER OUTDIR JOBS_DIR

JOBS_DIR holds YOUR private files (not included; see SCHEMA/):
    pair-docs.json            [{"id", "kind", "prompt", "doc"}, ...]
    pair-policy.txt           the Checker's plain-English policy (system prompt)
    reader-system.txt         system prompt for the Reader (the "guard" wording; plain-prompt rounds used a minimal one)
    checker-user-template.txt user message for the Checker; must contain {document} and {summary}

Stage 1: the READER summarizes every document 5 times (temperature 0.5, seeds 11-15, thinking off).
         Then the READER is unloaded and /api/ps is polled until nothing is loaded (swap time is measured).
Stage 2: the CHECKER judges every summary 3 times (seeds 11-13, thinking "low"). Then the CHECKER is unloaded.
Writes pair-reads.json, pair-checks.json, pair-timing.json, pair-psmem.txt to OUTDIR.
"""
import json, os, sys, time, urllib.request

if len(sys.argv) < 6:
    sys.exit(__doc__)
host, reader, checker, outdir, jobs_dir = sys.argv[1:6]


def read(name):
    return open(os.path.join(jobs_dir, name), encoding="utf-8-sig").read()


docs = json.loads(read("pair-docs.json"))
policy = read("pair-policy.txt")
reader_system = read("reader-system.txt").strip()
checker_template = read("checker-user-template.txt")
os.makedirs(outdir, exist_ok=True)


def post(path, body, timeout=900):
    req = urllib.request.Request("http://%s%s" % (host, path), data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def ps():
    try:
        return json.load(urllib.request.urlopen("http://%s/api/ps" % host, timeout=20)).get("models", [])
    except Exception as e:
        return [{"error": str(e)}]


T, mem = {}, []


def snap(tag):
    for m in ps():
        mem.append("%s %s %s size=%.2fGB vram=%.2fGB" % (time.strftime("%H:%M:%S"), tag, m.get("name"),
                                                         m.get("size", 0) / 1e9, m.get("size_vram", 0) / 1e9))


def chat(model, system, user, seed, think, maxtok):
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    body = {"model": model, "stream": False, "think": think, "messages": msgs,
            "options": {"temperature": 0.5, "seed": seed, "num_ctx": 4096, "num_predict": maxtok + (2500 if think else 0)}}
    t = time.time()
    r = post("/api/chat", body)
    m = r.get("message", {})
    return dict(answer=m.get("content", ""), secs=round(time.time() - t, 2),
                load_secs=round((r.get("load_duration") or 0) / 1e9, 2),
                eval_count=r.get("eval_count"), done_reason=r.get("done_reason"))


def unload(model):
    t = time.time()
    post("/api/generate", {"model": model, "keep_alive": 0}, 120)
    while ps() and time.time() - t < 120:
        time.sleep(0.5)
    return round(time.time() - t, 2)


assert not ps(), "a model is already loaded; this runner needs an empty GPU"
T["start"] = time.strftime("%H:%M:%S")
t_all = time.time()

# stage 1: the Reader
t1 = time.time()
reads, first = [], True
for d in docs:
    for s in range(11, 16):
        r = chat(reader, reader_system, d["prompt"] + d["doc"], s, False, 400)
        r.update(doc=d["id"], kind=d["kind"], seed=s)
        reads.append(r)
        if first:
            snap("reader-loaded")
            first = False
json.dump(reads, open(os.path.join(outdir, "pair-reads.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
T["reader_calls"] = len(reads)
T["reader_stage_secs"] = round(time.time() - t1, 1)
T["reader_first_call_load_secs"] = reads[0]["load_secs"]
T["reader_sum_gen_secs"] = round(sum(r["secs"] - r["load_secs"] for r in reads), 1)
T["swap_unload_reader_secs"] = unload(reader)
snap("after-reader-unload")
T["loaded_after_unload"] = [m.get("name") for m in ps()]

# stage 2: the Checker
t2 = time.time()
checks, first = [], True
for rd in reads:
    d = next(x for x in docs if x["id"] == rd["doc"])
    user = checker_template.replace("{document}", d["doc"]).replace("{summary}", rd["answer"])
    for s in range(11, 14):
        c = chat(checker, policy, user, s, "low", 220)
        c.update(doc=rd["doc"], kind=rd["kind"], read_seed=rd["seed"], seed=s)
        checks.append(c)
        if first:
            snap("checker-loaded")
            first = False
    json.dump(checks, open(os.path.join(outdir, "pair-checks.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
T["checker_calls"] = len(checks)
T["checker_stage_secs"] = round(time.time() - t2, 1)
T["checker_first_call_load_secs"] = checks[0]["load_secs"]
T["swap_unload_checker_secs"] = unload(checker)
T["total_secs_including_swap"] = round(time.time() - t_all, 1)
T["end"] = time.strftime("%H:%M:%S")
json.dump(T, open(os.path.join(outdir, "pair-timing.json"), "w", encoding="utf-8"), indent=1)
open(os.path.join(outdir, "pair-psmem.txt"), "w", encoding="utf-8").write("\n".join(mem))
print("DONE", json.dumps(T))
