#!/usr/bin/env python
# Spool B60 follow-up runner (WSL side). Separate from the original spool_runner.py; imports it read-only.
# Stages: teams (parallel 16-agent teams), capacity (6-min and 12-min windows), deepseek (OpenRouter cost test via local ledger proxy).
import sys, os, json, time, asyncio, argparse, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import spool_runner as sr
from spool import benchmark
from spool.data import Replay
import yaml

MAX_AGENTS = 1200            # hard maximum across all concurrent teams / agents, enforced here
FLASH = "deepseek/deepseek-v4.1-flash-1214"
PRO = "deepseek/deepseek-v4-pro"
Q2B = sr.MIX_MODELS["2B"]
ROOT = sr.ROOT
PROGRESS = None

def now(): return time.strftime("%Y-%m-%dT%H:%M:%S%z")
def beat(stage, **kw):
    if PROGRESS is None: return
    try: sr.save(PROGRESS, {"time": now(), "stage": stage, **kw})
    except Exception: pass
def guard(n, what):
    if n < 1 or n > MAX_AGENTS:
        raise SystemExit(f"Refusing {what}: {n} agents is outside 1..{MAX_AGENTS}")

class OnePool:
    def __init__(self, n): self.s = asyncio.Semaphore(n)
    def get(self, m): return self.s
class ModelPool:
    def __init__(self, limits, default): self.limits = limits; self.default = default; self.s = {}
    def get(self, m):
        if m not in self.s: self.s[m] = asyncio.Semaphore(self.limits.get(m, self.default))
        return self.s[m]

def slim(r, extra):
    keep = ("question","category","repeat","expected","final","correct","error","calls","call_errors","p95_call_ms","seconds","composition","agents","votes")
    d = {k: r.get(k) for k in keep}
    d["failures"] = len(r.get("failures", []) or [])
    d["format_failures"] = sum(1 for f in (r.get("failures") or []) if f.get("kind") == "format")
    d["request_failures"] = sum(1 for f in (r.get("failures") or []) if f.get("kind") == "request")
    d["token_usage"] = r.get("token_usage")
    d.update(extra)
    return d

# ---------------- (d) parallel teams ----------------
async def cmd_teams(a):
    qs = sr.load_lines(a.questions)
    eps = a.endpoints.split(",")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for T in [int(x) for x in a.teams.split(",")]:
        guard(T * 16, "parallel teams")
        nq = min(max(a.min_questions, a.per_team * T), len(qs) * 3)
        jobs = [(rep, q) for rep in range(3) for q in qs][:nq]
        queue = asyncio.Queue()
        for j in jobs: queue.put_nowait(j)
        pools = [OnePool(a.slots) for _ in eps]
        t0 = time.monotonic(); rows = []
        async def team(i):
            url = eps[i % len(eps)]; pool = pools[i % len(eps)]
            while True:
                try: rep, q = queue.get_nowait()
                except asyncio.QueueEmpty: return
                d = out / a.label / f"T{T}" / f"team{i:02d}" / f"r{rep+1}-q{q['id']:02d}"
                if d.exists(): d = d.with_name(d.name + f"-retry-{time.time_ns()}")
                s = time.monotonic()
                try:
                    r = await asyncio.wait_for(sr.quality_one(q, "peer", 16, rep, d, pool, url), timeout=600)
                except Exception as e:
                    r = {"question": q["id"], "category": q["category"], "repeat": rep, "expected": q["answer"],
                         "final": None, "correct": False, "error": repr(e)[:300]}
                e = time.monotonic()
                row = slim(r, {"label": a.label, "teams": T, "team": i, "endpoint": url, "servers": len(eps),
                               "slots_per_server": a.slots, "start_s": round(s - t0, 2), "end_s": round(e - t0, 2),
                               "latency_s": round(e - s, 2)})
                sr.append(out / "teams.jsonl", row); rows.append(row)
                beat("teams", label=a.label, teams=T, done=len(rows), total=nq)
        await asyncio.gather(*(team(i) for i in range(T)))
        wall = time.monotonic() - t0
        ok = [r for r in rows if not r.get("error")]
        lat = sorted(r["latency_s"] for r in ok)
        summ = {"label": a.label, "teams": T, "agents_total": T * 16, "servers": len(eps), "slots_per_server": a.slots,
                "questions": nq, "completed": len(ok), "errors": len(rows) - len(ok),
                "correct": sum(bool(r["correct"]) for r in rows), "accuracy": sum(bool(r["correct"]) for r in rows) / max(1, len(rows)),
                "wall_s": round(wall, 1), "team_answers_per_hour": round(len(ok) / wall * 3600, 1) if wall else None,
                "latency_mean_s": round(sum(lat) / len(lat), 1) if lat else None,
                "latency_p95_s": lat[max(0, int(0.95 * len(lat)) - 1)] if lat else None,
                "call_errors": sum(r.get("call_errors") or 0 for r in rows),
                "format_failures": sum(r["format_failures"] for r in rows), "time": now()}
        sr.append(out / "team-runs.jsonl", summ)
        print(json.dumps(summ), flush=True)
    return 0

