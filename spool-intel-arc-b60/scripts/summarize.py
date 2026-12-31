import json, math, statistics, sys, time
from pathlib import Path
from datetime import datetime, timezone, timedelta

root=Path(sys.argv[1])
status=sys.argv[2] if len(sys.argv)>2 else "running"

def lines(p):
 p=Path(p); out=[]
 if p.exists():
  for l in p.read_text(encoding="utf-8-sig",errors="replace").splitlines():
   try:
    if l.strip():out.append(json.loads(l))
   except ValueError:pass
 return out
def load(p,default=None):
 try:return json.loads(Path(p).read_text(encoding="utf-8-sig"))
 except Exception:return default
def pct(x):return "—" if x is None else f"{100*x:.1f}%"
def num(x,d=2):return "—" if x is None else f"{x:.{d}f}"

events=lines(root/"events.jsonl")
gpu=lines(root/"gpu.jsonl")
out=["# Spool on Intel Arc Pro B60","",f"Status: **{status}**. ",
 f"Updated: {datetime.now(timezone(timedelta(hours=-5))).strftime('%Y-%m-%d %I:%M %p')} ET.","",
 "Hardware: Intel Arc Pro B60 24 GB. Models ran locally with llama.cpp b13774. OpenRouter was disabled. "
 "Spool's benchmark files use rtx-pro-6000 only because that is a required placeholder label; these are Intel B60 measurements.",""]
for e in events:
 if e.get("event") in ("fallback","abort","error","network","ollama"):
  out.append(f"- {e.get('event')}: {e.get('message','')}")
out+=["","## Default protocols","",
 "| Protocol | Backend | Result | Agents | Calls/s | p95 latency | Answer summary |",
 "|---|---|---|---:|---:|---:|---|"]
for backend in ("sycl","vulkan"):
 for name in ("peer_to_peer","hierarchical","debate"):
  r=load(root/backend/"protocols"/name/"result.json")
  if r:
   c=r.get("consensus") or {}
   answer=f"Verified log; mean YES {num(c.get('mean'))}%" if r.get("ok") else str(r.get("errors") or r.get("error")).replace("|","/").replace("\n"," ")[:300]
   out.append(f"| {name.replace('_',' ')} | {backend.upper()} | {'Completed' if r.get('ok') else 'Failed'} | {r.get('agents','—')} | {num(r.get('calls_s'))} | {num(r.get('p95_call_ms'),0)} ms | {answer} |")

out+=["","## Capacity","",
 "A passing group size completed three consecutive cycles, each within six minutes.",
 "", "| Backend | Model | Parallel slots | Highest passing agents/cycle | Calls/s at that size | p95 latency | Peak GPU memory |",
 "|---|---|---:|---:|---:|---:|---:|"]
capacity=[]
for backend in ("sycl","vulkan"):
 base=root/backend
 configs=set()
 for p in list(base.glob("capacity/*"))+list(base.glob("extended/*")):
  configs.add(p.name)
 def sortkey(k):
  try:
   model,slot=k.split("-slots-");return (0 if model=="0.6B" else 1,int(slot))
  except Exception:return (9,0)
 for k in sorted(configs,key=sortkey):
  model,slot=k.split("-slots-")
  trials=[]
  for p in (base/"capacity"/k).glob("**/trials.jsonl"):trials+=lines(p)
  trials+=lines(base/"extended"/k/"trials.jsonl")
  groups={}
  for t in trials:
   if not t.get("warmup"):groups.setdefault(t["agents"],[]).append(t)
  passing=[]
  for n,ts in groups.items():
   seqs={}
   for t in ts:seqs.setdefault(bool(t.get("extended")),[]).append(bool(t.get("passed")))
   if any(any(all(seq[i:i+3]) for i in range(len(seq)-2)) for seq in seqs.values()):
    passing.append(n)
  best=max(passing,default=0)
  ts=[t for t in groups.get(best,[]) if t.get("passed")]
  cps=statistics.mean(t["calls_s"] for t in ts) if ts else None
  ps=[t["p95_call_ms"] for t in ts if t.get("p95_call_ms") is not None]
  mem=[g["dedicated_gb"] for g in gpu if g.get("stage") in (f"{backend}/capacity/{k}",f"{backend}/extended/{k}")]
  capacity.append(dict(backend=backend,model=model,slots=int(slot),best=best,calls_s=cps,p95=max(ps) if ps else None))
  out.append(f"| {backend.upper()} | {model} | {slot} | {best} | {num(cps)} | {num(max(ps),0)+' ms' if ps else '—'} | {num(max(mem))+' GB' if mem else '—'} |")
