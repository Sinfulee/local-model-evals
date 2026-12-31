# Builds SUMMARY.md for the Spool B60 follow-up run (Windows Python, stdlib only).
import json, sys, os, time
from pathlib import Path
RUN = Path(sys.argv[1]); STATUS = sys.argv[2] if len(sys.argv) > 2 else "unknown"
D = "$"
def lines(p):
    p = Path(p)
    if not p.exists(): return []
    out = []
    for l in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try: out.append(json.loads(l))
        except Exception: pass
    return out
def pct(x): return "-" if x is None else f"{x*100:.1f}%"
def num(x, d=1): return "-" if x is None else f"{x:,.{d}f}"
md = ["# Spool B60 follow-up", "", f"Status: **{STATUS}**. Updated {time.strftime('%Y-%m-%d %I:%M %p')} ET.", "",
      "All local runs used Qwen3.5-2B (Q4_K_M) on llama.cpp b13774 SYCL, bound to 127.0.0.1. The original run and its results were not modified.", ""]


tr = lines(RUN / "teams" / "team-runs.jsonl")
md += ["## (d) Parallel 16-agent teams", ""]
if tr:
    md += ["| Setup | Teams | Agents | Questions | Accuracy | Team answers/hour | Mean latency per team answer | p95 latency | Errors |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in tr:
        setup = f"{r['servers']} server(s) x {r['slots_per_server']} slots"
        md.append(f"| {setup} | {r['teams']} | {r['agents_total']} | {r['questions']} | {pct(r['accuracy'])} | {num(r['team_answers_per_hour'])} | {num(r['latency_mean_s'])} s | {num(r['latency_p95_s'])} s | {r['errors']} |")
    md += ["", "Team answers/hour = completed team answers / wall time for that team count (includes the tail while the last questions finish)."]
else: md.append("No results.")
md.append("")

cap = lines(RUN / "capacity" / "capacity.jsonl")
cs = lines(RUN / "capacity" / "capacity-summary.jsonl")
md += ["## (a)(b)(c) Capacity: agents per cycle", ""]
real = [r for r in cap if not r.get("warmup")]
if real:
    md += ["| Test | Servers x slots | Agents | Finished within 6 min | Passed 6-min | Finished within 12 min | Passed 12-min | Cycle time | Calls/s | p95 call |", "|---|---|---:|---:|---|---:|---|---:|---:|---:|"]
    for r in real:
        md.append(f"| {r['label']} | {r['servers']} x {r['slots_per_server']} | {r['agents']} | {r.get('completed_within_short')} | {'yes' if r['passed_short'] else 'no'} | {r['completed_within_long']} | {'yes' if r['passed_long'] else 'no'} | {num(r['seconds'],0)} s | {r.get('calls_s')} | {num((r.get('p95_call_ms') or 0)/1000,1)} s |")
    for s in cs:
        if "ceiling_low_passed" in s:
            md.append(f"\n- **{s['label']}: single-server 6-minute ceiling is between {s['ceiling_low_passed']} (passed) and {s['ceiling_high_failed']} (failed)** agents per cycle. One repeat per probe (the original run required three in a row), so treat the boundary as approximate.")
    md.append("- 12-minute numbers come from the same runs, which were given a 12-minute limit; a run that finished inside 6 minutes counts for both.")
else: md.append("No results.")
md.append("")

dd = RUN / "deepseek"
cfgs = lines(dd / "configs.jsonl")
md += ["## (e) DeepSeek + swarm cost test (OpenRouter)", ""]
led = {}
try: led = json.loads((dd / "ledger.json").read_text(encoding="utf-8"))
except Exception: pass
if cfgs:
    md += ["| Configuration | Agents | Trials | Accuracy | Paid calls | Cost | Cost per question | Cost per 1000 team answers | Team answers/hour (as run) | Mean latency |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in cfgs:
        md.append(f"| {c['config']} | {c['agents']} | {c['trials']} | {pct(c['accuracy'])} | {c['paid_calls']} | {D}{c['cost_usd']:.4f} | {D}{c['cost_per_question_usd']:.6f} | {D}{c['cost_per_1000_answers_usd']:.3f} | {num(c['team_answers_per_hour'])} | {num(c['latency_mean_s'])} s |")
    md += ["", "### Projected spend for teams running nonstop", "",
           "Cost per answer x answers per hour. One team runs back to back at its measured latency. DeepSeek-only teams scale roughly linearly with more teams (API-bound). Mixed teams share the one B60, so 8 or 24 mixed teams are capped at the throughput measured for that configuration in this run.", "",
           "| Configuration | Teams | 1 hour | 8 hours | 24 hours |", "|---|---:|---:|---:|---:|"]
    for c in cfgs:
        if not c["trials"] or not c.get("latency_mean_s"): continue
        per = c["cost_usd"] / c["trials"]
        single = 3600 / c["latency_mean_s"]
        for T in (1, 8, 24):
            rate = single * T
            if c["kind"] == "lead" and T > 1 and c.get("team_answers_per_hour"):
                rate = min(rate, max(c["team_answers_per_hour"], single))
            hr = per * rate
            md.append(f"| {c['config']} | {T} | {D}{hr:.3f} | {D}{hr*8:.2f} | {D}{hr*24:.2f} |")
    md.append("")
    md.append(f"Ledger: **{D}{led.get('spent_usd', 0):.4f} spent** across {led.get('calls', 0)} paid calls ({led.get('failed', 0)} failed or retried, {led.get('refused_for_cap', 0)} refused by the cap). Final cap setting {D}{led.get('cap_usd', 7)} (hard maximum {D}13). Separate coding-help spend: {D}{led.get('coding_help_usd', 0):.2f}.")
    rep = sum(c.get("repaired_json", 0) for c in cfgs)
    if rep: md.append(f"- {rep} DeepSeek replies were wrapped JSON and were unwrapped by the proxy so the harness could read them.")
else: md.append("No results.")
sk = []
try: sk = json.loads((dd / "skipped.json").read_text(encoding="utf-8"))
except Exception: pass
if sk:
    md += ["", "Skipped DeepSeek configurations:"] + [f"- {s['config']}: {s['reason']}" for s in sk]
md.append("")

ev = lines(RUN / "events.jsonl")
notes = [e for e in ev if e.get("event") in ("skip", "error", "abort", "note")]
if notes:
    md += ["## Skipped, changed or failed", ""] + [f"- {e['time'][11:16]} {e['event']}: {e['message']}" for e in notes]
gpu = lines(RUN / "gpu.jsonl")
if gpu:
    md += ["", f"Peak dedicated GPU memory during the follow-up: **{max(g['dedicated_gb'] for g in gpu):.2f} GB** (limit 22 GB). Lowest free system RAM: **{min(g.get('free_ram_gb', 99) for g in gpu):.1f} GB**."]
(RUN / "SUMMARY.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("summary written")