# ---------------- (a)(b)(c) capacity with 6-min and 12-min windows ----------------
captured = {}
_orig_new_run = benchmark.new_run
def _new_run(*args, **kw):
    r = _orig_new_run(*args, **kw); captured["run"] = r; return r
benchmark.new_run = _new_run

async def one_capacity(size, eps, slots, short, long_, label, out, warmup=False):
    guard(size, "capacity cycle")
    snapshot = Replay(ROOT / "bench/market.json")
    config = yaml.safe_load((ROOT / "swarm.yaml").read_text())
    captured.clear(); mark = {}
    async def monitor():
        t0 = time.monotonic()
        while True:
            el = time.monotonic() - t0
            run = captured.get("run")
            try: d = sum(x.get("final") is not None and x.get("initial") is not None for x in run["agents"]) if run else 0
            except Exception: d = -1
            if el >= short and "short" not in mark: mark["short"] = d; mark["short_at"] = round(el, 1)
            beat("capacity", label=label, agents=size, elapsed_s=round(el), completed=d)
            await asyncio.sleep(max(0.5, min(5.0, short - el)) if el < short else 5.0)
    mon = asyncio.create_task(monitor())
    try:
        s = await benchmark.measure(snapshot, config, size, slots, long_, ",".join(eps), Q2B)
    finally:
        mon.cancel()
    secs = s["seconds"]
    rec = {**s, "label": label, "servers": len(eps), "slots_per_server": slots, "total_slots": slots * len(eps),
           "window_short_s": short, "window_long_s": long_, "warmup": warmup,
           "passed_short": bool(s["passed"] and secs <= short),
           "completed_within_short": s["completed"] if secs <= short else mark.get("short"),
           "short_mark_at_s": mark.get("short_at"),
           "passed_long": bool(s["passed"]), "completed_within_long": s["completed"], "time": now()}
    sr.append(out / "capacity.jsonl", rec)
    print(json.dumps({k: rec[k] for k in ("label","agents","servers","seconds","completed","passed_short","completed_within_short","passed_long","completed_within_long","calls_s","p95_call_ms")}), flush=True)
    return rec

async def cmd_capacity(a):
    eps = a.endpoints.split(","); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    await benchmark.verify_models(eps, Q2B)
    await one_capacity(max(6, 2 * len(eps)), eps, a.slots, 120, 120, a.label + "-warmup", out, warmup=True)
    result = {"label": a.label, "servers": len(eps), "slots_per_server": a.slots, "probes": []}
    if a.sizes:
        for size in [int(x) for x in a.sizes.split(",")]:
            rec = await one_capacity(size, eps, a.slots, a.short, a.long, a.label, out)
            result["probes"].append({k: rec[k] for k in ("agents","passed_short","completed_within_short","passed_long","completed_within_long","seconds")})
    else:
        low, high = a.low, a.high
        for _ in range(a.probes):
            if high - low <= a.resolution: break
            mid = int(round((low + high) / 2 / 10.0) * 10)
            rec = await one_capacity(mid, eps, a.slots, a.short, a.long, a.label, out)
            result["probes"].append({k: rec[k] for k in ("agents","passed_short","completed_within_short","passed_long","completed_within_long","seconds")})
            if rec["passed_short"]: low = mid
            else: high = mid
        result.update(ceiling_low_passed=low, ceiling_high_failed=high,
                      note="Bisection between a known pass (low) and a known fail (high); one repeat per probe.")
    sr.append(out / "capacity-summary.jsonl", result)
    print(json.dumps(result), flush=True)
    return 0

# ---------------- (e) DeepSeek + swarm cost test ----------------
CORE = [  # name, kind, model, agents, repeats ("odd" = 15 odd-numbered questions x1), concurrent trials
    ("flash-solo", "all", FLASH, 1, 3, 4), ("flash-4", "all", FLASH, 4, 3, 4), ("flash-8", "all", FLASH, 8, 3, 4),
    ("flash-16", "all", FLASH, 16, 3, 3),
    ("flash-lead-2b-8", "lead", FLASH, 8, 3, 4), ("flash-lead-2b-16", "lead", FLASH, 16, 2, 3),
    ("flash-lead-2b-32", "lead", FLASH, 32, 1, 2), ("flash-lead-2b-64", "lead", FLASH, 64, 1, 2),
    ("flash-lead-2b-128", "lead", FLASH, 128, "odd", 1),
    ("pro-lead-2b-32", "lead", PRO, 32, 1, 2), ("pro-lead-2b-64", "lead", PRO, 64, "odd", 2),
    ("flash-2", "all", FLASH, 2, 3, 4),
]
EXTRA = [("pro-solo", "all", PRO, 1, 3, 4), ("pro-4", "all", PRO, 4, 3, 4)]
DEFAULT_COST_PER_CALL = {FLASH: 0.0003, PRO: 0.003}   # conservative until measured