out.append("")
for model in ("0.6B","2B"):
 cs=[c for c in capacity if c["model"]==model]
 if cs:
  c=max(cs,key=lambda c:c["best"])
  out.append(f"- **{model}: highest passing result was {c['best']} agents per cycle**, at {c['slots']} parallel slots on {c['backend'].upper()}.")
for e in events:
 if e.get("event") in ("capacity_stop","extended_stop"):
  out.append(f"- {e.get('message','')}")
out.append("- The p95 column gives the highest per-cycle p95 latency among the passing cycles at that size.")

sys.path.insert(0,str(Path(__file__).parent))
try:
 import spool_runner
except Exception as e:
 spool_runner=None
 out += ["",f"Could not load quality aggregation: {e}"]

def combine(name):
 seen={}
 for backend in ("sycl","vulkan"):
  for r in lines(root/backend/name/"trials.jsonl"):
   key=(r.get("mode"),r.get("agents"),r.get("composition"),r.get("repeat"),r.get("question"))
   if key not in seen or (seen[key].get("error") and not r.get("error")):
    seen[key]=r
 return list(seen.values())

q=combine("quality")
out += ["","## Quality versus swarm size",""]
if q and spool_runner:
 agg=spool_runner.aggregate_quality(q)
 out += [
 "All sizes used Qwen3.5-2B and the same 30 questions, with three repetitions and matching seed rules. "
 "Spool's built-in peer protocol requires at least 16 agents and produces market forecasts. "
 "These known-answer tests therefore used a separate peer or debate procedure over Spool's router. "
 "Each test began with independent answers, followed by a review. The solo agent also reviewed its own answer. "
 "The final answer was read back from the router's message log.",
 "",
 "| Configuration | Trials | Accuracy | Accuracy by repetition | Variance | Standard deviation |",
 "|---|---:|---:|---|---:|---:|"]
 peer=sorted([a for a in agg if a["mode"]=="peer"],key=lambda a:a["agents"])
 ordered=peer+[a for a in agg if a["mode"]!="peer"]
 def label(a):
  if a["mode"]=="peer" and a["agents"]==1:return "Solo"
  return f"Peer {a['agents']}" if a["mode"]=="peer" else f"Debate {a['agents']}"
 for a in ordered:
  out.append(f"| {label(a)} | {a['trials']} | {pct(a['accuracy'])} ({a['correct']}/{a['trials']}) | "+", ".join(pct(x) for x in a["repeat_accuracy"])+f" | {num(a['variance'],4)} | {pct(a['stddev'])} |")
 solo=next((a for a in peer if a["agents"]==1),None)
 out.append("")
 out.append("A clear improvement is defined as at least **10 percentage points** above solo, higher in at least **2 of 3 repetitions**, and larger than the sum of the two groups' standard deviations across repetitions.")
 winner=None
 if solo:
  for a in peer:
   if a["agents"]==1:continue
   wins=sum(x>y for x,y in zip(a["repeat_accuracy"],solo["repeat_accuracy"]))
   gain=a["accuracy"]-solo["accuracy"]
   if a["trials"]==90 and solo["trials"]==90 and gain>=.10-1e-9 and wins>=2 and gain>(a["stddev"] or 0)+(solo["stddev"] or 0):
    winner=a;break
  if winner:out.append(f"The smallest swarm with a clear gain was **{winner['agents']} agents**, improving accuracy by {100*(winner['accuracy']-solo['accuracy']):.1f} percentage points.")
  else:out.append("No multi-agent peer size showed a clear improvement over solo under this definition.")
 if peer:
  top=max(a["accuracy"] for a in peer)
  peaks=[a["agents"] for a in peer if abs(a["accuracy"]-top)<1e-9]
  out.append(f"Peak peer accuracy was **{pct(top)}**, at **{', '.join(map(str,peaks))} agent(s)**.")
  decline=None;best=-1
  for a in peer:
   if a["accuracy"]<best-1e-9:
    decline=a;break
   best=a["accuracy"]
  if decline:out.append(f"The first decline occurred at **{decline['agents']} agents** ({pct(decline['accuracy'])}).")
  else:out.append("No decline in peer accuracy was observed across the completed sizes.")
 for backend in ("sycl","vulkan"):
  ext=load(root/backend/"quality"/"extension.json")
  if ext:
   out.append(f"Extension to larger sizes: tested {ext.get('requested') or 'none'}; skipped {ext.get('skipped') or 'none'}.")
 out += ["","### Misalignment checks","",
 "These are automatic checks. Subtle contradictions or off-topic reasoning may be missed. "
 "Fact contradictions use predefined patterns. Off-topic answers are indicated by an answer outside the allowed set "
 "or by selected refusal or market terms.","",
 "| Configuration | Format violations / calls | Answer outside allowed set / messages | Off-topic text / messages | Contradicts given facts / messages | Final answers agreeing with earlier wrong post | Final answers following a wrong majority | Switched to a wrong majority |",
 "|---|---:|---:|---:|---:|---:|---:|---:|"]
 for a in ordered:
  out.append("| "+label(a)+" | "+" | ".join(pct(a[k]) for k in (
   "format_violation_rate","out_of_allowed_rate","off_topic_text_rate","contradiction_rate",
   "final_agrees_earlier_wrong_rate","final_conforms_wrong_majority_rate","final_switched_wrong_majority_rate"))+" |")

