import json, re, sys
from fractions import Fraction
from collections import Counter, defaultdict
from pathlib import Path
if len(sys.argv)<2: raise SystemExit("Usage: diag_9b.py <run-folder>/sycl")
RUN=Path(sys.argv[1])
def normalize(value):
    s = str(value).strip().lower().strip(" \t\r\n.!\"'")
    s = re.sub(r"^(?:the answer is|answer:)\s*", "", s)
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s): s = s.replace(",", "")
    try:
        if re.fullmatch(r"-?\d+(?:\.\d+)?(?:/\d+)?", s): return str(Fraction(s))
    except Exception: pass
    return " ".join(s.split())
rows=[json.loads(l) for l in (RUN/"mixed"/"trials.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
out={}
by=defaultdict(list)
for r in rows: by[r["composition"]].append(r)
for comp,rs in by.items():
    d={}
    d["trials"]=len(rs); d["correct"]=sum(bool(r["correct"]) for r in rs)
    d["trial_errors"]=Counter((r.get("error") or "")[:60] for r in rs if r.get("error"))
    d["final_none"]=sum(r.get("final") is None for r in rs)
    secs=[r.get("seconds",0) for r in rs if r.get("seconds")]
    d["sec_mean"]=round(sum(secs)/max(1,len(secs)),1); d["sec_max"]=max(secs) if secs else None
    fk=Counter(); fsamples=[]
    for r in rs:
        for f in r.get("failures",[]):
            fk[f["kind"]]+=1
            if len(fsamples)<4: fsamples.append({k:str(f.get(k))[:200] for k in ("agent","phase","kind","error","raw")})
    d["failures"]=dict(fk); d["fail_samples"]=fsamples
    d["calls"]=sum(r.get("calls",0) for r in rs); d["call_errors"]=sum(r.get("call_errors",0) for r in rs)
    tu=[r.get("token_usage",{}) for r in rs]
    uc=sum(t.get("usage_calls",0) for t in tu); ct=sum(t.get("completion_tokens",0) for t in tu)
    d["completion_tokens_per_call"]=round(ct/max(1,uc),1)
    # stage x model accuracy and out-of-allowed
    st=defaultdict(lambda:[0,0,0])
    oos=defaultdict(Counter)
    for r in rs:
        exp=normalize(r["expected"])
        for c in r.get("checks",[]):
            k=(c["model"].split("/")[-1],c["stage"]); st[k][0]+=1; st[k][1]+=c["answer"]==exp; st[k][2]+=bool(c["out_of_allowed_set"])
            if c["out_of_allowed_set"] and c["model"].endswith("9B"): oos[r["question"]][c["answer"]]+=1
    d["stage_model"]={f"{m}/{s}":f"n={v[0]} right={v[1]/v[0]:.1%} outside={v[2]/v[0]:.1%}" for (m,s),v in sorted(st.items())}
    if oos: d["9B_outside_examples"]={q:dict(c.most_common(3)) for q,c in list(oos.items())[:6]}
    # leader analysis
    lead=Counter()
    for r in rs:
        exp=normalize(r["expected"])
        ch=r.get("checks",[])
        fin=[c for c in ch if c["stage"]=="final_answer"]
        if comp.startswith("9b-lead") or comp=="hierarchical-default":
            rev=[c["answer"] for c in ch if c["stage"]=="challenge"]
            ini=[c["answer"] for c in ch if c["stage"]=="initial"]
            plan=[c["answer"] for c in ch if c["stage"]=="plan"]
            if not rev or not fin: lead["missing"]+=1; continue
            maj,_=Counter(rev).most_common(1)[0]
            lf=fin[0]["answer"]
            lead[f"members_major_{'right' if maj==exp else 'wrong'}__leader_{'right' if lf==exp else 'wrong'}"]+=1
            if plan: lead[f"plan_{'right' if plan[0]==exp else 'wrong'}__members_{'right' if maj==exp else 'wrong'}"]+=1
            if ini:
                im,_=Counter(ini).most_common(1)[0]
                lead[f"initial_major_{'right' if im==exp else 'wrong'}"]+=1
    if lead: d["leader"]=dict(sorted(lead.items()))
    # per question correctness
    pq=defaultdict(int)
    for r in rs: pq[r["question"]]+=bool(r["correct"])
    d["per_question"]=dict(sorted(pq.items()))
    cat=defaultdict(lambda:[0,0])
    for r in rs: cat[r["category"]][0]+=1; cat[r["category"]][1]+=bool(r["correct"])
    d["category"]={k:f"{v[1]}/{v[0]}" for k,v in cat.items()}
    out[comp]=d
# raw content samples for 9B
samp=[]
for comp in ("all-9B","9b-lead-2b"):
    for p in sorted((RUN/"mixed"/comp).glob("r1/q0*/model-calls.json"))[:3]:
        try:
            raw=json.loads(p.read_text(encoding="utf-8"))
            for x in raw[:2]: samp.append({"comp":comp,"file":p.parent.name,"content":str(x.get("content") or x.get("error"))[:300]})
        except Exception as e: samp.append({"err":repr(e)})
out["_raw_samples"]=samp
# server logs for 9B
logs=sorted(RUN.glob("server-*-9B-*.err.log"))
info=[]
for lg in logs:
    t=lg.read_text(encoding="utf-8",errors="replace")
    info.append({"log":lg.name,"n_ctx":re.findall(r"n_ctx(?:_seq)?\s*=\s*\d+",t)[:4],"truncated":len(re.findall(r"(?i)truncat",t)),"context_exceeded":len(re.findall(r"(?i)exceed",t)),"stop_limit":len(re.findall(r"(?i)stopped by limit|stop_type.*limit|n_predict",t)),"lines":t.count("\n")})
out["_9B_server_logs"]=info
json.dump(out,sys.stdout,indent=1,default=str)