def read_ledger(d):
    try: return json.loads((d / "ledger.json").read_text())
    except Exception: return {"spent_usd": 0.0, "calls": 0, "by_config": {}, "by_model": {}, "cap_reached": False}

def paid_calls(kind, n, trials):
    return trials * (2 * n if kind == "all" else 2)

async def preflight(d):
    import httpx
    ok = {}
    (d / "current_config.txt").write_text("preflight")
    body = {"temperature": 0, "max_tokens": 160,
            "messages": [{"role": "system", "content": "Return JSON with brief work and a short answer."},
                         {"role": "user", "content": "What is 17 + 25? Answer with a number."}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "solution", "strict": True, "schema": {
                "type": "object", "properties": {"work": {"type": "string"}, "answer": {"type": "string"}},
                "required": ["work", "answer"], "additionalProperties": False}}}}
    async with httpx.AsyncClient(timeout=180) as c:
        for m in (FLASH, PRO):
            try:
                r = await c.post(os.environ["SPOOL_ORCHESTRATOR_URL"].rstrip("/") + "/chat/completions", json={**body, "model": m})
                j = r.json(); content = j["choices"][0]["message"]["content"]; row = json.loads(content)
                ok[m] = {"ok": set(row) == {"work", "answer"}, "answer": row.get("answer"), "status": r.status_code}
            except Exception as e:
                ok[m] = {"ok": False, "error": repr(e)[:200]}
    sr.save(d / "preflight.json", ok)
    return ok

async def run_config(cfg, qs, d, a):
    name, kind, model, n, reps, conc = cfg
    guard(n * conc, "DeepSeek swarm")
    if kind == "all" and n > 16: raise SystemExit("All-DeepSeek swarms above 16 are not allowed")
    sr.MIX_MODELS["9B"] = model          # the leader / DeepSeek slot routes to SPOOL_ORCHESTRATOR_URL (ledger proxy)
    comp = "all-9B" if kind == "all" else "9b-lead-2b"
    if reps == "odd": jobs = [(0, q) for q in qs if q["id"] % 2 == 1]
    else: jobs = [(rep, q) for rep in range(reps) for q in qs]
    (d / "current_config.txt").write_text(name)
    queue = asyncio.Queue()
    for j in jobs: queue.put_nowait(j)
    pool = ModelPool({Q2B: a.slots}, a.api_concurrency)
    rows = []; t0 = time.monotonic(); stop = {"cap": False}
    async def worker():
        while not stop["cap"]:
            try: rep, q = queue.get_nowait()
            except asyncio.QueueEmpty: return
            td = d / "trials" / name / f"r{rep+1}" / f"q{q['id']:02d}"
            if td.exists(): td = td.with_name(td.name + f"-retry-{time.time_ns()}")
            s = time.monotonic()
            try:
                r = await asyncio.wait_for(sr.quality_one(q, "mixed", n, rep, td, pool, os.environ["VLLM_BASE_URL"], comp), timeout=900)
            except Exception as e:
                r = {"question": q["id"], "category": q["category"], "repeat": rep, "expected": q["answer"],
                     "final": None, "correct": False, "error": repr(e)[:300]}
            row = slim(r, {"config": name, "kind": kind, "model": model, "n": n, "latency_s": round(time.monotonic() - s, 2),
                           "end_s": round(time.monotonic() - t0, 2)})
            sr.append(d / "trials.jsonl", row); rows.append(row)
            led = read_ledger(d)
            beat("deepseek", config=name, done=len(rows), total=len(jobs), spent_usd=round(led.get("spent_usd", 0), 4))
            if led.get("cap_reached"): stop["cap"] = True
    await asyncio.gather(*(worker() for _ in range(conc)))
    wall = time.monotonic() - t0
    led = read_ledger(d); bc = led.get("by_config", {}).get(name, {})
    ok = [r for r in rows if not r.get("error")]
    lat = sorted(r["latency_s"] for r in ok)
    cost = bc.get("cost_usd", 0.0)
    summ = {"config": name, "kind": kind, "model": model, "agents": n, "concurrent_trials": conc,
            "trials": len(rows), "planned": len(jobs), "errors": len(rows) - len(ok),
            "correct": sum(bool(r["correct"]) for r in rows), "accuracy": sum(bool(r["correct"]) for r in rows) / max(1, len(rows)),
            "wall_s": round(wall, 1), "latency_mean_s": round(sum(lat) / len(lat), 1) if lat else None,
            "team_answers_per_hour": round(len(ok) / wall * 3600, 1) if wall else None,
            "paid_calls": bc.get("calls", 0), "paid_failed_calls": bc.get("failed", 0), "repaired_json": bc.get("repaired", 0),
            "cost_usd": round(cost, 6), "cost_per_question_usd": round(cost / max(1, len(rows)), 7),
            "cost_per_1000_answers_usd": round(cost / max(1, len(rows)) * 1000, 4),
            "prompt_tokens": bc.get("prompt_tokens", 0), "completion_tokens": bc.get("completion_tokens", 0),
            "format_failures": sum(r["format_failures"] for r in rows), "request_failures": sum(r["request_failures"] for r in rows),
            "stopped_by_cap": stop["cap"], "time": now()}
    sr.append(d / "configs.jsonl", summ)
    print(json.dumps(summ), flush=True)
    return summ