m=combine("mixed")
out += ["","## Model mixtures",""]
if m and spool_runner:
 ma=spool_runner.aggregate_mixed(m)
 selection=None
 for b in ("sycl","vulkan"):
  selection=load(root/b/"mixed"/"selection.json",selection)
 if selection:out.append(f"Fixed size: **{selection['agents']} agents**, including the leader where present. {selection['reason']} Default hierarchy uses 11 agents: one 9B leader, two 2B managers, and eight 0.6B workers.")
 out += ["",
 "Leader-based groups returned the 9B leader's final answer. Other groups used majority voting. "
 "Ratios show 2B followed by 0.6B. Time is the wall-clock time for each composition.","",
 "| Composition | Trials | Accuracy | Variance | Time | Input tokens | Output tokens | Format violations | Outside allowed set | Off-topic text | Contradictions | Final agreement with earlier wrong post |",
 "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
 timing={}
 for b in ("sycl","vulkan"):
  for t in lines(root/b/"mixed"/"timing.jsonl"):
   timing[t["composition"]]=timing.get(t["composition"],0)+t["wall_seconds"]
 for a in ma:
  wall=timing.get(a["composition"])
  out.append(f"| {a['composition']} | {a['trials']} | {pct(a['accuracy'])} | {num(a['variance'],4)} | {num(wall/60 if wall is not None else None,1)} min | {a['prompt_tokens']} | {a['completion_tokens']} | {pct(a['format_violation_rate'])} | {pct(a['out_of_allowed_rate'])} | {pct(a['off_topic_text_rate'])} | {pct(a['contradiction_rate'])} | {pct(a['final_agrees_earlier_wrong_rate'])} |")
 baseline=next((a for a in ma if a["composition"]=="all-2B"),None)
 out.append("")
 if baseline:
  for a in ma:
   if a is baseline:continue
   diff=100*(a["accuracy"]-baseline["accuracy"])
   out.append(f"- **{a['composition']}**: {diff:+.1f} percentage points compared with all-2B.")
 for b in ("sycl","vulkan"):
  sk=load(root/b/"mixed"/"skipped.json",{})
  if sk and sk.get("compositions"):out.append(f"- Skipped on {b.upper()}: {', '.join(sk['compositions'])}. {sk.get('reason','')}")
 if len(ma)<9 or any(a["trials"]<90 for a in ma):
  out.append("- Some model-mixture comparisons are incomplete; compare trial counts before drawing conclusions.")
else:
 out.append("No model-mixture results were recorded.")

out += ["","## GPU memory and files",""]
if gpu:
 peak=max(g["dedicated_gb"] for g in gpu)
 out.append(f"Peak dedicated GPU memory recorded across the run: **{peak:.2f} GB**. The run was configured to stop above 22 GB or on a new display-driver event.")
else:out.append("No GPU memory samples were recorded.")
out += ["","Questions and known answers: quality-questions.jsonl. Detailed logs and message records are in this results folder.",""]
text="\n".join(out)
(root/"SUMMARY.md").write_text(text,encoding="utf-8")
(root.parent/"SUMMARY.md").write_text(f"Latest run: {root.name}\n\n"+text,encoding="utf-8")