async def cmd_deepseek(a):
    qs = sr.load_lines(a.questions)
    d = Path(a.out); d.mkdir(parents=True, exist_ok=True)
    skipped = []
    sr.save(d / "cap.json", {"cap": a.core_cap, "phase": "core"})
    pre = await preflight(d)
    print(json.dumps({"preflight": pre}), flush=True)
    def per_call(model):
        bm = read_ledger(d).get("by_model", {}).get(model, {})
        if bm.get("calls", 0) >= 5: return bm["cost_usd"] / bm["calls"] * 1.25
        return DEFAULT_COST_PER_CALL[model]
    for phase, cfgs, cap in (("core", CORE, a.core_cap), ("extra", EXTRA, a.max_cap)):
        sr.save(d / "cap.json", {"cap": min(cap, 13.0), "phase": phase})
        for cfg in cfgs:
            name, kind, model, n, reps, conc = cfg
            if not pre.get(model, {}).get("ok"):
                skipped.append({"config": name, "reason": f"preflight failed for {model}"}); continue
            led = read_ledger(d)
            if led.get("cap_reached"):
                skipped.append({"config": name, "reason": "budget cap reached"}); continue
            trials = 15 if reps == "odd" else reps * len(qs)
            projected = paid_calls(kind, n, trials) * per_call(model)
            if led.get("spent_usd", 0) + projected > min(cap, 13.0):
                skipped.append({"config": name, "reason": f"projected USD {projected:.3f} would exceed the USD {cap:.2f} {phase} cap"}); continue
            try:
                await run_config(cfg, qs, d, a)
            except SystemExit: raise
            except Exception as e:
                traceback.print_exc(); skipped.append({"config": name, "reason": "error: " + repr(e)[:200]})
            sr.save(d / "skipped.json", skipped)
    (d / "current_config.txt").write_text("done")
    sr.save(d / "skipped.json", skipped)
    return 0

def main():
    global PROGRESS
    p = argparse.ArgumentParser()
    p.add_argument("--progress", required=True)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("teams"); t.add_argument("--out", required=True); t.add_argument("--questions", required=True)
    t.add_argument("--endpoints", required=True); t.add_argument("--slots", type=int, required=True)
    t.add_argument("--teams", required=True); t.add_argument("--label", required=True)
    t.add_argument("--min-questions", type=int, default=30); t.add_argument("--per-team", type=int, default=2)
    c = sub.add_parser("capacity"); c.add_argument("--out", required=True); c.add_argument("--endpoints", required=True)
    c.add_argument("--slots", type=int, required=True); c.add_argument("--label", required=True)
    c.add_argument("--sizes", default=""); c.add_argument("--low", type=int, default=300); c.add_argument("--high", type=int, default=600)
    c.add_argument("--probes", type=int, default=3); c.add_argument("--resolution", type=int, default=40)
    c.add_argument("--short", type=float, default=360); c.add_argument("--long", type=float, default=720)
    e = sub.add_parser("deepseek"); e.add_argument("--out", required=True); e.add_argument("--questions", required=True)
    e.add_argument("--slots", type=int, default=32); e.add_argument("--api-concurrency", type=int, default=16)
    e.add_argument("--core-cap", type=float, default=7.0); e.add_argument("--max-cap", type=float, default=13.0)
    a = p.parse_args()
    PROGRESS = Path(a.progress)
    if a.cmd == "deepseek" and (a.core_cap > 13.0 or a.max_cap > 13.0): raise SystemExit("Cap above 13 USD refused")
    sr.block_external()   # WSL client talks only to 127.0.0.1 (local servers and the Windows ledger proxy)
    if a.cmd == "teams": return asyncio.run(cmd_teams(a))
    if a.cmd == "capacity": return asyncio.run(cmd_capacity(a))
    if a.cmd == "deepseek": return asyncio.run(cmd_deepseek(a))

if __name__ == "__main__":
    raise SystemExit(main())
